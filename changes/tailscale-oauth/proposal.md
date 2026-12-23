# tailscale-oauth

## Why

The Tailscale DNS plugin authenticates with a long-lived static API token, and an expired or
revoked token is treated as a successful run: the fetch logs an error, returns `None`, and `main`
returns `0`, so `last_run` advances without sending an alarm. Tailscale OAuth clients keep a
non-expiring secret only until it is revoked and exchange it for a one-hour access token, while
authentication failures should fail the run and reach the existing alarm path.

## What Changes

- **BREAKING** Replace `TAILSCALE_API_KEY` with `TAILSCALE_OAUTH_CLIENT_ID` and
  `TAILSCALE_OAUTH_CLIENT_SECRET`. Each run exchanges the OAuth client credentials at
  `/api/v2/oauth/token` for a one-hour access token, then uses that token for the device list. No
  token cache is kept because the task runs every 30 minutes.
- Raise `TailscaleAuthError` when credentials are missing, rejected, or lack the device-list scope,
  so `InformaPlugin.execute` alarms and leaves `last_run` and `last_count` unchanged.
- Raise `TailscaleApiError` for permanent non-authentication failures — other 4xx responses such as
  a wrong endpoint returning 404, and a malformed successful token response — instead of reporting
  zero updates.
- Keep timeouts, connection failures, 429 rate limits, and 5xx responses as transient: log and wait
  for the next scheduled run without emailing an alarm.
- Add unit tests for the OAuth exchange and failure classification, including execution-path
  tests that prove authentication, permanent API, and malformed-token failures alarm without
  advancing in-memory or persisted state.
- Amend architecture record `0010` to name the OAuth environment variables in place of
  `TAILSCALE_API_KEY`.

## Impact

- Affected: `informa/plugins/tailscale_dns.py`, `test/test_plugin_tailscale_dns.py`, and
  `docs/decisions/0010-configuration-and-secrets.md`.
- Dependencies: none added or changed.
- Operational: before deploying, create a Tailscale OAuth client with `devices:core:read`, add
  `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET` to `.secrets`, remove
  `TAILSCALE_API_KEY`, rebuild the image, and recreate the container. The client secret remains
  valid until revoked. A rejected credential emails an alarm every 30 minutes until fixed because
  alarm throttling is unchanged.
- Deliberately out of scope: Gandi access-token lifetime and silent update failures, duplicate
  hostname collisions, devices without IPv4 blocking the batch, stale DNS records for removed or
  renamed devices, and reconciliation against live Gandi DNS. These are existing plugin defects
  for a follow-up change.
