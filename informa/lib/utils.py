import contextlib
import datetime
import io
import logging
import traceback
from collections.abc import Iterator
from zoneinfo import ZoneInfo

from informa.lib import mailgun


@contextlib.contextmanager
def capture_plugin_logs(name: str, level: int = logging.INFO) -> Iterator[io.StringIO]:
    '''
    Capture logs from a named logger, removing the handler when the context exits

    Args:
        name: Logger name to capture
        level: Level to set the logger and handler to

    Yields:
        StringIO capturing the log output
    '''
    log = logging.getLogger(name)
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setLevel(level)
    log.addHandler(handler)
    log.setLevel(level)
    try:
        yield stream
    finally:
        log.removeHandler(handler)


def now_aest() -> datetime.datetime:
    '''
    Utility function to return now as TZ-aware datetime

    Returns:
        Current datetime in AEST
    '''
    return datetime.datetime.now(ZoneInfo('Australia/Melbourne'))


def raise_alarm(logger: logging.Logger | logging.LoggerAdapter, msg: str, ex: Exception | None = None):
    'Log an error and send an email'
    if ex and logger.getEffectiveLevel() == logging.DEBUG:
        # Equivalent to logger.exception(), with exc_info attached for the traceback
        logger.error(ex, exc_info=ex)
    else:
        logger.error(msg)

    # Send the traceback in the email body
    tb = None
    if ex:
        tb = '\n'.join(traceback.format_list(traceback.extract_tb(ex.__traceback__)))

    # Format message using PluginAdapter if available, otherwise use raw message
    if hasattr(logger, 'process'):
        fmtd_msg, _ = logger.process(msg, {})
    else:
        fmtd_msg = msg

    mailgun.send(logger, f'ERROR {fmtd_msg}', content=f'<pre>{tb}<br>{ex!s}</pre>')
