import datetime
import logging
import math
import os
import re
import socket
import xmlrpc.client
from dataclasses import dataclass, field
from typing import cast
from urllib.parse import urlparse

import click
import feedparser
import googleapiclient
import googleapiclient.errors
import httplib2
import pytz
import requests
from gcsa.google_calendar import GoogleCalendar
from google.oauth2.service_account import Credentials
from rocketry.conds import cron

from informa import app
from informa.exceptions import PluginRequiresConfigError
from informa.lib import (
    ConfigBase,
    PluginAdapter,
    StateBase,
    mailgun,
    pretty,
)
from informa.lib.plugin import InformaPlugin

logger = PluginAdapter(logging.getLogger('informa'))


RTORRENT_HOST = '192.168.1.104'
TEMPLATE_NAME = 'f1torrents.tmpl'

# Bound on SCGI socket waits, so an unresponsive rtorrent cannot hang a task forever
SCGI_TIMEOUT_S = 10

RT_PRI_HIGH = 2
RT_PRI_NORM = 1
RT_PRI_OFF = 0


@dataclass
class Download:
    key: str
    title: str
    magnet: str
    added_to_rtorrent: bool = False


@dataclass
class State(StateBase):
    races: dict[str, Download] = field(default_factory=dict)


class FailedFetchingTorrents(Exception):
    pass


@dataclass
class Race:
    title: str
    start: datetime.datetime


@dataclass
class Config(ConfigBase):
    current_season: int
    gcal: str
    calendar: list[Race] | None = None


def fetch_f1_calendar(plugin: InformaPlugin) -> dict[str, datetime.datetime] | None:
    '''
    Fetch current F1 calendar

    Returns:
        Dict of race names to calendar dates, or None if credentials are missing
    '''
    gsuite_creds = os.environ.get('GSUITE_OAUTH_CREDS')
    if not gsuite_creds:
        logger.error('No Google service account credentials')
        return None

    try:
        gc = GoogleCalendar(credentials=Credentials.from_service_account_file(gsuite_creds))
    except googleapiclient.errors.HttpError:
        logger.error('Failed to authenticate to Google Calendar API')
        return None

    try:
        config = cast('Config', plugin.load_config())
    except PluginRequiresConfigError:
        logger.error('No config file for %s; not fetching the F1 calendar', plugin.name)
        return None

    try:
        events = gc.get_events(
            calendar_id=config.gcal,
            time_min=datetime.date(config.current_season, 1, 1),
            single_events=True,
            order_by='startTime',
        )
        return {
            e.summary[16:-1]: e.start.astimezone(pytz.timezone('Australia/Melbourne'))
            for e in events
            if e.summary.startswith('F1: Grand Prix')
        }

    except (httplib2.error.ServerNotFoundError, TimeoutError, ConnectionError, socket.gaierror):
        logger.error('Failed fetching calendar data (timeout or server not found)')
        return None


@app.task(cron('*/15 * * * *'))
def run(plugin):
    cal = fetch_f1_calendar(plugin)
    if not cal:
        return

    today = datetime.datetime.now(tz=datetime.UTC).date()

    for race in [Race(k, v) for k, v in cal.items()]:
        if race.start.date() - datetime.timedelta(days=3) < today < race.start.date() + datetime.timedelta(days=3):
            plugin.execute()
            return

    logger.debug('Today not within F1 weekend range')


def main(state: State, config: Config) -> int:
    '''
    Check for new F1 torrents and add to rtorrent

    Returns:
        1 if torrents were added, otherwise 0
    '''
    try:
        if check_thepiratebay(config.current_season, state):
            # if torrents found, try to add immediately
            add_magnet_to_rtorrent(state.races)
            return 1
    except FailedFetchingTorrents as e:
        logger.error(e)

    return 0


