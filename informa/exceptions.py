class AppError(Exception):
    def __init__(self, message: str = ''):
        self.message = message
        super().__init__(message)

    def __str__(self):
        if self.message:
            return f'{self.__doc__} ({self.message})'
        if self.__doc__ is not None:
            return str(self.__doc__)
        return self.__class__.__name__


class StateJsonDecodeError(AppError):
    'Unable to decode plugin state JSON'


class PluginError(AppError):
    def __init__(self, plugin_name):
        self.plugin_name = plugin_name

    def __str__(self):
        return self.__doc__.format(self.plugin_name)


class PluginAlreadyEnabled(PluginError):
    'Plugin {} already enabled'


class PluginAlreadyDisabled(PluginError):
    'Plugin {} already disabled'


class PluginDisabled(AppError):
    'Plugin is disabled'

    def __init__(self, plugin_name: str):
        self.plugin_name = plugin_name
        super().__init__(f'{plugin_name} is disabled; enable it with: informa admin enable {plugin_name}')

    def __str__(self):
        return self.message


class PluginAlreadyRunning(AppError):
    'Plugin is already running'

    def __init__(self, plugin_name: str):
        self.plugin_name = plugin_name
        super().__init__(f'{plugin_name} is already running')

    def __str__(self):
        return self.message


class MailgunKeyMissing(AppError):
    'Environment var MAILGUN_KEY is missing. Are you running in DEBUG?'


class MailgunTemplateFail(AppError):
    'Mailgun template supplied without content'


class MailgunSendFailed(AppError):
    'Mailgun email send failed!'


class PluginRequiresConfigError(PluginError):
    'Plugin {} requires a config file to be used'
