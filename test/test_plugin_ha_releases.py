from unittest.mock import Mock, patch

import pytest

from informa.plugins.ha_releases import NewVersion, fetch_ha_releases


@patch('requests.get')
@pytest.mark.parametrize('version', [None, '2024.8.1', '2024.9.3'])
def test_ha_releases_returns_version_on_diff_version(mock_requests_get, http_response, version):
    '''
    Ensure NewVersion object is returned when no version match is found
    '''
    mock_requests_get.return_value.text = http_response('ha_releases')

    assert fetch_ha_releases(version) == NewVersion(
        '2024.8.3', '/blog/2024/08/07/release-20248/', '2024.8: Beautiful badges!'
    )


@patch('requests.get')
def test_ha_releases_returns_none_on_same_version(mock_requests_get, http_response):
    '''
    Ensure None is returned when the same version is found
    '''
    mock_requests_get.return_value.text = http_response('ha_releases')

    assert fetch_ha_releases('2024.8.3') is None


@patch('informa.plugins.ha_releases.raise_alarm')
def test_ha_releases_returns_none_on_unparseable_page(mock_raise_alarm):
    '''
    Ensure None is returned (and the alarm sent) when the page has no version element
    '''
    with patch('requests.get', return_value=Mock(text='<html><body></body></html>')):
        assert fetch_ha_releases(None) is None

    mock_raise_alarm.assert_called_once()


def test_keyboard_interrupt_propagates():
    '''A bare except would swallow Ctrl-C during the version parse

    Fails without the except-Exception contract: the bare except swallowed KeyboardInterrupt and
    returned None instead of propagating.
    '''
    soup = Mock()
    soup.select.side_effect = KeyboardInterrupt

    with patch('requests.get', return_value=Mock(text='<html></html>')):
        with patch('informa.plugins.ha_releases.bs4.BeautifulSoup', return_value=soup):
            with pytest.raises(KeyboardInterrupt):
                fetch_ha_releases(None)
