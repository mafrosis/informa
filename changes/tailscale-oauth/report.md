# tailscale-oauth — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 0/5 · review — · archive —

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

Ready for `/wf-implement`.

**Checks:** `make lint` passed (26 files unchanged), `make check` passed, and `make test` passed
(223 tests). The `informa/` conditional `make typecheck` gate was not run for this Markdown-only
review commit; task 1.5 requires it with the implementation gate.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 1 group, 4 tasks | (proposal commit) |
| 2026-12-23 | review-proposal | Refine — 4 findings closed; 1 group, 5 tasks | (review-proposal commit) |
