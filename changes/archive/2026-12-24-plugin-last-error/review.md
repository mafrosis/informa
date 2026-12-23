# Review — plugin-last-error

## Review 1

**Verdict:** Approved with fixes applied

**Scope:** `InformaPlugin.execute` / `record_failure`, `StateBase`'s failure fields, and MQTT failure publication/discovery. Non-MQTT admin/CLI rendering, `last_run_impl`, alarm-message formatting, and the earlier kindle_gcal fix were out of scope.

### Grounding

- **Gate:** in a clean temporary worktree at `3c07140` plus this round's test fixes: `make lint`, `make check`, `make test` (356 passed), and the conditional `make typecheck` (26 passed) all passed. The main checkout's unrelated dirty files were not used for this result.
- **Proposal both ways:** no scoped promise is absent and no scoped mechanism lacks a *What Changes* provenance. Findings against review-derived work: 0 of 2.
- **Coverage:** `{coverage}` and `{coverage-gaps}` are undeclared; coverage was therefore unavailable separately for `informa.lib.plugin` and `informa.lib`, not passing checks.
- **Invariants:** `{invariants}` and `{invariants-index}` are undeclared; no mechanical or index-row check was available.
- **Decisions both ways:** `0019` holds the new failure-record policy and amendments to `0005`/`0008` match the code; no scoped accepted record was made false and no further durable decision is owed.
- **Tree:** before triage the temporary worktree was clean. The main checkout had only its pre-existing `Makefile`, `docker-compose.yml`, `informa/lib/pretty.py`, and `slsk_migrate.py` changes.

Individual mutations, each restored before the next:

| Guard | Result against the original tests |
|---|---|
| Initial-state sentinel | Red: `test_initial_state_load_failure_skips_persistence` (`UnboundLocalError`) |
| Durable-state reload | Red: mutation-isolation and reload-containment tests |
| 255-character cap | Red: `test_failure_summary_capped_at_255` |
| Failure timestamp | Red: all three caught-exception cases |
| Reload/write containment | Red: `test_failure_reload_or_write_error_is_swallowed` |
| Publication only after a successful write | **Green: guard not pinned** — R1.1 |
| Failure publication ordering | Red: `test_failure_publish_follows_failure_write` |
| Failure DEBUG suppression | Red: `test_failure_publication_suppressed_at_debug` |
| Failure telemetry containment | Red: `test_failure_telemetry_exception_contained` |
| `alarm` suppression | Red: `test_alarm_false_suppresses_alarm` |
| Alarm-send containment | Red: both alarm-exception parameter cases |
| Successful-state error clearing | Red: durable clearing and MQTT recovery tests |
| Plugin-mirror error clearing | Red: `test_successful_run_clears_recorded_error` |
| Null `last_run` tolerance | Red: `test_publish_tolerates_null_run_metadata` |
| Retained `last_error` topic | Red: topic, recovery, null-run, and bounded-wait tests |
| Empty recovery payload | Red: `test_publishes_cleared_error_after_recovery` |
| `last_error` discovery sensor | Red: `TestMqttSetup.test_setup_mqtt` |

### Tests

- **R1.1 — Should fix · verification · test-only · route A, fixed.** `informa/lib/plugin.py:511` correctly gates MQTT on `published`, but `test/test_plugin.py:1635` exercised only a successful write. Removing `published and` left all 27 focused tests green. `test_failure_write_failure_skips_publication` now asserts no publication after `write_state` raises and fails under that mutation.
- **R1.2 — Should fix · verification · test-only · route A, fixed.** The failure paths in `test/test_plugin.py:1635`, `:1660`, and `:1728` called the real `raise_alarm`; with `MAILGUN_KEY` configured, the supposedly hermetic suite could attempt Mailgun delivery. `TestFailureTelemetry` now mocks and asserts the alarm; replacing its production call with `None` makes five tests red.

### Proposal, quality, security and documentation

No scoped findings.

### Recommended fixes remaining

None.

### Deferred — follow-up change

None.
