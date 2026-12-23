# tailscale-oauth — test plan

## Automated (all green at the implement commit)

- `make test` — 256 passed, including the 33 new tests in `test/test_plugin_tailscale_dns.py`:
  - OAuth exchange: form-encoded credentials to `/api/v2/oauth/token`, bearer header on the device
    list, linux devices with an IPv4 address returned (`test_fetch_devices_exchanges_client_credentials`)
  - Missing credentials (none, ID only, secret only), token-endpoint 400/401/403, and device-list
    400/401/403 raise `TailscaleAuthError` through `main`
  - Token-endpoint and device-list 404/409/418 raise exactly `TailscaleApiError` (not its
    `TailscaleAuthError` subclass)
  - Malformed token responses (invalid JSON, array/string payload, missing, empty, or non-string
    `access_token`) raise exactly `TailscaleApiError`
  - Connection errors, timeouts, 429, and 503 on either request return 0 from `main` without
    calling `tailscale_dns.raise_alarm`
  - `InformaPlugin.execute` boundary (`test_execute_alarms_without_advancing_state`): token 401,
    404, and invalid JSON each produce `ExecutionResult.count is None`, the exact error class, one
    alarm call, unchanged in-memory `last_run`/`last_count`, and a byte-identical persisted state
    file
- `make lint`, `make check` — ruff clean (in place reformat of the new test file applied)
- `make typecheck` — mypy clean, 25 source files

## Manual (deployment, per design.md Migration Plan)

1. Create a Tailscale OAuth client with only `devices:core:read`; record client ID and secret.
2. Add `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET` to `.secrets`; remove
   `TAILSCALE_API_KEY`.
3. Rebuild the image, recreate the container, then run `informa plugin tailscale_dns run` and
   confirm it completes without an authentication error.
4. Failure drills (optional, in a staging container with the client secret revoked): a rejected
   client should email an alarm and leave `last_run`/`last_count` unchanged; a wrong
   `TAILSCALE_API` endpoint or an unscoped client behaves the same.
5. Rollback: restore the previous image and `TAILSCALE_API_KEY` if not yet revoked. Plugin state
   format is unchanged.
