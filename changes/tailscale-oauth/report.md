# tailscale-oauth — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 5/5 ✓ · review — · archive —

All five tasks of the single group "1. OAuth migration and failure classification" are complete:
`TAILSCALE_API_KEY` is replaced by `TAILSCALE_OAUTH_CLIENT_ID`/`TAILSCALE_OAUTH_CLIENT_SECRET`,
exchanged for a one-hour access token on every run; permanent non-authentication failures and
malformed token responses now raise `TailscaleApiError`/`TailscaleAuthError` (`AppError`
subclasses) so `InformaPlugin.execute` alarms without advancing `last_run`/`last_count`; timeouts,
connection errors, 429, and 5xx stay on the quiet `None`/0 path; ADR `0010` is amended.

## Waiting on you

Nothing — the flow is running or done.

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

## Proposal Review Complete: tailscale-oauth

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 4 (assumptions, tasks, decisions, grounding)
**Tasks:** +1 / -0 (5)
**Revisions:** `proposal.md`, `design.md`, `tasks.md` — complete malformed-token handling, exact
failure-class assertions, framework alarm coverage with persisted-state comparison, corrected
current-alarm/transient descriptions, and complete ADR symbol accounting
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (5)

## Implementation Complete

**Change:** tailscale-oauth
**Progress:** 5/5 tasks complete ✓

### Completed This Session
- [x] 1.1 Direct tests: OAuth exchange, credential/status classification, malformed tokens, transient failures
- [x] 1.2 Parameterized `InformaPlugin.execute` boundary test with temp `STATE_DIR`, in-memory and persisted state compared
- [x] 1.3 OAuth migration and failure classification in `informa/plugins/tailscale_dns.py`
- [x] 1.4 ADR `0010` amendment block and OAuth environment examples; `README.md` row still `Accepted (amended)`
- [x] 1.5 Gate run and group commit

### Gates

- `make lint` ✓ (fixed 4 findings: DOC502 Raises entry, 3× PLR2004 via named constants)
- `make check` ✓
- `make test` ✓ — 256 passed (33 new), tests confirmed red before implementation (collection
  ImportError on `TailscaleApiError`)
- `make typecheck` ✓ — mypy clean, 25 source files
- `{coverage}`/`{coverage-gaps}`: not declared in `PROJECT.md` — check unavailable, skipped

### Recommended Test Plan

- `make test` (256 tests; the 33 new ones in `test/test_plugin_tailscale_dns.py` cover exchange,
  classification, malformed tokens, transient failures, and the execute boundary)
- `make lint` && `make check` && `make typecheck`
- Manual deployment drills: rotate to OAuth credentials in `.secrets`, run
  `informa plugin tailscale_dns run`; optionally revoke the client to see the alarm path

Full plan in `test_plan.md`.

### Review Recommendation

**Review, scoped to surface `informa/plugins/tailscale_dns.py` and its new tests**

Conditions unmet: 1 of 4 — the production diff is small (≈70 lines across one module plus one test
file) and every behaviour the proposal promised is pinned by a named test, but the new failure
classification guard's tests are verified only at their claim level (no mutation run of
`check_auth`'s branches was executed this session), and `check_auth` is a new classification
mechanism on a module no review has yet read.

| Signal | This session |
|---|---|
| Production lines changed | ≈70 (82 insertions, 12 deletions in one module) |
| New mechanism, interface or module boundary | `TailscaleApiError`/`TailscaleAuthError` + `check_auth`/`fetch_access_token`, local to the plugin |
| Guards added, and mutation-proven red | 1 classification guard; red at collection, no per-branch mutation run |
| Behaviours promised, and pinned by a named test | 9 of 9 (exchange, missing creds, rejected token, rejected device list, other-4xx both endpoints, malformed token, transient token, transient device list, execute boundary) |
| Provenance of this session's work | proposal's What Changes (not review-derived) |
| Artifact volume | ≈250 lines across the change's artifacts |

**What would change this:** a per-branch mutation run of `check_auth` (invert each status class)
coming back red-with-restore would close the one unmet condition and make the targeted check
sufficient.

All tasks complete. Next: review — scoped to `informa/plugins/tailscale_dns.py` and
`test/test_plugin_tailscale_dns.py`.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 1 group, 4 tasks | (proposal commit) |
| 2026-12-23 | review-proposal | Refine — 4 findings closed; 1 group, 5 tasks | (review-proposal commit) |
| 2026-12-23 | implement | 5/5 tasks, gate green (256 tests, mypy clean) | (implement commit) |
