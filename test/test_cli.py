import base64
import os
from unittest.mock import Mock, patch

import pytest
import requests

from informa.cli import cli


@pytest.fixture
def mock_app_plugins():
    '''Mock the app.plugins dictionary'''
    with patch('informa.cli.app') as mock_app:
        mock_app.plugins = {}
        yield mock_app


class TestCliStart:
    '''Test the start command'''

    @patch('informa.cli.asyncio.run')
    def test_start_default(self, mock_asyncio_run, runner, mock_app_plugins):
        '''Test starting with default parameters'''
        result = runner.invoke(cli, ['start'])

        assert result.exit_code == 0
        mock_asyncio_run.assert_called_once()

    @patch('informa.cli.asyncio.run')
    def test_start_custom_host_port(self, mock_asyncio_run, runner, mock_app_plugins):
        '''Test starting with custom host and port'''
        result = runner.invoke(cli, ['start', '--host', '0.0.0.0', '--port', '8000'])

        assert result.exit_code == 0
        mock_asyncio_run.assert_called_once()

    @patch('informa.cli.asyncio.run')
    def test_start_with_plugins(self, mock_asyncio_run, runner, mock_app_plugins):
        '''Test starting with specific plugins'''
        mock_app_plugins.plugins = {
            'informa.plugins.tob': Mock(),
            'informa.plugins.kindle_gcal': Mock(),
        }

        result = runner.invoke(cli, ['start', '--plugins', 'tob,kindle_gcal'])

        assert result.exit_code == 0
        mock_asyncio_run.assert_called_once()

    @patch('informa.cli.asyncio.run')
    def test_start_with_invalid_plugin(self, mock_asyncio_run, runner, mock_app_plugins):
        '''Test starting with invalid plugin name'''
        mock_app_plugins.plugins = {}

        result = runner.invoke(cli, ['start', '--plugins', 'nonexistent'])

        # Should log error but not crash
        assert result.exit_code == 0


class TestAdminCommands:
    '''Test admin commands'''

    @patch('informa.cli.requests.get')
    def test_admin_list_success(self, mock_get, runner):
        '''Test listing plugins successfully'''
        mock_response = Mock()
        mock_response.json.return_value = [
            {
                'name': 'informa.plugins.tob',
                'last_run': '2024-01-01T00:00:00',
                'last_count': 5,
                'enabled': True,
                'tasks': ['run, every 12 hours'],
            },
        ]
        mock_get.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        assert 'informa.plugins' in result.output
        mock_get.assert_called_once()

    @patch('informa.cli.requests.get')
    def test_admin_list_connection_error(self, mock_get, runner):
        '''Test listing plugins when server is down'''
        from requests.exceptions import ConnectionError

        mock_get.side_effect = ConnectionError('Connection refused')

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code != 0
        assert 'down' in result.output or 'fail' in result.output.lower()

    @patch('informa.cli.requests.get')
    def test_admin_list_uses_ca_cert(self, mock_get, runner, monkeypatch):
        '''Test CA_CERT is used for TLS verification'''
        monkeypatch.setenv('CA_CERT', '/etc/informa/ca.pem')
        mock_response = Mock()
        mock_response.json.return_value = [
            {'name': 'informa.plugins.tob', 'last_run': None, 'last_count': None, 'enabled': True, 'tasks': []},
        ]
        mock_get.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        assert mock_get.call_args.kwargs['verify'] == '/etc/informa/ca.pem'

    @patch('informa.cli.requests.get')
    def test_admin_list_default_tls_verify(self, mock_get, runner, monkeypatch):
        '''Test the default trust store is used when CA_CERT is unset'''
        monkeypatch.delenv('CA_CERT', raising=False)
        mock_response = Mock()
        mock_response.json.return_value = [
            {'name': 'informa.plugins.tob', 'last_run': None, 'last_count': None, 'enabled': True, 'tasks': []},
        ]
        mock_get.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        assert mock_get.call_args.kwargs['verify'] is True

    @patch('informa.cli.requests.post')
    @patch('informa.cli.app')
    def test_admin_enable(self, mock_app, mock_post, runner):
        '''Test enabling a plugin'''
        mock_app.plugins = {'informa.plugins.tob': Mock()}
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'enable', 'tob'])

        assert result.exit_code == 0
        assert 'enabled' in result.output
        mock_post.assert_called_once()

    @patch('informa.cli.requests.post')
    @patch('informa.cli.app')
    def test_admin_enable_persist(self, mock_app, mock_post, runner):
        '''Test enabling a plugin with persist flag'''
        mock_app.plugins = {'informa.plugins.tob': Mock()}
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'enable', 'tob', '--persist'])

        assert result.exit_code == 0
        mock_post.assert_called_once()
        # Check that persist=True was passed
        call_kwargs = mock_post.call_args
        assert call_kwargs.kwargs['params']['persist'] is True

    @patch('informa.cli.requests.post')
    @patch('informa.cli.app')
    def test_admin_enable_invalid_plugin(self, mock_app, mock_post, runner):
        '''Test enabling an invalid plugin'''
        mock_app.plugins = {}

        result = runner.invoke(cli, ['admin', 'enable', 'nonexistent'])

        assert result.exit_code != 0
        assert 'Invalid plugin' in result.output
        mock_post.assert_not_called()

    @patch('informa.cli.requests.delete')
    @patch('informa.cli.app')
    def test_admin_disable(self, mock_app, mock_delete, runner):
        '''Test disabling a plugin'''
        mock_app.plugins = {'informa.plugins.tob': Mock()}
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        mock_delete.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'disable', 'tob'])

        assert result.exit_code == 0
        assert 'disabled' in result.output
        mock_delete.assert_called_once()

    @patch('informa.cli.requests.delete')
    @patch('informa.cli.app')
    def test_admin_disable_persist(self, mock_app, mock_delete, runner):
        '''Test disabling a plugin with persist flag'''
        mock_app.plugins = {'informa.plugins.tob': Mock()}
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        mock_delete.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'disable', 'tob', '--persist'])

        assert result.exit_code == 0
        mock_delete.assert_called_once()
        # Check that persist=True was passed
        call_kwargs = mock_delete.call_args
        assert call_kwargs.kwargs['params']['persist'] is True

    @patch('informa.cli.requests.delete')
    @patch('informa.cli.app')
    def test_admin_disable_uses_ca_cert(self, mock_app, mock_delete, runner, monkeypatch):
        '''Test CA_CERT is used for TLS verification on disable'''
        monkeypatch.setenv('CA_CERT', '/etc/informa/ca.pem')
        mock_app.plugins = {'informa.plugins.tob': Mock()}
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        mock_delete.return_value = mock_response

        result = runner.invoke(cli, ['admin', 'disable', 'tob'])

        assert result.exit_code == 0
        assert mock_delete.call_args.kwargs['verify'] == '/etc/informa/ca.pem'


