import pytest  # noqa: F401
import requests
from unittest.mock import Mock, patch

from informa.plugins.tahbilk import query_cellar_releases


def test_request_failure_returns_zero(monkeypatch):
    '''A request failure returns 0, not a phantom count of 1

    Fails without the return contract: None was returned and execute's fallback recorded 1.
    '''
    monkeypatch.setattr('informa.plugins.tahbilk.requests.get', Mock(side_effect=requests.RequestException('boom')))

    assert query_cellar_releases(set()) == 0


@pytest.mark.parametrize('missing', ['title', 'price'])
def test_products_missing_elements_are_skipped(missing, monkeypatch):
    '''Products missing title OR price are skipped instead of raising

    Fails without the corresponding half of the guard: removing the title half previously left
    both tests green.
    '''
    bad = '' if missing == 'title' else '<h4>Wine Two</h4>'
    price = '' if missing == 'price' else '<div class="wine-club-price"><span class="price">$10</span></div>'
    html = (
        '<html><body>'
        '<a class="product-info" href="/w1"><h4>Wine One</h4>'
        '<div class="wine-club-price"><span class="price">$10</span></div></a>'
        f'<a class="product-info" href="/w2">{bad}{price}</a>'
        '</body></html>'
    )
    monkeypatch.setattr('informa.plugins.tahbilk.requests.get', Mock(return_value=Mock(text=html)))

    seen = set()
    with patch('informa.plugins.tahbilk.mailgun.send'):
        assert query_cellar_releases(seen) == 1

    assert len(seen) == 1
