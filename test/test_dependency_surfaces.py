'''
Focused real-dependency surface tests for the Python 3.13 dependency bumps.

These tests drive the real Feedparser, paho-mqtt and slskd_api packages, mocking only
the network transport: Feedparser parses real RSS text, paho talks to a loopback fake
broker over a real socket, and slskd_api builds its real URLs and bodies against a
mocked HTTP adapter. They pin the API contracts the bumped packages must keep for
informa.plugins.f1torrents, informa.lib.plugin and informa.plugins.slsk.
'''

import json
import os
import socket
import threading
import time
from unittest.mock import patch

import feedparser
import paramiko
import paho.mqtt.client as mqtt
import pytest
import requests
from paho.mqtt import publish as mqtt_publish
from paho.mqtt.enums import CallbackAPIVersion
from slskd_api import SlskdClient

# Real RSS 2.0 text of the shape f1torrents.check_torrentgalaxy parses from torrentgalaxy
RSS_TEXT = '''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>TorrentGalaxy</title>
    <item>
      <title>Formula.1.2025.SkyF1HD.1080p.Race</title>
      <link>magnet:?xt=urn:btih:abc123</link>
    </item>
    <item>
      <title>Formula.1.2025.SkyF1UHD.Teds.Race</title>
      <link>magnet:?xt=urn:btih:def456</link>
    </item>
  </channel>
</rss>'''


class TestFeedparserRealSurface:
    '''feedparser.parse reads real RSS text and exposes the attributes the f1torrents call site reads

    Fails without Feedparser's parse contract: entries, titles and link hrefs come back empty.
    '''

    def test_parses_real_rss_text(self):
        feed = feedparser.parse(RSS_TEXT)

        assert not feed.bozo
        assert [entry['title'] for entry in feed['entries']] == [
            'Formula.1.2025.SkyF1HD.1080p.Race',
            'Formula.1.2025.SkyF1UHD.Teds.Race',
        ]
        assert feed['entries'][0]['links'][0]['href'] == 'magnet:?xt=urn:btih:abc123'


class FakeMQTTBroker(threading.Thread):
    '''
    Minimal MQTT v3.1.1 broker on a loopback socket: answers CONNECT with CONNACK,
    PUBACKs QoS 1 publishes, records received PUBLISH topics and payloads.
    The real paho client code runs against it; only the external broker is faked.
    '''

    def __init__(self):
        super().__init__(daemon=True)
        self._server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server.bind(('127.0.0.1', 0))
        self._server.listen(5)
        self._server.settimeout(0.5)
        self.port = self._server.getsockname()[1]
        self.received: list[tuple[str, bytes]] = []
        self._running = True

    def run(self):
        while self._running:
            try:
                conn, _ = self._server.accept()
            except TimeoutError:
                continue
            except OSError:  # server socket closed during teardown
                return
            with conn:
                conn.settimeout(2)
                try:
                    self._serve(conn)
                except OSError:
                    pass

    def _serve(self, conn):
        while True:
            header = self._read_exact(conn, 2)
            if header is None:
                return
            packet_type = header[0] >> 4
            length, consumed = self._read_remaining_length(conn, header[1])
            body = self._read_exact(conn, length)
            if body is None:
                return

            if packet_type == 0x01:  # CONNECT -> CONNACK (session 0, accepted)
                conn.sendall(b'\x20\x02\x00\x00')
            elif packet_type == 0x03:  # PUBLISH -> record topic/payload, PUBACK if QoS 1
                self._handle_publish(conn, header[0], body)
            elif packet_type == 0x0E:  # DISCONNECT
                return
            elif packet_type == 0x0C:  # PINGREQ -> PINGRESP
                conn.sendall(b'\xd0\x00')

    def _handle_publish(self, conn, header, body):
        qos = (header >> 1) & 0x03
        topic_len = int.from_bytes(body[0:2], 'big')
        topic = body[2 : 2 + topic_len].decode()
        rest = body[2 + topic_len :]
        packet_id = None
        if qos > 0:
            packet_id = rest[:2]
            rest = rest[2:]
        self.received.append((topic, rest))
        if packet_id is not None:
            conn.sendall(b'\x40\x02' + packet_id)

    @staticmethod
    def _read_remaining_length(conn, first_byte):
        length = first_byte & 0x7F
        shift = 7
        consumed = 1
        byte = first_byte
        while byte & 0x80:
            nxt = conn.recv(1)
            if not nxt:
                return None, consumed
            byte = nxt[0]
            consumed += 1
            length |= (byte & 0x7F) << shift
            shift += 7
        return length, consumed

    @staticmethod
    def _read_exact(conn, count):
        data = b''
        while len(data) < count:
            chunk = conn.recv(count - len(data))
            if not chunk:
                return None
            data += chunk
        return data

    def stop(self):
        self._running = False
        with socket.create_connection(('127.0.0.1', self.port), timeout=1):
            pass
        self._server.close()
        self.join(timeout=2)

    def wait_for(self, count: int, timeout: float = 5.0):
        '''
        Block until the broker has recorded `count` publishes or `timeout` seconds pass

        Args:
            count: Number of recorded publishes to wait for
            timeout: Maximum seconds to wait
        '''
        deadline = time.monotonic() + timeout
        while len(self.received) < count and time.monotonic() < deadline:
            time.sleep(0.01)
        return len(self.received) >= count


