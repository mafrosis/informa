# threaded-task-safety — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 19/19 ✓ · review — · archive —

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

## Implementation Complete: threaded-task-safety

**Change:** threaded-task-safety
**Progress:** 19/19 tasks complete ✓

### Completed This Session
- [x] 1.1–1.6 TLS verification scoped to `slsk.get_client`'s own `SlskdClient`; `slskd_ca_context` and its decorators deleted; record `0018` written (`Proposed`) and `0010` amended
- [x] 2.1–2.4 `InformaPlugin.execution_guard` (non-blocking, raises `PluginAlreadyRunning`) used by `execute` and all seven listed direct state-writers; `f1torrents.add_torrents` keeps the blocking lock (regression-pinned)
- [x] 3.1–3.3 `capture_cli_output` in `informa/lib/utils.py` — thread-routed writes, lock only at install/teardown, buffer readable after exit; `cli_handler` uses it; endpoint still synchronous
- [x] 4.1–4.3 `capture_plugin_logs` — per-thread handler filter, reference-counted exact level restore (including `NOTSET`) in both exit orders and after exceptions
- [x] 5.1–5.3 README operator notes (busy-plugin 409 behaviour, `CA_CERT` scoping); `0018` → `Accepted`; record coverage re-checked

### Recommended Test Plan
- `make test`, then the narrower touched-surface run and `make typecheck` — see `test_plan.md`
- Manual: issue `slsk rename-user` while a scheduled `slsk` run is in flight → expect 409; dry-run and read-only commands proceed; concurrent CLI commands each capture their own output

### Review Recommendation

**Review, scoped to the surface the new machinery lives on: `InformaPlugin.execution_guard`, `capture_cli_output`/`_ThreadRoutingStream` and `capture_plugin_logs` concurrency (`informa/lib/plugin.py`, `informa/lib/utils.py`), plus the four new concurrency test classes.**

Conditions unmet: 1 of 4 — the production diff is small and every guard added is mutation-proven red, but not every clause of the new behaviour is pinned by a named test per clause: the stdout routing's lock-free write path has concurrent-handler tests, yet the nested-capture (same thread twice) and `--local` dispatch paths of `capture_cli_output` are untested, and `sys.stdout` restoration when a sibling capture is still active mid-flight is asserted only indirectly.

| Signal | This session |
|---|---|
| Production lines changed | ~90 (net of deletions in `slsk.py`; plus ~120 new lines in `utils.py`/`plugin.py`) |
| New mechanism, interface or module boundary | yes — `InformaPlugin.execution_guard`, `capture_cli_output`/`_ThreadRoutingStream`, thread-filtered `capture_plugin_logs` |
| Guards added, and mutation-proven red | 3 of 3 (guard, thread routing, log filter/level restore — each seen red under mutation, restored) |
| Behaviours promised, and pinned by a named test | 4 of 4 classes of behaviour, clause-level gaps noted above |
| Provenance of this session's work | proposal's What Changes (no RN.X tasks) |
| Artifact volume | ~140 lines across the change's artifacts |

**What would change this:** a finding that the routing stream mishandles a real CLI command (e.g. `rich` output or an fd-1 writer), or a concurrency defect in the level bookkeeping — either would justify a full round instead of the scoped one.

All tasks complete. Next: review — scoped to the surface named above.

**Checks:** every group ran `{gate}` (`make lint`, `make check`, `make test`, `make typecheck`) before its commit; final suite 308 passed, mypy clean over 25 files.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
| 2026-12-23 | review-proposal | Refine; 8 findings corrected, 19/19 tasks open | |
| 2026-12-23 | implement | 19/19 tasks complete; gate green each group | 38c0c29, 0642780, 78e50e5, aee053e, +1 (this commit) |
