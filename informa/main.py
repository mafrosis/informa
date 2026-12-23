import asyncio
import datetime
import importlib
import inspect
import logging
import pathlib
from collections.abc import Awaitable
from typing import TYPE_CHECKING, Any, Callable, cast
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from types import FrameType, ModuleType

import click
import dataclasses_json
import uvicorn
from fastapi import APIRouter, FastAPI, Request, Response
from rocketry import Rocketry

from informa import __version__
from informa.exceptions import PluginAlreadyDisabled, PluginAlreadyEnabled
from informa.lib.config import AppConfig, load_app_config, save_app_config
from informa.lib.plugin import F, InformaPlugin, InformaTask
from informa.lib.utils import raise_alarm

logger = logging.getLogger('informa')

# Uvicorn's default logging config, with timestamps added to every line
LOG_CONFIG: dict[str, Any] = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'default': {
            '()': 'uvicorn.logging.DefaultFormatter',
            'fmt': '%(asctime)s.%(msecs)03d %(levelprefix)s %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S',
            'use_colors': None,
        },
        'access': {
            '()': 'uvicorn.logging.AccessFormatter',
            'fmt': '%(asctime)s.%(msecs)03d %(levelprefix)s %(client_addr)s - "%(request_line)s" %(status_code)s',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },
    'handlers': {
        'default': {
            'formatter': 'default',
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stderr',
        },
        'access': {
            'formatter': 'access',
            'class': 'logging.StreamHandler',
            'stream': 'ext://sys.stdout',
        },
    },
    'loggers': {
        'uvicorn': {'handlers': ['default'], 'level': 'INFO', 'propagate': False},
        'uvicorn.error': {'level': 'INFO'},
        'uvicorn.access': {'handlers': ['access'], 'level': 'INFO', 'propagate': False},
    },
}


# Setup dataclasses_json to serialise date & datetime as ISO8601
dataclasses_json.cfg.global_config.encoders[datetime.date] = datetime.date.isoformat
dataclasses_json.cfg.global_config.decoders[datetime.date] = datetime.date.fromisoformat
dataclasses_json.cfg.global_config.encoders[datetime.datetime] = datetime.datetime.isoformat
dataclasses_json.cfg.global_config.decoders[datetime.datetime] = datetime.datetime.fromisoformat


