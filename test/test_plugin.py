import datetime
import inspect
import io
import json
import logging
import os
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

import click
import pytest
import requests
from fastapi import HTTPException
from marshmallow.exceptions import ValidationError
from zoneinfo import ZoneInfo

from informa.exceptions import (
    AppError,
    MailgunKeyMissing,
    PluginAlreadyRunning,
    PluginDisabled,
    PluginRequiresConfigError,
    StateJsonDecodeError,
)
from informa.lib import ConfigBase, PluginAdapter, StateBase
from informa.lib.plugin import InformaPlugin, publish_plugin_run_to_mqtt
from informa.lib.utils import capture_cli_output, raise_alarm


@pytest.fixture
def mock_module():
    '''Create a mock plugin module'''
    module = Mock()
    module.__name__ = 'informa.plugins.test_plugin'

    # Mock logger
    from informa.lib import PluginAdapter
    import logging

    module.logger = PluginAdapter(logging.getLogger('informa'), 'test_plugin')

    return module


@pytest.fixture
def plugin_module():
    '''Create a mock plugin module'''
    module = Mock()
    module.__name__ = 'informa.plugins.test_plugin'

    # Mock logger
    module.logger = PluginAdapter(logging.getLogger('informa'), 'test_plugin')

    return module


@pytest.fixture
def test_plugin(plugin_module, temp_state_dir):
    '''Create a test plugin instance'''
    # Patch __post_init__ to avoid state loading issues
    with patch.object(InformaPlugin, '__post_init__', return_value=None):
        plugin = InformaPlugin(plugin_module)
        plugin.last_run = None
        plugin.last_count = None
    return plugin


@pytest.fixture
def temp_state_dir():
    '''Create a temporary state directory'''
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'STATE_DIR': tmpdir}):
            yield tmpdir


@pytest.fixture
def temp_config_dir():
    '''Create a temporary config directory'''
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'CONFIG_DIR': tmpdir}):
            yield tmpdir


class TestInformaPluginInit:
    '''Test InformaPlugin initialization'''

    def test_plugin_name(self, test_plugin):
        '''Test plugin name property'''
        assert test_plugin.name == 'informa.plugins.test_plugin'

    def test_plugin_initial_state(self, test_plugin):
        '''Test plugin starts with no tasks'''
        assert test_plugin.tasks == []
        assert test_plugin.enabled is None
        assert test_plugin.api is None


class TestStateManagement:
    '''Test plugin state loading and saving'''

    def test_load_state_new_plugin(self, test_plugin, temp_state_dir):
        '''Test loading state for new plugin creates empty state'''
        state = test_plugin.load_state()

        assert isinstance(state, StateBase)
        assert state.last_run is None
        assert state.last_count is None

    def test_write_state(self, test_plugin, temp_state_dir):
        '''Test writing state to disk'''
        state = StateBase(
            last_run=datetime.datetime(2024, 1, 1, 0, 0, 0, tzinfo=ZoneInfo('Australia/Melbourne')), last_count=5
        )

        test_plugin.write_state(state)

        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        assert state_file.exists()

        with open(state_file, encoding='utf8') as f:
            data = json.load(f)
            assert data['last_count'] == 5
            assert '2024-01-01' in data['last_run']

    def test_load_existing_state(self, test_plugin, temp_state_dir):
        '''Test loading existing state from disk'''
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_data = {'last_run': '2024-01-01T00:00:00+11:00', 'last_count': 10}

        with open(state_file, 'w', encoding='utf8') as f:
            json.dump(state_data, f)

        state = test_plugin.load_state()

        assert state.last_count == 10
        assert state.last_run is not None

    def test_load_old_state_without_error_fields(self, test_plugin, temp_state_dir):
        '''An old state file without the failure-record keys decodes with both fields None

        Control for the additive StateBase schema: existing state files must keep decoding.
        '''
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text('{"last_run": "2024-01-01T00:00:00+11:00", "last_count": 3}')

        state = test_plugin.load_state()

        assert state.last_run is not None
        assert state.last_count == 3
        assert state.last_error is None
        assert state.last_error_at is None

    def test_error_fields_round_trip(self, test_plugin, temp_state_dir):
        '''A write/load round trip preserves a populated last_error and timezone-aware last_error_at

        Fails without the StateBase failure-record fields: StateBase has no last_error
        attribute, so the round trip raises AttributeError instead of returning the values.
        '''
        at = datetime.datetime(2024, 1, 1, 12, 0, 0, tzinfo=ZoneInfo('Australia/Melbourne'))

        test_plugin.write_state(StateBase(last_error='RuntimeError: kaboom', last_error_at=at))

        state = test_plugin.load_state()
        assert state.last_error == 'RuntimeError: kaboom'
        assert state.last_error_at == at
        assert state.last_error_at.tzinfo is not None

    def test_write_state_with_custom_types(self, test_plugin, temp_state_dir):
        '''Test writing state with custom types like Decimal and set'''

        @dataclass
        class CustomState(StateBase):
            amounts: list[Decimal] = field(default_factory=list)
            tags: set[str] = field(default_factory=set)

        with patch.object(test_plugin, 'state_cls', CustomState):
            state = CustomState(amounts=[Decimal('10.50'), Decimal('20.75')], tags={'tag1', 'tag2'})

            test_plugin.write_state(state)

            state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
            assert state_file.exists()


class TestConfigManagement:
    '''Test plugin config loading'''

    def test_load_config_no_config_class(self, test_plugin, temp_config_dir):
        '''Test loading config when plugin has no config class'''
        with patch.object(test_plugin, 'config_cls', None):
            config = test_plugin.load_config()

            assert config is None

    def test_load_config_file_not_found(self, test_plugin, temp_config_dir):
        '''Test loading config when file doesn't exist'''

        @dataclass
        class TestConfig(ConfigBase):
            api_key: str = ''

        with patch.object(test_plugin, 'config_cls', TestConfig):
            with pytest.raises(PluginRequiresConfigError):
                test_plugin.load_config()

    def test_load_config_success(self, test_plugin, temp_config_dir):
        '''Test successfully loading config'''

        @dataclass
        class TestConfig(ConfigBase):
            api_key: str = ''
            timeout: int = 5

        config_file = Path(temp_config_dir) / 'informa.plugins.test_plugin.yaml'
        config_file.write_text('api_key: secret123\ntimeout: 10\n')

        with patch.object(test_plugin, 'config_cls', TestConfig):
            config = test_plugin.load_config()

            assert config.api_key == 'secret123'
            assert config.timeout == 10

    def test_load_config_empty_file(self, test_plugin, temp_config_dir):
        '''Test loading empty config file'''

        @dataclass
        class TestConfig(ConfigBase):
            api_key: str = ''

        config_file = Path(temp_config_dir) / 'informa.plugins.test_plugin.yaml'
        config_file.write_text('')

        with patch.object(test_plugin, 'config_cls', TestConfig):
            config = test_plugin.load_config()

            assert config is None