@pytest.fixture
def fake_broker():
    broker = FakeMQTTBroker()
    broker.start()
    yield broker
    broker.stop()


class TestPahoRealSurface:
    '''Real paho client and publish helpers talk to a loopback fake broker

    Fails without paho's connect/publish contract: connect errors, publishes are not
    delivered or wait_for_publish times out without is_published().
    '''

    def test_client_connect_loop_and_publish_qos1(self, fake_broker):
        # Same client construction and publish sequence publish_plugin_run_to_mqtt performs
        client = mqtt.Client(CallbackAPIVersion.VERSION2)
        client.connect_timeout = 5
        assert client.connect('127.0.0.1', fake_broker.port) == mqtt.MQTT_ERR_SUCCESS

        client.loop_start()
        try:
            info = client.publish('informa/informa.plugins.test/last_run', '2026-12-23T10:00:00+11:00', retain=True, qos=1)
            info.wait_for_publish(timeout=5)
            assert info.is_published()
        finally:
            client.loop_stop()
            client.disconnect()

        assert fake_broker.wait_for(1)
        assert fake_broker.received == [('informa/informa.plugins.test/last_run', b'2026-12-23T10:00:00+11:00')]

    def test_publish_single_helper_with_retain(self, fake_broker):
        # Same helper call setup_mqtt performs, with retain=True
        mqtt_publish.single(
            'homeassistant/sensor/informa/test_last_run/config',
            json.dumps({'name': 'Informa test Last Run'}),
            hostname='127.0.0.1',
            port=fake_broker.port,
            retain=True,
        )

        assert fake_broker.wait_for(1)
        assert fake_broker.received == [
            ('homeassistant/sensor/informa/test_last_run/config', json.dumps({'name': 'Informa test Last Run'}).encode())
        ]


def http_response(status_code: int, payload: object) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(payload).encode()
    response.headers['Content-Type'] = 'application/json'
    return response


class TestSlskdRealSurface:
    '''Real SlskdClient users.browse and transfers.enqueue against a mocked HTTP transport

    Fails without slskd_api's URL construction and response handling: the wrong endpoint is
    hit, or the JSON body/enqueue result are not returned to the caller.
    '''

    def _captured_send(self, status_code: int, payload: object):
        'Mock only the HTTP adapter transport, keeping real session and URL building'
        calls = []

        def fake_send(self, request, **kwargs):
            calls.append(request)
            return http_response(status_code, payload)

        return patch('requests.adapters.HTTPAdapter.send', autospec=True, side_effect=fake_send), calls

    def test_users_browse(self):
        payload = {
            'username': 'someuser',
            'directories': [{'name': 'C:/music/Artist - Album', 'files': [{'filename': '01.mp3'}]}],
        }
        patcher, calls = self._captured_send(200, payload)

        with patcher as mock_send:
            client = SlskdClient('https://slsk.mafro.net', 'test-key')
            result = client.users.browse('someuser')

        mock_send.assert_called_once()
        assert calls[0].url == 'https://slsk.mafro.net/api/v0/users/someuser/browse'
        assert result == payload

    def test_transfers_enqueue(self):
        files = [{'filename': '01.mp3', 'size': 1, 'extension': '.mp3'}]
        patcher, calls = self._captured_send(200, {'success': True})

        with patcher as mock_send:
            client = SlskdClient('https://slsk.mafro.net', 'test-key')
            result = client.transfers.enqueue(username='someuser', files=files)

        mock_send.assert_called_once()
        assert calls[0].url == 'https://slsk.mafro.net/api/v0/transfers/downloads/someuser'
        assert json.loads(calls[0].body) == files
        assert result is True


