import contextlib
import datetime
import decimal
import inspect
import json
import logging
import os
import pathlib
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from types import ModuleType
from typing import Any, TypeVar, cast

import arrow
import click
import orjson
import requests
import yaml
from dataclasses_json import DataClassJsonMixin
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from marshmallow.exceptions import ValidationError
from paho.mqtt import client as mqtt
from paho.mqtt import publish as mqtt_publish
from paho.mqtt.enums import CallbackAPIVersion
from pydantic import BaseModel

from informa.exceptions import (
    AppError,
    PluginAlreadyRunning,
    PluginDisabled,
    PluginRequiresConfigError,
    StateJsonDecodeError,
)
from informa.lib import ConfigBase, PluginAdapter, StateBase
from informa.lib.utils import capture_cli_output, now_aest, raise_alarm

F = TypeVar('F', bound=Callable[..., Any])

logger = PluginAdapter(logging.getLogger('informa'))

# Smallest HTTP status considered a client error, for response mapping
HTTP_CLIENT_ERROR_MIN = 400

# Failure summaries are bounded for MQTT sensor states (Home Assistant limit)
LAST_ERROR_MAX = 255


@dataclass
class InformaTask:
    func: Callable[..., Any]
    condition: str


class CliResponse(BaseModel):
    output: str


@dataclass
class ExecutionResult:
    'The outcome of one InformaPlugin.execute call'

    count: int | None = None
    error: Exception | None = None