class TestPluginExecution:
    '''Test plugin execution'''

    def test_execute_simple_plugin(self, test_plugin, temp_state_dir):
        '''Test executing a simple plugin'''
        call_count = 0

        def main_func(state: StateBase) -> int:
            nonlocal call_count
            call_count += 1
            return 5

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                test_plugin.execute()

        assert call_count == 1

        # Check state was updated
        state = test_plugin.load_state()
        assert state.last_count == 5
        assert state.last_run is not None

    def test_execute_plugin_with_config(self, test_plugin, temp_state_dir, temp_config_dir):
        '''Test executing plugin that requires config'''

        @dataclass
        class TestConfig(ConfigBase):
            value: int = 10

        config_file = Path(temp_config_dir) / 'informa.plugins.test_plugin.yaml'
        config_file.write_text('value: 42\n')

        received_config = None

        def main_func(state: StateBase, config: TestConfig) -> int:
            nonlocal received_config
            received_config = config
            return 1

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', TestConfig):
                test_plugin.execute()

        assert received_config is not None
        assert received_config.value == 42

    def test_execute_plugin_returns_none(self, test_plugin, temp_state_dir):
        '''Test executing plugin that returns None'''

        def main_func(state: StateBase):
            return None

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                test_plugin.execute()

        # Should default to 1 when None is returned
        state = test_plugin.load_state()
        assert state.last_count == 1

    def test_execute_plugin_handles_app_error(self, test_plugin, temp_state_dir):
        '''Test executing plugin that raises AppError'''

        def main_func(state: StateBase) -> int:
            raise AppError('Test error')

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.raise_alarm') as mock_alarm:
                    test_plugin.execute()

                    mock_alarm.assert_called_once()

    def test_execute_plugin_mqtt_publish(self, test_plugin, temp_state_dir):
        '''Test plugin publishes to MQTT when running async'''

        def main_func(state: StateBase) -> int:
            return 3

        # Mock the logger to have a proper level
        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_mqtt:
                    test_plugin.execute()

                    mock_mqtt.assert_called_once()

    def test_execute_plugin_no_mqtt_at_debug_level(self, test_plugin, temp_state_dir):
        '''Test plugin doesn't publish to MQTT when the logger is at DEBUG level'''

        def main_func(state: StateBase) -> int:
            return 3

        # Mock the logger to have a proper level
        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.DEBUG

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_mqtt:
                    test_plugin.execute()

                    mock_mqtt.assert_not_called()

    def test_execute_keeps_working_directory(self, test_plugin, tmp_path, monkeypatch):
        '''Test execute resolves the state directory absolutely and never changes the cwd.

        Fails without the InformaPlugin.execute contract: main then observes the state directory
        as the working directory instead of the caller's.
        '''
        monkeypatch.chdir(tmp_path)
        seen = {}

        def main_func(state: StateBase) -> int:
            seen['cwd'] = Path.cwd()
            return 1

        with patch.dict(os.environ, {'STATE_DIR': 'state'}):
            with patch.object(test_plugin, 'main_func', main_func):
                with patch.object(test_plugin, 'config_cls', None):
                    test_plugin.execute()

        assert seen['cwd'] == tmp_path
        assert (tmp_path / 'state' / 'informa.plugins.test_plugin.json').exists()
        assert not (tmp_path / 'state' / 'state').exists()


class TestAtomicWriteState:
    '''write_state replaces the destination atomically

    Fails without the durable-state contract: the destination is truncated before serialisation
    runs, so a failed write destroys the previous state.
    '''

    def test_failed_write_preserves_previous_state(self, test_plugin, temp_state_dir):
        @dataclass
        class UnserializableState(StateBase):
            bad: object = None

        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        original = '{"last_run": null, "last_count": 3}'
        state_file.write_text(original)

        with patch.object(test_plugin, 'state_cls', UnserializableState):
            with pytest.raises(TypeError):
                test_plugin.write_state(UnserializableState(bad=object()))

        assert state_file.read_text() == original
        assert not list(Path(temp_state_dir).glob('*.tmp'))

    def test_write_replaces_destination(self, test_plugin, temp_state_dir):
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text('old')

        state = StateBase(last_run=datetime.datetime(2024, 1, 1, 0, 0, 0, tzinfo=ZoneInfo('Australia/Melbourne')), last_count=9)
        test_plugin.write_state(state)

        assert json.loads(state_file.read_text())['last_count'] == 9

    def test_failure_after_temp_file_creation_preserves_state_and_cleans_up(self, test_plugin, temp_state_dir):
        '''A failure after the temp file is created preserves previous state and removes the temp file

        Fails without the temp-file cleanup: removing the finally-unlink leaves a *.tmp file behind
        (the pre-existing atomic-write test only fails before temp-file creation).
        '''
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        original = '{"last_run": null, "last_count": 3}'
        state_file.write_text(original)

        with patch('informa.lib.plugin.os.replace', side_effect=OSError('disk full')):
            with pytest.raises(OSError, match='disk full'):
                test_plugin.write_state(StateBase(last_count=9))

        assert state_file.read_text() == original
        assert not list(Path(temp_state_dir).glob('*.tmp'))


