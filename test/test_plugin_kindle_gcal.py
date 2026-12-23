import asyncio
import pytest
import threading
from unittest.mock import Mock, patch

from informa.lib.utils import run_coro_blocking
from informa.plugins import kindle_gcal


class TestCaptureUrl:
    '''The capture URL is built from INFORMA_URL, defaulting to localhost:3000

    Fails without the URL contract: the URL is hardcoded to localhost:3000.
    '''

    def test_uses_env(self, monkeypatch):
        monkeypatch.setenv('INFORMA_URL', 'https://informa.example:8443')

        assert kindle_gcal.capture_url() == 'https://informa.example:8443/kindle-gcal/html'

    def test_default(self, monkeypatch):
        monkeypatch.delenv('INFORMA_URL', raising=False)

        assert kindle_gcal.capture_url() == 'http://localhost:3000/kindle-gcal/html'


class TestCaptureUsesUrl:
    '''capture() loads the URL built from INFORMA_URL, not a hardcoded localhost:3000

    Fails without the capture_url use: restoring a hardcoded page.goto left the helper tests green.
    '''

    def test_goto_receives_env_derived_url(self, tmp_path, monkeypatch):
        import types

        monkeypatch.setenv('INFORMA_URL', 'https://informa.example:8443')
        gotos = []

        class FakePage:
            async def goto(self, url):
                gotos.append(url)

            async def set_viewport_size(self, size):
                pass

            async def screenshot(self, path):
                pass

        async def close():
            pass

        class FakeCM:
            async def __aenter__(self):
                async def launch():
                    async def new_page():
                        return FakePage()

                    return types.SimpleNamespace(new_page=new_page, close=close)

                return types.SimpleNamespace(chromium=types.SimpleNamespace(launch=launch))

            async def __aexit__(self, *args):
                pass

        with patch('informa.plugins.kindle_gcal.async_playwright', return_value=FakeCM()):
            with patch('informa.plugins.kindle_gcal.Image.open', return_value=Mock()):
                with patch.object(kindle_gcal, 'get_tmpdir', return_value=str(tmp_path)):
                    import asyncio

                    asyncio.run(kindle_gcal.capture())

        assert gotos == ['https://informa.example:8443/kindle-gcal/html']


class TestMainCapture:
    '''kindle_gcal.main runs capture to completion before returning

    Fails without the InformaPlugin.main contract for kindle_gcal: the screenshot is scheduled
    with asyncio.ensure_future outside a running loop and never awaited, so main returns before
    the image exists.
    '''

    def test_main_awaits_capture(self, tmp_path):
        done = threading.Event()

        async def fake_capture():
            done.set()

        events = [kindle_gcal.Event(start=None, end=None, location=None, title='t')]

        with patch.object(kindle_gcal, 'capture', fake_capture):
            with patch.object(kindle_gcal, 'fetch_calendar', return_value=events):
                with patch.object(kindle_gcal, 'get_tmpdir', return_value=str(tmp_path)):
                    ret = kindle_gcal.main(None, kindle_gcal.Config(gcal_id='x'))

        assert ret == 1
        assert done.is_set(), 'main returned before capture completed'


class TestMainCaptureInsideRunningLoop:
    '''kindle_gcal.main completes capture even when its thread already has a running event loop

    Rocketry's thread execution runs main on a worker thread via asyncio.run(self._run_as_async(...)),
    so asyncio.run called directly from main raised RuntimeError on every scheduled run
    (see docs/decisions/0013). Fails without run_coro_blocking: asyncio.run cannot be called from
    a running event loop.
    '''

    def test_main_completes_capture_inside_running_loop(self, tmp_path):
        done = threading.Event()

        async def fake_capture():
            done.set()

        async def scenario():
            # Runs on the asyncio.run loop, like Rocketry's _run_as_async
            return kindle_gcal.main(None, kindle_gcal.Config(gcal_id='x'))

        events = [kindle_gcal.Event(start=None, end=None, location=None, title='t')]

        with patch.object(kindle_gcal, 'capture', fake_capture):
            with patch.object(kindle_gcal, 'fetch_calendar', return_value=events):
                with patch.object(kindle_gcal, 'get_tmpdir', return_value=str(tmp_path)):
                    ret = asyncio.run(scenario())

        assert ret == 1
        assert done.is_set(), 'main returned before capture completed'


class TestRunCoroBlocking:
    '''run_coro_blocking runs a coroutine to completion from either ambient loop context

    Fails without the fresh-thread helper: asyncio.run raises RuntimeError when the calling
    thread already has a running event loop, as Rocketry's thread execution leaves behind
    (see docs/decisions/0013).
    '''

    def test_returns_value_with_no_running_loop(self):
        async def coro():
            return 42

        assert run_coro_blocking(coro()) == 42

    def test_reraises_coroutine_exception_with_no_running_loop(self):
        async def coro():
            raise ValueError('boom')

        with pytest.raises(ValueError, match='boom'):
            run_coro_blocking(coro())

    def test_returns_value_inside_running_loop(self):
        results = []

        async def scenario():
            # Runs on the asyncio.run loop, like Rocketry's _run_as_async
            async def coro():
                return 'ok'

            results.append(run_coro_blocking(coro()))

        asyncio.run(scenario())

        assert results == ['ok']

    def test_reraises_coroutine_exception_inside_running_loop(self):
        async def scenario():
            async def coro():
                raise KeyError('missing')

            with pytest.raises(KeyError, match='missing'):
                run_coro_blocking(coro())

        asyncio.run(scenario())
