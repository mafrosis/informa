# 19. Plugin failure record

Date: 2026-12-24

## Status

Accepted

Amends [0005](0005-plugin-state-as-dataclasses-and-json.md) (common fields and persistence timing)
and [0008](0008-alarms-and-telemetry.md) (retained topics, sensors, and publication rules); both
records carry the amendment blocks.

## Context

A plugin's scheduled run can fail on every execution while its observability surfaces report
stale health: `write_state` ran only on the success path, so `last_run` kept showing the last
success, and the failure's full detail existed only in the alarm email (record `0008`'s alarm path
logged the message alone outside DEBUG). kindle_gcal failed for two consecutive days on every
scheduled run and the only trace was email. `admin list`'s `error`/`error_kind` keys (record
`0016`) describe plugin load and state-read failures, not run failures.

## Decision

- **Failure evidence lives on `StateBase`.** Two nullable common fields, `last_error` and
  `last_error_at`, join `last_run` and `last_count`. Every plugin's state gains the fields; old
  state files decode unchanged with `None` defaults. `InformaPlugin` mirrors them as
  `last_error`/`last_error_at`, read by `refresh_metadata`.
- **The content is one bounded summary across all surfaces:** `f'{type(exc).__name__}: {exc}'`,
  truncated as a whole to 255 characters. The cap bounds what an arbitrary exception message can
  persist into state and publish to a Home Assistant sensor, whose state values are limited to 255
  characters. It is a size bound, not secret redaction; exception messages remain visible to
  operators through the existing network trust model (record `0011`). Tracebacks stay out of state
  and in email and server logs. `last_error_at` is set with `now_aest()`, consistent with
  `last_run`.
- **A failure write updates only error metadata on the last durable state.** When
  `InformaPlugin.execute` catches `AppError`, marshmallow `ValidationError`, or a generic
  exception after a successful initial state load, it reloads the state file, applies the summary
  and timestamp to that freshly decoded object, and writes it inside the existing execution guard
  (record `0018`) before alarming. It never serialises the state object a failed `main` received,
  so partial plugin work is discarded exactly as the success-only write used to discard it.
- **An initial state-load failure records nothing and repairs nothing.** If `load_state` raises
  `StateJsonDecodeError` (record `0015`), the unreadable file is left byte-for-byte unchanged; the
  run's error is alarmed and returned, and the existing `plugin_list` state-error row remains the
  only signal.
- **Recording, alarming and failure telemetry are best-effort.** A failure-state reload or write
  error is logged and swallowed; failure MQTT publication is skipped when the write failed, so
  retained telemetry never leads disk. `raise_alarm` is called with the run's exception, and any
  exception from the alarm attempt — including the Mailgun `AppError` subclasses and
  `requests.RequestException` network errors — is logged and swallowed, so an alarm-delivery
  failure cannot escape `execute` or replace the original `ExecutionResult.error`.
  `run_now_impl` still re-raises the original error, and `alarm=False` still suppresses the alarm
  attempt but not the durable record.
- **Recovery clears the record.** A successful run sets both fields to `None` before the normal
  state write, and the MQTT helper publishes a zero-length retained `last_error` payload, which
  clears the broker's retained error.
- **Failure publication reuses the existing helper and gate.** `publish_plugin_run_to_mqtt`
  tolerates null run metadata (a first run can fail before any success), publishes the retained
  `informa/<plugin>/last_error` topic on every call, and runs under the same effective-DEBUG
  suppression and bounded waits as success publication (record `0008`).
- **Rejected alternatives.** A separate per-plugin error file would add a second write path, a
  second retention question, and a file no existing consumer (`refresh_metadata`, `plugin_list`,
  `publish_plugin_run_to_mqtt`) reads; state is already atomic (record `0015`), already guarded
  (record `0018`), and already decoded by every consumer. A memory-only field on `InformaPlugin`
  would be lost on restart and invisible after redeploy — the exact gap that hid the kindle_gcal
  failure. Traceback-in-state was rejected: email and logs keep the traceback, and 255 characters
  cannot hold one usefully.

## Consequences

- A failing plugin becomes visible through `admin list` and the admin API (two new keys),
  a retained MQTT sensor with autodiscovery, `informa plugin <name> last-run` output, and server
  logs — without waiting for an email.
- Every state file gains two nullable keys; no migration, and `orjson` writes the null entries
  harmlessly.
- A repeating failure re-writes state and re-publishes telemetry on every run: one atomic replace
  and one bounded publish sequence per failure, idempotent, with no deduplication.
- A failure write replaces the success-only persistence sentence in records `0005` and `0008`:
  caught failures with readable state persist error metadata; plugin-owned fields keep their last
  durable values. Failures in scheduled wrappers that bypass `execute` remain central Rocketry
  alarms through `Informa._handle_task_failure` (record `0009`'s recorded limitation stands).
- The failure-record schema, durable-state isolation, alarm containment, surface rendering, and
  MQTT recovery semantics are pinned in `test/test_plugin.py` (`TestStateManagement`,
  `TestFailureRecord`, `TestFailureRecordIsolation`, `TestFailureTelemetry`,
  `TestRaiseAlarmLogging`, `TestLastRunOutput`), `test/test_cli.py`, and
  `test/test_plugin_tailscale_dns.py`.