@dataclass
class InformaPlugin:
    module: ModuleType
    tasks: list[InformaTask] = field(default_factory=list)
    enabled: bool | None = None
    api: APIRouter | None = None
    informa_hostname: str | None = None
    local: bool = False
    request_timeout: int | None = None
    last_run: datetime.datetime | None = None
    last_count: int | None = None
    last_error: str | None = None
    last_error_at: datetime.datetime | None = None
    commands: dict[str, click.core.Command] | None = None
    api_routes: list[Any] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def __post_init__(self):
        'Dataclass initialisation hook; state is read on demand, never at construction'

    @property
    def name(self):
        return self.module.__name__

    @cached_property
    def cli(self):
        for _, member in inspect.getmembers(self.module):
            if isinstance(member, click.core.Group):
                return member

    @cached_property
    def logger(self):
        def get_plugin_logger():
            '''
            Return the class attribute which is an instance of lib.PluginAdapter

            Returns:
                The PluginAdapter instance, or None if not found
            '''
            return next(iter([v for _, v in inspect.getmembers(self.module) if isinstance(v, PluginAdapter)]), None)

        return get_plugin_logger()

    @cached_property
    def state_cls(self):
        return self.get_class_attr(StateBase) or StateBase

    @cached_property
    def config_cls(self):
        return self.get_class_attr(ConfigBase)

    @cached_property
    def main_func(self):
        return self.module.main

    @property
    def execution_lock(self) -> threading.Lock:
        'The lock serialising execute and direct state-writing tasks of this plugin'
        return self._lock

    @contextlib.contextmanager
    def execution_guard(self):
        '''
        Acquire this plugin's execution lock without blocking

        The lock is released on exit, including when the guarded body raises. Direct
        state-writing CLI commands and `execute` share this guard, so every writer of
        the plugin's state serialises within one process.

        Raises:
            PluginAlreadyRunning: If the plugin is already executing

        Yields:
            None
        '''
        if not self._lock.acquire(blocking=False):
            raise PluginAlreadyRunning(self.name)
        try:
            yield
        finally:
            self._lock.release()

    def get_class_attr(self, type_):
        '''
        Return the class type defined in the plugin, which inherits from `type_`

        Returns:
            The matching class defined in the plugin module, or None if not found
        '''
        clss = [
            v for _, v in inspect.getmembers(self.module, inspect.isclass) if issubclass(v, type_) and v is not type_
        ]
        return next(iter(clss), None)

    def wrap_cli(self, cli_command: click.core.Command):
        '''
        Wrap CLI functions with dispatcher

        Returns:
            The click command with its callback wrapped by the dispatcher
        '''

        def dispatch(**kwargs):
            request_timeout = self.request_timeout
            if cli_command.name == 'run':
                # Only the lib-owned run option is transport-only; a custom callback's own
                # timeout argument must survive untouched
                request_timeout = kwargs.pop('timeout', None) or self.request_timeout

            if self.local:
                try:
                    cli_command.inner_callback(self, **kwargs)
                except click.ClickException:
                    raise
                except HTTPException as e:
                    raise click.ClickException(str(e.detail) or str(e.status_code)) from e
                except Exception as e:
                    # Report the same message a remote error response would carry
                    raise click.ClickException(str(e) or e.__class__.__name__) from e
                return

            try:
                # Handle pathlib objects before JSON serialization
                for k, v in kwargs.items():
                    kwargs[k] = str(v) if isinstance(v, pathlib.Path) else v

                # POST the CLI kwargs to Informa server
                resp = requests.post(
                    f'{self.informa_hostname}/cli/{self.name}/{cli_command.name}',
                    json=kwargs,
                    timeout=request_timeout,
                    verify=os.environ.get('CA_CERT') or True,
                )

                try:
                    body = resp.json()
                except requests.exceptions.JSONDecodeError as e:
                    detail = (
                        'Empty response from the server'
                        if not resp.text
                        else f'Invalid response from the server ({resp.text[:200]})'
                    )
                    raise click.ClickException(detail) from e

                # A 2xx must carry the expected envelope, not merely parse as JSON
                if not isinstance(body, dict) or 'output' not in body:
                    raise click.ClickException(f'Invalid response from the server ({resp.text[:200] or "<empty>"})')

                output = body.get('output') or ''
                if resp.status_code >= HTTP_CLIENT_ERROR_MIN:
                    # Print output captured before the failure, then the server's message
                    if output:
                        print(output, end='')
                    raise click.ClickException(body.get('detail') or f'{resp.status_code} {resp.reason}')

                print(output.strip())

            except requests.exceptions.ConnectionError as e:
                raise click.ClickException('It appears that Informa is currently down') from e
            except requests.RequestException as e:
                raise click.ClickException(str(e)) from e

        cli_command.callback = dispatch
        return cli_command

    def cli_handler(self, cli_command: click.core.Command):
        '''
        Handle HTTP requests by an Informa client CLI (calls originate in function `wrap_cli`)

        Returns:
            A function accepting CLI kwargs and returning a CliResponse on success, or a
            JSONResponse error body carrying output captured before the failure and a detail
        '''

        def error(status: int, output: str, detail: str) -> JSONResponse:
            return JSONResponse(status_code=status, content={'output': output, 'detail': detail})

        def inner(kwargs: dict):
            # Handle pathlib objects serialized in the JSON request body
            for p in cli_command.params:
                if isinstance(p.type, click.types.Path):
                    kwargs[p.name] = pathlib.Path(kwargs[p.name])

            # Capture this request's stdout from its own thread and send it in the response
            with capture_cli_output() as f:
                try:
                    # inner_callback is attached dynamically by Informa.configure_cli, so it is
                    # not visible to mypy as a Command attribute.
                    cast('Any', cli_command).inner_callback(self, **kwargs)
                except click.ClickException as e:
                    return error(400, f.getvalue(), e.format_message())
                except PluginAlreadyRunning as e:
                    return error(409, f.getvalue(), str(e))
                except PluginDisabled as e:
                    return error(409, f.getvalue(), str(e))
                except (AppError, ValidationError) as e:
                    return error(422, f.getvalue(), str(e))
                except HTTPException as e:
                    return error(e.status_code, f.getvalue(), str(e.detail))
                except Exception as e:
                    logger.exception('Unhandled error in CLI command %s.%s', self.name, cli_command.name)
                    return error(500, f.getvalue(), str(e))
            return CliResponse(output=f.getvalue())

        return inner

    def load_config(self) -> DataClassJsonMixin | None:
        '''
        Load plugin config

        Returns:
            An instance of the plugin's config class, or None if the plugin has no config

        Raises:
            PluginRequiresConfigError: If the plugin's config file does not exist
        '''
        if self.config_cls is None:
            return None

        try:
            config_dir = pathlib.Path(os.environ.get('CONFIG_DIR', './config')).resolve()

            with open(config_dir / f'{self.name}.yaml', encoding='utf8') as f:
                data = yaml.load(f, Loader=yaml.Loader)  # noqa: S506
                if not data:
                    return None
        except FileNotFoundError as e:
            raise PluginRequiresConfigError(self.name) from e

        return cast('ConfigBase', self.config_cls.from_dict(data))

    def load_state(self) -> StateBase:
        '''
        Load plugin state, raising for a file that exists but cannot be decoded

        Returns:
            An instance of the plugin's state class; missing files initialise empty state

        Raises:
            StateJsonDecodeError: If the state file exists but is invalid JSON or does not match
                the plugin's state schema
        '''
        state_dir = pathlib.Path(os.environ.get('STATE_DIR', './state')).resolve()
        state_path = state_dir / f'{self.name}.json'

        decode_error: Exception | None = None
        data: dict | list | None = None
        try:
            with open(state_path, encoding='utf8') as f:
                raw = f.read()
        except FileNotFoundError:
            self.logger.debug('Empty state initialised for %s', self.name)
            return cast('StateBase', self.state_cls())
        except (OSError, UnicodeError) as e:
            decode_error = e

        if decode_error is None:
            try:
                data = orjson.loads(raw)
            except (orjson.JSONDecodeError, UnicodeError) as e:
                decode_error = e

        if decode_error is None and not data:
            decode_error = ValueError('state file is empty')

        if decode_error is None:
            try:
                state = self.state_cls.from_dict(data)
            except (TypeError, ValueError, KeyError, AttributeError, decimal.DecimalException) as e:
                decode_error = e

        if decode_error is not None:
            raise StateJsonDecodeError(
                f'{self.name} state file is invalid: {state_path} ({decode_error})'
            ) from decode_error

        self.logger.debug('Loaded state for %s', self.name)
        return cast('StateBase', state)

    def refresh_metadata(self):
        'Read last_run, last_count, last_error and last_error_at from state into the plugin\'s fields'
        state = self.load_state()
        self.last_run = state.last_run
        self.last_count = state.last_count
        self.last_error = state.last_error
        self.last_error_at = state.last_error_at

    def write_state(self, state: StateBase):
        '''
        Persist plugin state to the filesystem, replacing the destination atomically; raises
        TypeError for a type orjson cannot serialise
        '''

        def default(obj):
            '''
            Handler for types unknown to orjson

            Returns:
                A serializable representation of the object

            Raises:
                TypeError: If the object type is not supported
            '''
            if isinstance(obj, decimal.Decimal):
                return str(obj)
            if isinstance(obj, set):
                return list(obj)
            raise TypeError

        state_dir = pathlib.Path(os.environ.get('STATE_DIR', './state')).resolve()
        state_dir.mkdir(parents=True, exist_ok=True)

        # Serialise before touching the destination, then replace it in one step
        payload = orjson.dumps(state, default=default)
        tmp_path = state_dir / f'{self.name}.json.tmp'
        try:
            with open(tmp_path, 'wb') as f:
                f.write(payload)
            os.replace(tmp_path, state_dir / f'{self.name}.json')
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    def setup_mqtt(self):
        'Publish an autodiscovery message for a HA sensor'
        sensors = [
            ('last_run', 'Last Run'),
            ('last_count', 'Last Count'),
            ('last_error', 'Last Error'),
        ]
        for key, label in sensors:
            mqtt_publish.single(
                f'homeassistant/sensor/informa/{self.name}_{key}/config',
                json.dumps({
                    'name': f'Informa {self.name} {label}',
                    'unique_id': f'informa.plugins.{self.name}.{key}',
                    'state_topic': f'informa/{self.name}/{key}',
                    'device': {'identifiers': ['informa'], 'manufacturer': 'mafro'},
                }),
                hostname=os.environ.get('MQTT_HOST', 'trevor'),
                retain=True,
            )

    def execute(self, alarm: bool = True) -> ExecutionResult:
        '''
        Load plugin state, run plugin main function via callback, persist state to disk.

        Dynamically inspects the parameter `main_func` to determine if it has a parameter derived from
        `ConfigBase`, and if so, loads a plugin's config into an instance of this `ConfigBase` class.

        Args:
            alarm: Whether to email an alarm on failure; interactive runs set this False

        Returns:
            An ExecutionResult carrying the item count or the failure

        A concurrent invocation raises PluginAlreadyRunning through the execution guard.
        '''
        result = ExecutionResult()

        with self.execution_guard():
            state: StateBase | None = None
            try:
                state = self.load_state()

                self.logger.info('Running, last run: %s', state.last_run or 'Never')

                # Reload config each time plugin runs
                config = self.load_config()

                # Run plugin's decorated main function with or without config
                if config is not None:
                    ret = self.main_func(state, config)
                else:
                    ret = self.main_func(state)

                # Handle misbehaving plugins (when main does not return a value)
                if ret is None:
                    self.logger.debug('WARN: Plugin %s did not return a value', self.name)
                    ret = 1

                # Update common plugin state attributes, clearing any recorded failure
                state.last_run = now_aest()
                state.last_count = ret
                state.last_error = None
                state.last_error_at = None

                # Persist plugin metadata before any telemetry, so a broker failure cannot lose it
                self.write_state(state)
                self.logger.debug('Plugin returned %s. State persisted.', ret)
                result.count = ret
                self.last_run = state.last_run
                self.last_count = ret
                self.last_error = None
                self.last_error_at = None

                if self.logger.getEffectiveLevel() != logging.DEBUG:
                    # Publish state to MQTT only after it is safely on disk
                    publish_plugin_run_to_mqtt(self.name, state)
                    self.logger.debug('Published to informa/%s via MQTT', self.name)

            except AppError as e:
                self.record_failure(state, e, str(e), alarm)
                result.error = e
            except ValidationError as e:
                self.record_failure(state, e, 'State ValidationError, possible corruption', alarm)
                result.error = e
            except Exception as e:  # noqa: BLE001
                self.record_failure(state, e, f'Unhandled exception {e.__class__.__name__}', alarm)
                result.error = e

        return result

    def record_failure(self, state: StateBase | None, exc: Exception, alarm_msg: str, alarm: bool):
        '''
        Record a caught failure on the plugin's last durable state, best-effort, then alarm

        The error metadata is applied to a freshly loaded copy of the last durable state, never
        to the mutated state object a failed main received, so partial plugin work is not
        persisted. Persistence is skipped when the initial state load failed, and failure
        telemetry is published only after that write succeeds. An alarm-send or telemetry
        failure is logged and swallowed so it cannot replace the original ExecutionResult.
        '''
        published = False
        durable: StateBase | None = None

        if state is not None:
            try:
                durable = self.load_state()
                durable.last_error = f'{type(exc).__name__}: {exc}'[:LAST_ERROR_MAX]
                durable.last_error_at = now_aest()

                self.write_state(durable)
                self.logger.debug('Recorded failure for %s in state', self.name)

                # Assign the plugin's error metadata from the persisted state
                self.last_error = durable.last_error
                self.last_error_at = durable.last_error_at
                published = True
            except Exception as e:  # noqa: BLE001
                self.logger.error('Unable to record %s failure in state: %s', self.name, e)

        if published and durable is not None and self.logger.getEffectiveLevel() != logging.DEBUG:
            try:
                publish_plugin_run_to_mqtt(self.name, durable)
            except Exception as e:  # noqa: BLE001
                self.logger.error('Failed to publish failure telemetry for %s: %s', self.name, e)

        if alarm:
            try:
                raise_alarm(self.logger, alarm_msg, exc)
            except Exception as e:  # noqa: BLE001
                self.logger.error('Alarm send failed for %s: %s', self.name, e)

    def last_run_impl(self):
        'When was the last run?'
        state = self.load_state()
        last_run = arrow.get(state.last_run).humanize() if state.last_run else 'Never'
        print(f'Last run: {last_run} (returned {state.last_count})')

        if state.last_error:
            last_error_at = arrow.get(state.last_error_at).humanize() if state.last_error_at else 'unknown time'
            print(f'Last error: {state.last_error} ({last_error_at})')

    def run_now_impl(self):
        '''
        Run the plugin now in the foreground

        Raises:
            PluginDisabled: If the plugin is explicitly disabled
        '''
        if self.enabled is False:
            raise PluginDisabled(self.name)

        result = self.execute(alarm=False)
        if result.error is not None:
            raise result.error
        print(f'Ran {self.name}: {result.count} items')

    @cached_property
    def command_last_run(self):
        'Create a Click command for last-run that is bound to this plugin instance'

        @click.command('last-run')
        def last_run_cmd():
            self.last_run_impl()

        last_run_cmd.callback.__doc__ = self.last_run_impl.__doc__
        return last_run_cmd

    @cached_property
    def command_run_now(self):
        'Create a Click command for run that is bound to this plugin instance'

        @click.command('run')
        @click.option('--timeout', type=int, default=600, help='Request timeout in seconds')
        def run_cmd(timeout):  # noqa: ARG001
            self.run_now_impl()

        run_cmd.callback.__doc__ = self.run_now_impl.__doc__
        return run_cmd


