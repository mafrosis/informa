# tailscale-oauth — design

## Context

`tailscale_dns.fetch_tailscale_devices` currently authenticates the device-list request with the
static `TAILSCALE_API_KEY` and returns `None` on every request failure. `tailscale_dns.main` maps
that result to `0`, so `InformaPlugin.execute` treats an expired or revoked credential as a
successful run and advances `last_run` without an alarm. The plugin currently handles some device
format failures by calling `raise_alarm` directly and returning `None`; this change leaves that
existing path unchanged.

The OAuth migration replaces the static key with client credentials exchanged for a one-hour
access token. The review of the proposed patch identified three gaps to close in the same change:
permanent non-authentication responses such as 404 still pass through `raise_for_status` and are
swallowed as transient, malformed token responses are either swallowed or mislabelled as device
format errors, and the new failure path is not tested through `InformaPlugin.execute`.

The Gandi failures, hostname collisions, missing-IPv4 devices, stale records, and live-DNS drift
remain separate plugin defects.

## Goals / Non-Goals

**Goals**

- Exchange `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET` for an access token on
  each run, then list devices with that bearer token.
- Make missing or rejected credentials fail the run as an `AppError` so the existing alarm fires
  and state is not advanced.
- Classify permanent non-authentication failures and malformed token responses as alarms, while
  keeping timeouts, connection failures, 429s, and 5xx responses quiet until the next run.
- Pin the behavior with direct tests and an `InformaPlugin.execute` integration test.

**Non-Goals**

- Changing Gandi authentication or DNS record synchronization.
- Resolving duplicate hostnames, devices without an IPv4 address, or record cleanup.
- Adding alarm throttling, token caching, retries inside one run, or a new configuration file.
- Changing how malformed device-list payloads are handled beyond the existing format-error path.

## Decisions

1. **OAuth client credentials are exchanged on every run without caching.** `fetch_access_token`
   posts form-encoded `client_id` and `client_secret` to
   `https://api.tailscale.com/api/v2/oauth/token`, validates the token payload, and returns the
   bearer token used by `fetch_tailscale_devices`. The task runs every 30 minutes and the token
   lasts one hour, so caching would add expiry and thread-safety state for little benefit.
   *Alternative rejected*: keeping the static API key — it expires and cannot be scoped to the
   device-list read like an OAuth client.

2. **Permanent failures use plugin-specific `AppError` subclasses.** `TailscaleApiError(AppError)`
   names a permanent API or response failure; `TailscaleAuthError(TailscaleApiError)` names
   missing, rejected, or insufficiently scoped credentials. `check_auth` raises
   `TailscaleAuthError` for 400, 401, and 403, raises `TailscaleApiError` for other 4xx statuses
   except 429, and lets `raise_for_status` handle 5xx and 429 for the transient path. A malformed
   successful token response (invalid JSON, a non-object payload, missing `access_token`, or a
   non-string/empty token) raises exactly `TailscaleApiError` from `fetch_access_token` instead of
   reaching the device-data `KeyError` handler or being caught as a `RequestException`. JSON
   decoding and token-shape failures are converted inside `fetch_access_token` because
   `requests.exceptions.JSONDecodeError` is itself a `RequestException`.
   *Alternative rejected*: calling `raise_alarm` directly and returning `None` — it bypasses the
   framework's state/error semantics and reports success. *Alternative rejected*: a single generic
   `AppError` — tests and operators cannot distinguish credential failures from a URL/configuration
   failure.

3. **Network and retryable HTTP request failures remain transient.** `fetch_tailscale_devices`
   catches `requests.RequestException` after `check_auth` has converted permanent statuses, logs
   the transient failure, and returns `None`; `main` returns 0 for the next scheduled attempt. 429
   is intentionally in this transient set, as are timeouts, connection errors, and 5xx responses.
   `fetch_access_token` converts JSON decoding and token-shape errors to `TailscaleApiError` before
   the transient handler can see them. Existing device-list payload handling is otherwise
   unchanged, as the Non-Goals state.
   *Alternative rejected*: retrying within the run — the scheduler already retries every 30
   minutes and inline retries would lengthen a hung run.

