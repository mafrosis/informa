import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import requests

import informa.plugins.tailscale_dns as tailscale_dns
from informa.exceptions import AppError
from informa.lib.plugin import InformaPlugin
from informa.plugins.tailscale_dns import Device, State, TailscaleApiError, TailscaleAuthError, main

CREDS = {'TAILSCALE_OAUTH_CLIENT_ID': 'id', 'TAILSCALE_OAUTH_CLIENT_SECRET': 'secret'}


def response(status: int = 200, body: str = '{}') -> requests.Response:
    resp = requests.Response()
    resp.status_code = status
    resp._content = body.encode()
    return resp


TOKEN = response(body='{"access_token": "short-lived"}')
DEVICES = response(
    body='''{"devices": [
        {"hostname": "trevor", "os": "linux", "addresses": ["fd7a::1", "100.64.0.1"]},
        {"hostname": "phone", "os": "iOS", "addresses": ["100.64.0.2"]}
    ]}'''
)

TRANSIENT_FAILURES = [
    pytest.param({'side_effect': requests.ConnectionError}, id='connection-error'),
    pytest.param({'side_effect': requests.Timeout}, id='timeout'),
    pytest.param({'return_value': response(429)}, id='rate-limited'),
    pytest.param({'return_value': response(500)}, id='internal-server-error'),
    pytest.param({'return_value': response(503)}, id='server-error'),
]

MALFORMED_TOKEN_BODIES = [
    pytest.param('not json', id='invalid-json'),
    pytest.param('[]', id='array-payload'),
    pytest.param('"token"', id='string-payload'),
    pytest.param('{}', id='missing-access-token'),
    pytest.param('{"access_token": ""}', id='empty-access-token'),
    pytest.param('{"access_token": 42}', id='non-string-access-token'),
]

OTHER_4XX_STATUSES = [404, 409, 418]


@pytest.fixture
def state_dir():
    '''Temporary STATE_DIR for the execute boundary test'''
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.dict(os.environ, {'STATE_DIR': tmpdir}):
            yield Path(tmpdir)


@patch.dict('os.environ', CREDS)
@patch('requests.get', return_value=DEVICES)
@patch('requests.post', return_value=TOKEN)
def test_fetch_devices_exchanges_client_credentials(mock_post, mock_get):
    '''
    Ensure the OAuth client credentials are posted form-encoded to the token endpoint, the returned
    token is sent as a bearer header, and linux devices with an IPv4 address are returned

    Fails without the OAuth exchange: no token request is made and the static API key header is sent.
    Fails without the token-request timeout: removing timeout=10 leaves the timeout assertion red.
    '''
    assert tailscale_dns.fetch_tailscale_devices() == [Device('trevor', '100.64.0.1')]
    assert mock_post.call_args.args[0] == f'{tailscale_dns.TAILSCALE_API}/oauth/token'
    assert mock_post.call_args.kwargs['data'] == {'client_id': 'id', 'client_secret': 'secret'}
    assert mock_post.call_args.kwargs['timeout'] == 10
    assert mock_get.call_args.args[0] == f'{tailscale_dns.TAILSCALE_API}/tailnet/mafro.net/devices'
    assert mock_get.call_args.kwargs['headers'] == {'Authorization': 'Bearer short-lived'}


@pytest.mark.parametrize('creds', [{}, {'TAILSCALE_OAUTH_CLIENT_ID': 'id'}, {'TAILSCALE_OAUTH_CLIENT_SECRET': 'secret'}])
@patch('requests.post', return_value=response(400))
@patch.dict('os.environ', clear=True)
def test_main_raises_when_credentials_missing(mock_post, creds):
    '''
    Ensure missing credentials fail the run, rather than reporting zero updates

    Fails without the missing-credential guard: removing it attempts the mocked token exchange,
    so the no-request assertion fails instead of passing through a live HTTP authentication error.
    '''
    with patch.dict('os.environ', creds), pytest.raises(TailscaleAuthError):
        main(State())

    mock_post.assert_not_called()


@pytest.mark.parametrize('status', [400, 401, 403])
@patch.dict('os.environ', CREDS)
def test_main_raises_when_client_rejected(status):
    '''
    Ensure a rejected OAuth client fails the run as exactly TailscaleAuthError

    Fails without the 400/401/403 mapping: a rejected client is swallowed as a transient failure.
    '''
    with patch('requests.post', return_value=response(status)) as mock_post, pytest.raises(TailscaleAuthError) as excinfo:
        main(State())

    assert type(excinfo.value) is TailscaleAuthError
    assert mock_post.call_args.args[0].endswith('/oauth/token')


@pytest.mark.parametrize('status', [400, 401, 403])
@patch.dict('os.environ', CREDS)
@patch('requests.post', return_value=TOKEN)
def test_main_raises_when_device_list_rejected(mock_post, status):
    '''
    Ensure a rejected device-list request fails the run as exactly TailscaleAuthError

    Fails without the 400/401/403 mapping on the device list: it is swallowed as transient.
    '''
    with patch('requests.get', return_value=response(status)), pytest.raises(TailscaleAuthError) as excinfo:
        main(State())

    assert type(excinfo.value) is TailscaleAuthError


