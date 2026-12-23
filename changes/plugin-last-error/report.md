# plugin-last-error — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-24

## Where it stands

propose ✓ · review-proposal Refine · implement 11/19 · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] Failure evidence lives in plugin state (`last_error`/`last_error_at` on `StateBase`) — over a separate per-plugin error file or a memory-only field, because state is already atomic, guarded and read by every existing surface, and the alternatives are lost on restart or invisible to consumers (record: 0019 owed, task group 4)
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

## Proposal Review Complete: plugin-last-error

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 10 (problem-fit, assumptions, tasks, decisions, grounding)
**Tasks:** +3 / -0 (19 total)
**Revisions:** `proposal.md`, `design.md`, `tasks.md` — durable-state isolation, initial-load and
first-run failure handling, MQTT recovery/DEBUG semantics, Home Assistant bounds, actual
`admin list` visibility, execute-only scope, complete regression coverage, and full decision-record accounting
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (19)

Ready for `/wf-implement`.

**Checks:** in a temporary worktree containing HEAD plus only the reviewed artifacts, `make lint` ✓,
`make check` ✓, and `make test` ✓ (325 passed). The `informa/` conditional `make typecheck` was
skipped for this documentation-only review commit; it remains required for implementation groups
1–3. The main checkout's unisolated `make lint` remains red on its unrelated, pre-existing
`ipdb.set_trace()` in `informa/lib/pretty.py`; that file and all other unrelated dirty files were
left byte-for-byte unchanged.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-24 | propose | 16 tasks across 4 groups | 3e73bd6 |
| 2026-12-24 | review-proposal | Refine; 10 findings corrected; 19 tasks across 4 groups; isolated gate green | (this commit) |
