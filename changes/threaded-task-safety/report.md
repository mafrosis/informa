# threaded-task-safety — report

**Last stage:** review · **Next:** implement · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 19/19 ✓ · review 1: Changes required · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] `slsk.get_client` passes `CA_CERT` to its own client's session — over keeping the temporary `REQUESTS_CA_BUNDLE` swap, because process environment is shared by every thread; record `0018`
- [propose] Direct state-writing CLI commands fail fast with `PluginAlreadyRunning` through a non-blocking guard — over blocking on the lock, which would queue an edit past the CLI's 15-second timeout behind a scheduled run; record `0018`
- ~~[propose] `slsk.verify_completed --dry-run` and read-only commands stay unlocked — over locking every state read, because atomic state reads are already safe~~
- [propose] CLI stdout is captured by a thread-scoped routing stream — over process-wide `redirect_stdout`, which lets concurrent commands capture each other's output, and over serialising captures, which would block other CLI commands behind a long `run`; record `0018`
- [propose] `capture_plugin_logs` filters log records to the capturing thread and reference-counts the logger level — over serialising whole captures, which would make one statement import wait on the other's import and email, and over per-context level restore, which races; record `0018`
- [propose] Decision `0018` is written and `0010` is amended for the `REQUESTS_CA_BUNDLE` sentence — the shared-state contract outlives this change, while the remaining implementation decisions are local to it
- [review-proposal] The execution guard is acquired before the first load or side effect and held through the full write, and its contract is process-local — over guarding only the write or implying coordination with `--local` and other processes, which would leave the stale-state race or overclaim the boundary; record `0018`
- [review-proposal] Only JSON-only reads rely on atomic replacement; dry-run feather-cache reads and cross-process writers remain explicit residual risks — over the struck-through claim that every unlocked read is already safe, with those reader/cross-process mechanisms staying outside the direct-writer objective; record `0018`
- [review-proposal] Stdout routing uses thread-local buffers with locks only around installation/teardown, preserves buffers and restoration on every exit, and keeps CLI endpoints synchronous — over shared-registry writes or an async endpoint, which would add contention or invalidate thread attribution; record `0018`
- [review-proposal] Logger capture restores the exact level, including `NOTSET`, after either completion order; transient widening of other handlers and future helper-thread exclusion are recorded trade-offs — over claiming whole-logger isolation; record `0018`
- [review-proposal] TLS regression tests observe `REQUESTS_CA_BUNDLE` during mocked API calls — over post-return assertions, which the old restoring decorator would satisfy without fixing the race
- [review-proposal] Record `0018` carries all four durable contracts plus their boundaries and risks, and `0010` is the sole amendment — the design now explicitly accounts for every standing record that names its symbols
- [implement] `execution_guard` is a `@contextlib.contextmanager` method on `InformaPlugin` (not a property returning a guard object) — over a wrapper class, because the contextmanager defers the non-blocking acquire to `with`-entry exactly where commands need it and keeps mypy happy with one type
- [implement] `dans.validate`/`slsk.verify_completed` choose guard vs `contextlib.nullcontext()` from the flag at command entry — over branching inside the body, so a mutating command acquires before its first load as the design requires
- [implement] Record `0018` moved to `Accepted` at apply end, and the design's record-coverage list re-checked against all standing records — `0017` names no symbol the design uses; `0007`'s `CA_CERT` sentence describes the CLI client's `requests.post`, which is unchanged; `0011`'s CA mount stands

## Review 1 Complete: threaded-task-safety

Pre-existing unrelated `docker-compose.yml` and `slsk_migrate.py` changes remain untouched and uncommitted.

**Verdict:** Changes required
**Findings:** 3 (Proposal: 2, Quality: 0, Security: 0, Tests: 1)
**Fixed in this commit:** 1 (route A — five additive stdout/local-dispatch tests, gate green)
**Tasks written:** 2 (route B — R1.1 overlapping logger levels; R1.2 retained-router output loss)
**Awaiting your decision:** 0 (route C — none)
**Review-derived:** 0 of 3 (user-observable: 0)
**Deferred:** 0 (structural cleanups; neither fixed nor tasked)
**Grounding:** gate green (`make lint`, `make check`, 313 tests, mypy over 25 source files); coverage commands not declared; 14 added guards mutated
**Written:** review.md (Review 1) — 40 lines against design.md's 137

Next: implement R1.1 and R1.2, then review their fixes.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
| 2026-12-23 | review-proposal | Refine; 8 findings corrected, 19/19 tasks open | |
| 2026-12-23 | implement | 19/19 tasks complete; gate green each group | 38c0c29, 0642780, 78e50e5, aee053e, +1 (this commit) |
| 2026-12-23 | review | Review 1 Changes required; R1.3 fixed, R1.1–R1.2 open | this commit |
