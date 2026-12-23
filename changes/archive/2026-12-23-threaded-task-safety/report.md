# threaded-task-safety — report

**Last stage:** archive · **Next:** done · **State:** done
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 21/21 ✓ · review 1: Changes required → fixes applied ✓ · review 2: Approved ✓ · archive ✓ — archived to `changes/archive/2026-12-23-threaded-task-safety/`

## Waiting on you

Nothing — the change is archived.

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
- [implement R1.1] Overlapping captures set the logger to the most verbose of the active captures' levels (`min` of the tracked levels), recomputed on every exit — over per-entrant overwrite with count-only restore, which left the last entrant's level in place and suppressed the more verbose capture's records; still inside record `0018`'s contract (exact original level restored on the last exit, in `finally`, either order, exceptional exits)
- [implement R1.2] The last capture exit restores `sys.stdout` but keeps `_stdout_base` referenced — over clearing it, which made a router reference retained across that exit drop its writes (`return len(s)`); the next capture entry re-saves the base, so no stale reference survives into a new capture. Still inside record `0018`'s contract (every non-capturing thread's write reaches the saved underlying stream)

## Archive Complete

**Change:** threaded-task-safety
**Archived to:** changes/archive/2026-12-23-threaded-task-safety/
**Tasks:** 21/21
**Review:** review.md present (round 2, Approved)
**Decisions:** `0018` written (accepted); `0010` amended (`REQUESTS_CA_BUNDLE` sentence), amendment block and index row verified

Notes: `{invariants}` is not declared in `PROJECT.md`, so the invariant-index check was not run and the index rows were not checked mechanically.

## Review 2 Complete: threaded-task-safety

**Verdict:** Approved
**Findings:** 0 (Proposal: 0, Quality: 0, Security: 0, Tests: 0)
**Fixed in this commit:** 0 (route A — tests and docs, gate green)
**Tasks written:** 0 (route B — bugs and proposal-adherence defects)
**Awaiting your decision:** 0 (route C — design, or the proposal itself)
**Review-derived:** 0 of 0 (against work no proposal asked for; user-observable: 0)
**Deferred:** 0 (structural cleanups; neither fixed nor tasked)
**Grounding:** gate passed; coverage gaps per module not declared; guards mutated 9
**Written:** review.md (Review 2) — 27 lines against design.md's 137

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
| 2026-12-23 | review-proposal | Refine; 8 findings corrected, 19/19 tasks open | |
| 2026-12-23 | implement | 19/19 tasks complete; gate green each group | 38c0c29, 0642780, 78e50e5, aee053e, 204dffb |
| 2026-12-23 | review | Review 1 Changes required; R1.3 fixed, R1.1–R1.2 open | 8f52caa |
| 2026-12-23 | implement | R1.1–R1.2 fixed, 21/21 complete; gate green; coverage checks not declared in PROJECT.md | 967f07c |
| 2026-12-23 | review | Review 2 Approved; targeted check, nine mutations and full gate green; no findings | 70ba778 |
| 2026-12-23 | archive | moved to changes/archive/2026-12-23-threaded-task-safety/; 21/21 verified; `0018` accepted, `0010` amendment verified; `{invariants}` not declared | (this commit) |