@app.task('every 5 minute')
def set_torrent_file_priorities(plugin):  # noqa: ARG001
    '''
    Set priority high on the 02.Race.Session or 02.Qualifying.Session torrent parts
    '''
    rt = RTorrent(RTORRENT_HOST, 5000)
    try:
        torrents = rt.get_torrents()
    except RtorrentError as e:
        # No error logging to save log noise when jorg is switched off
        logger.debug(e)
        return

    for hash_id, torrent_data in torrents.items():
        if 'Formula.1.' not in torrent_data['name']:
            continue

        try:
            # Set label on F1 torrents
            rt.set_tag(hash_id, 'F1')
        except RtorrentError as e:
            logger.error('Failed setting tag on %s (%s)', hash_id, e)
            continue

        for i, file_data in enumerate(torrent_data['files']):
            # Match the 02.Race / 02.Qualifying session parts, anchored so the year (2025) and
            # round numbers (Round.20) never match
            if re.search(r'(?:^|[./])02\.', file_data['filename']):
                try:
                    pri = rt.get_file_priority(hash_id, i)

                    if pri != RT_PRI_HIGH:
                        rt.set_file_priority(hash_id, i, RT_PRI_HIGH)
                        logger.debug('Set high priority on %s', torrent_data['name'])

                except RtorrentError as e:
                    logger.error('Failed setting priority on %s:%s (%s)', hash_id, i, e)
                    continue


@app.task('every 15 minutes')
def add_torrents(plugin):
    # Serialize with every other execution of this plugin, since this task writes state directly
    with plugin.execution_lock:
        state = plugin.load_state()
        if add_magnet_to_rtorrent(state.races):
            plugin.write_state(state)


def add_magnet_to_rtorrent(races: dict[str, Download]) -> bool:
    '''
    Add magnets directly to rtorrent via RPC

    Returns:
        True if any torrent was added, otherwise False
    '''
    torrent_added = False

    for key, race_data in races.items():
        if not race_data.added_to_rtorrent:
            try:
                rt = RTorrent(RTORRENT_HOST, 5000)
                rt.add_magnet(race_data.magnet)
            except RtorrentError as e:
                if 'No route to host' in str(e):
                    # Wake jorg via wol-sender running on 3001
                    requests.get('http://trevor:3001/wake/d0:50:99:c1:63:c9', timeout=3)
                    logger.info('WOL packet sent to wake rtorrent')
                    return False

                logger.error('Failed adding magnet for %s (%s)', key, e)
                continue

            # parse magnet link to get torrent filename
            qs = urlparse(race_data.magnet).query.split('&')
            filename = next((p[3:] for p in qs if p.startswith('dn=')), '')

            logger.info('Added magnet for %s', filename)
            race_data.added_to_rtorrent = True

            mailgun.send(
                logger,
                f'{filename} torrent added',
                TEMPLATE_NAME,
                {
                    'filename': filename,
                },
            )
            torrent_added = True

    return torrent_added


