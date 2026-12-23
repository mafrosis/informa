import os
import tempfile
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import click
import polars as pl
import pytest
from zoneinfo import ZoneInfo

from informa.lib.plugin import InformaPlugin
from informa.plugins import slsk


@pytest.fixture
def temp_state_dir():
    '''Create a temporary state directory'''
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'STATE_DIR': tmpdir}):
            yield tmpdir


@pytest.fixture
def slsk_plugin(temp_state_dir):
    '''Create an slsk InformaPlugin without reading state at construction'''
    with patch.object(InformaPlugin, '__post_init__', return_value=None):
        plugin = InformaPlugin(slsk)
    return plugin


def write_state(plugin, users, completed):
    plugin.write_state(slsk.State(users=users, completed=completed))


def invoke(command, *args):
    'Call the underlying callback, which Informa.configure_cli moves to inner_callback'
    callback = getattr(command, 'inner_callback', command.callback)
    return callback(*args)


class TestRemoveCompleted:
    '''slsk.remove_completed removes an album from whichever pattern list holds it'''

    def test_removes_album_from_its_pattern(self, slsk_plugin):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'pat': ['a', 'b']}})

        invoke(slsk.remove_completed, slsk_plugin, 'u', 'a')

        state = slsk_plugin.load_state()
        assert state.completed['u'] == {'pat': ['b']}
        assert list(state.users) == ['u']

    def test_unknown_album_raises(self, slsk_plugin):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'pat': ['a']}})

        with pytest.raises(click.ClickException, match='Album z not found'):
            invoke(slsk.remove_completed, slsk_plugin, 'u', 'z')

    def test_removes_user_entry_when_last_album_gone(self, slsk_plugin):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'pat': ['a']}})

        invoke(slsk.remove_completed, slsk_plugin, 'u', 'a')

        state = slsk_plugin.load_state()
        assert state.completed.get('u') is None


class TestRenameUserPattern:
    '''slsk.rename_user_pattern moves the album list between patterns of one user'''

    def test_moves_albums_between_patterns(self, slsk_plugin):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'pat': ['a', 'b']}})

        invoke(slsk.rename_user_pattern, slsk_plugin, 'u', 'pat', 'new')

        state = slsk_plugin.load_state()
        assert state.completed['u'] == {'new': ['a', 'b']}
        assert list(state.users) == ['u']
        assert state.users['u'].username == 'u'

    def test_invalid_pattern_raises(self, slsk_plugin):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'pat': ['a']}})

        with pytest.raises(click.ClickException, match='Invalid pattern supplied'):
            invoke(slsk.rename_user_pattern, slsk_plugin, 'u', 'nope', 'new')

        state = slsk_plugin.load_state()
        assert state.completed['u'] == {'pat': ['a']}

    def test_collision_with_existing_pattern_rejected(self, slsk_plugin):
        '''Renaming onto an existing pattern is refused rather than losing its albums

        Fails without the collision guard: the destination pattern is overwritten.
        '''
        write_state(slsk_plugin, {'u': slsk.User('u')}, {'u': {'old': ['keep-old'], 'new': ['keep-new']}})

        with pytest.raises(click.ClickException, match='Pattern already exists: new'):
            invoke(slsk.rename_user_pattern, slsk_plugin, 'u', 'old', 'new')

        state = slsk_plugin.load_state()
        assert state.completed['u'] == {'old': ['keep-old'], 'new': ['keep-new']}


class TestMissingCache:
    '''view_files and view_completed report a missing cache or entries instead of raising

    Fails without the guards: view_files raises TypeError on a None cache path and
    view_completed raises KeyError when the user has no completed entries.
    '''

    def test_view_files_no_cached_file(self, slsk_plugin, capsys):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {})

        invoke(slsk.view_files, slsk_plugin, 'u')

        assert 'No cached file' in capsys.readouterr().out

    def test_view_completed_no_completed_entries(self, slsk_plugin, capsys):
        write_state(slsk_plugin, {'u': slsk.User('u')}, {})

        invoke(slsk.view_completed, slsk_plugin, 'u')

        assert 'No completed downloads' in capsys.readouterr().out


class TestNumAlbums:
    '''An invalid SLSKD_NUM_ALBUMS falls back to 1, matching the documented default

    Fails without the fallback contract: the except branch returned 2 while the default was 1.
    '''

    def test_invalid_env_falls_back_to_one(self, monkeypatch):
        monkeypatch.setenv('SLSKD_NUM_ALBUMS', 'abc')

        assert slsk._num_albums() == 1

    def test_valid_env_is_used(self, monkeypatch):
        monkeypatch.setenv('SLSKD_NUM_ALBUMS', '3')

        assert slsk._num_albums() == 3


class TestFetchUserFileListing:
    '''slsk.fetch_user_file_listing writes its cache under the plugin's state directory

    Fails without the slsk cache contract: the cache file lands in the process working directory
    instead of the directory given as a parameter.
    '''

    def test_writes_cache_under_state_dir(self, tmp_path, monkeypatch):
        cache_dir = tmp_path / 'cache'
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv('SLSKD_API_KEY', 'x')
        browse_result = {'directories': [{'name': 'C:/music/Artist - Album', 'files': [{'filename': '01.mp3'}]}]}

        with patch('informa.plugins.slsk.get_client') as mock_client:
            mock_client.return_value.users.browse.return_value = browse_result
            df = slsk.fetch_user_file_listing(slsk.User('u'), cache_dir)

        assert df is not None and not df.is_empty()
        assert (cache_dir / 'u.feather').exists()
        assert not (tmp_path / 'u.feather').exists()


class TestPolarsRealSurface:
    '''slsk.py drives the real polars IPC round trip and display-configuration call sites

    Fails without polars' IPC and display contract: the cached feather round trip loses
    data, or the view_files Config settings no longer render the cached DataFrame.
    '''

    def test_fetch_then_cached_ipc_round_trip(self, tmp_path, monkeypatch):
        cache_dir = tmp_path / 'cache'
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv('SLSKD_API_KEY', 'x')
        browse_result = {'directories': [{'name': 'C:/music/Artist - Album (2025)', 'files': [{'filename': '01.mp3'}, {'filename': '02.flac'}]}]}
        user = slsk.User('u')

        with patch('informa.plugins.slsk.get_client') as mock_client:
            mock_client.return_value.users.browse.return_value = browse_result
            df_fetched = slsk.fetch_user_file_listing(user, cache_dir)

        # Fresh fetch caches the file; a subsequent fetch within 7 days reads it back via real polars
        assert user.date_fetched is not None and user.cached_path is not None
        with patch('informa.plugins.slsk.get_client') as mock_client:
            df_cached = slsk.fetch_user_file_listing(user, cache_dir)
            mock_client.return_value.users.browse.assert_not_called()

        assert df_fetched is not None and df_cached is not None
        assert df_cached.equals(df_fetched)
        assert df_cached['folder_name'].unique().to_list() == ['Artist - Album (2025)']

    def test_view_files_renders_cached_dataframe(self, slsk_plugin, capsys, tmp_path):
        cache_file = tmp_path / 'u.feather'
        df = pl.DataFrame({
            'dir_path': ['C:/music/Artist - Album', 'C:/music/Artist - Album'],
            'folder_name': ['Album', 'Album'],
        })
        df.write_ipc(cache_file)
        write_state(slsk_plugin, {'u': slsk.User('u', cached_path=str(cache_file))}, {})

        invoke(slsk.view_files, slsk_plugin, 'u')

        output = capsys.readouterr().out
        assert 'Album' in output, 'view_files did not render the cached DataFrame through polars 2.x Config settings'
