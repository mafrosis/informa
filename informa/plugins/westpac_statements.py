import logging
import os
import pathlib
from dataclasses import dataclass, field

import click
from transto.exceptions import MissingEnvVar

from informa import app
from informa.lib import PluginAdapter, StateBase, mailgun
from informa.lib.utils import capture_plugin_logs, raise_alarm
from transto import westpac

logger = PluginAdapter(logging.getLogger('informa'))


@dataclass
class State(StateBase):
    'Track which statement PDFs have been imported'

    imported: list[str] = field(default_factory=list)


@app.task('every 24 hours')
def run(plugin):
    plugin.execute()


def main(state: State) -> int:
    '''
    Import any new Westpac statement PDFs found in the mounted statements directory

    Args:
        state: Plugin state, tracking imported statement filenames

    Returns:
        Count of newly imported statements
    '''
    # With no chdir, a relative default must resolve beneath STATE_DIR, not the process cwd
    default_dir = pathlib.Path(os.environ.get('STATE_DIR', './state')).resolve() / 'statements'
    stmt_dir = pathlib.Path(os.environ.get('WESTPAC_STATEMENTS_DIR', str(default_dir)))

    if not stmt_dir.is_dir():
        logger.warning('Westpac statements directory not found: %s', stmt_dir)
        return 0

    # Import unprocessed statements, oldest first
    pdfs = sorted(pdf for pdf in stmt_dir.glob('*.pdf') if pdf.name not in state.imported)
    count = 0

    for pdf in pdfs:
        if process_statement(pdf):
            state.imported.append(pdf.name)
            count += 1

    return count


def process_statement(pdf: pathlib.Path) -> bool:
    '''
    Import a single statement PDF via transto, emailing the transaction log

    Args:
        pdf: Path to the statement PDF

    Returns:
        True if the statement was imported successfully
    '''
    try:
        with capture_plugin_logs('transto') as log_stream, pdf.open('rb') as f:
            westpac.cc(f)

        logger.info('Imported statement %s', pdf.name)
        mailgun.send(logger, f'Westpac statement {pdf.name} imported', content=log_stream.getvalue())

    except (OSError, MissingEnvVar) as e:
        raise_alarm(logger, f'Westpac statement import failed: {pdf.name}', e)
        return False
    else:
        return True


@click.group(name='westpac-statements')
def cli():
    'Westpac statement loader'
