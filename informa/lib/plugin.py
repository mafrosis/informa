import contextlib
import datetime
import decimal
import inspect
import io
import json
import logging
import os
import pathlib
import socket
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
from informa.lib.utils import now_aest, raise_alarm

F = TypeVar('F', bound=Callable[..., Any])

logger = PluginAdapter(logging.getLogger('informa'))

# Smallest HTTP status considered a client error, for response mapping
HTTP_CLIENT_ERROR_MIN = 400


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
    commands: dict[str, click.core.Command] | None = None

    def __post_init__(self):
        'Load plugin state on startup to populate last_run, last_count'
        if self.state_cls:
            state = self.load_state()
            self.last_run = state.last_run
            self.last_count = state.last_count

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
            # run's --timeout is transport-only; pop it so it never reaches a callback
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

            # Capture stdout from the CLI function and send in HTTP response
            with contextlib.redirect_stdout(io.StringIO()) as f:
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
        Load or initialise plugin state

        Returns:
            An instance of the plugin's state class

        Raises:
            StateJsonDecodeError: If the state JSON file is empty
        '''
        try:
            state_dir = pathlib.Path(os.environ.get('STATE_DIR', './state')).resolve()

            with open(state_dir / f'{self.name}.json', encoding='utf8') as f:
                data = orjson.loads(f.read())
                if not data:
                    raise StateJsonDecodeError

            # Inflate JSON into the State dataclass
            state = self.state_cls.from_dict(data)
            self.logger.debug('Loaded state for %s', self.name)

        except (FileNotFoundError, orjson.JSONDecodeError):
            self.logger.debug('Empty state initialised for %s', self.name)
            state = self.state_cls()

        return cast('StateBase', state)

    def write_state(self, state: StateBase):
        'Persist plugin state to the filesystem'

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

        with open(state_dir / f'{self.name}.json', 'w', encoding='utf8') as f:
            f.write(orjson.dumps(state, default=default).decode())

    def setup_mqtt(self):
        'Publish an autodiscovery message for a HA sensor'
        mqtt_publish.single(
            f'homeassistant/sensor/informa/{self.name}_last_run/config',
            json.dumps({
                'name': f'Informa {self.name} Last Run',
                'unique_id': f'informa.plugins.{self.name}.last_run',
                'state_topic': f'informa/informa.plugins.{self.name}/last_run',
                'device': {'identifiers': ['informa'], 'manufacturer': 'mafro'},
            }),
            hostname='trevor',
            retain=True,
        )

        mqtt_publish.single(
            f'homeassistant/sensor/informa/{self.name}_last_count/config',
            json.dumps({
                'name': f'Informa {self.name} Last Count',
                'unique_id': f'informa.plugins.{self.name}.last_count',
                'state_topic': f'informa/informa.plugins.{self.name}/last_count',
                'device': {'identifiers': ['informa'], 'manufacturer': 'mafro'},
            }),
            hostname='trevor',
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
        '''
        result = ExecutionResult()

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

            # Update common plugin state attributes
            state.last_run = now_aest()
            state.last_count = ret

            if self.logger.getEffectiveLevel() != logging.DEBUG:
                # Publish state to MQTT
                publish_plugin_run_to_mqtt(self.name, state)
                self.logger.debug('Published to informa/%s via MQTT', self.name)

            # Persist plugin metadata
            self.write_state(state)
            self.logger.debug('Plugin returned %s. State persisted.', ret)
            result.count = ret

        except AppError as e:
            if alarm:
                raise_alarm(self.logger, str(e), e)
            result.error = e
        except ValidationError as e:
            if alarm:
                raise_alarm(self.logger, 'State ValidationError, possible corruption', e)
            result.error = e
        except Exception as e:  # noqa: BLE001
            if alarm:
                raise_alarm(self.logger, f'Unhandled exception {e.__class__.__name__}', e)
            result.error = e

        return result

    def last_run_impl(self):
        'When was the last run?'
        state = self.load_state()
        last_run = arrow.get(state.last_run).humanize() if state.last_run else 'Never'
        print(f'Last run: {last_run} (returned {state.last_count})')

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
    'Write plugin\'s output to a MQTT topic'
    client = mqtt.Client(CallbackAPIVersion.VERSION2)

    try:
        client.connect('trevor', 1883)
    except socket.gaierror:
        # Broker hostname is only resolvable on the home LAN
        logger.warning('Unable to connect to MQTT broker')
        return

    client.publish(
        f'informa/{plugin_name}/last_run', cast('datetime.datetime', state.last_run).isoformat(), retain=True
    )
    client.publish(f'informa/{plugin_name}/last_count', state.last_count, retain=True)
