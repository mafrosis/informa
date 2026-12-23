import contextlib
import datetime
import io
import logging
import sys
import threading
import traceback
from collections.abc import Iterator
from zoneinfo import ZoneInfo

from informa.lib import mailgun

# Reference counts active captures per logger name, with the level each logger had
# before its first capture widened it
_log_capture_lock = threading.Lock()
_log_capture_counts: dict[str, int] = {}
_log_saved_levels: dict[str, int] = {}


@contextlib.contextmanager
def capture_plugin_logs(name: str, level: int = logging.INFO) -> Iterator[io.StringIO]:
    '''
    Capture logs from a named logger, scoped to the capturing thread

    Only records emitted by the thread that opened the capture enter its buffer.
    Concurrent captures of one logger stay isolated; the first widens the logger's
    level and the last one restores the exact original level (including NOTSET),
    whether captures exit in either order or exceptionally.

    Args:
        name: Logger name to capture
        level: Level to set the logger and handler to

    Yields:
        StringIO capturing the log output
    '''
    log = logging.getLogger(name)
    stream = io.StringIO()
    ident = threading.get_ident()
    handler = logging.StreamHandler(stream)
    handler.setLevel(level)
    handler.addFilter(lambda record: record.thread == ident)
    log.addHandler(handler)

    with _log_capture_lock:
        count = _log_capture_counts.get(name, 0)
        if count == 0:
            _log_saved_levels[name] = log.level
        _log_capture_counts[name] = count + 1
        log.setLevel(level)
    try:
        yield stream
    finally:
        with _log_capture_lock:
            remaining = _log_capture_counts[name] - 1
            if remaining == 0:
                log.setLevel(_log_saved_levels.pop(name))
            _log_capture_counts[name] = remaining
        log.removeHandler(handler)


# --- Thread-scoped stdout capture -------------------------------------------------
# Locks guard only capture installation and teardown; writes never take a lock.

_stdout_lock = threading.Lock()
_stdout_active = 0
_stdout_base = None
_stdout_thread_state = threading.local()


class _ThreadRoutingStream(io.TextIOBase):
    '''
    Installed as sys.stdout while captures are active: writes from a capturing thread
    go to that thread's innermost buffer, every other thread delegates to the saved
    underlying stream
    '''

    def write(self, s: str) -> int:  # noqa: PLR6301 - stream-protocol method, reached via file.write
        buffers = getattr(_stdout_thread_state, 'buffers', None)
        if buffers:
            return buffers[-1].write(s)
        if _stdout_base is not None:
            return _stdout_base.write(s)
        return len(s)

    def flush(self):  # noqa: PLR6301 - stream-protocol method, reached via file.flush
        buffers = getattr(_stdout_thread_state, 'buffers', None)
        if buffers:
            buffers[-1].flush()
        elif _stdout_base is not None:
            _stdout_base.flush()


_ROUTING_STREAM = _ThreadRoutingStream()


@contextlib.contextmanager
def capture_cli_output() -> Iterator[io.StringIO]:
    '''
    Capture the calling thread's stdout into a buffer

    Concurrent captures each route only their own thread's writes; the underlying
    stream is restored when the last active capture exits, including on exceptional
    exit. The yielded buffer stays open and readable after the context exits, so an
    error handler can include partial output.

    Yields:
        StringIO capturing the calling thread's output
    '''
    global _stdout_active, _stdout_base  # noqa: PLW0603 - capture state is process-scoped by design

    buffers: list[io.StringIO] = getattr(_stdout_thread_state, 'buffers', None) or []
    _stdout_thread_state.buffers = buffers

    buf = io.StringIO()
    with _stdout_lock:
        if _stdout_active == 0:
            _stdout_base = sys.stdout
            sys.stdout = _ROUTING_STREAM
        _stdout_active += 1
        buffers.append(buf)
    try:
        yield buf
    finally:
        with _stdout_lock:
            if buf in buffers:
                buffers.remove(buf)
            _stdout_active -= 1
            if _stdout_active == 0 and _stdout_base is not None:
                sys.stdout = _stdout_base
                _stdout_base = None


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