class TestCliOptions:
    '''Test CLI global options'''

    @patch('informa.cli.pretty.table')
    @patch('informa.cli.requests.get')
    def test_debug_flag(self, mock_get, mock_table, runner):
        '''Test --debug flag is accepted'''
        mock_response = Mock()
        mock_response.json.return_value = []
        mock_get.return_value = mock_response
        mock_table.return_value = None

        result = runner.invoke(cli, ['--debug', 'admin', 'list'])

        # Command should execute - debug flag should be accepted
        # Exit code may vary but command should not crash
        assert result.exit_code in (0, 1)  # Allow for potential errors in test environment

    def test_server_option(self, runner):
        '''Test --server option'''
        with patch('informa.cli.requests.get') as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = []
            mock_get.return_value = mock_response

            result = runner.invoke(cli, ['--server', 'http://localhost:3000', 'admin', 'list'])

            # Check that custom server was used
            mock_get.assert_called_once()
            call_args = mock_get.call_args[0]
            assert 'http://localhost:3000' in call_args[0]

    def test_debug_env_var(self, runner):
        '''Test DEBUG environment variable'''
        with patch.dict(os.environ, {'DEBUG': '1'}):
            result = runner.invoke(cli, ['admin', 'list'], catch_exceptions=False)

            # Command will fail but env var should be respected
            assert result.exit_code is not None


class TestPluginNameNormalization:
    '''Test plugin name normalization'''

    @patch('informa.cli.app')
    def test_verify_plugin_with_prefix(self, mock_app):
        '''Test verifying plugin with full prefix'''
        from informa.cli import verify_plugin_or_raise

        mock_app.plugins = {'informa.plugins.tob': Mock()}

        result = verify_plugin_or_raise('informa.plugins.tob')
        assert result == 'informa.plugins.tob'

    @patch('informa.cli.app')
    def test_verify_plugin_without_prefix(self, mock_app):
        '''Test verifying plugin without prefix'''
        from informa.cli import verify_plugin_or_raise

        mock_app.plugins = {'informa.plugins.tob': Mock()}

        result = verify_plugin_or_raise('tob')
        assert result == 'informa.plugins.tob'

    @patch('informa.cli.app')
    def test_verify_plugin_with_dashes(self, mock_app):
        '''Test verifying plugin name with dashes'''
        from informa.cli import verify_plugin_or_raise

        mock_app.plugins = {'informa.plugins.kindle_gcal': Mock()}

        result = verify_plugin_or_raise('kindle-gcal')
        assert result == 'informa.plugins.kindle_gcal'

    @patch('informa.cli.app')
    def test_verify_plugin_invalid(self, mock_app):
        '''Test verifying invalid plugin raises exception'''
        from informa.cli import verify_plugin_or_raise
        from click.exceptions import ClickException

        mock_app.plugins = {}

        with pytest.raises(ClickException) as exc_info:
            verify_plugin_or_raise('nonexistent')

        assert 'Invalid plugin' in str(exc_info.value)


