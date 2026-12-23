import asyncio
import logging
import os

import arrow
import click
import requests
from fastapi import HTTPException

from informa import app
from informa.admin import plugin_disable, plugin_enable, plugin_list
from informa.lib import CliOpts, pretty
from informa.main import start as start_app

logger = logging.getLogger('informa')
sh = logging.StreamHandler()
logger.addHandler(sh)
sh.setFormatter(logging.Formatter('%(asctime)s.%(msecs)03d - %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
logger.setLevel(logging.INFO)
if os.environ.get('DEBUG'):
    logger.setLevel(logging.DEBUG)

DEFAULT_SERVER = 'https://informa.mafro.net/'


@click.group()
@click.option('--debug', is_flag=True, default=False)
@click.option('--server', help='Connect to an Informa at hostname', default=None, type=str)
@click.option('--timeout', help='Request timeout in seconds', default=15, type=int)
@click.option(
    '--local', is_flag=True, default=False, help='Run plugin and admin commands in this process, not against a server'
)
@click.pass_context
def cli(ctx, debug: bool, server: str | None, timeout: int, local: bool):
    # Set DEBUG logging based on ENV or --debug CLI flag
    if debug or os.environ.get('DEBUG'):
        logger.setLevel(logging.DEBUG)

    # Server resolution: --server, then INFORMA_SERVER, then the remote default
    server = server or os.environ.get('INFORMA_SERVER') or DEFAULT_SERVER

    ctx.obj = CliOpts(server, local=local, timeout=timeout)


def _tls_verify() -> str | bool:
    '''
    TLS verification setting for client requests

    Returns:
        The CA_CERT path when set, otherwise True to use the default trust store
    '''
    return os.environ.get('CA_CERT') or True


def _admin_detail(resp: requests.Response) -> str:
    '''
    Extract an error message from an admin API response body

    Returns:
        The response's detail field, or a status line when the body is not JSON
    '''
    try:
        body = resp.json()
    except ValueError:
        return f'{resp.status_code} {resp.reason}'
    return body.get('detail') or f'{resp.status_code} {resp.reason}'


@cli.group('plugin')
@click.pass_obj
def plugin_(opts: CliOpts):
    'Invoke a plugin\'s CLI'

    for plugin in app.plugins.values():
        # Ensure the --server, --local and --timeout params are available within each InformaPlugin
        plugin.informa_hostname = opts.server
        plugin.local = opts.local
        plugin.request_timeout = opts.timeout

        # Set every plugin's CLI to accept their InformaPlugin object via context
        plugin.module.cli.context_settings = {'obj': plugin}


# Load all the plugins at import time, to populate the CLI
app.init()
app.configure_cli(plugin_)


@cli.command
@click.option('--host', help='Start Informa on host', default='127.0.0.1', type=str)
@click.option('--port', help='Start Informa on port', default=3000, type=int)
@click.option('--plugins', help='Start informa with a subset of plugins enabled (comma-separated)', default=None)
def start(host: str, port: int, plugins: str | None):
    'Start the async workers for each plugin, and the API server'
    plugin_names: list[str] | None = None
    if plugins:
        plugin_names = plugins.replace('-', '_').split(',')

        for i, pn in enumerate(plugin_names):
            if not pn.startswith('informa.plugins.'):
                plugin_name = f'informa.plugins.{pn}'
                plugin_names[i] = plugin_name

            if plugin_name not in app.plugins:
                logger.error('Plugin %s not found', plugin_name)
                return

    asyncio.run(start_app(host, port, plugin_names))


@cli.group('admin')
def admin_():
    'Plugin management commands'


def verify_plugin_or_raise(plugin_name: str):
    if not plugin_name.startswith('informa.plugins.'):
        plugin_name = f"informa.plugins.{plugin_name.replace('-', '_')}"
    else:
        plugin_name = plugin_name.replace('-', '_')

    if plugin_name not in app.plugins:
        raise click.ClickException(f'Invalid plugin: {plugin_name}')
    return plugin_name


@admin_.command
@click.argument('plugin_name')
@click.option('--persist', is_flag=True, default=False)
@click.pass_obj
def enable(opts: CliOpts, plugin_name: str, persist: bool):
    '''
    Enable a plugin

    Raises:
        ClickException: If the plugin is invalid, or the request fails
    '''
    plugin_name = verify_plugin_or_raise(plugin_name)

    if opts.local:
        try:
            plugin_enable(plugin_name, persist)
            print(f'Plugin {plugin_name} enabled')
        except HTTPException as e:
            raise click.ClickException(e.detail) from e
        return

    try:
        resp = requests.post(
            f'{opts.server}/admin/plugins/{plugin_name}',
            timeout=opts.timeout,
            params={'persist': persist},
            verify=_tls_verify(),
        )
        resp.raise_for_status()

        print(f'Plugin {plugin_name} enabled')

    except requests.exceptions.ConnectionError as e:
        raise click.ClickException('It appears that Informa is currently down') from e
    except requests.RequestException as e:
        raise click.ClickException(_admin_detail(resp)) from e


@admin_.command
@click.argument('plugin_name')
@click.option('--persist', is_flag=True, default=False)
@click.pass_obj
def disable(opts: CliOpts, plugin_name: str, persist: bool):
    '''
    Disable a plugin

    Raises:
        ClickException: If the plugin is invalid, or the request fails
    '''
    plugin_name = verify_plugin_or_raise(plugin_name)

    if opts.local:
        try:
            plugin_disable(plugin_name, persist)
            print(f'Plugin {plugin_name} disabled')
        except HTTPException as e:
            raise click.ClickException(e.detail) from e
        return

    try:
        resp = requests.delete(
            f'{opts.server}/admin/plugins/{plugin_name}',
            timeout=opts.timeout,
            params={'persist': persist},
            verify=_tls_verify(),
        )
        resp.raise_for_status()

        print(f'Plugin {plugin_name} disabled')

    except requests.exceptions.ConnectionError as e:
        raise click.ClickException('It appears that Informa is currently down') from e
    except requests.RequestException as e:
        raise click.ClickException(_admin_detail(resp)) from e


@admin_.command('list')
@click.pass_obj
def list_plugins(opts: CliOpts):
    '''
    List configured plugins by fetching from API

    Raises:
        ClickException: If the plugins cannot be fetched from the API
    '''

    if opts.local:
        plugins = plugin_list()
    else:
        try:
            resp = requests.get(f'{opts.server}/admin/plugins', timeout=opts.timeout, verify=_tls_verify())
            resp.raise_for_status()
            plugins = resp.json()

        except requests.exceptions.ConnectionError as e:
            raise click.ClickException('It appears that Informa is currently down') from e
        except requests.RequestException as e:
            raise click.ClickException(_admin_detail(resp)) from e

    table_data = []
    for plugin in plugins:
        if plugin.get('error'):
            status = 'Load error' if plugin.get('error_kind') == 'load' else 'Invalid state'
            table_data.append((plugin['name'], 'n/a', 'n/a', status, plugin['error']))
        else:
            status = 'Enabled' if plugin['enabled'] else 'Disabled'
            if plugin.get('last_error'):
                status = f'{status} (last run failed)'
            table_data.append((
                plugin['name'],
                arrow.get(plugin['last_run']).humanize() if plugin['last_run'] else 'Never',
                plugin['last_count'] if plugin['last_count'] is not None else 'n/a',
                status,
                '\n'.join(plugin.get('tasks') or []),
            ))

    pretty.table(table_data, columns=['name', 'last_run', 'last_count', 'status', 'tasks'])
