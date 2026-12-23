import asyncio
import contextlib
import datetime
import io
import logging
import sys
import threading
import traceback
from collections.abc import Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

from informa.lib import mailgun

T = TypeVar('T')

# Active capture levels per logger name, with the level each logger had before its
# first capture; while captures overlap the logger sits at the most verbose of the
# active levels, so every capture's requested level stays effective until its own exit
_log_capture_lock = threading.Lock()
_log_capture_levels: dict[str, list[int]] = {}
_log_saved_levels: dict[str, int] = {}


@contextlib.contextmanager
def capture_plugin_logs(name: str, level: int = logging.INFO) -> Iterator[io.StringIO]:
    '''
    Capture logs from a named logger, scoped to the capturing thread

    Only records emitted by the thread that opened the capture enter its buffer.
    Concurrent captures of one logger stay isolated; while captures overlap the
    logger's level is the most verbose of the active captures' levels, so each stays
    effective until its own exit, and the last one restores the exact original level
    (including NOTSET), whether captures exit in either order or exceptionally.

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
        levels = _log_capture_levels.setdefault(name, [])
        if not levels:
            _log_saved_levels[name] = log.level
        levels.append(level)
        log.setLevel(min(levels))
    try:
        yield stream
    finally:
        with _log_capture_lock:
            levels = _log_capture_levels[name]
            levels.remove(level)
            if levels:
                log.setLevel(min(levels))
            else:
                log.setLevel(_log_saved_levels.pop(name))
                del _log_capture_levels[name]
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
        # _stdout_base stays referenced after the last capture exits, so a router
        # reference held across that exit keeps reaching the saved stream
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
    exit, and a router reference held across that exit keeps writing to it. The
    yielded buffer stays open and readable after the context exits, so an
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
                # restore sys.stdout but keep _stdout_base referenced: a router
                # reference retained across this exit still delegates writes to it
                sys.stdout = _stdout_base


def now_aest() -> datetime.datetime:
    '''
    Utility function to return now as TZ-aware datetime

    Returns:
        Current datetime in AEST
    '''
    return datetime.datetime.now(ZoneInfo('Australia/Melbourne'))


def run_coro_blocking(coro: Coroutine[Any, Any, T]) -> T:
    '''
    Run a coroutine to completion in a fresh thread, regardless of ambient event loop state

    Rocketry's thread execution runs synchronous task functions on a thread whose event loop is
    already running (see docs/decisions/0013), so asyncio.run cannot be called directly there.

    Args:
        coro: Coroutine to run to completion on a fresh event loop

    Returns:
        The coroutine's return value

    Raises:
        Exception: Whatever the coroutine raises, propagated unchanged
    '''  # noqa: DOC502 - exceptions from coro re-raise dynamically via Future.result
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, coro).result()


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
