# Design — plugin-last-error

## Context

`InformaPlugin.execute` catches its three failure classes, calls `raise_alarm`, and returns an
`ExecutionResult` carrying the error. Nothing else records the failure: `write_state` runs only on
the success path, `refresh_metadata` reads only `last_run`/`last_count`, and the scheduled wrapper
discards the `ExecutionResult`. `raise_alarm` logs the message alone unless the effective level is
DEBUG, then formats `ex.__traceback__` into the Mailgun body. The failure detail therefore lives
only in email. This design adds the durable record the proposal asks for and hardens the alarm
path around it.

## Goals / Non-Goals

Goals:

- A per-plugin, restart-surviving record of the most recent failed run, visible through the
  surfaces an operator already uses (`admin list`, MQTT, `last-run`, server logs).
- A failure that cannot be recorded must not destroy the alarm, and an alarm that cannot be sent
  must not destroy the record or the `ExecutionResult`.

Non-Goals:

- Email deduplication or rate limiting for repeating failures.
- Storing tracebacks or chained-exception detail in state (email and logs keep those).
- New HTTP endpoints or a change to the `admin list` table columns in `informa.cli`.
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
   - Old state files decode unchanged: dataclasses-json fills missing keys from defaults.
2. **Content is a bounded summary, not a traceback.** `f'{type(e).__name__}: {e}'`, truncated to
   500 characters. Tracebacks stay in email and (after decision 4) logs. A cap bounds what an
   arbitrary exception message can put into every subscriber's MQTT broker and the admin payload.
   `last_error_at` is set with `now_aest()`, consistent with `last_run`.
3. **Failure paths write state, best-effort.** Each of `execute`'s three except branches sets the
   fields and calls `write_state` inside the existing `execution_guard`, before `raise_alarm`, so a
   Mailgun failure cannot delay or lose the record. If the failure happened before `load_state`
   returned (`StateJsonDecodeError`), there is no state object to update and the record is skipped
   — that plugin is already unhealthy and visible via `plugin_list`'s `error_kind: 'state'`. A
   failed best-effort write is logged and swallowed. On success, both fields are cleared before the
   normal write, so recovery is observable.
4. **`raise_alarm` logs with the exception at every level.** When `ex` is given, the call becomes
   `logger.error(msg, exc_info=ex)`; the DEBUG-only branch is removed. The Mailgun body and the
   DEBUG-level mailgun suppression in `mailgun.send` are unchanged.
5. **Alarm-send failures cannot escape `execute`.** `raise_alarm` raises for missing
   `MAILGUN_KEY`/template faults/network failure; called from an except handler, that would replace
   the original failure, break the `ExecutionResult` contract, and (for the scheduled path) look
   like a Rocketry task failure. The three call sites in `execute` catch the alarm failure, log it,
   and still set `result.error`.
6. **Surfacing reuses the existing metadata pipeline.** `refresh_metadata` reads both new fields
   into `InformaPlugin` attributes (like `last_run`/`last_count`, set after both success and failure
   persistence); `plugin_list` adds the two keys to each row; `publish_plugin_run_to_mqtt` adds a
   retained `informa/<plugin>/last_error` topic and is also called on the failure path after the
   best-effort write; `setup_mqtt` publishes the matching autodiscovery sensor; `last_run_impl`
   prints `Last error: <class>: <message> (<when>)` when set.
7. **The `admin list` table columns are unchanged.** The API payload carries the keys; the table in
   `informa.cli` keeps its five columns so a long error cannot break the column layout. Operators
   see the failure via `last-run` or the API.

### Decision records

The new record `0019` (plugin failure record; state written on failure) is owed under the
"constrains a change nobody has proposed yet" and "evidence is an absence" tests: it fixes where
failure evidence lives, and records the rejected alternatives (separate error file, memory-only)
with the reason each lost. Task group 4 writes it, after the behaviour exists to describe.
The design accounts for the records naming symbols it touches, citing rather than restating:

- `0005` — `StateBase`'s common-field description and the success-only write framing become stale;
  amended.
- `0008` — its exhaustive retained-topics sentence becomes false when `last_error` is added;
  amended.
- `0009` — "updates common state" in the authoring contract remains true and now includes the
  error fields; checked, not owed.
- `0013` — the failure write runs in the Rocketry worker thread inside the same guard as success;
  consistent; checked, not owed.
- `0015` — atomic write, persistence-before-telemetry, and `StateJsonDecodeError` semantics all
  hold on the failure path; checked, not owed.
- `0016` — `plugin_list`'s `error`/`error_kind` rows describe load/state-read failures and are
  untouched; `last_error` is a third, distinct kind of visibility; checked, not owed.
- `0018` — the failure write happens under the `execution_guard` `execute` already holds; checked,
  not owed.

`AGENTS.md`'s "State is written atomically and only after a successful run" bullet and Gotchas item
5, and `README.md`'s state-file bullet, are updated to the new rule (failure also writes, recording
`last_error`).

## Risks / Trade-offs

- [Two more keys in every state file] → nullable defaults, old files decode unchanged; `orjson`
  writes `null` entries harmlessly; no migration.
- [Exception messages may contain user data, now persisted and broadcast] → 500-char cap; the same
  text already reaches Mailgun and server logs today, so no new exposure class.
- [Best-effort failure write can itself fail (disk full)] → logged and swallowed; the alarm still
  sends, and `ExecutionResult` still carries the error.
- [A repeating failure re-writes identical state every run] → idempotent overwrite of the same two
  fields; file churn is one atomic replace per failure, no larger than a successful run's write.
- [Failure-path MQTT publish adds latency to the failure path] → bounded by the existing
  `connect_timeout`/`wait_for_publish(timeout=...)` waits in `publish_plugin_run_to_mqtt`
  (record `0015`); worst case unchanged from a success-path publish.
- [`last_error` may confuse a plugin whose own state class re-serialises the whole state object] →
  plugins already add fields beyond the base; `from_dict` tolerance is the existing contract
  (record `0009`).

## Migration Plan

None required: additive nullable fields, no deployment ordering, rollback is reverting the change.
First deploy after the change writes `last_error: null` into each state file on its next
successful run; failure visibility begins with the first failure.

## Open Questions

None.
