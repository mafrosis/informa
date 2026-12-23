import logging
import os
from dataclasses import dataclass, field
from typing import cast

import click
import requests

from informa import app
from informa.exceptions import AppError
from informa.lib import PluginAdapter, StateBase
from informa.lib.plugin import InformaPlugin
from informa.lib.utils import raise_alarm

logger = PluginAdapter(logging.getLogger('informa'))

TAILSCALE_API = 'https://api.tailscale.com/api/v2'

# HTTP status range which retrying cannot fix, excluding 429 rate limiting
HTTP_CLIENT_ERROR_MIN = 400
HTTP_CLIENT_ERROR_MAX = 500
HTTP_TOO_MANY_REQUESTS = 429


class TailscaleApiError(AppError):
    'Tailscale API request failed'


class TailscaleAuthError(TailscaleApiError):
    'Tailscale API authentication failed'


@dataclass
class Device:
    hostname: str
    ip: str


@dataclass
class State(StateBase):
    tailnet: dict[str, str] = field(default_factory=dict)


@app.task('every 30 minutes')
def run(plugin):
    plugin.execute()


def main(state: State) -> int:
    '''
    Main processing logic to update DNS records for Linux machines

    Returns:
        Number of DNS records updated
    '''
    devices = fetch_tailscale_devices()
    if not devices:
        return 0

    updated = 0
    for device in devices:
        # If current IP differs from informa state, update Gandi DNS and refresh state
        if state.tailnet.get(device.hostname) != device.ip and update_dns_record(device.hostname, device.ip):
            state.tailnet[device.hostname] = device.ip
            updated += 1
            logger.info('Updated %s.mafro.net -> %s', device.hostname, device.ip)

    return updated


def check_auth(resp: requests.Response) -> None:
    '''
    Raise for a Tailscale API response which retrying cannot fix

    Args:
        resp: Response from the Tailscale API

    Raises:
        TailscaleAuthError: If the credential was rejected, or lacks the required scope
        TailscaleApiError: For any other client error status which retrying cannot fix
    '''
    if resp.status_code in {400, 401, 403}:
        raise TailscaleAuthError(f'HTTP {resp.status_code} from {resp.url}')
    if HTTP_CLIENT_ERROR_MIN <= resp.status_code < HTTP_CLIENT_ERROR_MAX and resp.status_code != HTTP_TOO_MANY_REQUESTS:
        raise TailscaleApiError(f'HTTP {resp.status_code} from {resp.url}')
    resp.raise_for_status()


def fetch_access_token() -> str:
    '''
    Exchange the non-expiring OAuth client credentials for a one hour API access token

    Returns:
        Tailscale API access token

    Raises:
        TailscaleAuthError: If the credentials are missing or rejected
        TailscaleApiError: If the token response is malformed
    '''
    client_id = os.getenv('TAILSCALE_OAUTH_CLIENT_ID')
    client_secret = os.getenv('TAILSCALE_OAUTH_CLIENT_SECRET')
    if not client_id or not client_secret:
        raise TailscaleAuthError('TAILSCALE_OAUTH_CLIENT_ID and TAILSCALE_OAUTH_CLIENT_SECRET must be set')

    resp = requests.post(
        f'{TAILSCALE_API}/oauth/token',
        data={'client_id': client_id, 'client_secret': client_secret},
        timeout=10,
    )
    check_auth(resp)

    # Convert here, as requests.exceptions.JSONDecodeError is itself a RequestException
    try:
        payload = resp.json()
    except requests.JSONDecodeError as e:
        raise TailscaleApiError('Token endpoint returned invalid JSON') from e

    if not isinstance(payload, dict) or not isinstance(payload.get('access_token'), str) or not payload['access_token']:
        raise TailscaleApiError('Token endpoint response is malformed')
    return payload['access_token']


def fetch_tailscale_devices() -> list[Device] | None:
    '''
    Fetch devices from Tailscale API

    Returns:
        List of linux Device objects with an ipv4 address, or None if the request failed
    '''
    try:
        # Tokens last one hour and this runs every 30 minutes, so caching is not worthwhile
        access_token = fetch_access_token()

        resp = requests.get(
            f'{TAILSCALE_API}/tailnet/mafro.net/devices',
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=10,
        )
        check_auth(resp)

        # Return linux tailnet hosts as Device objects with an ipv4 address
        return [
            Device(device['hostname'], next(ip for ip in device['addresses'] if ':' not in ip))
            for device in resp.json().get('devices', [])
            if device.get('os', '') == 'linux'
        ]

    except requests.RequestException as e:
        logger.error('Failed to fetch Tailscale devices: %s', e)
        return None
    except (KeyError, StopIteration):
        raise_alarm(logger, 'Tailscale device data format changed!')
        return None


def update_dns_record(hostname: str, ip: str) -> bool:
    '''
    Update DNS record via Gandi API

    Returns:
        True if the DNS record was updated, otherwise False
    '''
    gandi_api_key = os.getenv('GANDI_API_KEY')
    if not gandi_api_key:
        logger.error('GANDI_API_KEY environment variable is not set')
        return False

    try:
        # PUT overwrites an existing hostname/type record
        resp = requests.put(
            f'https://api.gandi.net/v5/livedns/domains/mafro.net/records/{hostname}/A',
            headers={'Authorization': f'Bearer {gandi_api_key}'},
            json={'rrset_values': [ip], 'rrset_ttl': 300},
            timeout=10,
        )
        resp.raise_for_status()

    except requests.RequestException as e:
        logger.error('Gandi API failed for %s: %s', hostname, e)
        return False
    else:
        return True


@click.group(name='tailscale-dns')
def cli():
    'Tailscale DNS manager'


@cli.command
def current(plugin: InformaPlugin):
    'Show current DNS mappings'
    state = cast('State', plugin.load_state())
    for hostname, ip in state.tailnet.items():
        click.echo(f'{hostname}.mafro.net: {ip}')
