# threaded-task-safety — report

**Last stage:** implement · **Next:** review (targeted check recommended) · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 21/21 ✓ · review 1: Changes required → fixes applied ✓ · archive —

All tasks are ticked, including the two review-1 fix tasks (R1.1, R1.2). R1.3 was fixed in
place by the review round and verified still present (`test_plugin.py`'s
`TestCliOutputIsolation` focused cases with mutation comments).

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
- [implement R1.1] Overlapping captures set the logger to the most verbose of the active captures' levels (`min` of the tracked levels), recomputed on every exit — over per-entrant overwrite with count-only restore, which left the last entrant's level in place and suppressed the more verbose capture's records; still inside record `0018`'s contract (exact original level restored on the last exit, in `finally`, either order, exceptional exits)
- [implement R1.2] The last capture exit restores `sys.stdout` but keeps `_stdout_base` referenced — over clearing it, which made a router reference retained across that exit drop its writes (`return len(s)`); the next capture entry re-saves the base, so no stale reference survives into a new capture. Still inside record `0018`'s contract (every non-capturing thread's write reaches the saved underlying stream)

## Implementation Complete: review-1 fixes

Pre-existing unrelated `docker-compose.yml` and `slsk_migrate.py` changes remain untouched and uncommitted.

**Change:** threaded-task-safety
**Progress:** 21/21 tasks complete ✓ (R1.1, R1.2 this session; R1.3 verified in place from review 1)

### Completed This Session
- [x] R1.1 Overlapping logger captures keep their requested level effective until their own exit — `capture_plugin_logs` tracks active capture levels per logger, sits the logger at `min` of them, recomputes on each exit, and restores the exact original level on the last exit; regression tests in both exit orders (`TestCapturePluginLogsOverlappingLevels`), each confirmed red against the pre-fix code (`Fails without the min-of-active-levels guard: …` comment)
- [x] R1.2 Retained routing-stream writes reach the saved underlying stream across the last capture exit — the teardown no longer clears `_stdout_base`; synchronised regression test `test_retained_router_writes_reach_saved_stream_after_last_exit`, confirmed red against the pre-fix code (`Fails without the retained-base guard: …` comment)
- [x] R1.3 verified still in place: the five focused stdout/local-dispatch cases with mutation comments from review 1's route-A fix

### Recommended Test Plan
- Full gate: `make lint`, `make check`, `make test` (316 passed), `make typecheck` (25 source files) — all green this session
- Narrower re-run of the touched surface: `hatch run test:test test/test_plugin_hsbc_statements.py test/test_plugin.py::TestCliOutputIsolation`
- Manual: run two concurrent CLI commands against one plugin and confirm each response holds only its own output; a response body still holds partial output after an in-command error

### Review Recommendation

**Skip the round — run the targeted check instead: `hatch run test:test test/test_plugin_hsbc_statements.py test/test_plugin.py::TestCliOutputIsolation`** (`next-scope: targeted`)

Conditions unmet: 0 of 4. Provenance: this session's work is the prior review's own R1.1–R1.2 fixes, so a following round could block only on a user-observable defect — the round's conclusion is largely predetermined, which is why the targeted check replaces it rather than a full round.

| Signal | This session |
|---|---|
| Production lines changed | ≈15 in `informa/lib/utils.py` (2 deletions, rest reworked in place) |
| New mechanism, interface or module boundary | none — both fixes stay inside `capture_plugin_logs` and `_ThreadRoutingStream` |
| Guards added, and mutation-proven red | 2 of 2 (min-of-active-levels; retained-base), both seen red before the fix |
| Behaviours promised, and pinned by a named test | 2 of 2 findings' behaviours pinned (3 tests, both exit orders) |
| Provenance of this session's work | prior review's R1.1–R1.2 |
| Artifact volume | ≈130 lines across the change's artifacts this session |

**What would change this:** a red targeted check, or a reading of the two `Fails without …` mutations that shows a third unguarded edge (e.g. `_stdout_base` re-save racing a retained router into a new capture).

All tasks complete. Next: review — targeted: the capture concurrency classes.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
| 2026-12-23 | review-proposal | Refine; 8 findings corrected, 19/19 tasks open | |
| 2026-12-23 | implement | 19/19 tasks complete; gate green each group | 38c0c29, 0642780, 78e50e5, aee053e, 204dffb |
| 2026-12-23 | review | Review 1 Changes required; R1.3 fixed, R1.1–R1.2 open | 8f52caa |
| 2026-12-23 | implement | R1.1–R1.2 fixed, 21/21 complete; gate green; coverage checks not declared in PROJECT.md | (this commit) |
