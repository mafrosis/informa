import logging
import threading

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


class TestCapturePluginLogsThreadScope:
    '''capture_plugin_logs records only the capturing thread's records and restores the level exactly

    Fails without the thread-scoped capture contract: concurrent captures of one logger
    recorded each other's records, and the logger was left at the capture level after
    every capture exited.
    '''

    def _run_two_captures(self, original_level: int, exit_order: tuple[str, str]):
        log = logging.getLogger('transto')
        log.setLevel(original_level)
        both_logged = threading.Barrier(2)
        logged = {'A': threading.Event(), 'B': threading.Event()}
        releases = {'A': threading.Event(), 'B': threading.Event()}
        outputs: dict[str, str] = {}

        def capture(marker):
            with capture_plugin_logs('transto', level=logging.DEBUG) as stream:
                both_logged.wait(5)
                log.info(f'{marker}-record')
                logged[marker].set()
                releases[marker].wait(5)
            outputs[marker] = stream.getvalue()

        threads = [threading.Thread(target=capture, args=(m,)) for m in ('A', 'B')]
        for t in threads:
            t.start()

        assert logged['A'].wait(5) and logged['B'].wait(5)
        for marker in exit_order:
            releases[marker].set()
        for t in threads:
            t.join(5)
            assert not t.is_alive()

        return outputs, log.level

    def test_each_capture_records_only_its_own_thread(self):
        outputs, _ = self._run_two_captures(logging.WARNING, ('A', 'B'))

        assert 'A-record' in outputs['A'] and 'B-record' not in outputs['A']
        assert 'B-record' in outputs['B'] and 'A-record' not in outputs['B']

    def test_restores_concrete_original_level_in_first_exit_order(self):
        _, final_level = self._run_two_captures(logging.WARNING, ('A', 'B'))

        assert final_level == logging.WARNING

    def test_restores_concrete_original_level_in_second_exit_order(self):
        _, final_level = self._run_two_captures(logging.WARNING, ('B', 'A'))

        assert final_level == logging.WARNING

    def test_restores_notset_original_level(self):
        _, final_level = self._run_two_captures(logging.NOTSET, ('A', 'B'))

        assert final_level == logging.NOTSET

    def test_level_restored_after_exceptional_exit(self):
        log = logging.getLogger('transto')
        log.setLevel(logging.WARNING)

        with pytest.raises(ValueError, match='boom'):
            with capture_plugin_logs('transto', level=logging.DEBUG):
                raise ValueError('boom')

        assert log.level == logging.WARNING

    def test_overlapping_capture_records_while_sibling_raises(self):
        '''The surviving capture still records its thread's output when the sibling exits on error'''
        log = logging.getLogger('transto')
        log.setLevel(logging.WARNING)
        both_started = threading.Barrier(2)
        outputs: dict[str, str] = {}

        def raiser():
            with capture_plugin_logs('transto', level=logging.DEBUG):
                both_started.wait(5)
                log.info('raiser-record')
                raise ValueError('boom')

        def survivor():
            with capture_plugin_logs('transto', level=logging.DEBUG) as stream:
                both_started.wait(5)
                log.info('survivor-record')
            outputs['survivor'] = stream.getvalue()

        threads = [threading.Thread(target=raiser), threading.Thread(target=survivor)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(5)

        assert 'survivor-record' in outputs['survivor']
        assert 'raiser-record' not in outputs['survivor']
        assert log.level == logging.WARNING
