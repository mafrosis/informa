# Propose plugin-last-error

## Why

When a plugin's scheduled run fails, the exception's full detail exists only in the alarm email.
The server log carries a bare `'Unhandled exception <ClassName>'` line, the plugin's state keeps
showing the last *successful* run (the failure never touches it), and MQTT/`admin list` therefore
present a stale-healthy picture. kindle_gcal failed for two days on every scheduled run and the
only trace was email. Failures need a durable, per-plugin record that the existing observability
surfaces can show without leaving the system.

## What Changes

- `StateBase` gains two nullable common fields, `last_error` (bounded exception summary, e.g.
  `'RuntimeError: asyncio.run() cannot be called from a running event loop'`) and `last_error_at`.
  Every plugin's state gains the fields; old state files decode unchanged with `None` defaults.
- `InformaPlugin.execute` records the failure into state on each of its three failure branches
  (`AppError`, dataclasses `ValidationError`, generic exception) with a best-effort state write,
  and clears both fields on success. State is no longer written *only* after a successful run.
- The failure record is surfaced through the existing channels: `plugin_list` (admin API) carries
  `last_error` / `last_error_at`, `publish_plugin_run_to_mqtt` publishes a retained
  `informa/<plugin>/last_error` topic (with an `InformaPlugin.setup_mqtt` autodiscovery sensor kept
  in step), and `InformaPlugin.last_run_impl` prints the recorded error under `last-run`.
- `raise_alarm` logs the alarm message with the exception attached (`exc_info`) at every level, not
  only when the effective level is DEBUG, so server logs carry the traceback they currently lose.
- An alarm-send failure (e.g. `MailgunSendFailed`) can no longer escape `execute` and lose the
  `ExecutionResult`; the error is logged and the run's failure record already written.

BREAKING: none. The state schema change is additive and nullable; the admin API payload grows two
optional keys; MQTT grows a topic.

## Impact

- Affected code: `StateBase` and `InformaPlugin.execute` / `refresh_metadata` / `last_run_impl` /
  `setup_mqtt` / `publish_plugin_run_to_mqtt` in `informa/lib`, `plugin_list` in `informa/admin`,
  and `raise_alarm` in `informa/lib.utils`.
- Operational consequences: a failing plugin becomes visible in `admin list`, MQTT and `last-run`
  without email; every state file gains two null-able keys; state writes now also happen on
  failure (still atomic per record `0015`, still inside the plugin's execution guard per `0018`).
- Decision records: `0008`'s exhaustive topic sentence and `0005`'s description of `StateBase`'s
  common fields become stale and are amended; the new failure-record policy gets record `0019`;
  the "state only saved after successful execution" sentences in `AGENTS.md` and the `README.md`
  state-file bullet are updated.
- Deliberately out of scope: alarm-email deduplication for repeated identical failures (a state
  comparison could gate it later; needs its own change if wanted); tracebacks in state (email and
  logs keep those); ` Informa.configure_cli`'s `admin list` table columns (the API payload gains
  the keys; the table stays as-is); the kindle_gcal `asyncio.run` fix already committed separately
  in `63e1e35`.