def publish_plugin_run_to_mqtt(plugin_name: str, state: StateBase):
    '''
    Write plugin's output and failure record to MQTT topics, best-effort with bounded waits

    Args:
        plugin_name: Fully qualified plugin name
        state: Plugin state with last_count set; last_run may be None on a first-run failure,
            and last_error is published as a cleared (empty) payload once recovered
    '''
    broker_host = os.environ.get('MQTT_HOST', 'trevor')
    client = mqtt.Client(CallbackAPIVersion.VERSION2)
    client.connect_timeout = 5

    try:
        client.connect(broker_host, 1883)
        client.loop_start()
        infos = [
            client.publish(
                f'informa/{plugin_name}/last_run',
                state.last_run.isoformat() if state.last_run else None,
                retain=True,
            ),
            client.publish(f'informa/{plugin_name}/last_count', state.last_count, retain=True),
            # A None payload clears the broker's retained error after recovery
            client.publish(f'informa/{plugin_name}/last_error', state.last_error, retain=True),
        ]
        for info in infos:
            info.wait_for_publish(timeout=5)
            if not info.is_published():
                logger.warning('MQTT publish timed out for %s', plugin_name)
    except (OSError, RuntimeError, ValueError) as e:
        logger.warning('Unable to publish to MQTT broker: %s', e)
    finally:
        with contextlib.suppress(Exception):
            client.loop_stop()
            client.disconnect()
