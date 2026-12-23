import datetime
import decimal
import os
import tempfile
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import pytest

from informa.exceptions import PluginAlreadyRunning
from informa.lib.plugin import InformaPlugin
from informa.lib.utils import now_aest
from informa.plugins import dans
from informa.plugins.dans import History, Product, State, add_to_history, main


def invoke(command, *args):
    'Call the underlying callback, which Informa.configure_cli moves to inner_callback'
    callback = getattr(command, 'inner_callback', command.callback)
    return callback(*args)


def product(name: str) -> Product:
    return Product(id='1', name=name, target=10)


def history_item(name: str, days_ago: int, alerted: bool) -> History:
    return History(
        product=product(name),
        price=decimal.Decimal('5.00'),
        ts=now_aest() - datetime.timedelta(days=days_ago),
        alerted=alerted,
    )


class TestExecutionGuardBlocksDirectWriters:
    '''Direct state-writing dans commands refuse a busy plugin before any side effect

    Fails without the execution_guard contract: the command's load–modify–write ran
    concurrently with a scheduled execute and overwrote its state.

    Fails without the read-only carve-out: validate without --fix would refuse or
    would write state, though it discards its in-memory edits.
    '''

    @pytest.fixture
    def dans_plugin(self, temp_state_dir):
        with patch.object(InformaPlugin, '__post_init__', return_value=None):
            plugin = InformaPlugin(dans)
        plugin._lock.acquire()
        yield plugin
        # The failed command must not have released the original owner's lock
        assert plugin._lock.locked()
        plugin._lock.release()

    def _state_file(self, plugin) -> str:
        return os.path.join(os.environ['STATE_DIR'], f'{plugin.name}.json')

    def test_validate_with_fix_refuses_busy_plugin(self, dans_plugin):
        state_file = self._state_file(dans_plugin)
        with open(state_file, 'w', encoding='utf8') as f:
            f.write('{"last_run": null, "last_count": 3}')

        with patch.object(dans_plugin, 'load_state') as mock_load:
            with pytest.raises(PluginAlreadyRunning):
                invoke(dans.validate, dans_plugin, True)

        mock_load.assert_not_called()
        with open(state_file, encoding='utf8') as f:
            assert f.read() == '{"last_run": null, "last_count": 3}'

    def test_delete_refuses_busy_plugin(self, dans_plugin):
        state_file = self._state_file(dans_plugin)
        with open(state_file, 'w', encoding='utf8') as f:
            f.write('{"last_run": null, "last_count": 3}')

        with patch.object(dans_plugin, 'load_state') as mock_load:
            with pytest.raises(PluginAlreadyRunning):
                invoke(dans.delete, dans_plugin, 'Old Wine')

        mock_load.assert_not_called()
        with open(state_file, encoding='utf8') as f:
            assert f.read() == '{"last_run": null, "last_count": 3}'

    def test_validate_without_fix_proceeds_while_busy(self, dans_plugin):
        '''Read-only validation keeps working while the plugin is busy'''
        state_file = self._state_file(dans_plugin)
        with open(state_file, 'w', encoding='utf8') as f:
            f.write('{"last_run": null, "last_count": 3}')

        with patch.object(dans_plugin, 'load_state') as mock_load:
            invoke(dans.validate, dans_plugin, False)

        mock_load.assert_called_once()
        with open(state_file, encoding='utf8') as f:
            assert f.read() == '{"last_run": null, "last_count": 3}'


class TestMain:
    '''dans.main does not leak alert suppression between products

    Fails without the per-product reset: a product never alerted inherits the previous product's
    alert and is suppressed instead of alerted.
    '''

    def test_second_product_is_alerted_after_first_was_alerted(self, temp_state_dir):
        state = State(history=[history_item('First Wine', days_ago=1, alerted=True)])
        config = Mock(products=[product('First Wine'), product('Second Wine')])

        alerted = []
        with patch('informa.plugins.dans.query_product', return_value=decimal.Decimal('5.00')):
            with patch('informa.plugins.dans.send_alert', side_effect=lambda p, price: alerted.append(p)):
                main(state, config)

        assert [p.name for p in alerted] == ['Second Wine']


class TestAddToHistory:
    '''add_to_history prunes history older than 13 months

    Fails without the age filter: the 401-day-old item survives.
    '''

    def test_drops_history_older_than_13_months(self, temp_state_dir):
        old = history_item('Old Wine', days_ago=401, alerted=True)
        recent = history_item('Recent Wine', days_ago=399, alerted=True)
        history = [old, recent]

        add_to_history(history, history_item('New Wine', days_ago=0, alerted=False))

        assert [(h.product.name, h.alerted) for h in history] == [('Recent Wine', True), ('New Wine', False)]


@pytest.fixture
def temp_state_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'STATE_DIR': tmpdir}):
            yield tmpdir