@pytest.mark.parametrize('status', OTHER_4XX_STATUSES)
@patch.dict('os.environ', CREDS)
def test_main_raises_api_error_when_token_endpoint_missing(status):
    '''
    Ensure a permanent non-authentication token-endpoint failure raises exactly TailscaleApiError,
    not its TailscaleAuthError subclass

    Fails without the other-4xx mapping: a 404 passes raise_for_status' HTTPError into the
    transient handler and the run reports zero updates.
    '''
    with patch('requests.post', return_value=response(status)), pytest.raises(TailscaleApiError) as excinfo:
        main(State())

    assert type(excinfo.value) is TailscaleApiError
    assert not isinstance(excinfo.value, TailscaleAuthError)


@pytest.mark.parametrize('status', OTHER_4XX_STATUSES)
@patch.dict('os.environ', CREDS)
@patch('requests.post', return_value=TOKEN)
def test_main_raises_api_error_when_device_list_missing(mock_post, status):
    '''
    Ensure a permanent non-authentication device-list failure raises exactly TailscaleApiError,
    not its TailscaleAuthError subclass

    Fails without the other-4xx mapping: a 404 is swallowed as transient and reported as zero.
    '''
    with patch('requests.get', return_value=response(status)), pytest.raises(TailscaleApiError) as excinfo:
        main(State())

    assert type(excinfo.value) is TailscaleApiError
    assert not isinstance(excinfo.value, TailscaleAuthError)


@pytest.mark.parametrize('body', MALFORMED_TOKEN_BODIES)
@patch.dict('os.environ', CREDS)
def test_main_raises_api_error_when_token_malformed(body):
    '''
    Ensure a malformed successful token response raises exactly TailscaleApiError

    Fails without the token-shape guard: invalid JSON enters the transient RequestException
    handler, and a valid non-object or non-string payload reaches the device-data handler instead.
    '''
    with patch('requests.post', return_value=response(200, body)), pytest.raises(TailscaleApiError) as excinfo:
        main(State())

    assert type(excinfo.value) is TailscaleApiError
    assert not isinstance(excinfo.value, TailscaleAuthError)


@pytest.mark.parametrize('failure', TRANSIENT_FAILURES)
@patch.dict('os.environ', CREDS)
@patch('informa.plugins.tailscale_dns.raise_alarm')
def test_main_tolerates_transient_token_failure(mock_alarm, failure):
    '''
    Ensure a token-endpoint outage is left to the next scheduled run without an alarm

    Fails without the transient path: an outage raises or alarms instead of returning 0.
    Fails without the 5xx boundary: making check_auth's 500 bound inclusive raises TailscaleApiError.
    '''
    with patch('requests.post', **failure):
        assert main(State()) == 0

    mock_alarm.assert_not_called()


@pytest.mark.parametrize('failure', TRANSIENT_FAILURES)
@patch.dict('os.environ', CREDS)
@patch('informa.plugins.tailscale_dns.raise_alarm')
def test_main_tolerates_transient_device_list_failure(mock_alarm, failure):
    '''
    Ensure a device-list outage is left to the next scheduled run without an alarm

    Fails without the transient path: an outage raises or alarms instead of returning 0.
    Fails without the 5xx boundary: making check_auth's 500 bound inclusive raises TailscaleApiError.
    '''
    with patch('requests.post', return_value=TOKEN), patch('requests.get', **failure):
        assert main(State()) == 0

    mock_alarm.assert_not_called()


def test_permanent_errors_follow_framework_contract():
    '''
    Ensure permanent Tailscale failures use the framework and plugin error hierarchy

    Fails without the error bases: removing AppError from TailscaleApiError or
    TailscaleApiError from TailscaleAuthError leaves the corresponding assertion red.
    '''
    assert issubclass(TailscaleApiError, AppError)
    assert issubclass(TailscaleAuthError, TailscaleApiError)


@pytest.mark.parametrize('status, body, expected_error', [
    pytest.param(401, '{"error": "invalid_client"}', TailscaleAuthError, id='token-401'),
    pytest.param(404, '{"error": "not_found"}', TailscaleApiError, id='token-404'),
    pytest.param(200, 'not json', TailscaleApiError, id='token-invalid-json'),
])
def test_execute_alarms_without_advancing_state(status, body, expected_error, state_dir):
    '''
    Ensure token-endpoint failures reach the framework alarm without advancing in-memory or
    persisted run metadata; the failure record is the only state change

    Fails without the execute boundary contract: a failure reports a successful run and overwrites
    last_run/last_count on disk, or persists partial plugin work.
    '''
    import json

    state_file = state_dir / f'{tailscale_dns.__name__}.json'
    state_file.write_text('{"last_run": "2026-12-23T00:00:00+11:00", "last_count": 7, "tailnet": {"trevor": "100.64.0.1"}}')

    plugin = InformaPlugin(tailscale_dns)
    plugin.refresh_metadata()
    last_run_before = plugin.last_run
    last_count_before = plugin.last_count

    with (
        patch.dict('os.environ', CREDS),
        patch('requests.post', return_value=response(status, body)),
        patch('informa.lib.plugin.raise_alarm') as mock_alarm,
    ):
        result = plugin.execute()

    assert result.count is None
    assert type(result.error) is expected_error
    mock_alarm.assert_called_once()
    assert plugin.last_run == last_run_before
    assert plugin.last_count == last_count_before

    persisted = json.loads(state_file.read_text())
    assert persisted['last_run'] == '2026-12-23T00:00:00+11:00'
    assert persisted['last_count'] == 7
    assert persisted['tailnet'] == {'trevor': '100.64.0.1'}
    assert persisted['last_error'].startswith(f'{expected_error.__name__}: ')
    assert persisted['last_error_at']
