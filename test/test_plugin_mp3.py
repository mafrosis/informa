import base64
import os
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from informa.plugins import mp3


@pytest.fixture
def mp3home(tmp_path):
    '''A music directory containing one album directory with an mp3 file'''
    album = tmp_path / 'Facelift [320]'
    album.mkdir()
    (album / 'track.mp3').write_bytes(b'not really an mp3')
    with patch.dict(os.environ, {'MP3HOME': str(tmp_path)}):
        with patch.object(mp3, 'MP3HOME', tmp_path):
            yield tmp_path


@pytest.fixture
def fake_eyed3_with_art():
    img = SimpleNamespace(image_data=b'jpegdata', mime_type='image/jpeg')
    audiofile = SimpleNamespace(tag=SimpleNamespace(images=[img]))
    with patch.object(mp3.eyed3, 'load', return_value=audiofile):
        yield img


class TestGetMp3AlbumArt:
    '''Embedded artwork is served from bytes, without a temporary file

    Fails without the byte-response contract: the artwork FileResponse points inside a
    TemporaryDirectory that is deleted before the response is sent.
    '''

    def test_streams_embedded_artwork(self, mp3home, fake_eyed3_with_art):
        response = mp3.get_mp3_album_art(b'Facelift [320]')

        assert response.body == b'jpegdata'
        assert response.media_type == 'image/jpeg'


class TestFindAlbumPath:
    '''Album names containing glob metacharacters are found

    Fails without the escaper: [320] is read as a character class and matches nothing.
    '''

    def test_album_name_with_metacharacters_matches(self, mp3home):
        path = mp3.find_album_path('Facelift [320]')

        assert path is not None
        assert path.name == 'Facelift [320]'


class TestArtCommand:
    '''The art command prints the deterministic artwork URL

    Fails without the URL contract: the command prints a Python object.
    '''

    def test_prints_artwork_url(self, mp3home, capsys):
        from informa.lib.plugin import InformaPlugin

        plugin = InformaPlugin(mp3)
        cmd = mp3.cli.commands['art']
        callback = getattr(cmd, 'inner_callback', cmd.callback)
        callback(plugin, 'Artist - Album')

        expected = base64.b64encode(b'Artist - Album').decode('utf8')
        assert f'https://informa.mafro.net/mp3/art/{expected}' in capsys.readouterr().out
