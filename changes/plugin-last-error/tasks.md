# Tasks — plugin-last-error

Each group is one commit at apply time. Tests are written first and seen red; `{gate}` (make lint,
make check, make test, make typecheck — typecheck required because every group touches `informa/`)
closes each group.

## 1. Record failures in plugin state

- [ ] 1.1 Write failing tests in `test/test_plugin.py`: `test_execute_plugin_records_last_error` (a `main_func` raising a generic exception leaves `last_error` holding `'<class>: <message>'` and `last_error_at` set, both persisted by `write_state`), `test_execute_plugin_clears_last_error_on_success` (a passing run after a recorded failure clears both fields), and `test_execute_plugin_records_last_error_app_error` (the `AppError` branch records too).
- [ ] 1.2 Add `last_error: str | None = None` and `last_error_at: datetime.datetime | None = None` to `StateBase`.
- [ ] 1.3 In `InformaPlugin.execute`, have each of the three except branches set the bounded summary (`type(e).__name__: message`, capped at 500 characters) and `now_aest()` timestamp on the loaded state, call `write_state` best-effort (log and swallow a write failure) before `raise_alarm`, and wrap each `raise_alarm` call so an alarm-send failure is logged and cannot replace `result.error`; the success path clears both fields before the normal write.
- [ ] 1.4 Confirm the tests from 1.1 pass, run `{gate}`, and commit the group.

## 2. Surface the failure record

- [ ] 2.1 Write failing tests: `plugin_list` rows carry `last_error`/`last_error_at` from state (in the file testing the admin router), `publish_plugin_run_to_mqtt` publishes a retained `informa/<plugin>/last_error` topic (extending the existing MQTT publish test), `InformaPlugin.last_run_impl` prints `Last error: ...` only when the record is set, and `refresh_metadata` reads both fields into the plugin's attributes.
- [ ] 2.2 Extend `InformaPlugin.refresh_metadata` and add `last_error`/`last_error_at` attributes to `InformaPlugin` (set after both success and failure persistence, mirroring `last_run`/`last_count`).
- [ ] 2.3 Add the `last_error` key to `plugin_list` rows (a load-error or state-error row carries `None`), and extend `publish_plugin_run_to_mqtt` with the retained `informa/<plugin>/last_error` topic plus the matching `InformaPlugin.setup_mqtt` autodiscovery sensor; also call `publish_plugin_run_to_mqtt` on `execute`'s failure path after the best-effort write.
- [ ] 2.4 Extend `InformaPlugin.last_run_impl` to print the recorded error line when set.
- [ ] 2.5 Confirm the tests from 2.1 pass, run `{gate}`, and commit the group.

## 3. Log alarms with the exception at every level

- [ ] 3.1 Write a failing test for `raise_alarm`: with the logger's effective level at INFO and an exception given, the emitted log record carries the traceback (`exc_info` set), not just the message.
- [ ] 3.2 In `raise_alarm`, log `logger.error(msg, exc_info=ex)` whenever `ex` is given, removing the DEBUG-only branch; the Mailgun send and the DEBUG suppression in `mailgun.send` stay as they are.
- [ ] 3.3 Confirm the test from 3.1 passes, run `{gate}`, and commit the group.

## 4. Decision records and operator docs

- [ ] 4.1 Write record `0019-plugin-failure-record.md` in `docs/decisions`: failure evidence lives in plugin state (`last_error`/`last_error_at` on `StateBase`), state is written on failure best-effort before the alarm, alarm-send failures cannot escape `execute`, and the rejected alternatives (separate error file, memory-only field) with why each lost. Add its `README.md` index row in the same commit.
- [ ] 4.2 Mark `0005` and `0008` as `Accepted (amended)` with amendment blocks naming `0019` (0005: `StateBase`'s common fields now include `last_error`/`last_error_at` and state is also written on failure; 0008: the retained topics now include `informa/<plugin>/last_error`), and update both index rows.
- [ ] 4.3 Update the state-persistence sentences in `AGENTS.md` (authoring-contract bullet and Gotchas item 5) and the `README.md` state-file bullet: state is also written after a failed run, recording `last_error`; failures are visible via `admin list`, MQTT and `last-run`.
- [ ] 4.4 Run `{gate}` (docs only, but the suite guards the contract tests), and commit the group with the records and their index rows together.