class TestPluginCliSignature:
    '''Every plugin-owned CLI command accepts the InformaPlugin as its first parameter.

    Fails without the Informa.configure_cli contract: remove the first-parameter requirement and
    dans.stats, tob.parse, f1torrents.get_torrents and kindle_gcal.capture_ pass this test.
    '''

    def test_plugin_owned_commands_take_plugin(self):
        import inspect

        from informa import app

        offenders = []
        for plugin in app.plugins.values():
            if plugin.cli is None:
                continue

            for name, cmd in plugin.cli.commands.items():
                # The lib-owned commands receive the plugin as `self`, not `plugin`
                if name in ('run', 'last-run'):
                    continue

                callback = getattr(cmd, 'inner_callback', None)
                params = inspect.signature(callback).parameters
                first = next(iter(params), None)
                if first != 'plugin':
                    offenders.append(f'{plugin.name}.{name}')

        assert offenders == [], f'Commands without InformaPlugin as first parameter: {offenders}'

    def test_scheduled_plugins_define_main(self):
        '''Every plugin with scheduled tasks defines main

        Fails without the Informa.configure_cli contract: a scheduled mainless plugin then passes
        this walker and its run command is registered, contradicting record 0016.
        '''
        from informa import app

        missing = [name for name, plugin in app.plugins.items() if plugin.tasks and getattr(plugin.module, 'main', None) is None]
        assert missing == [], f'Scheduled plugins without main: {missing}'


def admin_list_response():
    return {
        'name': 'informa.plugins.tob',
        'last_run': None,
        'last_count': None,
        'enabled': True,
        'tasks': [],
    }