def check_thepiratebay(current_season: int, state: State) -> bool:
    '''
    Query thepiratebay for smcgill1969 torrents

    Returns:
        True if new torrents were found, otherwise False

    Raises:
        FailedFetchingTorrents: If the apibay query fails
    '''
    try:
        sess = requests.Session()
        resp = sess.get('https://apibay.org/q.php?q=user%3Asmcgill1969', timeout=5)
    except requests.RequestException as e:
        raise FailedFetchingTorrents('Failed loading from https://apibay.org/q.php') from e

    RACE_TYPES = {'Race', 'Qualifying', 'Sprint', 'Season.Review', 'Shootout'}

    ret = False

    for torrent in resp.json():
        title = torrent['name']
        info_hash = torrent['info_hash']

        if 'Formula.1' in title and str(current_season) in title and 'SkyF1UHD' in title:
            if not any(s in title for s in RACE_TYPES) or 'Teds' in title:
                logger.debug('Skipped: %s', title)
                continue

            # Updated trackers for piratebay Dec 2025
            magnet = f'magnet:?xt=urn:btih:{info_hash}&dn={title}&tr=http%3A%2F%2Fp4p.arenabg.com%3A1337%2Fannounce&tr=udp%3A%2F%2F47.ip-51-68-199.eu%3A6969%2Fannounce&tr=udp%3A%2F%2F9.rarbg.me%3A2780%2Fannounce&tr=udp%3A%2F%2F9.rarbg.to%3A2710%2Fannounce&tr=udp%3A%2F%2F9.rarbg.to%3A2730%2Fannounce&tr=udp%3A%2F%2F9.rarbg.to%3A2920%2Fannounce&tr=udp%3A%2F%2Fopen.stealth.si%3A80%2Fannounce&tr=udp%3A%2F%2Fopentracker.i2p.rocks%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.coppersurfer.tk%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.cyberia.is%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.dler.org%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.internetwarriors.net%3A1337%2Fannounce&tr=udp%3A%2F%2Ftracker.leechers-paradise.org%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.openbittorrent.com%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337&tr=udp%3A%2F%2Ftracker.pirateparty.gr%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.tiny-vps.com%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.torrent.eu.org%3A451%2Fannounce'

            if save_magnet_as_download(state, title, magnet):
                ret = True

    return ret


def check_torrentgalaxy(current_season: int, state: State) -> bool:
    torrent_url = 'https://torrentgalaxy.to/rss?magnet&user=48067'

    try:
        sess = requests.Session()
        resp = sess.get(torrent_url, timeout=5)

    except requests.RequestException as e:
        raise FailedFetchingTorrents(f'Failed loading from {torrent_url}') from e

    feed = feedparser.parse(resp.text)

    ret = False

    RACE_TYPES = {'Race', 'Qualifying', 'Sprint', 'Season.Review', 'Shootout'}

    for entry in feed['entries']:
        title = entry['title']

        if 'Formula.1' in title and str(current_season) in title and 'SkyF1HD.1080p' in title:
            if not any(s in title for s in RACE_TYPES) or 'Teds' in title:
                logger.debug('Skipped: %s', title)
                continue

            try:
                # Find magnet link
                magnet = entry['links'][0]['href']
                if not magnet:
                    raise ValueError
            except (ValueError, KeyError, IndexError):
                logger.error('Failed extracting magnet: %s', entry.get('links', 'No key "links" on entry obj!'))
                continue

            if save_magnet_as_download(state, title, magnet):
                ret = True

    return ret


def save_magnet_as_download(state: State, title: str, magnet: str) -> bool:
    '''
    Add title/magnet as Download object to state

    Returns:
        True if the download was added, otherwise False
    '''
    # Race / Qualifying / Sprint etc
    if 'Sprint' in title:
        session_type = 'sq' if 'Qualifying' in title else 'sr'
    elif 'Qualifying' in title:
        session_type = 'qu'
    elif 'Race' in title:
        session_type = 'ra'
    else:
        session_type = 'rv'

    logger.debug('Found: %s (%s)', title, session_type)

    # Create a different key for each session type (eg. 2023x04ra)
    key = f'{title[10:17]}{session_type}'

    if key not in state.races:
        state.races[key] = Download(key=key, title=title, magnet=magnet)
        return True
    return False


class RtorrentError(Exception):
    pass


class SCGITransport(xmlrpc.client.Transport):
    def single_request(self, host, handler, request_body, verbose=0):  # noqa: ARG002
        # Create SCGI header
        header = f'CONTENT_LENGTH\x00{len(request_body)}\x00SCGI\x001\x00'
        request_body = f'{len(header)}:{header},{request_body}'
        sock = None

        try:
            if host:
                host, port = host.split(':')
                addrinfo = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
                sock = socket.socket(*addrinfo[0][:3])
                sock.settimeout(SCGI_TIMEOUT_S)
                sock.connect(addrinfo[0][4])
            else:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.connect(handler)

            sock.send(request_body.encode('ascii'))
            return self.parse_response(sock.makefile())

        finally:
            if sock:
                sock.close()

    def parse_response(self, response):
        p, u = self.getparser()

        response_body = ''
        while True:
            data = response.read(1024)
            if not data:
                break
            response_body += data

        try:
            # Remove SCGI headers from the response
            _, response_body = re.split(r'\n\s*?\n', response_body, maxsplit=1)
            p.feed(response_body)
            p.close()
            return u.close()

        except ValueError as e:
            raise RtorrentError('Failed parsing SCGI response!') from e


