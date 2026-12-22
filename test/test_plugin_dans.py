import datetime
import decimal
import os
import tempfile
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import pytest

from informa.lib.utils import now_aest
from informa.plugins.dans import History, Product, State, add_to_history, main


def product(name: str) -> Product:
    return Product(id='1', name=name, target=10)


def history_item(name: str, days_ago: int, alerted: bool) -> History:
    return History(
        product=product(name),
        price=decimal.Decimal('5.00'),
        ts=now_aest() - datetime.timedelta(days=days_ago),
        alerted=alerted,
    )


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