4. **The execution contract is tested at the framework boundary.** A parameterized test constructs
   an `InformaPlugin` around the real `tailscale_dns` module with a temporary `STATE_DIR`, seeds a
   `State` with known metadata, and calls `refresh_metadata`. It drives token-endpoint 401, 404,
   and invalid-JSON responses through `execute()` while patching `informa.lib.plugin.raise_alarm`.
   It asserts `ExecutionResult.count` is `None`, `ExecutionResult.error` has the expected exact
   class, the alarm is called once, neither in-memory `last_run` nor `last_count` advances, and the
   persisted state file remains unchanged. *Alternative rejected*: testing `main` alone or checking
   only a new plugin's default metadata — neither proves each new failure category reaches the
   framework alarm without overwriting existing state.

5. **Alarm throttling remains out of scope.** A revoked OAuth client will raise every 30 minutes
   and send an email each time until fixed. This is accepted for now because it makes the failure
   visible and does not add stateful suppression or automatic plugin disabling to this change.
   *Alternative rejected*: stateful alarm suppression or auto-disable — a separate operational
   design with its own state and recovery rules.

**Decision records accounted for.** `0010-configuration-and-secrets` currently lists
`TAILSCALE_API_KEY` as an environment example; this change replaces that example with the OAuth
variables and adds an amendment block under Status, while the index row already reads
`Accepted (amended)`. `0008-alarms-and-telemetry` and `0014-cli-client-server-contract` describe
the `AppError`/`raise_alarm`/`InformaPlugin.execute` behavior this change relies on and are not
changed. Records `0003`, `0005`, `0007`, `0009`, and `0013` also mention `InformaPlugin.execute`;
none of their statements are made false. `0004-fastapi-as-plugin-surface` and
`0016-isolate-plugin-load-and-lifecycle-failures` mention `InformaPlugin` and `main`; their plugin
surface and lifecycle decisions are unchanged. `0006-plugin-discovery-and-lifecycle` and
`0015-server-owned-durable-plugin-state` mention `last_run`/`last_count`; their construction and
metadata-refresh decisions stand, and the boundary test seeds and rereads persisted state
explicitly rather than assuming construction loads it. `0011-deployment-and-network-trust-model`
mentions `STATE_DIR`; the temporary test override does not change the Compose deployment it
records. No new durable decision record is owed: the choices are local to the Tailscale plugin and
its existing configuration and alarm contracts. The project declares no invariants index, so there
are no invariant rows to check or add.

## Risks / Trade-offs

- [A revoked OAuth client emails every 30 minutes] → accepted and documented; the operator must
  revoke/rotate or disable the plugin to stop it.
- [The OAuth client secret is long-lived] → grant only `devices:core:read`, keep it in `.secrets`,
  and revoke it on suspected exposure.
- [Permanent endpoint or configuration errors now alarm instead of silently succeeding] → this is
  the intended failure behavior; tests cover 404 and malformed token payloads.
- [OAuth behavior is verified only with mocked HTTP, not the live API] → deployment setup requires
  a manual `informa plugin tailscale_dns run` after updating `.secrets` and recreating the
  container.

## Migration Plan

1. In Tailscale's Trust credentials → Credential → OAuth screen, create a client with only
   `devices:core:read` and record its client ID and secret.
2. Add `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET` to `.secrets` and remove
   `TAILSCALE_API_KEY`; the compose service already loads `.secrets` through `env_file`.
3. Deploy the new image and recreate the container, then run
   `informa plugin tailscale_dns run` and confirm it completes without an authentication error.
4. Rollback restores the previous image and `TAILSCALE_API_KEY` (if it has not been revoked).
   Plugin state format is unchanged, so no state migration is required.

## Open Questions

None.
