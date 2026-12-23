# plugin-last-error — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-24

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] Failure evidence lives in plugin state (`last_error`/`last_error_at` on `StateBase`) — over a separate per-plugin error file or a memory-only field, because state is already atomic, guarded and read by every existing surface, and the alternatives are lost on restart or invisible to consumers (record: 0019 owed, task group 4)
- [propose] The record is a bounded `'<class>: <message>'` summary, not a traceback — tracebacks stay in email and (now) server logs; a cap bounds what an arbitrary exception message can broadcast to MQTT and the admin API
- [propose] Failure paths write state best-effort *before* `raise_alarm`, and alarm-send failures are caught so `ExecutionResult` survives — over the current order, where a Mailgun failure can escape `execute` and lose the run's error
- [propose] `raise_alarm` logs `exc_info` at every level — over the DEBUG-only logging, which is why the traceback currently exists only in email
- [propose] Surfacing reuses the metadata pipeline: `refresh_metadata`, `plugin_list`, a retained `last_error` MQTT topic with an autodiscovery sensor, and `last-run` output; the `admin list` table columns stay unchanged
- [propose] Out of scope: alarm-email deduplication, tracebacks in state, new endpoints, activating `setup_mqtt` in production; the kindle_gcal `asyncio.run` fix landed separately in `63e1e35`

## Latest stage: propose

Proposed the durable per-plugin failure record the kindle_gcal incident exposed: a two-day
unhandled-exception loop was visible only via email because `InformaPlugin.execute` wrote state
only after success, logged alarms without tracebacks at INFO, and let alarm-send failures escape.
The change adds `last_error`/`last_error_at` to `StateBase`, records failures best-effort in
`execute`'s three except branches (cleared on success), surfaces them through `plugin_list`, a
retained `informa/<plugin>/last_error` MQTT topic, and `last-run`, and hardens `raise_alarm` to log
with `exc_info` at every level. Four task groups, test-first: state recording, surfacing, alarm
logging, then decision records (`0019` owed; `0005`/`0008` amended) and operator docs.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-24 | propose | 16 tasks across 4 groups | (this commit) |
