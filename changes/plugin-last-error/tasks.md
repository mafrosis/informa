# Tasks — plugin-last-error

Each group is one commit at apply time. Write behaviour tests before implementation and see the
new-behaviour assertions fail; retain control cases for behaviour that must not change. Groups 1–3
run `{gate}` including `make typecheck` because they touch `informa/`; group 4 runs the base gate.

## 1. Record failures without persisting partial plugin state

- [x] 1.1 Extend `TestStateManagement` in `test/test_plugin.py` with failing schema tests: an old JSON state without the new keys loads with both fields `None`, and a write/load round trip preserves a populated `last_error` and timezone-aware `last_error_at`.
- [x] 1.2 Write failing execution tests for all three except branches (`AppError`, marshmallow `ValidationError`, and generic exception): each persists the `'<class>: <message>'` summary and timestamp, the complete summary is capped at 255 characters, and a later successful run clears both fields on disk and on the plugin.
- [x] 1.3 Write failure-path regression tests: a `main` that mutates a plugin-owned field and then raises leaves that field at its last durable value while recording the error; an initial `StateJsonDecodeError` returns the original error, alarms, and leaves the invalid file unchanged without an unbound-state error; a failure-state reload/write error is logged without replacing the original result or suppressing its alarm; and parameterised `MailgunKeyMissing` and `requests.RequestException` alarm failures cannot replace the original result. Keep the existing `alarm=False`/`run_now_impl` contract tests as controls.
- [ ] 1.4 Add `last_error: str | None = None` and `last_error_at: datetime.datetime | None = None` to `StateBase`.
- [ ] 1.5 In `InformaPlugin.execute`, initialise the state reference before the initial load; on a caught failure after a successful initial load, reload the last durable state, set the bounded summary and `now_aest()` timestamp on that fresh object, and write it best-effort under the existing guard before alarming. Never write the failed `main`'s mutated object; log and swallow reload/write failures; skip persistence when the initial load failed. Clear both fields on success, assign plugin metadata from each persisted state, and catch any ordinary alarm-send exception so the original `ExecutionResult.error` survives.
- [ ] 1.6 Confirm the tests from 1.1–1.3 pass, run `{gate}` plus `make typecheck`, and commit the group.

## 2. Surface the failure record and clear it on recovery

- [ ] 2.1 Write failing non-MQTT surface tests: extend `test_refresh_metadata_reads_state` and `test_plugin_list_isolates_state_errors` so all four metadata fields are read and ordinary/load-error/state-error `plugin_list` rows all carry `last_error` and `last_error_at` (null on error rows); add `last_run_impl` output tests for set and unset errors; and extend the `test_cli.py` admin-list tests so an ordinary failed row shows `Enabled (last run failed)` without adding a column while a healthy row keeps its existing status.
- [ ] 2.2 Write failing MQTT helper/discovery tests: a first-run state with `last_run=None` publishes without an attribute error; the helper publishes all three retained topics, using the bounded error string on failure and `None` for `last_error` after recovery; `test_bounded_connect_and_publish` expects three bounded waits; and `TestMqttSetup.test_setup_mqtt` expects the third sensor and its matching state topic.
- [ ] 2.3 Write failing execution/MQTT tests: a caught failure publishes only after its failure-state write succeeds, a first-run failure reaches the helper, failure publication uses the same DEBUG suppression as success, a subsequent successful run publishes the cleared error, and a telemetry exception on the failure path is logged without replacing the original result.
- [ ] 2.4 Extend `InformaPlugin` with the two metadata attributes and update `refresh_metadata`, success/failure assignments, `plugin_list` (both keys on every row), `informa.cli.list_plugins` status rendering, and `last_run_impl` to implement the tests from 2.1.
- [ ] 2.5 Update `publish_plugin_run_to_mqtt` to tolerate null run metadata and publish the retained `last_error` topic on every call, add the third `setup_mqtt` autodiscovery sensor, and invoke the helper after successful failure persistence under the existing DEBUG gate with telemetry failures contained, implementing the tests from 2.2–2.3.
- [ ] 2.6 Confirm the tests from 2.1–2.3 pass, run `{gate}` plus `make typecheck`, and commit the group.

## 3. Log alarms with the exception at INFO and DEBUG

- [ ] 3.1 Write a failing `raise_alarm` test in `test/test_plugin.py`, patching `informa.lib.utils.mailgun.send`: parameterise INFO and DEBUG effective levels and assert the emitted record uses the supplied alarm message and carries `exc_info` with the original traceback.
- [ ] 3.2 In `raise_alarm`, replace the DEBUG-only branch with `logger.error(msg, exc_info=ex)` whenever `ex` is given; keep the Mailgun send and DEBUG suppression in `mailgun.send` unchanged.
- [ ] 3.3 Confirm the test from 3.1 passes, run `{gate}` plus `make typecheck`, and commit the group.

## 4. Decision records and operator docs

- [ ] 4.1 Write record `0019-plugin-failure-record.md` in `docs/decisions`: failure evidence lives on `StateBase`; failure writes reload last durable state rather than persisting partial `main` mutations; initial invalid state is untouched; summaries are capped at 255 characters for Home Assistant; retained MQTT errors clear on recovery; failure recording and alarm/telemetry delivery are best-effort without replacing the original result; and the rejected separate-file and memory-only alternatives have their rationale. Add its `README.md` index row in the same commit.
- [ ] 4.2 Mark `0005` and `0008` as `Accepted (amended)` with amendment blocks naming `0019` (0005: the new common fields and failure-metadata persistence; 0008: the third retained topic and autodiscovery sensor, recovery clearing, and failure publication rules), and update both index rows.
- [ ] 4.3 Update the success-only state-persistence sentences in `AGENTS.md` and the `README.md` state-file operating notes: caught failures with readable state attempt an atomic metadata write without saving partial plugin work; unreadable state is not replaced; failures are visible through `admin list`, the admin API, MQTT, `last-run`, and logs.
- [ ] 4.4 Run the base `{gate}` and commit the group with the records and their index rows together.
