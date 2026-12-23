import socket
import threading
from unittest.mock import Mock, patch

import pytest

from informa.lib.plugin import InformaPlugin
from informa.plugins import f1torrents


def make_rt():
    '''A fake RTorrent with one torrent whose only 02 substring sits inside the year 2025'''
    torrents = {
        'hash1': {
            'name': 'Formula.1.2025.Round.20',
            'files': [
                {'filename': 'Formula.1.2025.Round.20.01.Buildup.mp4'},
                {'filename': 'Formula.1.2025.Round.20.02.Race.Session.mp4'},
                {'filename': 'Formula.1.2025.Round.20.03.Analysis.mp4'},
            ],
        }
    }
    rt = Mock()
    rt.get_torrents.return_value = torrents
    rt.get_file_priority.return_value = 1
    return rt


class TestSessionPartPriority:
    '''The priority rule marks only .02. session parts, not the year

    Fails without the .02. rule: the substring 02 is inside 2025, so every file was marked high
    priority.
    '''

    def test_marks_only_the_session_part(self):
        marked = []
        rt = make_rt()
        rt.set_file_priority.side_effect = lambda h, i, p: marked.append(i)

        with patch('informa.plugins.f1torrents.RTorrent', return_value=rt):
            f1torrents.set_torrent_file_priorities(Mock())

        assert marked == [1]


class TestRunMissingConfig:
    '''run neither raises nor alarms when the plugin config file is missing

    Fails without the PluginRequiresConfigError guard: load_config raises inside the task.
    '''

    def test_run_returns_none_when_config_missing(self, tmp_path, monkeypatch):
        monkeypatch.setenv('GSUITE_OAUTH_CREDS', str(tmp_path / 'creds.json'))
        monkeypatch.setenv('CONFIG_DIR', str(tmp_path / 'config'))
        (tmp_path / 'config').mkdir()

        plugin = InformaPlugin(f1torrents)
        with patch('informa.plugins.f1torrents.Credentials.from_service_account_file', return_value=Mock()):
            with patch('informa.plugins.f1torrents.GoogleCalendar'):
                assert f1torrents.run(plugin) is None


class TestAddTorrentsWaitsOnExecutionLock:
    '''f1torrents.add_torrents waits on the blocking execution_lock rather than refusing

    Fails without the blocking-wait contract: a scheduled task whose state write may
    wait for an in-flight run either raced it or skipped its write.

    The negative wait is a bounded poll (not a sleep-based race): it asserts the worker
    has not entered load_state while the owner still holds the lock.
    '''

    def test_add_torrents_waits_then_completes_after_owner_releases(self, tmp_path, monkeypatch):
        monkeypatch.setenv('STATE_DIR', str(tmp_path))
        plugin = InformaPlugin(f1torrents)
        plugin.write_state(f1torrents.State(races={
            'k': f1torrents.Download(key='k', title='Round 20', magnet='magnet:?xt=urn:btih:x&dn=Round.20'),
        }))

        owner_started = threading.Event()
        owner_may_release = threading.Event()
        worker_entered = threading.Event()
        order: list[str] = []

        def owner():
            with plugin.execution_lock:
                owner_started.set()
                owner_may_release.wait(5)
            order.append('owner_released')

        owner_thread = threading.Thread(target=owner)
        owner_thread.start()
        assert owner_started.wait(5)

        rt = Mock()
        real_load_state = plugin.load_state

        def load_state_side_effect():
            order.append('load_state')
            worker_entered.set()
            return real_load_state()

        rt.add_magnet.side_effect = lambda magnet: order.append('add_magnet')

        with patch('informa.plugins.f1torrents.RTorrent', return_value=rt):
            with patch('informa.plugins.f1torrents.mailgun.send'):
                with patch.object(plugin, 'load_state', side_effect=load_state_side_effect):
                    worker = threading.Thread(target=f1torrents.add_torrents, args=(plugin,))
                    worker.start()

                    # While the owner holds the lock, the worker must still be waiting
                    assert not worker_entered.wait(0.2), 'add_torrents ran while the lock was held'

                    owner_may_release.set()
                    owner_thread.join(5)
                    assert worker_entered.wait(5)
                    worker.join(5)

        assert not worker.is_alive()
        assert order == ['owner_released', 'load_state', 'add_magnet']
        assert plugin.load_state().races['k'].added_to_rtorrent is True


class TestScgiTimeout:
    '''The SCGI transport bounds its socket waits

    Fails without the socket timeout: a silent connection hangs the transport forever.
    '''

    def test_unresponsive_server_raises_timeout(self, monkeypatch):
        monkeypatch.setattr(f1torrents, 'SCGI_TIMEOUT_S', 0.1)
        server = socket.socket()
        server.bind(('127.0.0.1', 0))
        server.listen(1)

        outcome = {}

        def run():
            try:
                f1torrents.SCGITransport().single_request(f'127.0.0.1:{server.getsockname()[1]}', '/', b'')
                outcome['exc'] = None
            except Exception as e:  # noqa: BLE001
                outcome['exc'] = e

        thread = threading.Thread(target=run)
        thread.start()
        thread.join(2)

        server.close()
        assert not thread.is_alive(), 'the SCGI transport hung on a silent connection'
        assert isinstance(outcome['exc'], socket.timeout)
