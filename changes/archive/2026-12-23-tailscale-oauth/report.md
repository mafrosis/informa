# tailscale-oauth — report

**Last stage:** archive · **Next:** done · **State:** done
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 5/5 ✓ · review 1: Approved with fixes applied ✓ · archive ✓

The OAuth migration and permanent-failure alarms are implemented as proposed. Review 1 found four test-evidence gaps, all closed with test-only changes: missing credentials cannot fall through to HTTP, HTTP 500 stays transient, the exception hierarchy is pinned, and the token request requires its timeout. No production edits or `RN.X` tasks remain.

## Waiting on you

Nothing — the change is archived and done.

## Decisions and trade-offs

- [propose] Exchange OAuth client credentials on every run with no token cache — over keeping the static API key or caching a one-hour token, because the task runs every 30 minutes and caching adds expiry state for little benefit
- [propose] Represent permanent failures as `TailscaleApiError`/`TailscaleAuthError` `AppError` subclasses and keep network/retryable HTTP failures on the `None`/0 path — over direct `raise_alarm` or a generic `AppError`, because the framework then alarms without advancing state while outages wait for the next run
- ~~[propose] Test the authentication failure through `InformaPlugin.execute` — over `main`-only tests, because it proves the alarm is called and `last_run`/`last_count` do not advance~~
- [propose] Leave alarm throttling and auto-disable out of scope — over stateful suppression, because that is a separate operational design; a revoked client will email every 30 minutes until fixed
- [propose] Amend `0010-configuration-and-secrets` for the OAuth environment variables and owe no new durable record — because the decisions stay local to the Tailscale plugin and the existing alarm/configuration contracts stand
- [review-proposal] Exercise token-endpoint 401, 404, and invalid JSON through `InformaPlugin.execute` and compare existing in-memory and persisted metadata — over testing authentication only or checking a new plugin's defaults, because each new failure category must alarm without overwriting state
- [review-proposal] Require a token JSON object with a non-empty string `access_token` and convert JSON/shape failures inside `fetch_access_token` — over relying on the outer `RequestException` handler, because invalid JSON otherwise enters the transient path and valid non-object payloads need consistent permanent classification
- [review-proposal] Mark `0004`, `0006`, `0011`, `0015`, and `0016` checked with no amendment owed — because their `InformaPlugin`/`main`, run-metadata, and `STATE_DIR` decisions remain unchanged; `0010` remains the only planned amendment
- [implement] Name the local status bounds `HTTP_CLIENT_ERROR_MIN`/`HTTP_CLIENT_ERROR_MAX`/`HTTP_TOO_MANY_REQUESTS` in the plugin rather than suppressing `PLR2004` — because the Makefile lint gate flags magic values in comparisons and the named bounds read as the design's classification

## Archive Complete

**Change:** tailscale-oauth
**Archived to:** changes/archive/2026-12-23-tailscale-oauth/
**Tasks:** 5/5
**Review:** review.md present (Review 1: Approved with fixes applied, 4 test-only findings closed)
**Decisions:** 0010-configuration-and-secrets amended (env examples → `TAILSCALE_OAUTH_CLIENT_ID`/`TAILSCALE_OAUTH_CLIENT_SECRET`); no new durable record owed — the design's decisions stay local to the `tailscale_dns` plugin. No invariants index declared, so no invariant rows were checked mechanically.

## Review 1 Complete: tailscale-oauth

**Verdict:** Approved with fixes applied
**Findings:** 4 (Proposal: 0, Quality: 0, Security: 0, Tests: 4)
**Fixed in this commit:** 4 (route A — test-only, gate green)
**Tasks written:** 0 (route B)
**Awaiting your decision:** 0 (route C)
**Review-derived:** 0 of 4 (user-observable: 0)
**Deferred:** 0
**Grounding:** gate green (259 tests, mypy clean); coverage gaps unavailable for each module because no coverage commands are declared; 12 guards/contracts mutated, all red after fixes
**Written:** review.md (Review 1) — 29 lines against design.md's 133

Next: archive.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 1 group, 4 tasks | 6c2cf8f |
| 2026-12-23 | review-proposal | Refine — 4 findings closed; 1 group, 5 tasks | 767867f |
| 2026-12-23 | implement | 5/5 tasks, gate green (256 tests, mypy clean) | 049a5d2 |
| 2026-12-23 | review | Approved with fixes applied — 4 test-only findings closed; no RN tasks | 08e0931 |
| 2026-12-23 | archive | moved to changes/archive/2026-12-23-tailscale-oauth/ — 5/5 tasks verified, review gate satisfied | (this commit) |