class SCGIServerProxy(xmlrpc.client.ServerProxy):
    def __init__(self, uri):
        uri = urlparse(uri)
        if uri.scheme != 'scgi':
            raise OSError(f'unsupported XML-RPC protocol {uri.scheme}')

        self.__host = uri.netloc
        self.__handler = uri.path
        self.__transport = SCGITransport()
        self.__encoding = None
        self.__allow_none = None

    def __close(self):
        self.__transport.close()

    def __request(self, methodname, params):
        request = xmlrpc.client.dumps(params, methodname, encoding=self.__encoding, allow_none=self.__allow_none)

        response = self.__transport.request(
            self.__host,
            self.__handler,
            request,
        )

        if not response:
            return None
        if len(response) == 1:
            response = response[0]

        return response

    def __repr__(self):
        return f'<SCGIServerProxy for {self.__host}{self.__handler}>'

    def __getattr__(self, name):
        return xmlrpc.client._Method(self.__request, name)  # noqa: SLF001

    def __call__(self, attr):
        '''
        A workaround to get special attributes on the ServerProxy
        without interfering with the magic __getattr__

        Returns:
            The requested special attribute (close or transport)

        Raises:
            AttributeError: If the attribute is not found
        '''
        if attr == 'close':
            return self.__close
        if attr == 'transport':
            return self.__transport

        raise AttributeError(f'Attribute {attr} not found')