class TestRichRealSurface:
    '''informa.lib.pretty renders through real rich Console/Table objects

    Fails without rich's Table/Console rendering contract: the title, column headers
    or cell values are missing from the rendered output.
    '''

    def _render(self, func, *args, **kwargs) -> str:
        import io
        from unittest.mock import patch as _patch

        from rich.console import Console

        buf = io.StringIO()

        def capture_console():
            return Console(file=buf, width=100)

        with _patch('informa.lib.pretty.Console', side_effect=capture_console):
            func(*args, **kwargs)
        return buf.getvalue()

    def test_table_renders_strings(self):
        from informa.lib import pretty

        output = self._render(pretty.table, ['Album One', 'Album Two'], columns=('album',), title='Completed')

        assert 'Completed' in output
        assert 'Album' in output  # column header
        assert 'Album One' in output
        assert 'Album Two' in output

    def test_table_renders_dicts(self):
        from informa.lib import pretty

        output = self._render(
            pretty.table,
            [{'name': 'race', 'round': '1'}, {'name': 'quali', 'round': '2'}],
            columns=('name', 'round'),
        )

        assert 'Name' in output and 'Round' in output  # headers via str.title()
        assert 'race' in output and 'quali' in output

    def test_table_renders_tuples(self):
        from informa.lib import pretty

        output = self._render(pretty.table, [('Title A', 1), ('Title B', 2)], columns=('title', 'number'))

        assert 'Title A' in output and 'Title B' in output
        assert '1' in output and '2' in output

    def test_dataframe_renders(self):
        import pandas as pd

        from informa.lib import pretty

        df = pd.DataFrame({'name': ['val1', 'val2'], 'count': [1, 2]})
        output = self._render(pretty.dataframe, df, title='Data')

        assert 'Data' in output
        assert 'val1' in output and 'val2' in output

    def test_dataframe_renders_date_column(self):
        import pandas as pd

        from informa.lib import pretty

        df = pd.DataFrame({'date': pd.to_datetime(['2026-01-15', '2026-02-20']), 'value': [3, 4]})
        output = self._render(pretty.dataframe, df)

        assert '15-01-2026' in output, 'date column not formatted through the real rendering path'
        assert '20-02-2026' in output


class _MegaSSHServer(paramiko.ServerInterface):
    'Real paramiko SSH server side, serving canned exec output over loopback TCP'

    def __init__(self, output: str):
        self.output = output
        self.command: str | None = None
        self.authenticated = False

    def get_allowed_auths(self, username) -> str:
        return 'publickey'

    def check_auth_publickey(self, username, key) -> int:
        self.authenticated = True
        return paramiko.AUTH_SUCCESSFUL

    def check_channel_request(self, kind, chanid) -> int:
        return paramiko.OPEN_SUCCEEDED

    def check_channel_exec_request(self, channel, command) -> bool:
        self.command = command
        channel.send(self.output)
        channel.send_exit_status(0)
        return True


