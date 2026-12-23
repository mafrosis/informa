# plugin-last-error — report

**Last stage:** archive · **Next:** done · **State:** done
**Updated:** 2026-12-24

## Where it stands

propose ✓ · review-proposal Refine · implement 19/19 ✓ · review 1 Approved with fixes applied ✓ · archive ✓ (changes/archive/2026-12-24-plugin-last-error/)

## Waiting on you

Nothing — the change is archived.

## Archive Complete

**Change:** plugin-last-error
**Archived to:** changes/archive/2026-12-24-plugin-last-error/
**Tasks:** 19/19
**Review:** review.md present (Review 1 — Approved with fixes applied)
**Decisions:** record `0019` written with its index row during implement; `0005` and `0008` amended with backlinks and index rows

{invariants} is not declared in PROJECT.md, so no invariant index was checked mechanically. The ADR re-check at archive found no record owed: the durable failure-record policy already lives in `0019`, both amended records are marked, and `design.md` explicitly lists every other standing record naming a touched symbol as checked and not owed.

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

## Review 1 Complete: plugin-last-error

**Verdict:** Approved with fixes applied
**Findings:** 2 (Proposal: 0, Quality: 0, Security: 0, Tests: 2, Documentation: 0)
**Fixed in this commit:** 2 (route A — test-only fixes, gate green)
**Tasks written:** 0 (route B — no bugs or proposal-adherence defects)
**Awaiting your decision:** 0 (route C — no design or proposal findings)
**Review-derived:** 0 of 2 (user-observable: 0)
**Deferred:** 0
**Grounding:** isolated gate green; per-module coverage gaps unavailable (commands undeclared); 17 scoped guards individually mutated, with follow-up red proofs for both fixes
**Written:** review.md (Review 1) — 55 lines against design.md's 161

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-24 | propose | 16 tasks across 4 groups | 3e73bd6 |
| 2026-12-24 | review-proposal | Refine; 10 findings corrected; 19 tasks across 4 groups; isolated gate green | 49dfd0f |
| 2026-12-24 | implement | 19/19 tasks; 4 group commits; isolated gate green each group; record 0019 + 0005/0008 amendments | 3c07140 |
| 2026-12-24 | review | Review 1 Approved with fixes applied; 2 test-only findings closed; no RN.X tasks; isolated gate green | 7fa25a3 |
| 2026-12-24 | archive | moved to changes/archive/2026-12-24-plugin-last-error/; 19/19 verified; no records owed | (this commit) |