class RTorrent:
    def __init__(self, host, port):
        self.server = SCGIServerProxy(f'scgi://{host}:{port}/')

    def get_torrents(self, tag_filter=None):
        try:
            downloads = self.server.d.multicall2(
                '',  # empty target
                'main',
                'd.hash=',
                'd.name=',
                'd.completed_bytes=',
                'd.custom1=',
            )
            if downloads is None:
                raise RtorrentError('get_torrents: Failed to load from rtorrent SCGI')

        except ConnectionRefusedError as e:
            raise RtorrentError('get_torrents: Rtorrent is down') from e
        except (OSError, xmlrpc.client.Fault) as e:
            raise RtorrentError(f'get_torrents: Failed to load from rtorrent SCGI: {e}') from e

        data = {}

        for d in downloads:
            if not tag_filter or (tag_filter and d[4] == tag_filter):
                # calculate % done
                data[d[0]] = {
                    'name': d[1],
                    'size': format_size(d[2]),
                    'tag': d[3],
                    'files': [],
                }

                try:
                    files = self.server.f.multicall(
                        d[0],
                        '',
                        'f.path=',
                        'f.size_bytes=',
                        'f.size_chunks=',
                        'f.completed_chunks=',
                        'f.priority=',
                    )
                except ConnectionRefusedError as e:
                    raise RtorrentError('get_torrents: Rtorrent is down') from e
                except (OSError, xmlrpc.client.Fault) as e:
                    raise RtorrentError(f'get_torrents: Failed to load d.files from rtorrent SCGI: {e}') from e

                for f in files:
                    data[d[0]]['files'].append({
                        'filename': f[0],
                        'size': format_size(f[1]),
                        'progress': f'{float(f[3]) / float(f[2]) * 100:.1f}%' if f[2] else 0,
                        'priority': 'skip' if f[4] == RT_PRI_OFF else 'high' if f[4] == RT_PRI_HIGH else 'normal',
                    })

                try:
                    # torrent total progress based on each file's progress, ignoring 'skipped' files
                    torrent_progress = sum(f[3] for f in files if f[4] > 0) / sum(f[2] for f in files if f[4] > 0) * 100
                except ZeroDivisionError:
                    # all files are 'skip'
                    torrent_progress = 0

                data[d[0]]['progress'] = f'{torrent_progress:.1f}%'
                data[d[0]]['complete'] = torrent_progress == 100  # noqa: PLR2004

        return data

    def add_magnet(self, magnet_url):
        '''
        Add a magnet URL

        Params:
            magnet_url (str):   duh

        Raises:
            RtorrentError: If the magnet cannot be added
        '''
        try:
            self.server.load.start_verbose('', magnet_url)

        except ConnectionRefusedError as e:
            raise RtorrentError('add_magnet: Rtorrent is down') from e
        except (OSError, xmlrpc.client.Fault) as e:
            raise RtorrentError(f'add_magnet: Failed to add magnet: {e}') from e

    def set_tag(self, hash_id, tag_name):
        '''
        Set tag in custom1 field on a torrent

        Params:
            hash_id (str):      download hash_id
            tag_name (str):     tag text

        Raises:
            RtorrentError: If the tag cannot be set
        '''
        try:
            self.server.d.custom1.set(hash_id, tag_name)

        except ConnectionRefusedError as e:
            raise RtorrentError('set_tag: Rtorrent is down') from e
        except (OSError, xmlrpc.client.Fault) as e:
            raise RtorrentError(f'set_tag: Failed to load from rtorrent SCGI: {e}') from e

    def set_file_priority(self, hash_id, file_index, priority):
        '''
        Set priority of a file in a torrent

        Params:
            hash_id (str):     download hash_id
            file_index (int):  position in download.files[] from get_torrents()
            priority (int):    0: skip, 1: normal, 2: high

        Raises:
            RtorrentError: If the priority cannot be set
        '''
        try:
            self.server.f.priority.set(f'{hash_id}:f{file_index}', priority)

        except ConnectionRefusedError as e:
            raise RtorrentError('set_file_priority: Rtorrent is down') from e
        except (OSError, xmlrpc.client.Fault) as e:
            raise RtorrentError(f'set_file_priority: Failed to load from rtorrent SCGI: {e}') from e

    def get_file_priority(self, hash_id, file_index):
        '''
        Set priority of a file in a torrent

        Params:
            hash_id (str):     download hash_id
            file_index (int):  position in download.files[] from get_torrents()

        Returns:
            priority (int):    0: skip, 1: normal, 2: high

        Raises:
            RtorrentError: If the priority cannot be loaded
        '''
        try:
            return self.server.f.priority(f'{hash_id}:f{file_index}')

        except ConnectionRefusedError as e:
            raise RtorrentError('get_file_priority: Rtorrent is down') from e
        except (OSError, xmlrpc.client.Fault) as e:
            raise RtorrentError(f'get_file_priority: Failed to load from rtorrent SCGI: {e}') from e


def format_size(size):
    if size <= 0:
        return '0B'

    i = math.floor(math.log(size, 1024))
    s = round(size / math.pow(1024, i), 2)

    return '{}{}'.format(s, ('B', 'KB', 'MB', 'GB', 'TB', 'PB')[i])


@click.group(name=__name__[16:])
def cli():
    'F1 torrent downloader'


@cli.command
def found(plugin: InformaPlugin):
    'What races have we found already?'
    state = cast('State', plugin.load_state())
    for race in state.races.values():
        added = 'added  ' if race.added_to_rtorrent is True else 'pending'
        print(f'{added} {race.title}')


@cli.command
def get_torrents(plugin: InformaPlugin):  # noqa: ARG001
    'Load the current torrents from rtorrent'
    rt = RTorrent(RTORRENT_HOST, 5000)
    try:
        torrents = rt.get_torrents()
        pretty.table([t for t in torrents.values() if 'Formula.1' in t['name']], columns=('progress', 'name'))
    except RtorrentError as e:
        logger.error(e)
