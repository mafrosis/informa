# Design — plugin-last-error

## Context

`InformaPlugin.execute` catches its three failure classes, calls `raise_alarm`, and returns an
`ExecutionResult` carrying the error. Nothing else records the failure: `write_state` runs only on
the success path, `refresh_metadata` reads only `last_run`/`last_count`, and the scheduled wrapper
discards the `ExecutionResult`. `raise_alarm` logs the message alone unless the effective level is
DEBUG, then formats `ex.__traceback__` into the Mailgun body. The failure detail therefore lives
only in email. This design adds the durable record the proposal asks for and hardens the alarm
path around it.

`main` receives and may mutate its state object before raising. A failure write must therefore not
serialise that object: doing so would persist partial plugin work where the current success-only
write discards it.

## Goals / Non-Goals

Goals:

- A per-plugin, restart-surviving record of the most recent failure caught by
  `InformaPlugin.execute`, visible through `admin list`, the admin API, MQTT, `last-run`, and server
  logs.
- Failure recording preserves the last durable plugin-owned state and cannot destroy the alarm; an
  alarm or telemetry failure cannot destroy a durable record or replace `ExecutionResult.error`.

Non-Goals:

- Recording failures from scheduled wrappers that bypass `execute`; those remain central Rocketry
  alarms through `Informa._handle_task_failure`.
- Email deduplication or rate limiting for repeating failures.
- Storing tracebacks or chained-exception detail in state (email and logs keep those), or adding a
  general secret-redaction system for exception messages.
- New HTTP endpoints or `admin list` columns.
- Activating `setup_mqtt` autodiscovery in production (it has no production caller today, per
  record `0008`); the sensor row is added for consistency only.

## Decisions

1. **The record lives in plugin state, on `StateBase`.** `last_error: str | None` and
   `last_error_at: datetime.datetime | None`, defaulting to `None`, join `last_run`/`last_count` as
   common fields.
   - *Over a separate `state/<name>.error.json`*: a second file means a second write path, a second
     retention question, and none of the existing surfaces (`refresh_metadata`, `plugin_list`,
     `publish_plugin_run_to_mqtt`) reads it. State is already atomic (`os.replace`, record `0015`),
     already guarded (`execution_guard`, record `0018`), and already decoded by every consumer.
   - *Over an in-memory field on `InformaPlugin`*: lost on restart, invisible after redeploy — the
     exact gap that hid the kindle_gcal failure.
   - Old state files decode unchanged: dataclasses-json fills missing keys from defaults. A write
     and load round trip pins both new values.
2. **Content is one bounded summary across all surfaces.** `f'{type(e).__name__}: {e}'`, truncated
   as a whole to 255 characters. Tracebacks stay in email and logs. The cap bounds arbitrary
   exception text and keeps an MQTT sensor state within Home Assistant's 255-character state
   limit. `last_error_at` is set with `now_aest()`, consistent with `last_run`.
3. **Failure writes update only metadata on the last durable state, best-effort.** `execute`
   initialises its local state reference to `None` before the initial `load_state`. For a caught
   failure after that load succeeded, it calls `load_state` again, applies `last_error` and
   `last_error_at` to that freshly decoded object, and calls `write_state` inside the existing
   `execution_guard`, before `raise_alarm`. It never writes the object passed to the failed `main`.
   - If the initial load raised `StateJsonDecodeError`, no state object exists: skip the write and
     leave the invalid file untouched. `plugin_list` already reports `error_kind: 'state'`.
   - If the reload or write fails, log that secondary failure and continue to the alarm with the
     original exception. Do not publish failure telemetry without the corresponding durable write.
   - After a successful failure write, assign the plugin's error metadata from the persisted object,
     mirroring the existing direct assignments of `last_run`/`last_count` on success.
   - On success, clear both fields before the normal write and plugin-attribute assignments, so
     recovery is durable and observable.
4. **`raise_alarm` logs the supplied message with the exception whenever one is given.** The call is
   `logger.error(msg, exc_info=ex)` at both INFO and DEBUG; the DEBUG-only branch and its different
   exception-only log message are removed. The Mailgun body and DEBUG-level mail suppression in
   `mailgun.send` are unchanged.
5. **Alarm-send failures cannot escape `execute`.** The three `raise_alarm` call sites catch any
   ordinary exception from the alarm attempt, including the `AppError` subclasses raised by Mailgun
   and raw `requests.RequestException` network failures, log it, and still assign the original
   exception to `result.error`. `alarm=False` still suppresses the attempt, and `run_now_impl`
   continues to re-raise the original error.
