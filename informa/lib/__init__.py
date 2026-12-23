import abc
import datetime
import inspect
import logging
from dataclasses import dataclass

from dataclasses_json import DataClassJsonMixin


@dataclass
class CliOpts:
    server: str
    plugin: str | None = None
    local: bool = False
    timeout: int = 15


class ConfigBase(DataClassJsonMixin, abc.ABC):
    'Base class from which plugin Config classes must inherit'


@dataclass
class StateBase(DataClassJsonMixin):
    'Base class from which plugin State classes must inherit'

    last_run: datetime.datetime | None = None
    last_count: int | None = None
    last_error: str | None = None
    last_error_at: datetime.datetime | None = None


class PluginAdapter(logging.LoggerAdapter):
    "Logging wrapper which prepends a plugin's name before each log entry"

    plugin_name: str

    def __init__(self, logger_, plugin_name: str | None = None):
        if plugin_name is None:
            # Automatically determine plugin name from calling class
            module = inspect.getmodule(inspect.stack()[1][0])
            plugin_name = 'unknown' if module is None else module.__name__.split('.')[-1]

        self.plugin_name = plugin_name.upper()
        super().__init__(logger_, None)

    def process(self, msg, kwargs=None):
        return f'[{self.plugin_name}] {msg}', kwargs