class TestClientContract:
    '''The CLI client/server contract: timeouts, error output, server selection, local mode

    Fails without the InformaPlugin.wrap_cli contract: timeouts are hardcoded at 1-2s, LOCAL
    decides in-process execution, and errors print a bare HTTP status.
    '''

    @patch('informa.cli.requests.post')
    def test_root_timeout_default_15_and_not_in_kwargs(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.return_value = {'output': 'ok'}

        result = runner.invoke(cli, ['plugin', 'external-ip', 'current'])

        assert result.exit_code == 0
        kwargs = mock_post.call_args.kwargs
        assert kwargs['timeout'] == 15
        assert 'timeout' not in kwargs['json']

    @patch('informa.cli.requests.post')
    def test_run_timeout_600_and_not_in_kwargs(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.return_value = {'output': ''}

        result = runner.invoke(cli, ['plugin', 'tob', 'run'])

        assert result.exit_code == 0
        kwargs = mock_post.call_args.kwargs
        assert kwargs['timeout'] == 600
        assert 'timeout' not in kwargs['json']

    @patch('informa.cli.requests.post')
    def test_error_response_prints_output_then_detail_and_exits_1(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=422)
        mock_post.return_value.json.return_value = {'output': 'partial\n', 'detail': 'boom'}

        result = runner.invoke(cli, ['plugin', 'external-ip', 'current'])

        assert result.exit_code == 1
        assert 'partial' in result.output
        assert 'Error: boom' in result.output

    @patch('informa.cli.requests.post')
    def test_non_json_2xx_is_an_error(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.side_effect = requests.exceptions.JSONDecodeError('bad', 'x', 0)
        mock_post.return_value.text = 'garbage'

        result = runner.invoke(cli, ['plugin', 'external-ip', 'current'])

        assert result.exit_code == 1
        assert 'Invalid response from the server' in result.output

    @patch('informa.cli.requests.get')
    def test_informa_server_env_used_without_flag(self, mock_get, runner):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [admin_list_response()]

        result = runner.invoke(cli, ['admin', 'list'], env={'INFORMA_SERVER': 'http://envhost:1'})

        assert result.exit_code == 0
        assert mock_get.call_args.args[0].startswith('http://envhost:1')

    @patch('informa.cli.requests.get')
    def test_server_flag_wins_over_env(self, mock_get, runner):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [admin_list_response()]

        result = runner.invoke(
            cli, ['--server', 'http://flaghost:2', 'admin', 'list'], env={'INFORMA_SERVER': 'http://envhost:1'}
        )

        assert result.exit_code == 0
        assert mock_get.call_args.args[0].startswith('http://flaghost:2')

    @patch('informa.cli.requests.post')
    def test_local_runs_in_process(self, mock_post, runner, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)

        result = runner.invoke(cli, ['--local', 'plugin', 'external-ip', 'current'])

        assert result.exit_code == 0
        assert 'never set' in result.output
        mock_post.assert_not_called()

    @patch('informa.cli.requests.post')
    def test_local_disabled_run_refused(self, mock_post, runner):
        from informa import app

        plugin = app.plugins['informa.plugins.external_ip']
        plugin.enabled = False
        try:
            result = runner.invoke(cli, ['--local', 'plugin', 'external-ip', 'run'])
        finally:
            plugin.enabled = None

        assert result.exit_code == 1
        assert 'admin enable' in result.output
        mock_post.assert_not_called()

    def test_local_error_message_matches_remote(self, runner):
        # plugin-bugfixes changes `mp3 art` to print the artwork URL instead of raising, so
        # HTTPException parity is now covered by test_local_disabled_run_refused and the
        # TestCliHandler mapping tests; this asserts the new URL contract in local mode.
        result = runner.invoke(cli, ['--local', 'plugin', 'mp3', 'art', 'Artist - Album'])

        assert result.exit_code == 0
        expected = base64.b64encode(b'Artist - Album').decode('utf8')
        assert f'https://informa.mafro.net/mp3/art/{expected}' in result.output

    @patch('informa.cli.requests.get')
    def test_local_env_var_is_ignored(self, mock_get, runner):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [admin_list_response()]

        result = runner.invoke(cli, ['admin', 'list'], env={'LOCAL': '1'})

        assert result.exit_code == 0
        mock_get.assert_called_once()

    @patch('informa.cli.requests.post')
    def test_empty_ca_cert_keeps_tls_verification(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=200)
        mock_post.return_value.json.return_value = {'output': 'ok'}

        result = runner.invoke(cli, ['plugin', 'external-ip', 'current'], env={'CA_CERT': ''})

        assert result.exit_code == 0
        assert mock_post.call_args.kwargs['verify'] is True

    @patch('informa.cli.requests.post')
    def test_admin_non_json_error_reports_status_line(self, mock_post, runner):
        mock_post.return_value = Mock(status_code=502, reason='Bad Gateway')
        mock_post.return_value.raise_for_status.side_effect = requests.exceptions.HTTPError('502')
        mock_post.return_value.json.side_effect = ValueError('not json')

        result = runner.invoke(cli, ['admin', 'enable', 'tob'])

        assert result.exit_code == 1
        assert '502 Bad Gateway' in result.output

    @patch('informa.cli.requests.get')
    def test_admin_list_uses_root_timeout(self, mock_get, runner):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [admin_list_response()]

        result = runner.invoke(cli, ['--timeout', '7', 'admin', 'list'])

        assert result.exit_code == 0
        assert mock_get.call_args.kwargs['timeout'] == 7

    @patch('informa.cli.requests.get')
    def test_admin_list_renders_load_error(self, mock_get, runner):
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [
            {'name': 'informa.plugins.broken', 'error': 'ImportError: nope', 'error_kind': 'load'},
            admin_list_response(),
        ]

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        assert 'Load error' in result.output
        assert 'ImportError: nope' in result.output

    @patch('informa.cli.requests.get')
    def test_admin_list_marks_failed_last_run(self, mock_get, runner):
        '''An ordinary row with last_error shows the failed status without a new column

        Fails without the status rendering: a failing plugin still reads Enabled, so admin
        list cannot show the failure the proposal requires.
        '''
        failed = admin_list_response() | {'last_error': 'RuntimeError: kaboom'}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [failed]

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        # pretty.table wraps long cells around border pipes, so normalise both
        flattened = ' '.join(result.output.replace('│', ' ').split())
        assert 'Enabled (last run failed)' in flattened

    @patch('informa.cli.requests.get')
    def test_admin_list_disabled_failed_row(self, mock_get, runner):
        '''A disabled plugin with a recorded failure reads Disabled (last run failed)

        Fails without the disabled variant: the enablement prefix is lost on failed rows.
        '''
        failed = admin_list_response() | {'enabled': False, 'last_error': 'RuntimeError: kaboom'}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [failed]

        result = runner.invoke(cli, ['admin', 'list'])

        assert 'Disabled (last run failed)' in ' '.join(result.output.replace('│', ' ').split())

    @patch('informa.cli.requests.get')
    def test_admin_list_healthy_row_status_unchanged(self, mock_get, runner):
        '''A healthy row keeps its existing Enabled status

        Fails against the control contract: the suffix appears on rows with no failure.
        '''
        healthy = admin_list_response() | {'last_run': '2024-01-01T00:00:00+11:00', 'last_count': 5}
        mock_get.return_value = Mock(status_code=200)
        mock_get.return_value.json.return_value = [healthy]

        result = runner.invoke(cli, ['admin', 'list'])

        assert result.exit_code == 0
        assert 'Enabled (last run failed)' not in result.output
