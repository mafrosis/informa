import logging
import os
import socket
import warnings
from dataclasses import dataclass, field
from typing import cast

import click
from cryptography.utils import CryptographyDeprecationWarning

with warnings.catch_warnings(action='ignore', category=CryptographyDeprecationWarning):
    import paramiko
import yaml

from informa import app
from informa.lib import PluginAdapter, StateBase
from informa.lib.plugin import InformaPlugin

logger = PluginAdapter(logging.getLogger('informa'))


@dataclass
class State(StateBase):
    completed: list[str] = field(default_factory=list)


@app.task('every 1 hours')
def run(plugin):
    plugin.execute()


def main(state: State) -> int:
    '''
    Trigger downloads from MEGA via SSH to jorg

    Returns:
        Number of files downloaded, or 0 on failure
    '''
    megadlz_dir = os.environ.get('MEGADLZ_DIR')
    if not megadlz_dir:
        logger.warning('MEGADLZ_DIR is not set; skipping')
        return 0

    client = paramiko.client.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # noqa: S507
    try:
        client.connect(
            'jorg',
            username='mafro',
            key_filename=os.environ.get('JORG_SSH_KEY'),
            look_for_keys=False,
            allow_agent=False,
        )

        # Run blocking command over SSH
        _, stdout, _ = client.exec_command(f'cd {megadlz_dir} && megadlz\n')
        stdout.channel.set_combine_stderr(True)
        output = stdout.readlines()

    except socket.gaierror:
        logger.error('Socket error on SSH connect')
        return 0
    except paramiko.ssh_exception.NoValidConnectionsError:
        # Server jorg is sleeping
        return 0
    except paramiko.ssh_exception.SSHException:
        logger.error('Bad SSH private key defined in JORG_SSH_KEY')
        return 0
    finally:
        client.close()

    try:
        # Extract name & file count downloaded
        dl = next(iter([line[11:] for line in output if line.startswith('Downloaded ')]))
        count = next(iter([line[6:] for line in output if line.startswith('Count ')]))
        error = next(iter([line[6:] for line in output if line.startswith('ERROR:')]))
        if error:
            logger.error(error)
        logger.info('Downloaded %s with %s files', dl.strip(), count.strip())

        # Persist something
        state.completed.append(dl)

    except StopIteration:
        return 0
    else:
        # Plugin only ever triggers a single download
        return int(count)


@click.group(name=__name__[16:].replace('_', '-'))
def cli():
    'MEGA.nz downloader'


@cli.command
def completed(plugin: InformaPlugin):
    'Print completed MEGA downloads'
    state = cast('State', plugin.load_state())
    print(yaml.dump(state.completed))
