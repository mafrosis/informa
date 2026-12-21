# core-runtime-reliability — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 40/47 · review — · archive —

## Waiting on you

Implementation is running; no input is required. Groups 1–7 are committed: the four contract
records, the typecheck gate cleared, plugin signatures and slsk commands fixed, thread execution,
the CLI contract, durable state, and lifecycle isolation — import failures recorded with rollback,
route identity tracking, and contract-conditional common commands. Records `0003`–`0009` are all
amended. Group 8 finishes with operator documentation and record acceptance.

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

## Latest stage: implement (in progress)

Groups 1–2 are complete. `0013`–`0016` are written with status `Proposed` and indexed. The
typecheck gate is green: 131 baseline errors in 17 files were cleared with annotations and
narrowing only; no type-stub or typechecking package needed pinning. Group 3 fixed the four
plugin-owned CLI signatures that took no plugin parameter (`dans.stats`, `tob.parse`,
`f1torrents.get_torrents`, `kindle_gcal.capture_`), pinned by a walking test, and corrected the two
slsk commands that corrupted state. Group 4 switched Rocketry to `execution='thread'` (pinned by a
thread-identity test), removed `contextlib.chdir` and the literal `state` directory from
`execute`/`write_state`, gave `slsk.fetch_user_file_listing` an explicit state directory for its
cache, and made `kindle_gcal.main` await its screenshot. Records `0003` and `0005` are amended.
One pre-existing order-dependent test (`test_execute_plugin_no_mqtt_when_sync`) was made
self-contained along the way. Group 5 implemented the CLI contract: `register_cli_routes` at
server start, the `output`/`detail` error envelope with mapped status codes (including a new
`PluginDisabled`), `ExecutionResult` with an `alarm` switch, transport-only timeouts, `--local`
replacing `LOCAL`, `INFORMA_SERVER` server resolution, and admin 404/non-JSON handling. Record
`0004` and `0007` are amended, and the `CLI dispatch` terminology row now names `--local`.
One deviation: Click's `expose_value=False` also removes the value from `ctx.params`, so `run`'s
timeout is popped from the callback kwargs in `wrap_cli` rather than read from the context.
Group 6 made state durable: atomic `write_state` (serialise, temp file, `os.replace`), MQTT
published after persistence with bounded `connect_timeout`/`wait_for_publish` and `MQTT_HOST`,
`load_state` raising `StateJsonDecodeError` for unreadable state instead of silently resetting,
`refresh_metadata` for `admin list` and post-run fields, and a per-plugin execution lock raising
`PluginAlreadyRunning`. Records `0005`, `0006` and `0008` are amended.
Group 7 isolated plugin loading and lifecycle: `Informa.init` tolerates any import exception and
rolls back partial decorator registration (recorded in `load_errors`, shown by `admin list`);
`enable_plugin` records the routes it adds and `disable_plugin` removes them by identity;
`configure_cli` drops invalid-signature commands at load and adds `run`/`last-run` only to plugins
that define `main`. Records `0004`, `0006` and `0009` carry the amendment.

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
| 2026-12-22 | implement | group 7: lifecycle isolation; 0004/0006/0009 amended; 40/47 | (this commit) |
