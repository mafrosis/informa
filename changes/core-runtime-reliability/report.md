# core-runtime-reliability — report

**Last stage:** implement · **Next:** review · **State:** running**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 55/55 ✓ · review 2: Approved · archive ✓

## Waiting on you

Nothing — Review 2 returned **Approved**: all `R1.x` fixes were verified by mutation, the gate is
green (192 tests), and no new findings remain. The change is archived.

Two decisions stand as proposed, and reversing either changes one task group: the remote server
stays the default when neither `--server` nor `INFORMA_SERVER` is given, and `run` stays a single
synchronous request with a 600-second default timeout rather than a polled job. A client timeout
does not cancel work already running on the server.

## Decisions and trade-offs

- [propose] Scheduled plugins run in threads through Rocketry's `execution` setting — over a hand-registered coroutine wrapper, because the framework already owns thread lifecycle and termination; recorded in 'Run plugins off the API event loop' when task 1.1 runs
- [propose] Plugins stop relying on the process working directory — required by thread execution, since a process-wide directory change would redirect handler threads and other plugins; record 'Run plugins off the API event loop'
- [propose] `kindle_gcal.main` awaits its screenshot — over fire-and-forget scheduling, which has no loop to schedule onto off the event loop; record 'Run plugins off the API event loop'
- [propose] One execution per plugin at a time, a second call refused — over waiting on a lock, which would block a CLI `run` behind a scheduled run for an unbounded time; record 'Run plugins off the API event loop'
- [propose] Server chosen by `--server`, then `INFORMA_SERVER`, then the existing remote default — over defaulting to a local server, which silently redirects every existing unqualified command; record 'Define the CLI client/server contract'
- [propose] `LOCAL` replaced by an explicit `--local` flag (BREAKING) — over keeping an environment variable decide whether a command runs in-process; record 'Define the CLI client/server contract'
- [propose] Long commands stay synchronous with per-command timeouts (`--timeout` 15 s, `run` 600 s) — over a background-job model with run IDs and polling, which needs job storage and status routes a single-user scheduler does not need; record 'Define the CLI client/server contract'
- [propose] Server-side failures become status codes with a message the client prints (400, 422, 409, 500) — over bare 404/500 responses, which hid the cause; record 'Define the CLI client/server contract'
- [propose] CLI routes belong to a loaded plugin, not an enabled one; only `run` is refused on a disabled plugin — over refusing every command, since inspecting state is what a user does before enabling; record 'Define the CLI client/server contract'
- [propose] `execute` returns an outcome; the CLI reports it without an alarm email — over alarming on every failure, because the CLI user is watching the terminal; record 'Define the CLI client/server contract'
- [propose] State is written atomically and before MQTT, which becomes best-effort — over publishing first, which lost the state write whenever the broker was unreachable; record 'Server-owned, durable plugin state'
- [propose] An unreadable state file is an error of its own plugin and is repaired by hand, never reset — over automatic reset, which would re-send alerts and re-download; record 'Server-owned, durable plugin state'
- [propose] Import failures are collected and shown by `admin list` — over failing the whole command on the first broken plugin; record 'Isolate plugin load and lifecycle failures'
- [propose] Enable and disable track the routes they add and remove them by identity — over matching by path prefix, which removes other plugins' routes and duplicates on re-enable; record 'Isolate plugin load and lifecycle failures'
- [propose] The remaining plugin defects from the review go to a follow-up change, `plugin-bugfixes` — over folding them in here, so the core change stays reviewable
- ~~[propose] The tree's existing mypy errors are a precondition met by a separate change, not a task group here — over folding a typing cleanup into a reliability change~~
- [update] The existing mypy errors are fixed in this change as task group 2, ahead of the behavioural work — over a separate `typecheck-green` change, because the gate blocks every other group and serialising a typing-only change first delays all reliability work; the owner chose to fold it in. Annotation-only, with a type-stub or typechecking package pinned when its version is the cause
- ~~[update] Three records of the standing architecture are added — `0003` the async plugin model on Rocketry, `0004` FastAPI as a plugin surface, `0005` dataclasses with JSON state — over contracts alone, at the owner's request, so the reasoning behind the existing model stops living only in the code; the four contract records move from `0003`–`0006` to `0006`–`0009` so the records describing the model precede those changing it~~
- [update] Recording the standing architecture is split out into `record-current-architecture`, which lands first and writes six records (`0003`–`0008`: execution model, HTTP surface, state and files, lifecycle, CLI transport, telemetry) — over keeping them in this change, at the owner's suggestion, so the baseline is reviewed on its own and this change's records cite and amend it; groups 4–7 each carry an amendment task for the standing records they contradict
- [update] The four contract records are referred to by title and numbered at write time, after the standing set — over pre-assigned numbers, which had to be renumbered each time a standing record was added; the standing set grew to ten records, and `0009` (the plugin authoring contract) is among those group 7 amends

