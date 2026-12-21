import os
import tempfile
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import click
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
