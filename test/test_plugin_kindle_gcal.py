import threading
from unittest.mock import patch

from informa.plugins import kindle_gcal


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
