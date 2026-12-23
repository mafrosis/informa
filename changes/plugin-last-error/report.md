# plugin-last-error — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-24

## Where it stands

propose ✓ · review-proposal Refine · implement 19/19 ✓ · review — · archive —

All four task groups implemented, each committed test-first with the isolated gate green
(`make lint`, `make check`, `make test`, `make typecheck` run in a temporary worktree at HEAD
plus only this change's files, because this checkout carries unrelated pre-existing dirty files —
`informa/lib/pretty.py` with an `import ipdb` — that fail the unisolated `make lint`/`typecheck`
and two `test_dependency_surfaces` tests; those files were left byte-for-byte unchanged).

## Waiting on you

Nothing — the flow is running. The review recommendation is at the bottom of "Latest stage".

## Decisions and trade-offs

- [propose] Failure evidence lives in plugin state (`last_error`/`last_error_at` on `StateBase`) — over a separate per-plugin error file or a memory-only field, because state is already atomic, guarded and read by every existing surface, and the alternatives are lost on restart or invisible to consumers (record: `0019`)
- [propose] The record is a bounded `'<class>: <message>'` summary, not a traceback — tracebacks stay in email and server logs; a cap bounds what an arbitrary exception message can broadcast to MQTT and the admin API
- [propose] Failure paths write state best-effort *before* `raise_alarm`, and alarm-send failures are caught so `ExecutionResult` survives — over the current order, where a Mailgun failure can escape `execute` and lose the run's error
- [propose] `raise_alarm` logs `exc_info` whenever an exception is supplied — over DEBUG-only logging, which is why the traceback currently exists only in email
- [propose] Surfacing reuses the metadata pipeline: `refresh_metadata`, `plugin_list`, a retained `last_error` MQTT topic with an autodiscovery sensor, and `last-run` output; the `admin list` table column count stays unchanged
- [propose] Out of scope: alarm-email deduplication, tracebacks in state, new endpoints, activating `setup_mqtt` in production; the kindle_gcal `asyncio.run` fix landed separately in `63e1e35`
- [review-proposal] Failure persistence reloads the last durable state and updates only its error metadata — over writing the failed `main`'s mutated object, which would persist partial plugin work that the current success-only write discards
- [review-proposal] Initial state-load failures skip persistence through an explicit empty-state sentinel and leave the invalid file untouched — over assuming `state` is bound in every except branch, which would raise `NameError`
- [review-proposal] The summary cap is 255 characters across every surface — over the proposed 500, which exceeds Home Assistant's state limit; the cap bounds size but is not represented as secret redaction
- [review-proposal] The existing MQTT helper accepts null run metadata for first-run failures, publishes `last_error` on failure and an empty retained payload on recovery, uses the existing DEBUG gate, and cannot replace the original result — over an unguarded failure-path call that would dereference `last_run=None` or leave a stale retained error
- [review-proposal] `admin list` uses `Enabled/Disabled (last run failed)` in its existing status column — over claiming visibility while leaving ordinary rows unchanged, or adding a wide error column
- [review-proposal] The record covers failures caught by `InformaPlugin.execute` only; wrappers bypassing it remain central Rocketry alarms — over implying every scheduled-task failure can update plugin state
- [review-proposal] Record `0019` carries the durable policy, `0005`/`0008` are the sole amendments, and every other standing record naming a touched symbol is explicitly checked/not owed in `design.md`
- [implement, group 1] `InformaPlugin` gained its `last_error`/`last_error_at` mirror attributes in group 1 rather than group 2 — task 1.5's "assign plugin metadata from each persisted state" requires them to exist before `TestFailureRecord` can pin the plugin-side assignments; group 2's `refresh_metadata` wiring then completes the read path
- [implement, group 1] The `test_plugin_tailscale_dns` control tests asserting byte-for-byte-unchanged state on failure were updated, not kept — their byte-for-byte claim contradicts the amendment this change intentionally makes to the success-only persistence rule; the rewritten assertions still pin the invariant they were protecting (`last_run`/`last_count`/plugin-owned `tailnet` unchanged on disk, error metadata recorded)
- [implement, group 2] `pretty.table` wraps long status cells around border pipes, so the CLI tests normalise whitespace and border characters before matching — the rendered status string itself is the contract, not the table's internal line breaks
- [implement, group 2] `setup_mqtt` was refactored from two copied publish blocks to a loop over three sensor definitions — behaviour-preserving, keeps the third sensor from being a third copy

## Implementation Complete: plugin-last-error

**Change:** plugin-last-error
**Progress:** 19/19 tasks complete ✓

### Completed This Session