6. **Metadata and operator surfaces reuse the existing shapes.** `refresh_metadata` reads both new
   fields into `InformaPlugin`; `plugin_list` includes both keys on ordinary, load-error, and
   state-error rows (the error rows use `None`); and `last_run_impl` prints
   `Last error: <class>: <message> (<when>)` only when set. `informa.cli.list_plugins` keeps its
   five columns but changes an ordinary row's status to `Enabled (last run failed)` or
   `Disabled (last run failed)` when `last_error` is present. The full bounded detail remains in
   `last-run` and the API, so long text does not distort the table.
7. **MQTT uses the existing helper on success and failure, with explicit null semantics.**
   `publish_plugin_run_to_mqtt` accepts missing run metadata instead of dereferencing a null
   `last_run`, allowing a first-run failure. It adds retained `informa/<plugin>/last_error`: the
   bounded string on failure and a zero-length payload (`None` through paho) after recovery, which
   clears the broker's retained error. `setup_mqtt` publishes the matching third autodiscovery
   sensor. Failure publication follows a successful failure-state write; it is skipped when that
   write fails and under the same effective-DEBUG gate as success publication. Any telemetry error
   on the failure path is logged and swallowed so it cannot replace the original result.

### Decision records

The new record `0019` (plugin failure record; state written on failure) is owed under the
"constrains a change nobody has proposed yet" and "evidence is an absence" tests: it fixes where
failure evidence lives, preserves last durable plugin-owned state, and records the rejected
alternatives (separate error file, memory-only) with the reason each lost. Task group 4 writes it
after the behaviour exists to describe.

The design accounts for every accepted record naming a symbol it touches:

- `0003` and `0013` — Rocketry's execution model is unchanged; the reload, write, and telemetry all
  run in the same worker invocation under the existing lock. Checked, not owed.
- `0004` — no plugin registration, API-router, or generated-route lifecycle changes. Checked, not
  owed.
- `0005` — `StateBase`'s common-field description and success-only persistence framing become
  stale; amended.
- `0006` — load/state errors remain isolated per plugin and visible in `plugin_list`; no lifecycle
  behaviour changes. Checked, not owed.
- `0007` and `0014` — the CLI transport and error envelope are unchanged; `run_now_impl` still uses
  `alarm=False` and re-raises the captured exception. Checked, not owed.
- `0008` — its exhaustive retained-topics and two-sensor descriptions become false; amended. DEBUG
  suppression and bounded best-effort publication otherwise remain.
- `0009` — only wrappers using `execute` gain the record; tasks bypassing it keep the recorded
  limitation. Checked, not owed.
- `0010` — configuration still reloads each execution; a config failure after a successful state
  load can be recorded without changing config semantics. Checked, not owed.
- `0011` — no route or authentication boundary changes; exposing summaries through the existing
  admin API is accepted under its network-reachability trust model. Checked, not owed.
- `0015` — atomic replacement, state-before-telemetry, and `StateJsonDecodeError` semantics hold;
  an invalid initial state is never reset or replaced. Checked, not owed.
- `0016` — `error`/`error_kind` continue to describe load/state-read failures, distinct from
  `last_error`; checked, not owed.
- `0018` — the initial load, failure reload, write, and telemetry remain inside `execution_guard`;
  no cross-process locking is claimed. Checked, not owed.

`AGENTS.md`'s success-only state bullet and Gotchas item, and `README.md`'s state-file operating
notes, are updated to describe best-effort failure metadata persistence and its surfaces without
claiming that unreadable state can be repaired automatically.

## Risks / Trade-offs

- [Two more keys in every state file] → nullable defaults, old files decode unchanged; `orjson`
  writes null entries harmlessly; no migration.
- [Exception messages may contain user data, now persisted and broadcast] → the summary is a new
  exposure through state, logs, the admin API, and retained MQTT, not merely a copy of today's log
  exposure. It is deliberately limited to 255 characters and no traceback, but the cap is not secret
  redaction; the existing operator/network trust boundary in record `0011` is accepted.
- [Best-effort failure reload/write can itself fail] → logged and swallowed; no failure MQTT is
  published without that durable write, and the alarm plus `ExecutionResult` still carry the error.
- [A second state read on every failure] → it prevents partial failed-run mutations from being
  persisted and runs under the existing execution guard; failures are exceptional, not the hot path.
- [A repeating failure re-writes state and republishes telemetry every run] → idempotent overwrite,
  one atomic replace and one bounded publish sequence per failure; deduplication remains out of
  scope.
- [Failure-path MQTT adds latency] → the existing `connect_timeout`/`wait_for_publish(timeout=...)`
  bounds apply; failure publication is skipped when its state write failed or DEBUG suppression is
  active.
- [Truncation can remove useful message detail] → the timestamp and bounded summary identify the
  durable failure, while email and logs retain the full exception and traceback.

## Migration Plan

None required: additive nullable fields, no deployment ordering, rollback is reverting the change.
The next successful run writes null error fields and clears any retained MQTT error; the next
caught failure with readable state writes the record immediately, including on a first run.

## Open Questions

None.
