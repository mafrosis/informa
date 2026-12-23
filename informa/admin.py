from fastapi import APIRouter, HTTPException

from informa import app
from informa.exceptions import AppError, PluginAlreadyDisabled, PluginAlreadyEnabled

router = APIRouter(prefix='/admin')


@router.get('/plugins')
def plugin_list():
    '''
    List all registered plugins

    Returns:
        List of dicts describing each plugin and its tasks; a plugin whose state cannot be
        read carries an error and an error_kind of 'state'
    '''
    data = []

    for plugin_name, error in sorted(app.load_errors.items()):
        data.append({
            'name': plugin_name,
            'last_run': None,
            'last_count': None,
            'last_error': None,
            'last_error_at': None,
            'enabled': False,
            'tasks': [],
            'error': error,
            'error_kind': 'load',
        })

    for plugin_name, plugin in sorted(app.plugins.items()):
        try:
            plugin.refresh_metadata()
        except AppError as e:
            data.append({
                'name': plugin_name,
                'last_run': None,
                'last_count': None,
                'last_error': None,
                'last_error_at': None,
                'enabled': plugin.enabled,
                'tasks': [],
                'error': str(e),
                'error_kind': 'state',
            })
            continue

        tasks = [
            f'{task.func.__name__}, {task.condition}'
            if isinstance(task.condition, str)
            else f'{task.func.__name__}, <condition>'
            for task in plugin.tasks
        ]

        data.append({
            'name': plugin_name,
            'last_run': plugin.last_run,
            'last_count': plugin.last_count,
            'last_error': plugin.last_error,
            'last_error_at': plugin.last_error_at,
            'enabled': plugin.enabled,
            'tasks': tasks,
        })

    return data


@router.post('/plugins/{plugin_name}')
def plugin_enable(plugin_name: str, persist: bool = False):
    '''
    Enable a plugin

    Raises:
        HTTPException: If the plugin is already enabled, or is not known to the server
    '''
    try:
        app.enable_plugin(plugin_name, persist)
    except PluginAlreadyEnabled as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f'Unknown plugin: {plugin_name}') from e


@router.delete('/plugins/{plugin_name}')
def plugin_disable(plugin_name: str, persist: bool = False):
    '''
    Disable a plugin

    Raises:
        HTTPException: If the plugin is already disabled, or is not known to the server
    '''
    try:
        app.disable_plugin(plugin_name, persist)
    except PluginAlreadyDisabled as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f'Unknown plugin: {plugin_name}') from e