class Informa:
    plugins: dict[str, InformaPlugin]
    rocketry: Rocketry
    fastapi: FastAPI
    config: AppConfig
    load_errors: dict[str, str]

    def __init__(self):
        self.plugins = {}
        self.load_errors = {}
        self.rocketry = Rocketry(
            config={
                # Scheduled plugin work runs in worker threads so the API event loop stays
                # responsive; see docs/decisions/0013.
                'execution': 'thread',
                'timezone': ZoneInfo('Australia/Melbourne'),
                'cycle_sleep': 10,
            }
        )
        self.fastapi = FastAPI()
        self.config = load_app_config()

        # Set up global task failure handler
        self._setup_task_failure_handler()

        # Add root health check endpoint
        @self.fastapi.get('/')
        def health_check():
            return {'status': 'ok', 'version': __version__}

        @self.fastapi.get('/health')
        def health():
            return {'status': 'healthy'}

        @self.fastapi.middleware('http')
        async def log_request(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
            '''
            Log one line per request with the details that identify API clients

            Returns:
                The response passed through the rest of the middleware chain
            '''
            response = await call_next(request)
            logger.info(
                'HTTP %s %s %s client=%s host=%s ua=%s xff=%s',
                request.method,
                request.url.path,
                response.status_code,
                request.client.host if request.client else None,
                request.headers.get('host'),
                request.headers.get('user-agent'),
                request.headers.get('x-forwarded-for'),
            )
            return response

    def init(self, plugin_path: pathlib.Path | None = None):
        '''
        Import every plugin module so decorators can register tasks and API routers.

        Args:
            plugin_path: Directory to import from; defaults to this package's plugins directory
        '''
        if plugin_path is None:
            frame = cast('FrameType', inspect.currentframe())
            plugin_path = pathlib.Path(inspect.getfile(frame)).parent / 'plugins'

        for plug in plugin_path.glob('*.py'):
            # Convert dashes into underscores for python imports
            module_name = plug.stem.replace('-', '_')
            full_name = f'informa.plugins.{module_name}'

            try:
                # Dynamic import
                importlib.import_module(full_name)

            except Exception as e:  # noqa: BLE001
                # A failed import must not prevent the remaining plugins from loading; roll back
                # any partial registration its decorators managed before the failure
                logger.error('Plugin "%s" not loaded: %s', plug.name, e)
                self.plugins.pop(full_name, None)
                self.load_errors[full_name] = f'{e.__class__.__name__}: {e}'

    def configure_cli(self, informa_cli: click.core.Group):
        for plugin in self.plugins.values():
            if plugin.cli is None:
                logger.debug('No CLI defined on plugin %s', plugin.name)
                continue

            # Drop commands whose callback does not take the plugin object first; they would only
            # fail at invocation
            for name, cmd in list(plugin.cli.commands.items()):
                first = next(iter(inspect.signature(cmd.callback).parameters), None)
                if first != 'plugin':
                    logger.error('Dropping CLI command %s.%s: first parameter must be InformaPlugin', plugin.name, name)
                    del plugin.cli.commands[name]

            # CLI commands are marshalled to a remote Informa server via HTTP.
            # Wrap each remaining CLI command with the HTTP dispatcher.
            for name, cmd in plugin.cli.commands.items():
                # Track the underlying function for calling during the HTTP handler
                plugin.cli.commands[name].inner_callback = cmd.callback

                # Wrap each CLI command with HTTP request dispatcher
                plugin.cli.commands[name] = plugin.wrap_cli(cmd)

            # Setup plugin CLI subcommand
            cli_name = plugin.cli.name
            if '-' in cli_name:
                plugin.cli.aliases = [cli_name.replace('-', '_')]

            informa_cli.add_command(plugin.cli)

            # Common commands only make sense for plugins that implement main
            plugin.module.cli.context_settings = {'obj': plugin}
            if getattr(plugin.module, 'main', None) is not None:
                plugin.module.cli.add_command(plugin.command_last_run)
                plugin.module.cli.add_command(plugin.command_run_now)

                # Redirect core plugin commands via HTTP callback also
                plugin.cli.commands['last-run'].inner_callback = InformaPlugin.last_run_impl
                plugin.cli.commands['last-run'] = plugin.wrap_cli(plugin.command_last_run)
                plugin.cli.commands['run'].inner_callback = InformaPlugin.run_now_impl
                plugin.cli.commands['run'] = plugin.wrap_cli(plugin.command_run_now)

    def _setup_task_failure_handler(self):
        '''
        Configure Rocketry to call our error handler when tasks fail.
        This wraps task registration to add error handling.
        '''
        # Store original create_task method
        original_create_task = self.rocketry.session.create_task

        def wrapped_create_task(*args, **kwargs):
            # Get the original function
            original_func = kwargs.get('func')
            if not original_func:
                # fallback to positional arg
                original_func = args[0] if args else None

            if original_func:
                # Wrap the function with error handling
                def error_handled_func(*func_args, **func_kwargs):
                    try:
                        return original_func(*func_args, **func_kwargs)
                    except Exception as e:
                        # Get task name from kwargs or construct it
                        task_name = kwargs.get('name', f'{original_func.__module__}.{original_func.__name__}')
                        self._handle_task_failure(task_name, e)
                        raise  # Re-raise so Rocketry knows the task failed

                # Replace the func with our wrapped version
                if 'func' in kwargs:
                    kwargs['func'] = error_handled_func
                elif args:
                    args = (error_handled_func, *args[1:])

            # Call original create_task
            return original_create_task(*args, **kwargs)

        # Replace create_task with our wrapped version
        self.rocketry.session.create_task = wrapped_create_task

    @staticmethod
    def _handle_task_failure(task_name: str, exception: Exception):
        '''
        Handle Rocketry task failures by logging and sending alerts

        Args:
            task_name: Name of the task that failed
            exception: The exception that was raised
        '''
        error_msg = f'Task {task_name} failed: {exception.__class__.__name__}: {exception}'

        # Log the error
        logger.error(error_msg)

        # Send alarm email with full traceback
        try:
            raise_alarm(logger, f'Rocketry task failure: {task_name}', exception)
        except Exception as e:  # noqa: BLE001
            # Don't let alarm failures crash the handler
            logger.error('Failed to send alarm for task failure: %s', e)

    def task(self, condition: str) -> Callable[[F], F]:
        '''
        Decorator to register a plugin function as a task. This method will instantiate an
        InformaPlugin if one doesn't yet exist for the plugin.

        Args:
            condition:  The condition string for the task (eg. `every 5 mins`)

        Returns:
            A decorator which registers the function as a task on the plugin
        '''

        def decorator(func: F) -> F:
            try:
                plugin = self.plugins[func.__module__]
            except KeyError:
                # Instantiate an InformaPlugin
                plugin = InformaPlugin(cast('ModuleType', inspect.getmodule(func)))
                self.plugins[func.__module__] = plugin

            plugin.tasks.append(InformaTask(func, condition))
            return func

        return decorator

    def api(self, router: APIRouter) -> Callable[[F], F]:
        '''
        Decorator to register a plugin function as a task. This method will instantiate an
        InformaPlugin if one doesn't yet exist for the plugin.

        Args:
            path:  The fastapi.APIRouter object used for this API

        Returns:
            A decorator which attaches the API router to the plugin
        '''

        def decorator(func: F) -> F:
            try:
                plugin = self.plugins[func.__module__]
            except KeyError:
                # Instantiate an InformaPlugin
                plugin = InformaPlugin(cast('ModuleType', inspect.getmodule(func)))
                self.plugins[func.__module__] = plugin

            plugin.api = router
            return func

        return decorator

    def enable_plugin(self, plugin_name: str, persist: bool = False):
        '''
        Enable plugin by adding its tasks and API router

        Raises:
            PluginAlreadyEnabled: If the plugin is already enabled
        '''
        plugin = self.plugins[plugin_name]
        if plugin.enabled is True:
            raise PluginAlreadyEnabled(plugin_name)
        plugin.enabled = True

        # Register Rocketry tasks
        for task in plugin.tasks:
            task_name = f'{plugin_name}.{task.func.__name__}'

            self.rocketry.session.create_task(
                func=task.func,
                start_cond=task.condition,
                name=task_name,
                parameters={'plugin': plugin},
            )
            logger.info('Started task %s', task_name)

        if plugin.api:
            # Register FastAPI routers, tracking exactly the routes this enablement added
            before = len(self.fastapi.routes)
            self.fastapi.include_router(plugin.api)
            plugin.api_routes = list(self.fastapi.routes[before:])
            logger.info('Added FastAPI router %s from %s', plugin.api.prefix, plugin_name)

        if persist:
            # Persist plugin enabled state to disk for next restart
            config = load_app_config()
            if plugin_name in config.disabled_plugins:
                config.disabled_plugins.remove(plugin_name)
                save_app_config(config)

    def register_cli_routes(self):
        '''
        Register `/cli/<plugin>/<command>` routes for every loaded plugin, enabled or not.

        Keeping this separate from enablement lets state-inspection commands work on a disabled
        plugin, and means enable/disable never duplicate or remove CLI routes.
        '''
        for plugin_name, plugin in self.plugins.items():
            if plugin.cli is None:
                logger.debug('No CLI defined on plugin %s', plugin_name)
                continue

            plugin_cli_router = APIRouter(prefix=f'/cli/{plugin_name}')
            for name, cmd in plugin.cli.commands.items():
                plugin_cli_router.add_api_route(
                    f'/{name}', plugin.cli_handler(cmd), methods=['POST'], response_model=None
                )
            self.fastapi.include_router(plugin_cli_router)
            logger.info('Added CLI routes for %s', plugin_name)

    def disable_plugin(self, plugin_name: str, persist: bool = False):
        '''
        Disable plugin by removing its tasks and API router

        Raises:
            PluginAlreadyDisabled: If the plugin is already disabled
        '''
        plugin = self.plugins[plugin_name]
        if plugin.enabled is False:
            raise PluginAlreadyDisabled(plugin_name)
        plugin.enabled = False

        # Remove tasks from rocketry scheduler
        for task in plugin.tasks:
            try:
                task_name = f'{plugin_name}.{task.func.__name__}'
                self.rocketry.session.remove_task(task_name)
                logger.info('Removed task %s', task_name)
            except KeyError:
                pass

        if plugin.api:
            # Remove exactly the routes enablement added, by identity
            for route in plugin.api_routes:
                try:
                    self.fastapi.routes.remove(route)
                    logger.info('Removed route %s from %s', getattr(route, 'path', ''), plugin_name)
                except ValueError:
                    pass
            plugin.api_routes = []

        if persist:
            # Persist plugin disabled state to disk for next restart
            config = load_app_config()
            if plugin_name not in config.disabled_plugins:
                config.disabled_plugins.add(plugin_name)
                save_app_config(config)


app = Informa()


class Server(uvicorn.Server):
    '''
    Customized uvicorn.Server. Rocketry needs to shutdown when Uvicorn shuts down.
    '''

    def handle_exit(self, sig: int, frame) -> None:
        app.rocketry.session.shut_down()
        return super().handle_exit(sig, frame)


async def start(host: str, port: int, only_run_plugins: list[str] | None = None):
    'Run Rocketry and FastAPI'
    logger.info('Starting Informa server on %s:%s', host, port)
    logger.info('FastAPI app has %d routes registered', len(app.fastapi.routes))

    server = Server(
        config=uvicorn.Config(
            app.fastapi,
            loop='asyncio',
            host=host,
            port=port,
            proxy_headers=True,
            forwarded_allow_ips='*',
            log_config=LOG_CONFIG,
            access_log=False,
        )
    )

    logger.info('Uvicorn server configured, enabling plugins...')

    for plugin_name, plugin in app.plugins.items():
        if only_run_plugins and plugin.name not in only_run_plugins:
            # Mark plugin as disabled in-memory; and do not enable
            plugin.enabled = False
            continue

        if plugin.name in app.config.disabled_plugins:
            # Plugin is disabled in config; do not enable
            logger.info('Plugin %s is disabled, not starting tasks or API', plugin.name)
            plugin.enabled = False
            continue

        # Activate plugin
        app.enable_plugin(plugin_name)

    # Register CLI routes for every loaded plugin, enabled or not
    app.register_cli_routes()

    # Include admin routes
    from informa.admin import router as admin_api  # noqa: PLC0415

    app.fastapi.include_router(admin_api)

    logger.info('All routes registered, starting servers...')
    logger.info('Total routes: %d', len(app.fastapi.routes))

    await asyncio.gather(
        server.serve(),
        app.rocketry.serve(),
    )
