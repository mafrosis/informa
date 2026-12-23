import asyncio
import json
import logging
import threading
from unittest.mock import Mock, patch

import pytest
from zoneinfo import ZoneInfo

from informa.exceptions import PluginAlreadyDisabled, PluginAlreadyEnabled
from informa.main import Informa


@pytest.fixture
def informa_app():
    '''Create a fresh Informa instance for testing'''
    app = Informa()
    return app


@pytest.fixture
def mock_plugin_module():
    '''Create a mock plugin module'''
    module = Mock()
    module.__name__ = 'informa.plugins.test_plugin'
    return module


class TestInformaInit:
    '''Test Informa initialization'''

    def test_init_creates_instances(self, informa_app):
        '''Test that __init__ creates required instances'''
        assert informa_app.plugins == {}
        assert informa_app.rocketry is not None
        assert informa_app.fastapi is not None
        assert informa_app.config is not None

    def test_rocketry_config(self, informa_app):
        '''Test Rocketry is configured correctly'''
        # Rocketry stores config in session.config
        assert informa_app.rocketry.session.config.execution == 'thread'
        assert isinstance(informa_app.rocketry.session.config.timezone, ZoneInfo)
        assert informa_app.rocketry.session.config.cycle_sleep == 10


class TestRequestLogging:
    '''Test the request-detail log line'''

    def test_request_headers_logged(self, informa_app, caplog):
        '''Test that identifying headers are logged for every request'''
        caplog.set_level(logging.INFO, logger='informa')

        scope = {
            'type': 'http',
            'asgi': {'version': '3.0'},
            'http_version': '1.1',
            'method': 'GET',
            'scheme': 'http',
            'path': '/',
            'raw_path': b'/',
            'query_string': b'',
            'root_path': '',
            'headers': [
                (b'host', b'informa.mafro.net'),
                (b'user-agent', b'pollbot/1.0'),
                (b'x-forwarded-for', b'172.16.2.1'),
            ],
            'client': ('172.16.2.1', 0),
            'server': ('172.16.2.2', 3000),
        }
        pending = [{'type': 'http.request', 'body': b'', 'more_body': False}]
        sent = []

        async def receive():
            return pending.pop(0) if pending else {'type': 'http.disconnect'}

        async def send(message):
            sent.append(message)

        asyncio.run(informa_app.fastapi(scope, receive, send))

        assert sent[0]['type'] == 'http.response.start'
        lines = [r.getMessage() for r in caplog.records if r.name == 'informa']
        assert any('GET / 200' in line and 'pollbot/1.0' in line and '172.16.2.1' in line for line in lines), lines