class TestParamikoRealSurface:
    '''megadl.py SSH setup runs a real SSHClient against a real paramiko server over loopback TCP

    Fails without paramiko's handshake/auth/exec contract: the key exchange, public key
    auth or exec channel does not deliver the command and output.
    '''

    @pytest.fixture
    def ssh_server(self, tmp_path):
        'A real paramiko SSH server on loopback with a generated host key'
        host_key = paramiko.RSAKey.generate(2048)
        # megadlz output always carries an ERROR line; the parser needs it or StopIteration
        # short-circuits main() to 0
        server = _MegaSSHServer('Downloaded 2026-12-20.mega\nCount 3\nERROR: \n')

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(('127.0.0.1', 0))
        sock.listen(1)
        port = sock.getsockname()[1]

        ready = threading.Event()
        errors = []

        def serve():
            try:
                conn, _ = sock.accept()
                transport = paramiko.Transport(conn)
                transport.add_server_key(host_key)
                try:
                    transport.start_server(server=server)
                    # Wait for the exec channel to be served
                    for _ in range(50):
                        if server.command is not None:
                            break
                        time.sleep(0.1)
                    # Give the client time to read the output before the channel EOF
                    time.sleep(1.0)
                finally:
                    transport.close()
                    sock.close()
            except Exception as e:  # noqa: BLE001
                errors.append(e)
            finally:
                ready.set()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        yield server, port, ready, errors

    @pytest.fixture
    def client_key(self, tmp_path):
        'Generate a client RSA key, as JORG_SSH_KEY would point at one'
        key = paramiko.RSAKey.generate(2048)
        path = tmp_path / 'client_id_rsa'
        key.write_private_key_file(str(path))
        return str(path)

    @pytest.fixture
    def resolve_jorg(self):
        'Mock only DNS: map the hardcoded host jorg to loopback'
        real_getaddrinfo = socket.getaddrinfo

        def fake_getaddrinfo(host, *args, **kwargs):
            if host == 'jorg':
                host = '127.0.0.1'
            return real_getaddrinfo(host, *args, **kwargs)

        with patch('socket.getaddrinfo', side_effect=fake_getaddrinfo):
            yield

    def test_main_downloads_over_real_ssh(self, ssh_server, client_key, resolve_jorg, monkeypatch):
        from informa.plugins import megadl

        server, port, ready, errors = ssh_server
        monkeypatch.setenv('MEGADLZ_DIR', '/mega')
        monkeypatch.setenv('JORG_SSH_KEY', client_key)
        # main() connects to the hardcoded host 'jorg' on port 22; resolve_jorg maps the host
        # and this connect patch reads the loopback server port from an env var
        real_connect = paramiko.SSHClient.connect

        def connect_on_test_port(self, hostname, port=22, **kwargs):
            return real_connect(self, hostname, int(os.environ.get('MEGA_SSH_PORT', 22)), **kwargs)

        monkeypatch.setenv('MEGA_SSH_PORT', str(port))
        with patch('paramiko.SSHClient.connect', autospec=True, side_effect=connect_on_test_port):
            state = megadl.State()
            count = megadl.main(state)

        assert ready.wait(5), f'server thread did not finish: {errors}'
        assert not errors
        assert server.authenticated, 'public key auth did not complete'
        assert server.command == b'cd /mega && megadlz\n'
        assert count == 3
        # main stores the raw parsed line, newline included, per the existing parser
        assert state.completed == ['2026-12-20.mega\n']

    def test_main_returns_zero_on_refused_connection(self, monkeypatch, resolve_jorg):
        # Fails without the refused-connection guard: replace NoValidConnectionsError with socket.timeout.
        from informa.plugins import megadl

        monkeypatch.setenv('MEGADLZ_DIR', '/mega')
        monkeypatch.delenv('JORG_SSH_KEY', raising=False)
        # Nothing listens on this port: paramiko raises NoValidConnectionsError
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            dead_port = s.getsockname()[1]

        real_connect = paramiko.SSHClient.connect

        def connect_on_dead_port(self, hostname, port=22, **kwargs):
            return real_connect(self, hostname, dead_port, **kwargs)

        with patch('paramiko.SSHClient.connect', autospec=True, side_effect=connect_on_dead_port):
            count = megadl.main(megadl.State())

        assert count == 0


class TestUvicornRealSurface:
    '''informa.main.start constructs a real uvicorn Server and serves the real FastAPI app

    Fails without uvicorn's config/server contract: the server does not bind, or /health
    does not respond with {"status": "healthy"}.
    '''

    def test_config_construction(self):
        import uvicorn

        from informa.main import Server, app

        config = uvicorn.Config(
            app.fastapi,
            loop='asyncio',
            host='127.0.0.1',
            port=0,
            proxy_headers=True,
            forwarded_allow_ips='*',
        )
        server = Server(config=config)

        assert server.config.host == '127.0.0.1'
        assert server.config.port == 0
        assert server.config.proxy_headers is True
        assert server.config.forwarded_allow_ips == '*'

    def test_start_serves_health_endpoint(self):
        import asyncio
        import contextlib

        import urllib.request

        from informa.main import start

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]

        def get_health():
            'Blocking request in a worker thread so the server loop stays free'
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=2) as resp:
                    return json.loads(resp.read())
            except OSError:
                return None

        async def scenario():
            server_task = asyncio.create_task(start('127.0.0.1', port, only_run_plugins=[]))
            healthy = None
            try:
                for _ in range(75):
                    await asyncio.sleep(0.2)
                    healthy = await asyncio.to_thread(get_health)
                    if healthy is not None:
                        break
                assert healthy == {'status': 'healthy'}, f'server never became healthy, last: {healthy}'
            finally:
                server_task.cancel()
                with contextlib.suppress(asyncio.CancelledError, TimeoutError):
                    await asyncio.wait_for(server_task, timeout=10)

        asyncio.run(scenario())
