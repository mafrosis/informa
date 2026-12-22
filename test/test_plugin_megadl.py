import requests
from unittest.mock import Mock, patch

from informa.plugins.megadl import State, main


def test_skips_when_megadlz_dir_unset(monkeypatch):
    '''main warns and returns 0 without touching SSH when MEGADLZ_DIR is unset

    Fails without the guard: the command becomes "cd None && megadlz" over SSH.
    '''
    monkeypatch.delenv('MEGADLZ_DIR', raising=False)

    with patch('informa.plugins.megadl.paramiko.client.SSHClient') as mock_client:
        assert main(State()) == 0

    mock_client.assert_not_called()