- [review-proposal] Precondition removed and contract records numbered `0013`–`0016` — `record-current-architecture` was archived, so the standing set exists and no further renumbering is needed
- [review-proposal] Amendment matrix widened to `0004`, `0009` (in group 3) and `0006` (in group 6), plus the `CLI dispatch` terminology row — the earlier draft wrongly said `0004` needed no amendment, and put `0009`'s signature amendment in the wrong group
- [review-proposal] `kindle_gcal.capture_` added to the signature fixes, and the walking test excludes the lib-owned `run` and `last-run`, whose callbacks take the plugin as `self`
- [review-proposal] CLI route registration becomes `Informa.register_cli_routes`, called from `start` — so the route tests need not serve uvicorn or Rocketry
- [review-proposal] `PluginAlreadyRunning` and `run`-while-disabled map before the generic `AppError` rule, or they would surface as 422 rather than 409; unknown plugins in `plugin_enable`/`plugin_disable` return 404 instead of `KeyError`
- [review-proposal] A 2xx response that is not the expected JSON becomes an error — today a nonempty invalid response is swallowed and looks like success
- [review-proposal] MQTT publication gets a bounded connect and publish wait — only DNS failure is caught today, so a black-holed broker could hang the task
- [review-proposal] The silent reset on a JSON syntax error is named explicitly as behaviour being removed — it re-sends alerts and re-downloads, and is distinct from the schema and I/O errors that propagate
- [review-proposal] The route-enumeration finding was dropped as stale — the lint pass already collects routes before removing them; the lifecycle tests now target prefix overlap and CLI route duplication, the overlap needing a fixture since no real pair exists
- [review-proposal] Tests the records pin and this change breaks are named in their groups — `TestInformaInit.test_rocketry_config`, `test_execute_plugin_returns_none`, `test_execute_plugin_no_mqtt_when_sync`, the `__post_init__` fixtures, and the `LOCAL`-based `runner` fixture

- [review-proposal] Timeouts are transport-only — the root value travels in `CliOpts`, `run`'s option is `expose_value=False` and read from Click context, so neither timeout reaches a plugin callback; a client timeout does not cancel server work and a retry can return 409
- [review-proposal] Error responses are `JSONResponse(output, detail)` while success stays `CliResponse(output)` — the client prints partial output before the message, and in-process dispatch produces the same message and exit code instead of a traceback
- [review-proposal] A new `PluginDisabled` carries `run`-while-disabled as 409 — over reusing `PluginAlreadyDisabled`, which remains the admin disable operation's 400 error; the guard is shared by `run_now_impl`, so `--local` cannot bypass it
- [review-proposal] `execute(alarm=True)` returns `ExecutionResult`; `run_now_impl` uses `alarm=False` and raises the captured error — the scheduled path keeps its alarm, the interactive path does not email as well
- [review-proposal] `refresh_metadata` reads `last_run` and `last_count` on demand for `plugin_list` and after successful persistence — over converting the existing dataclass fields to properties or leaving them stale after removing eager construction-time loading
- [review-proposal] A failed plugin import rolls back its partial `InformaPlugin` registration — a decorator can run before the module raises, and leaving it would produce a broken enabled-looking entry
- [review-proposal] The thread-execution test compares `threading.get_ident()` on the task and loop threads — over sleeps and timing tolerances, which would be flaky and measure the property only indirectly
- [review-proposal] MQTT uses paho's `connect_timeout` and `wait_for_publish(timeout=...)` with its network loop managed in `finally`, and `MQTT_HOST` applies to `setup_mqtt` too — the pinned client exposes both bounds, and one configurable host must cover every publish path

## Latest stage: Implementation Complete (review fixes)

**Change:** core-runtime-reliability
**Progress:** 55/55 tasks complete ✓

All eight `R1.x` fixes landed with red-first tests: MQTT publishes after the atomic state write;
`load_state` converts every read/decode/inflate failure to `StateJsonDecodeError` and
`plugin_list` isolates the bad plugin; `f1torrents.add_torrents` serialises through the public
`execution_lock` property (used as `with plugin.execution_lock:`); the Westpac default resolves
beneath `STATE_DIR`; paho `ValueError` is contained and publish timeouts are logged; only the
lib-owned `run` option is popped from callback kwargs; CLI responses must be a dict carrying
`output`; `rename_user_pattern` rejects an existing destination pattern.

