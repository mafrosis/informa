import logging

import pytest

from informa.lib.utils import capture_plugin_logs


class TestCapturePluginLogs:
    '''capture_plugin_logs removes the handler it added

    Fails without the shared helper contract: hsbc's inline helper added a handler per import and
    never removed it, so handlers accumulated across runs.
    '''

    def test_handler_count_unchanged_after_two_captures(self):
        log = logging.getLogger('transto')
        before = len(log.handlers)

        with capture_plugin_logs('transto'):
            pass
        with capture_plugin_logs('transto'):
            pass

        assert len(log.handlers) == before

    def test_handler_removed_when_wrapped_code_raises(self):
        log = logging.getLogger('transto')
        before = len(log.handlers)

        with pytest.raises(ValueError, match='boom'):
            with capture_plugin_logs('transto'):
                raise ValueError('boom')

        assert len(log.handlers) == before

    def test_captures_output(self):
        with capture_plugin_logs('transto') as stream:
            logging.getLogger('transto').info('hello from transto')

        assert 'hello from transto' in stream.getvalue()