- [x] 1.1–1.3 Failure-record tests written first and confirmed red (schema round trip, three except branches, 255 cap, clearing, partial-mutation isolation, initial-load skip, reload/write containment, alarm-send containment)
- [x] 1.4–1.6 `StateBase.last_error`/`last_error_at` and `InformaPlugin.record_failure` — durable-state reload, bounded summary, `now_aest()` timestamp, best-effort write under the execution guard, alarm-send containment (commit `9c5367b`)
- [x] 2.1–2.6 Surfaces: `refresh_metadata`, `plugin_list` rows, `admin list` failed-run status, `last-run` output, three-topic MQTT helper with null-run tolerance, third autodiscovery sensor, failure publication ordered after the failure write under the DEBUG gate (commit `ad1e361`)
- [x] 3.1–3.3 `raise_alarm` logs the alarm message with `exc_info` at every level (commit `44dc37c`)
- [x] 4.1–4.4 Record `0019` with its index row, amendment blocks and backlinks in `0005`/`0008` with index updates, `AGENTS.md`/`README.md` success-only sentences corrected (this commit)

### Guards mutation-proven red this session

- 255-character cap (`[:LAST_ERROR_MAX]` removed → `test_failure_summary_capped_at_255` red)
- Empty-state sentinel (initialisation deleted → `test_initial_state_load_failure_skips_persistence` red with `NameError`)
- Durable-state reload (`durable = state` instead of `load_state()` → `test_failed_main_mutation_not_persisted` red)
- Alarm containment (try/except unwrapped → both `test_alarm_send_failure_preserves_original_result` params red)
- Failure publication ordering and DEBUG gate, recovery clearing, and telemetry containment are pinned by `TestFailureTelemetry` (red before group 2's implementation, green after; ordering test drives a patched `write_state`/publish sequence)

### Recommended Test Plan

See `test_plan.md` (written this session, staged with this commit). Short version: `make lint`,
`make check`, `make test` (355 passed), `make typecheck` (26 passed); narrower pytest selections
target `TestFailureRecord`, `TestFailureRecordIsolation`, `TestFailureTelemetry`,
`TestRaiseAlarmLogging`, `TestLastRunOutput` and the `test_admin_list` CLI tests; manual steps for
a live server cover `admin list`, the API payload, `last-run`, server-log traceback, state file,
and the retained MQTT topic clearing on recovery.

### Review Recommendation

**Review, scoped to surface `InformaPlugin.execute`/`record_failure` and the MQTT failure path**

Conditions unmet: 2 of 4 — (1) a new mechanism was authored (the durable failure record and its
write path), and (2) two guards are pinned test-first and red-on-mutation but only two of the six
behaviour guards were individually mutation-verified this session (the cap, the sentinel, the
reload, and alarm containment were; the ordering/DEBUG/recovery/telemetry guards were verified at
whole-claim granularity by the pre-implementation red run, not by individual mutations). Conditions
3 (`{gate}` green in isolation) and 4 (scope held to the proposal's What Changes) are met. The
surface diff spans `execute`, a new `record_failure`, and the MQTT helper — enough edges that an
independent read is worth a round.

| Signal | This session |
|---|---|
| Production lines changed | ~180 across `informa/lib/{__init__,plugin,utils}.py`, `informa/admin.py`, `informa/cli.py` |
| New mechanism, interface or module boundary | Failure-record write path (`record_failure`) plus two `StateBase` common fields and one MQTT topic |
| Guards added, and mutation-proven red | 4 of 6 individually mutation-verified; the rest pinned test-first (red before implementation) |
| Behaviours promised, and pinned by a named test | All proposal promises have named tests; some verified at whole-claim granularity |
| Provenance of this session's work | proposal's What Changes (not review-derived) |
| Artifact volume | ~460 lines across proposal/design/tasks/report/test_plan + 3 decision records touched |

**What would change this:** a targeted mutation pass over `TestFailureTelemetry`'s ordering,
DEBUG-gate, recovery and containment guards showing they fail on inversion would drop the unmet
count to 1 (the new mechanism, which alone justifies the round); conversely a reviewer confirming
the execution/MQTT path against `design.md` without new findings would close it.

All tasks complete. Next: review — scoped to `InformaPlugin.execute`/`record_failure` and the MQTT
failure publication path.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-24 | propose | 16 tasks across 4 groups | 3e73bd6 |
| 2026-12-24 | review-proposal | Refine; 10 findings corrected; 19 tasks across 4 groups; isolated gate green | (this commit) |
| 2026-12-24 | implement | 19/19 tasks; 4 group commits; isolated gate green each group; record 0019 + 0005/0008 amendments | (this commit) |