One process note: `execution_lock` was initially called as a method by mistake and corrected to
property access, with the lock test passing.

### Recommended Test Plan

See `test_plan.md` (updated with the R1.x invocations): full gate plus targeted runs for every
fix. Coverage remains undeclared, so no profile was produced.

### Review Recommendation

**Review, scoped to the R1.x fixes and their tests** — these are small, mutation-proven fixes to
code the full review already covered, so a scoped round is sufficient rather than another whole
pass.

## Review 2 Complete: core-runtime-reliability

**Verdict:** Approved
**Findings:** 0 (Review 1's 8 tasks verified fixed by mutation)
**Fixed in this commit:** 0 new findings
**Tasks written:** 0
**Awaiting your decision:** 0
**Grounding:** gate green (192 tests); every R1.x guard removed, seen red, restored; coverage and
invariants not declared; decisions directory consistent with `0013`–`0016`
**Deferred:** the `dans` pruning form, unchanged — belongs to `plugin-bugfixes`

## Archive Complete

**Change:** core-runtime-reliability
**Archived to:** changes/archive/2026-12-22-core-runtime-reliability/
**Tasks:** 55/55
**Review:** review.md present (Review 1: Changes required; Review 2: Approved)
**Decisions:** `docs/decisions/0013`–`0016` accepted; `0003`–`0009` amended; `0010` and `0012`
amended for documentation drift. No further record or amendment owed.

No warnings outstanding.

## Review 1 Complete: core-runtime-reliability

**Verdict:** Changes required
**Findings:** 12 (Proposal/correctness: 8, Verification: 2, Docs: 3 — one further finding deferred)
**Fixed in this commit:** 3 (route A — temp-file cleanup test and scheduled-`main` walking test,
both mutation-proven red; record corrections for `0010`, `0012` and `0014`, gate green)
**Tasks written:** 8 (route B — `R1.1`–`R1.8`, production fixes with failing tests)
**Awaiting your decision:** 0 (route C)
**Review-derived:** 1 of 12 (the `dans` pruning form, from an earlier session — deferred to
`plugin-bugfixes`, not user-observable in this change)
**Deferred:** 1 (structural cleanup; neither fixed nor tasked)
**Grounding:** gate green; coverage not declared; 10 guards mutated, 2 more red-proofs added here
**Written:** review.md (Review 1) — 57 lines against design.md's 236

The implement-stage summary follows below as the previous completed stage.

## Latest stage: Implementation Complete

**Change:** core-runtime-reliability
**Progress:** 47/47 tasks complete ✓

### Completed This Session

All eight groups: contract records `0013`–`0016` (now Accepted, with `0003`–`0009` amended); the
typecheck gate cleared (131 baseline mypy errors in 17 files, annotations only, no pins); the four
broken CLI signatures and the two state-corrupting slsk commands fixed; thread execution with no
working-directory dependence; the CLI client/server contract (transport-only timeouts, `--local`,
error envelope, `ExecutionResult`, `register_cli_routes`, hardened admin commands); durable state
(atomic writes, bounded best-effort MQTT with `MQTT_HOST`, fail-closed state loading,
`refresh_metadata`, per-plugin lock); lifecycle isolation (import rollback, route identity,
contract-conditional commands); and the operator section in `README.md`.

One deviation recorded in `tasks.md`: Click's `expose_value=False` also removes the value from
`ctx.params`, so `run`'s timeout is popped from the callback kwargs in `wrap_cli`.

### Recommended Test Plan

See `test_plan.md` (staged with this commit): the four gate commands, sixteen targeted pytest
invocations, and a manual pass against a sandboxed local server covering run reporting, disabled
plugins, timeout-then-retry 409, corrupt-state recovery, and MQTT_HOST.

### Review Recommendation

**Run `/wf-review`**

Conditions unmet: 3 of 4 — new mechanisms and interfaces were authored (`register_cli_routes`,
`ExecutionResult`, `PluginDisabled`/`PluginAlreadyRunning`, `refresh_metadata`, route-identity
tracking, the per-plugin lock); not every promised clause is pinned by a named test (the
`Invalid state` admin-list rendering path and the full server boot flow are untested); and the
production diff is far larger than a reviewer can hold in their head (2,684 lines across 29 files
including tests). Guards themselves are largely covered: 15 of the 17 new client/contract tests
were observed failing before implementation, and `{coverage}`/`{coverage-gaps}` are undeclared in
`PROJECT.md`, so no coverage profile was produced.

| Signal | This session |
|---|---|
| Production lines changed | ~1,700 in `informa/` (29 files changed incl. tests: +1980/−329) |
| New mechanism, interface or module boundary | `register_cli_routes`, `ExecutionResult`, `PluginDisabled`/`PluginAlreadyRunning`, `refresh_metadata`, `api_routes` identity tracking, per-plugin lock, `load_errors` |
| Guards added, and mutation-proven red | 15 of 17 observed red-first; 2 (`LOCAL` ignored, flag-beats-env) assert behaviour the old code already satisfied |
| Behaviours promised, and pinned by a named test | most; `Invalid state` admin-list rendering and the end-to-end server boot path are untested |
| Provenance of this session's work | proposal's What Changes |
| Artifact volume | ~500 lines across proposal/design/tasks |

**What would change this:** a smaller diff (fewer groups per session) or pinning the two untested
clauses would drop the count; neither happened, so the full review stands.

The todo mirror's authoritative record is `tasks.md`; this harness ran the session todo list
directly from it.

The second proposal review follows below as the previous completed stage.

## Proposal Review Complete: core-runtime-reliability (second pass)

**Verdict:** Refine
**Precondition:** none — `record-current-architecture` is archived
**Scope reviewed:** whole proposal
**Findings:** 8 (assumptions, tasks, grounding)
**Tasks:** +0 / -0 (47)
**Revisions:** `proposal.md`, `design.md`, `tasks.md` — transport-only timeouts, a defined error
envelope and local/remote parity, `PluginDisabled`, `ExecutionResult` and its alarm switch,
`refresh_metadata`, import rollback, a deterministic thread test, and concrete bounded MQTT calls
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (47)

Ready for `/wf-implement`.

**Out of scope:** recording the current architecture (`record-current-architecture`), the remaining
plugin defects (follow-up `plugin-bugfixes`), endpoint authentication, a volume for the persisted
plugin config in `docker-compose.yml`, a background-job model for `run`, and changing which plugin
model is primary.

**Checks:** `make lint` passed (26 files unchanged), `make check` passed, and `make test` passed
(115 tests). The `informa/` conditional gate does not apply to this Markdown-only commit; it was
re-measured and is still red — `make typecheck` reports 17 failing files, all predating this change
— which task group 2 exists to clear. The todo mirror was skipped: this harness has no `todowrite`
tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 7 groups, 37 tasks | 937d38d |
| 2026-12-20 | update | typecheck fixes folded in as group 2; records 0003–0005 added; 8 groups, 45 tasks | c1973b0 |
| 2026-12-20 | update | current-state recording split into record-current-architecture; amendment tasks added; 8 groups, 46 tasks | 7b172eb |
| 2026-12-20 | update | contract records named by title and numbered at write time; 0009 also amended; 8 groups, 46 tasks | f915cfe |
| 2026-12-22 | review-proposal | Refine — 12 findings closed in artifacts; 8 groups, 47 tasks | 7a15ff5 |
| 2026-12-22 | review-proposal | Refine, second pass — 8 findings closed in artifacts; 8 groups, 47 tasks | d68bc5e |
| 2026-12-22 | implement | group 1: four contract records written and indexed; 4/47 | 7cc5604 |
| 2026-12-22 | implement | group 2: 131 mypy errors in 17 files cleared, no pins needed; 9/47 | fff661b |
| 2026-12-22 | implement | group 3: four CLI signatures fixed, slsk state commands corrected, 0009 amended; 12/47 | 4588857 |
| 2026-12-22 | implement | group 4: thread execution, cwd removal, slsk cache dir, kindle capture awaited; 0003/0005 amended; 18/47 | fa0f639 |
| 2026-12-22 | implement | group 5: CLI client/server contract; 0004/0007 amended; 28/47 | 5d2acc5 |
| 2026-12-22 | implement | group 6: durable state; 0005/0006/0008 amended; 34/47 | a8c897c |
| 2026-12-22 | implement | group 7: lifecycle isolation; 0004/0006/0009 amended; 40/47 | a76d26e |
| 2026-12-22 | implement | group 8: operator docs, records accepted; test plan written; 47/47 | e8dc906 |
| 2026-12-22 | review | Changes required — 12 findings; 3 closed in place, R1.1–R1.8 tasked | 3ca8c9a |
| 2026-12-22 | implement | R1.1–R1.8 fixed with red-first tests; gate green (192 tests) | e6f4459 |
| 2026-12-22 | review | Approved — all R1.x verified by mutation | (this commit) |
| 2026-12-22 | archive | moved to changes/archive/2026-12-22-core-runtime-reliability | (this commit) |