class TestInvalidState:
    '''A state file that cannot be read is an error of its own plugin

    Fails without the durable-state contract: invalid JSON silently initialises fresh state, and
    schema errors escape as unrelated exceptions during construction.
    '''

    def test_invalid_json_raises_naming_plugin(self, test_plugin, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_text('{not json')

        with pytest.raises(StateJsonDecodeError, match='informa.plugins.test_plugin'):
            test_plugin.load_state()

    def test_schema_invalid_raises_naming_plugin(self, test_plugin, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_text('{"last_run": 42}')

        with pytest.raises(StateJsonDecodeError, match='informa.plugins.test_plugin'):
            test_plugin.load_state()

    def test_construction_ignores_state_error(self, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_text('{"last_run": 42}')

        plugin = InformaPlugin(plugin_module)

        assert plugin.last_run is None
        assert plugin.last_count is None

    def test_refresh_metadata_reads_state(self, test_plugin, temp_state_dir):
        '''All four metadata fields are read from state into the plugin

        Fails without the failure-record metadata refresh: last_error/last_error_at stay
        None on the plugin even when recorded in state.
        '''
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text(
            '{"last_run": "2024-01-01T00:00:00+11:00", "last_count": 4,'
            ' "last_error": "RuntimeError: kaboom", "last_error_at": "2024-01-02T03:04:05+11:00"}'
        )

        test_plugin.refresh_metadata()

        assert test_plugin.last_count == 4
        assert test_plugin.last_run is not None
        assert test_plugin.last_error == 'RuntimeError: kaboom'
        assert test_plugin.last_error_at == datetime.datetime(2024, 1, 2, 3, 4, 5, tzinfo=ZoneInfo('Australia/Melbourne'))

    def test_refresh_metadata_raises_state_error(self, test_plugin, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_text('{bad')

        with pytest.raises(StateJsonDecodeError):
            test_plugin.refresh_metadata()

    def test_execute_refreshes_metadata(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 6

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                test_plugin.execute()

        assert test_plugin.last_count == 6
        assert test_plugin.last_run is not None


class TestStateFailureModes:
    '''Every state read, decode and inflation failure fails closed

    Fails without the durable-state contract: I/O, encoding and decimal errors escape as raw
    exceptions instead of StateJsonDecodeError, aborting plugin_list.
    '''

    def test_invalid_utf8_raises_state_error(self, test_plugin, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_bytes(b'\xff\xfe')

        with pytest.raises(StateJsonDecodeError, match='informa.plugins.test_plugin'):
            test_plugin.load_state()

    def test_state_path_is_a_directory_raises_state_error(self, test_plugin, temp_state_dir):
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').mkdir()

        with pytest.raises(StateJsonDecodeError, match='informa.plugins.test_plugin'):
            test_plugin.load_state()

    def test_invalid_decimal_raises_state_error(self, test_plugin, temp_state_dir):
        @dataclass
        class DecimalState(StateBase):
            amount: Decimal | None = None

        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_text('{"amount": "abc"}')

        with patch.object(test_plugin, 'state_cls', DecimalState):
            with pytest.raises(StateJsonDecodeError, match='informa.plugins.test_plugin'):
                test_plugin.load_state()

    def test_plugin_list_isolates_state_errors(self, test_plugin, temp_state_dir):
        from informa.admin import plugin_list
        from informa.main import Informa

        app = Informa()
        app.plugins[test_plugin.module.__name__] = test_plugin
        (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').write_bytes(b'\xff\xfe')

        with patch('informa.admin.app', app):
            data = plugin_list()

        assert len(data) == 1
        assert data[0]['error_kind'] == 'state'
        assert data[0]['last_error'] is None
        assert data[0]['last_error_at'] is None

    def test_plugin_list_load_error_rows_carry_null_error_fields(self, temp_state_dir):
        '''A load-error row carries last_error/last_error_at, both null

        Fails without the row shape: the key is missing from the load-error row.
        '''
        from informa.admin import plugin_list
        from informa.main import Informa

        app = Informa()
        app.load_errors = {'informa.plugins.broken': 'ImportError: nope'}  # type: ignore[assignment]

        with patch('informa.admin.app', app):
            data = plugin_list()

        row = next(r for r in data if r['name'] == 'informa.plugins.broken')
        assert row['error_kind'] == 'load'
        assert row['last_error'] is None
        assert row['last_error_at'] is None

    def test_plugin_list_ordinary_row_carries_recorded_error(self, test_plugin, temp_state_dir):
        '''An ordinary row exposes the recorded failure from state

        Fails without the row shape: the keys are missing from the ordinary row.
        '''
        from informa.admin import plugin_list
        from informa.main import Informa

        app = Informa()
        app.plugins[test_plugin.module.__name__] = test_plugin
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text(
            '{"last_run": "2024-01-01T00:00:00+11:00", "last_count": 2,'
            ' "last_error": "RuntimeError: kaboom", "last_error_at": "2024-01-02T03:04:05+11:00"}'
        )

        with patch('informa.admin.app', app):
            data = plugin_list()

        row = data[0]
        assert row['last_error'] == 'RuntimeError: kaboom'
        assert row['last_error_at'] == datetime.datetime(2024, 1, 2, 3, 4, 5, tzinfo=ZoneInfo('Australia/Melbourne'))


class TestConcurrentExecution:
    '''A plugin runs at most once at a time

    Fails without the per-plugin lock: two concurrent executions of one plugin overlap.
    '''

    def test_second_execute_refused_while_running(self, test_plugin, temp_state_dir):
        started = threading.Event()
        release = threading.Event()

        def main_func(state: StateBase) -> int:
            started.set()
            release.wait(5)
            return 1

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                worker = threading.Thread(target=test_plugin.execute)
                worker.start()
                assert started.wait(5)

                with pytest.raises(PluginAlreadyRunning, match='already running'):
                    test_plugin.execute()

                release.set()
                worker.join(5)

        assert not worker.is_alive()


class TestExecutionGuard:
    '''InformaPlugin.execute raises PluginAlreadyRunning through the same non-blocking guard
    the direct state-writing CLI commands use

    Fails without the shared guard: a busy-plugin execute either blocked, or used a lock
    the CLI commands did not share.
    '''

    def test_execute_raises_through_guard_while_lock_held(self, test_plugin, temp_state_dir):
        test_plugin._lock.acquire()
        try:
            with patch.object(test_plugin, 'load_state') as mock_load:
                with pytest.raises(PluginAlreadyRunning, match='already running'):
                    test_plugin.execute()

            mock_load.assert_not_called()
            assert test_plugin._lock.locked()
        finally:
            test_plugin._lock.release()

    def test_guard_is_releasable_after_exception_in_body(self, test_plugin, temp_state_dir):
        '''A body that raises releases the lock for the next writer

        Fails without the guard's finally-release: one failed execution wedges the
        plugin until the process restarts.
        '''

        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.raise_alarm'):
                    test_plugin.execute()

        def recovery_func(state: StateBase) -> int:
            return 1

        with patch.object(test_plugin, 'main_func', recovery_func):
            with patch.object(test_plugin, 'config_cls', None):
                assert test_plugin.execute().count == 1


class TestMqttDurability:
    '''MQTT publication is best-effort and bounded; state persists first

    Fails without the durable-state contract: a refused or black-holed broker prevents the state
    write or hangs the task.
    '''

    def test_write_state_precedes_mqtt_publication(self, test_plugin, temp_state_dir):
        '''State is persisted before any telemetry is published

        Fails without the publication-order guard: restoring publication-before-write yields
        ['mqtt', 'state'] instead of ['state', 'mqtt'].
        '''
        order = []

        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch.object(test_plugin, 'write_state', side_effect=lambda s: order.append('state')):
                    with patch('informa.lib.plugin.publish_plugin_run_to_mqtt', side_effect=lambda n, s: order.append('mqtt')):
                        test_plugin.execute()

        assert order == ['state', 'mqtt']

    def test_refused_broker_does_not_prevent_state_write(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 2

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.mqtt.Client') as mock_client:
                    mock_client.return_value.connect.side_effect = ConnectionRefusedError('refused')
                    test_plugin.execute()

        assert (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').exists()

    def test_bounded_connect_and_publish(self, test_plugin, temp_state_dir):
        '''Each of the three retained topics gets a bounded publish wait

        Fails without a bounded third wait: the last_error publish can hang the task on a
        black-holed broker.
        '''
        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.mqtt.Client') as mock_client:
                    mock_client.return_value.connect.return_value = 0
                    info = Mock()
                    mock_client.return_value.publish.return_value = info
                    test_plugin.execute()

        assert mock_client.return_value.connect_timeout == 5
        waits = [c.kwargs['timeout'] for c in info.wait_for_publish.call_args_list]
        assert waits == [5, 5, 5]

    def test_publish_tolerates_null_run_metadata(self):
        '''A first-run state with last_run=None publishes without an attribute error

        Fails without the null-run tolerance: the helper calls None.isoformat() and raises.
        '''
        with patch('informa.lib.plugin.mqtt.Client') as mock_client:
            mock_client.return_value.connect.return_value = 0
            info = Mock()
            info.is_published.return_value = True
            mock_client.return_value.publish.return_value = info

            publish_plugin_run_to_mqtt('informa.plugins.test_plugin', StateBase())

        assert mock_client.return_value.publish.call_count == 3

    def test_publishes_all_three_retained_topics(self):
        '''The helper publishes last_run, last_count and last_error, all retained

        Fails without the last_error topic: a recorded failure never reaches MQTT.
        '''
        state = StateBase(
            last_run=datetime.datetime(2024, 1, 1, tzinfo=ZoneInfo('Australia/Melbourne')),
            last_count=3,
            last_error='RuntimeError: kaboom',
        )

        with patch('informa.lib.plugin.mqtt.Client') as mock_client:
            mock_client.return_value.connect.return_value = 0
            info = Mock()
            info.is_published.return_value = True
            mock_client.return_value.publish.return_value = info

            publish_plugin_run_to_mqtt('informa.plugins.test_plugin', state)

        calls = mock_client.return_value.publish.call_args_list
        topics = [c.args[0] for c in calls]
        payloads = [c.args[1] for c in calls]
        assert topics == [
            'informa/informa.plugins.test_plugin/last_run',
            'informa/informa.plugins.test_plugin/last_count',
            'informa/informa.plugins.test_plugin/last_error',
        ]
        assert all(c.kwargs['retain'] for c in calls)
        assert payloads[2] == 'RuntimeError: kaboom'

    def test_publishes_cleared_error_after_recovery(self):
        '''A healthy state publishes a None last_error payload, clearing the retained error

        Fails without the recovery payload: the broker keeps the last failure retained while
        the plugin is healthy.
        '''
        state = StateBase(
            last_run=datetime.datetime(2024, 1, 1, tzinfo=ZoneInfo('Australia/Melbourne')),
            last_count=3,
        )

        with patch('informa.lib.plugin.mqtt.Client') as mock_client:
            mock_client.return_value.connect.return_value = 0
            info = Mock()
            info.is_published.return_value = True
            mock_client.return_value.publish.return_value = info

            publish_plugin_run_to_mqtt('informa.plugins.test_plugin', state)

        error_call = mock_client.return_value.publish.call_args_list[2]
        assert error_call.args[0] == 'informa/informa.plugins.test_plugin/last_error'
        assert error_call.args[1] is None

    def test_broker_host_from_env(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.dict(os.environ, {'MQTT_HOST': 'otherbroker'}):
            with patch.object(test_plugin, 'main_func', main_func):
                with patch.object(test_plugin, 'config_cls', None):
                    with patch('informa.lib.plugin.mqtt.Client') as mock_client:
                        mock_client.return_value.connect.return_value = 0
                        mock_client.return_value.publish.return_value = Mock()
                        test_plugin.execute()

        assert mock_client.return_value.connect.call_args.args[0] == 'otherbroker'

    def test_setup_mqtt_uses_env_host(self, test_plugin):
        with patch.dict(os.environ, {'MQTT_HOST': 'otherbroker'}):
            with patch('informa.lib.plugin.mqtt_publish.single') as mock_single:
                test_plugin.setup_mqtt()

        assert {c.kwargs['hostname'] for c in mock_single.call_args_list} == {'otherbroker'}

    def test_publish_value_error_does_not_escape(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.mqtt.Client') as mock_client:
                    mock_client.return_value.connect.return_value = 0
                    info = Mock()
                    info.wait_for_publish.side_effect = ValueError('queue full')
                    mock_client.return_value.publish.return_value = info
                    test_plugin.execute()

        assert (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').exists()

    def test_publish_timeout_is_logged(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.mqtt.Client') as mock_client:
                    mock_client.return_value.connect.return_value = 0
                    info = Mock()
                    info.is_published.return_value = False
                    mock_client.return_value.publish.return_value = info
                    with patch('informa.lib.plugin.logger') as mock_logger:
                        test_plugin.execute()

        warnings = [str(c) for c in mock_logger.warning.call_args_list]
        assert any('timed out' in w for w in warnings), f'no timeout warning in {warnings}'
        assert (Path(temp_state_dir) / 'informa.plugins.test_plugin.json').exists()


class TestMqttSetup:
    '''Test MQTT setup'''

    @patch('informa.lib.plugin.mqtt_publish.single')
    def test_setup_mqtt(self, mock_mqtt_publish, test_plugin):
        '''Test MQTT autodiscovery setup publishes three sensors with matching state topics

        Fails without the third sensor: a retained last_error value has no Home Assistant
        sensor to attach to.
        '''
        test_plugin.setup_mqtt()

        # Should publish three config messages (last_run, last_count, last_error)
        assert mock_mqtt_publish.call_count == 3

        # Check topics
        calls = mock_mqtt_publish.call_args_list
        topics = [call[0][0] for call in calls]
        assert any('last_run' in topic for topic in topics)
        assert any('last_count' in topic for topic in topics)
        assert any(topic.endswith('last_error/config') for topic in topics)

        error_cfg = next(c for c in calls if c[0][0].endswith('last_error/config'))
        body = json.loads(error_cfg[0][1])
        # self.name already carries the informa.plugins prefix, matching the existing sensors
        assert body['state_topic'] == 'informa/informa.plugins.test_plugin/last_error'
        assert body['unique_id'] == 'informa.plugins.informa.plugins.test_plugin.last_error'


class TestCachedProperties:
    '''Test cached properties'''

    def test_state_cls_default(self, test_plugin):
        '''Test state_cls returns StateBase by default'''
        assert test_plugin.state_cls == StateBase

    def test_config_cls_default(self, test_plugin):
        '''Test config_cls returns None by default'''
        assert test_plugin.config_cls is None

    def test_logger_property(self, test_plugin):
        '''Test logger property returns PluginAdapter'''
        from informa.lib import PluginAdapter

        assert isinstance(test_plugin.logger, PluginAdapter)


class TestRaiseAlarmLogging:
    '''raise_alarm logs the supplied message with the exception's traceback at any level

    Fails without the exc_info contract: server logs carry only the alarm message at INFO,
    so the traceback exists solely in the email body.
    '''

    @pytest.mark.parametrize('level', [logging.INFO, logging.DEBUG])
    def test_logs_message_with_exc_info(self, level):
        log = logging.getLogger('informa')
        try:
            raise RuntimeError('kaboom')
        except RuntimeError as e:
            exc = e

        with (
            patch('informa.lib.utils.mailgun.send') as mock_send,
            patch.object(log, 'handle') as mock_handle,
            patch.object(log, 'getEffectiveLevel', return_value=level),
        ):
            raise_alarm(log, 'Unhandled exception RuntimeError', exc)

        # The emitted record uses the alarm message and carries the original traceback
        records = [c.args[0] for c in mock_handle.call_args_list]
        msgs = [r.getMessage() for r in records]
        assert any('Unhandled exception RuntimeError' in m for m in msgs), f'message missing from {msgs}'
        emitted = next(r for r in records if 'Unhandled exception RuntimeError' in r.getMessage())
        assert emitted.exc_info is not None
        assert emitted.exc_info[0] is RuntimeError
        assert emitted.exc_info[1] is exc

        mock_send.assert_called_once()

    def test_no_exception_logs_plain_message(self):
        '''Without an exception the record carries no exc_info and uses the message

        Control: raise_alarm(logger, msg) keeps its plain-message contract.
        '''
        log = logging.getLogger('informa')

        with (
            patch('informa.lib.utils.mailgun.send') as mock_send,
            patch.object(log, 'handle') as mock_handle,
            patch.object(log, 'getEffectiveLevel', return_value=logging.INFO),
        ):
            raise_alarm(log, 'Something broke')

        records = [c.args[0] for c in mock_handle.call_args_list]
        assert any(r.getMessage() == 'Something broke' for r in records)
        assert all(r.exc_info is None for r in records)
        mock_send.assert_called_once()


def make_command(name, callback):
    'Build a Click command with a dynamic inner_callback, as Informa.configure_cli does'
    cmd = click.Command(name, params=[], callback=callback)
    cmd.inner_callback = callback
    return cmd


class TestTimeoutScoping:
    '''Only the lib-owned run option is transport-only

    Fails without the scoping guard: a custom callback's own timeout argument is popped from the
    JSON body as well as from local dispatch.
    '''

    def test_custom_timeout_argument_is_preserved(self, test_plugin):
        @click.command('show')
        @click.option('--timeout', type=int, default=42)
        def show(plugin, timeout):
            pass

        show.inner_callback = show.callback
        wrapped = test_plugin.wrap_cli(show)
        test_plugin.informa_hostname = 'http://x'
        test_plugin.request_timeout = 15
        test_plugin.local = False

        with patch('informa.lib.plugin.requests.post') as mock_post:
            mock_post.return_value = Mock(status_code=200)
            mock_post.return_value.json.return_value = {'output': ''}
            wrapped.callback(timeout=42)

        kwargs = mock_post.call_args.kwargs
        assert kwargs['json']['timeout'] == 42, 'a custom callback argument was stripped'
        assert kwargs['timeout'] == 15, 'the root transport timeout should still apply'

    def test_run_option_is_still_popped(self, test_plugin):
        wrapped = test_plugin.wrap_cli(test_plugin.command_run_now)
        test_plugin.informa_hostname = 'http://x'
        test_plugin.request_timeout = 15
        test_plugin.local = False

        with patch('informa.lib.plugin.requests.post') as mock_post:
            mock_post.return_value = Mock(status_code=200)
            mock_post.return_value.json.return_value = {'output': ''}
            wrapped.callback(timeout=600)

        kwargs = mock_post.call_args.kwargs
        assert 'timeout' not in kwargs['json']
        assert kwargs['timeout'] == 600


class TestResponseValidation:
    '''A 2xx response must be the expected envelope, not merely parseable JSON

    Fails without the response contract: {} exits 0 with blank output and JSON arrays/scalars
    raise AttributeError instead of an invalid-response error.
    '''

    def _post(self, test_plugin, body, status=200):
        test_plugin.informa_hostname = 'http://x'
        test_plugin.request_timeout = 15
        test_plugin.local = False
        with patch('informa.lib.plugin.requests.post') as mock_post:
            mock_post.return_value = Mock(status_code=status)
            mock_post.return_value.json.return_value = body
            mock_post.return_value.text = 'body'
            cmd = test_plugin.command_last_run
            test_plugin.wrap_cli(cmd)
            return cmd.callback()

    def test_empty_object_is_invalid(self, test_plugin):
        with pytest.raises(click.ClickException, match='Invalid response from the server'):
            self._post(test_plugin, {})

    def test_array_is_invalid(self, test_plugin):
        with pytest.raises(click.ClickException, match='Invalid response from the server'):
            self._post(test_plugin, [])

    def test_scalar_is_invalid(self, test_plugin):
        with pytest.raises(click.ClickException, match='Invalid response from the server'):
            self._post(test_plugin, 'text')


class TestLocalDispatchParity:
    '''In-process dispatch reports HTTPException detail like a remote 404, not a traceback

    Fails without the local HTTPException mapping: the error message degrades to the exception
    class name. This is the parity the mp3 art command previously exercised before it learned to
    print a URL.
    '''

    def test_local_http_exception_detail_matches_remote(self, test_plugin):
        @click.command('boom')
        def boom(plugin):
            raise HTTPException(status_code=404, detail='Path not found')

        boom.inner_callback = boom.callback
        wrapped = test_plugin.wrap_cli(boom)
        test_plugin.local = True

        with pytest.raises(click.ClickException, match='Path not found'):
            wrapped.callback()

    def test_local_output_bypasses_http_capture(self, test_plugin, capsys):
        '''Local callbacks write directly to the terminal, not the HTTP response capture

        Fails without the local-dispatch bypass: replacing `if self.local` with `if False`
        sends this command into the mocked HTTP path instead of producing terminal output.
        '''

        @click.command('speak')
        def speak(plugin):
            click.echo('local-output')

        speak.inner_callback = speak.callback
        wrapped = test_plugin.wrap_cli(speak)
        test_plugin.local = True

        with patch('informa.lib.plugin.capture_cli_output') as capture:
            with patch('informa.lib.plugin.requests.post') as mock_post:
                wrapped.callback()

        capture.assert_not_called()
        mock_post.assert_not_called()
        assert capsys.readouterr().out == 'local-output\n'


class TestCliHandler:
    '''InformaPlugin.cli_handler maps command failures to HTTP status codes with output preserved

    Fails without the CLI contract: every failure surfaces as a bare 500 and earlier output is
    lost.
    '''

    @pytest.fixture
    def handler(self, test_plugin):
        def _run(fn):
            cmd = make_command('x', fn)
            return test_plugin.cli_handler(cmd)({})

        return _run

    def test_success_returns_output(self, handler):
        def fn(plugin):
            print('ok')

        result = handler(fn)
        assert result.output == 'ok\n'

    def test_click_exception_maps_400_with_output(self, handler):
        def fn(plugin):
            print('partial')
            raise click.ClickException('bad usage')

        result = handler(fn)
        assert result.status_code == 400
        body = json.loads(result.body)
        assert body['output'] == 'partial\n'
        assert body['detail'] == 'bad usage'

    def test_app_error_maps_422(self, handler):
        def fn(plugin):
            raise AppError('plugin blew up')

        result = handler(fn)
        assert result.status_code == 422
        assert json.loads(result.body)['detail'] == 'plugin blew up (__doc__)' or 'plugin blew up' in json.loads(result.body)['detail']

    def test_validation_error_maps_422(self, handler):
        def fn(plugin):
            raise ValidationError('bad state')

        result = handler(fn)
        assert result.status_code == 422
        assert json.loads(result.body)['detail'] == 'bad state'

    def test_plugin_already_running_maps_409(self, handler):
        def fn(plugin):
            raise PluginAlreadyRunning('informa.plugins.test_plugin')

        result = handler(fn)
        assert result.status_code == 409
        assert 'already running' in json.loads(result.body)['detail']

    def test_plugin_disabled_maps_409(self, handler):
        def fn(plugin):
            raise PluginDisabled('informa.plugins.test_plugin')

        result = handler(fn)
        assert result.status_code == 409
        assert 'admin enable' in json.loads(result.body)['detail']

    def test_http_exception_maps_its_status(self, handler):
        def fn(plugin):
            raise HTTPException(status_code=404, detail='Path not found')

        result = handler(fn)
        assert result.status_code == 404
        assert json.loads(result.body)['detail'] == 'Path not found'

    def test_unexpected_exception_maps_500(self, handler):
        def fn(plugin):
            print('before boom')
            raise RuntimeError('kaboom')

        result = handler(fn)
        assert result.status_code == 500
        body = json.loads(result.body)
        assert body['output'] == 'before boom\n'
        assert body['detail'] == 'kaboom'


class _FlushTrackingStream(io.StringIO):
    def __init__(self):
        super().__init__()
        self.flush_count = 0

    def flush(self):
        self.flush_count += 1
        super().flush()


class TestCliOutputIsolation:
    '''Each CLI command's stdout belongs to its own HTTP response

    Fails without the thread-scoped capture contract: cli_handler's process-wide
    redirect_stdout let concurrent handlers capture each other's output, and an
    uncaptured thread's print landed in whichever response installed last.
    '''

    def _two_concurrent_handlers(self, plugin, printer):
        overlap = threading.Barrier(2)
        results: dict[str, str] = {}

        def run(marker):
            fn = make_command('x', lambda p: printer(p, marker, overlap))
            response = plugin.cli_handler(fn)({})
            results[marker] = response.output

        threads = [threading.Thread(target=run, args=(m,)) for m in ('A', 'B')]
        for t in threads:
            t.start()
        for t in threads:
            t.join(5)

        return results

    def test_concurrent_print_handlers_capture_their_own_output(self, test_plugin):
        def printer(plugin, marker, overlap):
            print(f'{marker}-before')
            overlap.wait(5)
            print(f'{marker}-after')

        results = self._two_concurrent_handlers(test_plugin, printer)

        assert results['A'] == 'A-before\nA-after\n'
        assert results['B'] == 'B-before\nB-after\n'

    def test_concurrent_click_echo_handlers_capture_their_own_output(self, test_plugin):
        def printer(plugin, marker, overlap):
            click.echo(f'{marker}-before')
            overlap.wait(5)
            click.echo(f'{marker}-after')

        results = self._two_concurrent_handlers(test_plugin, printer)

        assert results['A'] == 'A-before\nA-after\n'
        assert results['B'] == 'B-before\nB-after\n'

    def test_uncaptured_thread_writes_reach_saved_stream_at_fd_level(self, test_plugin):
        '''Writes from a thread with no capture go to the underlying stream, not a buffer

        The uncaptured thread's output is asserted through file descriptor 1's pipe,
        so a write into the capture buffer cannot satisfy it.
        '''
        original_stdout = sys.stdout
        fd_r, fd_w = os.pipe()
        real_stream = os.fdopen(fd_w, 'w', encoding='utf8')
        uncaptured_done = threading.Event()
        handler_started = threading.Event()

        try:
            sys.stdout = real_stream

            def fn(plugin):
                handler_started.set()
                uncaptured_done.wait(5)
                print('inside-capture')

            def other_thread():
                handler_started.wait(5)
                sys.stdout.write('outside-thread\n')
                sys.stdout.flush()
                uncaptured_done.set()

            t = threading.Thread(target=other_thread)
            t.start()
            cmd = make_command('x', fn)
            response = test_plugin.cli_handler(cmd)({})
            t.join(5)
            real_stream.flush()
        finally:
            sys.stdout = original_stdout
            real_stream.close()
            fd_output = b''
            while chunk := os.read(fd_r, 4096):
                fd_output += chunk
            os.close(fd_r)

        assert response.output == 'inside-capture\n'
        assert b'outside-thread' in fd_output
        assert b'inside-capture' not in fd_output

    def test_stdout_restored_after_normal_exit(self, test_plugin):
        original = sys.stdout

        with capture_cli_output() as buf:
            print('captured')
            assert sys.stdout is not original

        assert sys.stdout is original
        assert buf.getvalue() == 'captured\n'

    def test_stdout_restored_after_exceptional_exit(self, test_plugin):
        original = sys.stdout

        with pytest.raises(ValueError, match='boom'):
            with capture_cli_output():
                raise ValueError('boom')

        assert sys.stdout is original

    def test_nested_captures_use_innermost_buffer_then_restore_outer(self, test_plugin):
        '''Nested captures route to the innermost buffer, then resume the outer capture

        Fails without innermost routing or buffer cleanup: replacing `buffers[-1]` with
        `buffers[0]`, or skipping `buffers.remove(buf)`, misroutes nested output.
        '''
        original = sys.stdout

        with capture_cli_output() as outer:
            print('outer-before')
            with capture_cli_output() as inner:
                print('inner')
            print('outer-after')

        assert sys.stdout is original
        assert outer.getvalue() == 'outer-before\nouter-after\n'
        assert inner.getvalue() == 'inner\n'

    def test_first_exit_leaves_router_installed_for_sibling(self, test_plugin):
        '''One capture exiting does not restore stdout while its sibling is active

        Fails without the last-active restoration guard: restoring whenever
        `_stdout_base is not None` makes the mid-flight assertion fail.
        '''
        original = sys.stdout
        sibling_started = threading.Event()
        release_sibling = threading.Event()
        sibling_output = {}

        def sibling():
            with capture_cli_output() as buf:
                print('sibling')
                sibling_started.set()
                assert release_sibling.wait(5)
            sibling_output['text'] = buf.getvalue()

        thread = threading.Thread(target=sibling)
        try:
            thread.start()
            assert sibling_started.wait(5)
            with capture_cli_output() as first:
                print('first')

            assert sys.stdout is not original
            assert first.getvalue() == 'first\n'
        finally:
            release_sibling.set()
            thread.join(5)

        assert not thread.is_alive()
        assert sys.stdout is original
        assert sibling_output['text'] == 'sibling\n'

    def test_print_flush_reaches_innermost_buffer(self, test_plugin):
        '''A capturing thread's explicit flush reaches its own buffer

        Fails without the captured-flush guard: replacing `if buffers` with `if False`
        in `_ThreadRoutingStream.flush` leaves `flush_count` at zero.
        '''
        original = sys.stdout
        stream = _FlushTrackingStream()

        with patch('informa.lib.utils.io.StringIO', return_value=stream):
            with capture_cli_output() as buf:
                print('captured', flush=True)

        assert sys.stdout is original
        assert buf is stream
        assert stream.flush_count == 1
        assert stream.getvalue() == 'captured\n'

    def test_uncaptured_thread_flush_reaches_saved_stream(self, test_plugin):
        '''An uncaptured thread flushes the saved stream while a capture is active

        Fails without the uncaptured-flush guard: replacing the base-stream `elif`
        condition with `elif False` leaves the saved stream's `flush_count` at zero.
        '''
        original = sys.stdout
        base = _FlushTrackingStream()
        capture_started = threading.Event()
        flush_done = threading.Event()

        def uncaptured():
            assert capture_started.wait(5)
            sys.stdout.write('outside')
            sys.stdout.flush()
            flush_done.set()

        sys.stdout = base
        thread = threading.Thread(target=uncaptured)
        try:
            thread.start()
            with capture_cli_output():
                capture_started.set()
                assert flush_done.wait(5)
        finally:
            thread.join(5)
            sys.stdout = original

        assert not thread.is_alive()
        assert base.flush_count == 1
        assert base.getvalue() == 'outside'

    def test_generated_endpoint_remains_synchronous(self, test_plugin):
        handler = test_plugin.cli_handler(make_command('x', lambda plugin: None))

        assert not inspect.iscoroutinefunction(handler)

    def test_retained_router_writes_reach_saved_stream_after_last_exit(self):
        '''A router reference held across the last capture exit still reaches the saved stream

        Fails without the retained-base guard: clearing `_stdout_base` when the last
        capture exits makes the stale router write return len(s) and lose the output.
        '''
        original = sys.stdout
        base = io.StringIO()
        retained: dict[str, object] = {}
        stale_result: dict[str, object] = {}
        capture_installed = threading.Event()
        release_holder = threading.Event()

        def holder():
            with capture_cli_output() as buf:
                buf.write('captured\n')
                retained['router'] = sys.stdout
                capture_installed.set()
                assert release_holder.wait(5)
            # the capture has exited, so this thread writes uncaptured through the
            # router reference it retained while the capture was active
            stale_result['written'] = retained['router'].write('stale-thread-output')
            assert sys.stdout is base

        sys.stdout = base
        thread = threading.Thread(target=holder)
        try:
            thread.start()
            assert capture_installed.wait(5)
            assert sys.stdout is not base
        finally:
            release_holder.set()
            thread.join(5)
            sys.stdout = original

        assert not thread.is_alive()
        assert sys.stdout is original
        assert stale_result.get('written') == len('stale-thread-output')
        assert base.getvalue() == 'stale-thread-output'


class TestExecutionResult:
    '''InformaPlugin.execute reports an outcome instead of only alarming'''

    def test_execute_returns_count_on_success(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            return 5

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                result = test_plugin.execute()

        assert result.error is None
        assert result.count == 5

    def test_execute_returns_error_on_failure(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            raise AppError('nope')

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.raise_alarm'):
                    result = test_plugin.execute()

        assert result.count is None
        assert isinstance(result.error, AppError)

    def test_alarm_false_suppresses_alarm(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            raise AppError('nope')

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.raise_alarm') as mock_alarm:
                    result = test_plugin.execute(alarm=False)

        mock_alarm.assert_not_called()
        assert isinstance(result.error, AppError)


class TestRunNowImpl:
    '''run_now_impl reports the outcome and refuses a disabled plugin

    Fails without the CLI contract: run swallows the failure silently and runs a disabled plugin.
    '''

    def test_reports_success(self, test_plugin, temp_state_dir, capsys):
        def main_func(state: StateBase) -> int:
            return 7

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                test_plugin.run_now_impl()

        assert f'Ran {test_plugin.name}: 7 items' in capsys.readouterr().out

    def test_raises_failure_without_alarm(self, test_plugin, temp_state_dir):
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        with patch.object(test_plugin, 'main_func', main_func):
            with patch.object(test_plugin, 'config_cls', None):
                with patch('informa.lib.plugin.raise_alarm') as mock_alarm:
                    with pytest.raises(RuntimeError, match='kaboom'):
                        test_plugin.run_now_impl()

        mock_alarm.assert_not_called()

    def test_refuses_disabled_plugin(self, test_plugin, temp_state_dir):
        test_plugin.enabled = False

        with pytest.raises(PluginDisabled, match='admin enable'):
            test_plugin.run_now_impl()


class TestFailureRecord:
    '''execute records the caught failure on durable state and clears it on recovery

    Fails without the failure-record contract: a failed run leaves state untouched, so
    last_run keeps reporting the last success and the failure detail exists only in email.
    '''

    @staticmethod
    def run_failing(plugin: InformaPlugin, exc: Exception):
        def main_func(state: StateBase) -> int:
            raise exc

        with (
            patch.object(plugin, 'main_func', main_func),
            patch.object(plugin, 'config_cls', None),
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = plugin.execute()

        return result, mock_alarm

    @staticmethod
    def run_successful(plugin: InformaPlugin):
        def main_func(state: StateBase) -> int:
            return 2

        with (
            patch.object(plugin, 'main_func', main_func),
            patch.object(plugin, 'config_cls', None),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt'),
        ):
            return plugin.execute()

    @pytest.mark.parametrize(
        'make_exc,prefix',
        [
            (lambda: AppError('Test error'), 'AppError: '),
            (lambda: ValidationError('bad state'), 'ValidationError: '),
            (lambda: RuntimeError('kaboom'), 'RuntimeError: kaboom'),
        ],
    )
    def test_failure_persists_summary_and_timestamp(self, test_plugin, temp_state_dir, make_exc, prefix):
        '''Each caught failure class persists a '<class>: <message>' summary and a timestamp

        Fails without the failure-record contract: the except branches only alarm and set
        result.error, so state.last_error is never written and decoding raises AttributeError.
        '''
        exc = make_exc()

        result, mock_alarm = self.run_failing(test_plugin, exc)

        state = test_plugin.load_state()
        assert state.last_error.startswith(prefix)
        assert state.last_error_at is not None
        assert state.last_error_at.tzinfo is not None
        assert result.error is exc
        mock_alarm.assert_called_once()
        assert test_plugin.last_error == state.last_error
        assert test_plugin.last_error_at == state.last_error_at

    def test_failure_summary_capped_at_255(self, test_plugin, temp_state_dir):
        '''The summary is truncated as a whole to 255 characters

        Fails without the cap: the full message is stored, exceeding the MQTT sensor bound.
        '''
        exc = RuntimeError('x' * 500)

        self.run_failing(test_plugin, exc)

        state = test_plugin.load_state()
        assert len(state.last_error) == 255
        assert state.last_error.startswith('RuntimeError: xxx')

    def test_successful_run_clears_recorded_error(self, test_plugin, temp_state_dir):
        '''A later successful run clears both fields on disk and on the plugin

        Fails without the clearing contract: the error fields survive the successful run,
        leaving a healthy plugin reporting a stale failure.
        '''
        self.run_failing(test_plugin, RuntimeError('kaboom'))
        assert test_plugin.load_state().last_error == 'RuntimeError: kaboom'
        assert test_plugin.last_error == 'RuntimeError: kaboom'

        self.run_successful(test_plugin)

        state = test_plugin.load_state()
        assert state.last_run is not None
        assert state.last_error is None
        assert state.last_error_at is None
        assert test_plugin.last_error is None
        assert test_plugin.last_error_at is None


class TestLastRunOutput:
    '''last-run prints the recorded failure, and nothing about it when there is none

    Fails without the last_run_impl change: a recorded failure is invisible in last-run
    output, or the line appears on healthy state.
    '''

    def test_prints_recorded_error(self, test_plugin, temp_state_dir, capsys):
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text(
            '{"last_run": "2024-01-01T00:00:00+11:00", "last_count": 2,'
            ' "last_error": "RuntimeError: kaboom", "last_error_at": "2024-01-02T03:04:05+11:00"}'
        )

        test_plugin.last_run_impl()

        out = capsys.readouterr().out
        assert 'Last error: RuntimeError: kaboom' in out
        assert '(' in out.split('Last error:')[1]

    def test_omits_error_when_unset(self, test_plugin, temp_state_dir, capsys):
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        state_file.write_text('{"last_run": "2024-01-01T00:00:00+11:00", "last_count": 2}')

        test_plugin.last_run_impl()

        assert 'Last error' not in capsys.readouterr().out


class TestFailureTelemetry:
    '''The failure record is published through the existing MQTT helper, best-effort

    Fails without the failure publication: a failing plugin keeps its last MQTT error
    retained forever, or telemetry failure replaces the run's original error.
    '''

    def test_failure_publish_follows_failure_write(self, test_plugin, temp_state_dir):
        '''Failure telemetry is published only after the failure-state write succeeds

        Fails without the ordering guard: publication precedes (or replaces) the durable
        failure write, losing the record on a broker failure. The alarm assertion also
        fails when record_failure's raise_alarm call is removed.
        '''
        order = []

        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch.object(test_plugin, 'write_state', side_effect=lambda s: order.append('state')),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt', side_effect=lambda n, s: order.append('mqtt')),
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = test_plugin.execute()

        assert order == ['state', 'mqtt']
        assert isinstance(result.error, RuntimeError)
        mock_alarm.assert_called_once()

    def test_failure_write_failure_skips_publication(self, test_plugin, temp_state_dir):
        '''A failed failure-state write does not publish the unpersisted error

        Fails without the write-success publication guard: removing `published and`
        publishes the durable object after write_state raises OSError. The alarm assertion
        also fails when record_failure's raise_alarm call is removed.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch.object(test_plugin, 'write_state', side_effect=OSError('disk on fire')),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_publish,
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = test_plugin.execute()

        mock_publish.assert_not_called()
        mock_alarm.assert_called_once()
        assert isinstance(result.error, RuntimeError)

    def test_first_run_failure_reaches_helper(self, test_plugin, temp_state_dir):
        '''A failure on the plugin's first run reaches the MQTT helper

        Fails without failure publication: record_failure never reaches the helper after a
        first-run failure. The alarm assertion also fails when its raise_alarm call is removed.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_publish,
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            test_plugin.execute()

        mock_publish.assert_called_once()
        assert mock_publish.call_args.args[1].last_error == 'RuntimeError: kaboom'
        assert mock_publish.call_args.args[1].last_run is None
        mock_alarm.assert_called_once()

    def test_failure_publication_suppressed_at_debug(self, test_plugin, temp_state_dir):
        '''Failure publication uses the same DEBUG suppression as success publication

        Fails without the DEBUG gate: failure telemetry is published while the process is
        debugging, diverging from the success path. The alarm assertion also fails when
        record_failure's raise_alarm call is removed.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.DEBUG

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_publish,
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            test_plugin.execute()

        mock_publish.assert_not_called()
        mock_alarm.assert_called_once()

    def test_recovery_publishes_cleared_error(self, test_plugin, temp_state_dir):
        '''A successful run after a failure publishes state whose error is cleared

        Fails without publishing on the success path with cleared fields: the broker keeps
        the retained error while the plugin is healthy.
        '''
        TestFailureRecord.run_failing(test_plugin, RuntimeError('kaboom'))

        def main_func(state: StateBase) -> int:
            return 1

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt') as mock_publish,
        ):
            test_plugin.execute()

        mock_publish.assert_called_once()
        assert mock_publish.call_args.args[1].last_error is None

    def test_failure_telemetry_exception_contained(self, test_plugin, temp_state_dir):
        '''A telemetry exception on the failure path is logged without replacing result.error

        Fails without the containment guard: the telemetry failure escapes execute or
        becomes result.error, hiding the original run failure. The alarm assertion also
        fails when record_failure's raise_alarm call is removed.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()
        test_plugin.logger.getEffectiveLevel.return_value = logging.INFO

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.publish_plugin_run_to_mqtt', side_effect=Exception('broker exploded')),
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = test_plugin.execute()

        assert isinstance(result.error, RuntimeError)
        mock_alarm.assert_called_once()
        logged = [str(c) for c in test_plugin.logger.error.call_args_list]
        assert any('broker exploded' in c for c in logged), f'telemetry failure not logged in {logged}'


class TestFailureRecordIsolation:
    '''Failure recording preserves the last durable plugin-owned state and cannot destroy the alarm

    Fails without the durable-state isolation contract: recording writes the mutated state
    object main received, persisting partial plugin work, or a secondary failure replaces
    the run's original error.
    '''

    def test_failed_main_mutation_not_persisted(self, test_plugin, temp_state_dir):
        '''A main that mutates a plugin-owned field then raises leaves it at its durable value

        Fails without the reload-before-write contract: writing the mutated object persists
        the partial work (seen contains 'partial').
        '''

        @dataclass
        class MutatingState(StateBase):
            seen: list[str] = field(default_factory=list)

        with patch.object(test_plugin, 'state_cls', MutatingState):
            test_plugin.write_state(MutatingState(seen=['before']))

            def main_func(state: StateBase) -> int:
                state.seen.append('partial')
                raise RuntimeError('kaboom')

            with (
                patch.object(test_plugin, 'main_func', main_func),
                patch.object(test_plugin, 'config_cls', None),
                patch('informa.lib.plugin.raise_alarm'),
            ):
                test_plugin.execute()

            state = test_plugin.load_state()
            assert state.seen == ['before']
            assert state.last_error == 'RuntimeError: kaboom'

    def test_initial_state_load_failure_skips_persistence(self, test_plugin, temp_state_dir):
        '''An initial StateJsonDecodeError alarms the original error and leaves the file unchanged

        Fails without the empty-state sentinel: the failure branch dereferences the unbound
        state reference (NameError) or attempts a write that replaces the invalid file.
        '''
        state_file = Path(temp_state_dir) / 'informa.plugins.test_plugin.json'
        invalid = '{not json'
        state_file.write_text(invalid)
        ran = []

        def main_func(state: StateBase) -> int:
            ran.append(True)
            raise RuntimeError('main should not run')

        ran = []

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = test_plugin.execute()

        assert ran == []
        mock_alarm.assert_called_once()
        assert isinstance(result.error, StateJsonDecodeError)
        assert state_file.read_text() == invalid

    def test_failure_reload_or_write_error_is_swallowed(self, test_plugin, temp_state_dir):
        '''A failure-state reload/write error is logged without replacing the result or alarm

        Fails without the best-effort containment: the secondary failure escapes execute or
        becomes result.error, and the alarm is suppressed.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        test_plugin.logger = Mock()

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch.object(
                test_plugin,
                'load_state',
                side_effect=[StateBase(), OSError('disk on fire')],
            ),
            patch('informa.lib.plugin.raise_alarm') as mock_alarm,
        ):
            result = test_plugin.execute()

        assert mock_alarm.call_count == 1
        assert mock_alarm.call_args.args[1] == 'Unhandled exception RuntimeError'
        assert isinstance(result.error, RuntimeError)
        logged = [str(c) for c in test_plugin.logger.error.call_args_list]
        assert any('disk on fire' in c for c in logged), f'write failure not logged in {logged}'

    @pytest.mark.parametrize(
        'alarm_exc',
        [MailgunKeyMissing('no key'), requests.RequestException('network down')],
    )
    def test_alarm_send_failure_preserves_original_result(self, test_plugin, temp_state_dir, alarm_exc):
        '''A Mailgun or network failure during alarming cannot replace result.error

        Fails without the alarm containment: the alarm exception escapes execute (or replaces
        result.error), losing the original run failure.
        '''
        def main_func(state: StateBase) -> int:
            raise RuntimeError('kaboom')

        with (
            patch.object(test_plugin, 'main_func', main_func),
            patch.object(test_plugin, 'config_cls', None),
            patch('informa.lib.plugin.raise_alarm', side_effect=alarm_exc) as mock_alarm,
        ):
            result = test_plugin.execute()

        mock_alarm.assert_called_once()
        assert isinstance(result.error, RuntimeError)
        assert 'kaboom' in str(result.error)
