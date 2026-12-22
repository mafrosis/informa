import threading
from unittest.mock import patch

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