class TestTaskDecorator:
    '''Test @app.task() decorator'''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_task_decorator_registers_plugin(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test that @task decorator registers a new plugin'''

        def test_task(plugin):
            pass

        test_task.__module__ = mock_plugin_module.__name__

        # Register the task
        with patch('inspect.getmodule', return_value=mock_plugin_module):
            informa_app.task('every 5 mins')(test_task)

        assert mock_plugin_module.__name__ in informa_app.plugins

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_task_decorator_adds_task(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test that @task decorator adds task to plugin'''

        def test_task(plugin):
            pass

        test_task.__module__ = mock_plugin_module.__name__

        with patch('inspect.getmodule', return_value=mock_plugin_module):
            decorated = informa_app.task('every 5 mins')(test_task)

        plugin = informa_app.plugins[mock_plugin_module.__name__]
        assert len(plugin.tasks) == 1
        assert plugin.tasks[0].condition == 'every 5 mins'
        assert decorated == test_task

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_task_decorator_multiple_tasks(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test multiple tasks can be registered for same plugin'''

        def task1(plugin):
            pass

        def task2(plugin):
            pass

        task1.__module__ = mock_plugin_module.__name__
        task2.__module__ = mock_plugin_module.__name__

        with patch('inspect.getmodule', return_value=mock_plugin_module):
            informa_app.task('every 5 mins')(task1)
            informa_app.task('every 10 mins')(task2)

        plugin = informa_app.plugins[mock_plugin_module.__name__]
        assert len(plugin.tasks) == 2


class TestApiDecorator:
    '''Test @app.api() decorator'''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_api_decorator_registers_plugin(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test that @api decorator registers a new plugin'''
        from fastapi import APIRouter

        router = APIRouter()

        def test_api(plugin):
            pass

        test_api.__module__ = mock_plugin_module.__name__

        with patch('inspect.getmodule', return_value=mock_plugin_module):
            informa_app.api(router)(test_api)

        assert mock_plugin_module.__name__ in informa_app.plugins

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_api_decorator_sets_router(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test that @api decorator sets router on plugin'''
        from fastapi import APIRouter

        router = APIRouter()

        def test_api(plugin):
            pass

        test_api.__module__ = mock_plugin_module.__name__

        with patch('inspect.getmodule', return_value=mock_plugin_module):
            informa_app.api(router)(test_api)

        plugin = informa_app.plugins[mock_plugin_module.__name__]
        assert plugin.api == router


class TestThreadExecution:
    '''Scheduled plugin tasks run off the event-loop thread.

    Fails without the Rocketry thread-execution setting: the task then records the calling
    event-loop thread's own ident and the identities compare equal.
    '''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_task_runs_off_the_loop_thread(self, mock_post_init, informa_app, mock_plugin_module):
        from informa.lib.plugin import InformaPlugin, InformaTask

        ids = {}
        done = threading.Event()

        def test_task(plugin):
            ids['task'] = threading.get_ident()
            done.set()

        plugin = InformaPlugin(mock_plugin_module)
        plugin.tasks = [InformaTask(test_task, 'every 1 hours')]
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        task_name = f'{mock_plugin_module.__name__}.test_task'
        informa_app.enable_plugin(mock_plugin_module.__name__)
        task = next(t for t in informa_app.rocketry.session.tasks if t.name == task_name)

        async def run_task():
            ids['loop'] = threading.get_ident()
            await task.start_async()
            # Wait for the task to complete, whichever thread it ran on
            for _ in range(100):
                if done.is_set():
                    break
                await asyncio.sleep(0.05)

        asyncio.run(run_task())

        assert done.is_set(), 'task never completed'
        assert ids['task'] != ids['loop'], 'scheduled task ran on the event-loop thread'


def make_cli_module(name='informa.plugins.test_cli_plugin'):
    'A real module with a Click group, since Mock modules cannot be inspected for a cli group'
    from types import ModuleType

    import click
    from informa.lib.plugin import InformaPlugin

    mod = ModuleType(name)

    @click.group(name='test-cli-plugin')
    def cli():
        'Test plugin CLI'

    @cli.command
    def show(plugin: InformaPlugin):
        'Show something'
        print('showing')

    def main(state):
        return 0

    mod.cli = cli
    mod.main = main
    return mod


def make_mainless_cli_module(name='informa.plugins.test_mainless'):
    'A CLI-only module without main, like informa.plugins.mp3'
    from types import ModuleType

    import click
    from informa.lib.plugin import InformaPlugin

    mod = ModuleType(name)

    @click.group(name='test-mainless')
    def cli():
        'Mainless plugin CLI'

    @cli.command
    def info(plugin: InformaPlugin):
        'Show info'
        print('info')

    mod.cli = cli
    return mod


class TestRegisterCliRoutes:
    '''CLI routes belong to loaded plugins, not enabled ones

    Fails without the Informa.register_cli_routes seam: a disabled plugin has no CLI routes and
    run is simply a 404.
    '''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_routes_exist_for_disabled_plugin(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_cli_module()
        plugin = InformaPlugin(mod)
        plugin.enabled = False
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))
        informa_app.register_cli_routes()

        cli_routes = [r.path for r in informa_app.fastapi.routes if '/cli/' in r.path]
        assert sorted(cli_routes) == sorted(
            [
                f'/cli/{mod.__name__}/show',
                f'/cli/{mod.__name__}/run',
                f'/cli/{mod.__name__}/last-run',
            ]
        )

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_run_refused_on_disabled_plugin_with_message(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_cli_module()
        plugin = InformaPlugin(mod)
        plugin.enabled = False
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))
        informa_app.register_cli_routes()

        run_route = next(r for r in informa_app.fastapi.routes if r.path == f'/cli/{mod.__name__}/run')
        resp = run_route.endpoint({})

        assert resp.status_code == 409
        assert 'admin enable' in json.loads(resp.body)['detail']

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_other_commands_execute_on_disabled_plugin(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_cli_module()
        plugin = InformaPlugin(mod)
        plugin.enabled = False
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))
        informa_app.register_cli_routes()

        show_route = next(r for r in informa_app.fastapi.routes if r.path == f'/cli/{mod.__name__}/show')
        resp = show_route.endpoint({})

        assert resp.output == 'showing\n'

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_enable_disable_does_not_change_cli_routes(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_cli_module()
        plugin = InformaPlugin(mod)
        plugin.enabled = False
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))
        informa_app.register_cli_routes()

        def cli_route_count():
            return len([r for r in informa_app.fastapi.routes if '/cli/' in r.path])

        before = cli_route_count()
        informa_app.enable_plugin(mod.__name__)
        assert cli_route_count() == before
        informa_app.disable_plugin(mod.__name__)
        assert cli_route_count() == before


class TestDirectStateTaskLock:
    '''Scheduled tasks that write state directly share the plugin execution lock

    Fails without the execution-ownership contract: f1torrents.add_torrents proceeds while the
    lock is held by another execution.
    '''

    def test_add_torrents_waits_for_the_plugin_lock(self, tmp_path):
        import threading
        import time

        from informa.lib.plugin import InformaPlugin
        from informa.plugins import f1torrents

        plugin = InformaPlugin(f1torrents)
        plugin._lock.acquire()

        called = []
        with patch('informa.plugins.f1torrents.add_magnet_to_rtorrent', side_effect=lambda races: called.append(True) or False):
            thread = threading.Thread(target=f1torrents.add_torrents, args=(plugin,))
            thread.start()
            time.sleep(0.2)
            assert called == [], 'add_torrents proceeded while the plugin lock was held'
            assert thread.is_alive()

            plugin._lock.release()
            thread.join(5)

        assert called == [True]
        assert not thread.is_alive()


class TestImportFailureIsolation:
    '''A broken plugin does not prevent the others from loading

    Fails without the Informa.init contract: an import exception other than ModuleNotFoundError
    aborts the whole discovery loop, and a plugin whose decorators ran before the failure stays
    registered as a broken entry.
    '''

    def test_import_failure_recorded_and_rolled_back(self, informa_app, tmp_path):
        for name in ('aaa_good', 'bbb_broken', 'ccc_second'):
            (tmp_path / f'{name}.py').write_text('')

        imported = []

        def fake_import(module_name):
            imported.append(module_name)
            if module_name.endswith('bbb_broken'):
                def dummy(plugin):
                    pass

                dummy.__module__ = 'informa.plugins.bbb_broken'
                informa_app.task('every 1 hours')(dummy)
                raise ImportError('broken dependency')
            return Mock()

        with patch('informa.main.importlib.import_module', side_effect=fake_import):
            informa_app.init(plugin_path=tmp_path)

        assert len(imported) == 3, 'a broken plugin prevented the remaining plugins from loading'
        assert 'informa.plugins.bbb_broken' not in informa_app.plugins, 'partial registration survived'
        assert 'informa.plugins.bbb_broken' in informa_app.load_errors
        assert 'ImportError' in informa_app.load_errors['informa.plugins.bbb_broken']


class TestRouteLifecycle:
    '''Enable and disable track the routes they add and remove them by identity

    Fails without the Informa.enable_plugin contract: disabling matches routes by path prefix and
    can remove another plugin's routes, while surviving CLI routes duplicate on re-enable.
    '''

    def _make_plugin(self, informa_app, mock_plugin_module, router):
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mock_plugin_module)
        plugin.api = router
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin
        return plugin

    def test_repeated_cycles_leave_no_duplicates(self, informa_app, mock_plugin_module):
        from fastapi import APIRouter

        router = APIRouter(prefix='/kindle-test')

        @router.get('/one')
        def one():
            return {}

        @router.get('/two')
        def two():
            return {}

        self._make_plugin(informa_app, mock_plugin_module, router)

        for _ in range(3):
            informa_app.enable_plugin(mock_plugin_module.__name__)
            paths = sorted(r.path for r in informa_app.fastapi.routes if r.path.startswith('/kindle-test'))
            assert paths == ['/kindle-test/one', '/kindle-test/two']
            informa_app.disable_plugin(mock_plugin_module.__name__)
            assert not [r for r in informa_app.fastapi.routes if r.path.startswith('/kindle-test')]

    def test_disable_removes_only_its_own_routes(self, informa_app, mock_plugin_module):
        from fastapi import APIRouter

        from informa.lib.plugin import InformaPlugin

        router_a = APIRouter(prefix='/test')

        @router_a.get('/a')
        def a():
            return {}

        router_b = APIRouter(prefix='/test-other')

        @router_b.get('/b')
        def b():
            return {}

        plugin_a = self._make_plugin(informa_app, mock_plugin_module, router_a)

        # The second plugin needs its own module identity
        from types import ModuleType

        mod_b = ModuleType('informa.plugins.other')
        plugin_b = InformaPlugin(mod_b)
        plugin_b.api = router_b
        plugin_b.enabled = False
        informa_app.plugins[mod_b.__name__] = plugin_b

        informa_app.enable_plugin(mock_plugin_module.__name__)
        informa_app.enable_plugin(mod_b.__name__)
        informa_app.disable_plugin(mock_plugin_module.__name__)

        paths = sorted(r.path for r in informa_app.fastapi.routes if r.path.startswith('/test'))
        assert paths == ['/test-other/b']


class TestCommonCommands:
    '''Common commands follow the plugin authoring contract

    Fails without the Informa.configure_cli contract: run and last-run are added to plugins
    without main, and invalid callback signatures survive to invocation.
    '''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_mainless_plugin_gets_no_common_commands(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_mainless_cli_module()
        plugin = InformaPlugin(mod)
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))

        assert 'run' not in plugin.cli.commands
        assert 'last-run' not in plugin.cli.commands
        assert 'info' in plugin.cli.commands

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_invalid_signature_dropped_at_load(self, mock_post_init, informa_app):
        import click

        from informa.lib.plugin import InformaPlugin

        mod = make_cli_module()

        @mod.cli.command
        def bad_cmd():
            'No plugin parameter'

        plugin = InformaPlugin(mod)
        informa_app.plugins[mod.__name__] = plugin

        informa_app.configure_cli(click.Group('informa'))

        assert 'bad-cmd' not in plugin.cli.commands
        assert 'show' in plugin.cli.commands


class TestEnablePlugin:
    '''Test plugin enabling functionality'''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_enable_plugin_success(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test successfully enabling a plugin'''
        from informa.lib.plugin import InformaPlugin, InformaTask

        def test_task(plugin):
            pass

        plugin = InformaPlugin(mock_plugin_module)
        plugin.tasks = [InformaTask(test_task, 'every 5 mins')]
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        informa_app.enable_plugin(mock_plugin_module.__name__)

        assert plugin.enabled is True

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_enable_plugin_already_enabled(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test enabling already enabled plugin raises exception'''
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mock_plugin_module)
        plugin.enabled = True
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        with pytest.raises(PluginAlreadyEnabled):
            informa_app.enable_plugin(mock_plugin_module.__name__)

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_enable_plugin_registers_tasks(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test enabling plugin registers tasks with Rocketry'''
        from informa.lib.plugin import InformaPlugin, InformaTask

        def test_task(plugin):
            pass

        plugin = InformaPlugin(mock_plugin_module)
        plugin.tasks = [InformaTask(test_task, 'every 5 mins')]
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        with patch.object(informa_app.rocketry.session, 'create_task') as mock_create:
            informa_app.enable_plugin(mock_plugin_module.__name__)

            mock_create.assert_called_once()
            call_kwargs = mock_create.call_args.kwargs
            assert call_kwargs['func'] == test_task
            assert call_kwargs['start_cond'] == 'every 5 mins'

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_enable_plugin_registers_api(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test enabling plugin registers API router'''
        from fastapi import APIRouter
        from informa.lib.plugin import InformaPlugin

        router = APIRouter(prefix='/test')
        plugin = InformaPlugin(mock_plugin_module)
        plugin.api = router
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        with patch.object(informa_app.fastapi, 'include_router') as mock_include:
            informa_app.enable_plugin(mock_plugin_module.__name__)

            mock_include.assert_called()

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    @patch('informa.main.save_app_config')
    @patch('informa.main.load_app_config')
    def test_enable_plugin_persist(self, mock_load, mock_save, mock_post_init, informa_app, mock_plugin_module):
        '''Test enabling plugin with persist flag'''
        from informa.lib.config import AppConfig
        from informa.lib.plugin import InformaPlugin

        config = AppConfig(disabled_plugins={'informa.plugins.test_plugin'})
        mock_load.return_value = config

        plugin = InformaPlugin(mock_plugin_module)
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        informa_app.enable_plugin(mock_plugin_module.__name__, persist=True)

        mock_load.assert_called_once()
        mock_save.assert_called_once()
        saved_config = mock_save.call_args[0][0]
        assert mock_plugin_module.__name__ not in saved_config.disabled_plugins


class TestDisablePlugin:
    '''Test plugin disabling functionality'''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_disable_plugin_success(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test successfully disabling a plugin'''
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mock_plugin_module)
        plugin.enabled = True
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        informa_app.disable_plugin(mock_plugin_module.__name__)

        assert plugin.enabled is False

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_disable_plugin_already_disabled(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test disabling already disabled plugin raises exception'''
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mock_plugin_module)
        plugin.enabled = False
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        with pytest.raises(PluginAlreadyDisabled):
            informa_app.disable_plugin(mock_plugin_module.__name__)

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_disable_plugin_removes_tasks(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test disabling plugin removes tasks from Rocketry'''
        from informa.lib.plugin import InformaPlugin, InformaTask

        def test_task(plugin):
            pass

        plugin = InformaPlugin(mock_plugin_module)
        plugin.tasks = [InformaTask(test_task, 'every 5 mins')]
        plugin.enabled = True
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        with patch.object(informa_app.rocketry.session, 'remove_task') as mock_remove:
            informa_app.disable_plugin(mock_plugin_module.__name__)

            mock_remove.assert_called_once()

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_disable_plugin_removes_api(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test disabling plugin attempts to remove API routes'''
        from fastapi import APIRouter
        from informa.lib.plugin import InformaPlugin

        router = APIRouter(prefix='/test')
        plugin = InformaPlugin(mock_plugin_module)
        plugin.api = router
        plugin.enabled = True
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        # Don't actually test route removal as FastAPI routes are complex
        # Just verify disable doesn't crash when plugin has API
        informa_app.disable_plugin(mock_plugin_module.__name__)

        # Plugin should be disabled
        assert plugin.enabled is False

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    @patch('informa.main.save_app_config')
    @patch('informa.main.load_app_config')
    def test_disable_plugin_persist(self, mock_load, mock_save, mock_post_init, informa_app, mock_plugin_module):
        '''Test disabling plugin with persist flag'''
        from informa.lib.config import AppConfig
        from informa.lib.plugin import InformaPlugin

        config = AppConfig(disabled_plugins=set())
        mock_load.return_value = config

        plugin = InformaPlugin(mock_plugin_module)
        plugin.enabled = True
        informa_app.plugins[mock_plugin_module.__name__] = plugin

        informa_app.disable_plugin(mock_plugin_module.__name__, persist=True)

        mock_load.assert_called_once()
        mock_save.assert_called_once()
        saved_config = mock_save.call_args[0][0]
        assert mock_plugin_module.__name__ in saved_config.disabled_plugins


class TestConfigureCli:
    '''Test CLI configuration'''

    @patch('informa.lib.plugin.InformaPlugin.__post_init__', return_value=None)
    def test_configure_cli_adds_commands(self, mock_post_init, informa_app, mock_plugin_module):
        '''Test configure_cli adds plugin CLI commands'''
        import click
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mock_plugin_module)

        # Create a mock CLI group
        cli_group = click.Group(name='test_plugin')

        @cli_group.command('test-cmd')
        def test_command():
            pass

        mock_plugin_module.cli = cli_group

        with patch.object(plugin, 'cli', cli_group):
            with patch.object(plugin, 'wrap_cli', return_value=test_command):
                informa_app.plugins[mock_plugin_module.__name__] = plugin

                informa_cli = click.Group(name='informa')
                informa_app.configure_cli(informa_cli)

                # Plugin CLI should be added to main CLI
                assert 'test_plugin' in informa_cli.commands or len(informa_cli.commands) > 0
