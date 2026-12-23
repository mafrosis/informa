# Propose plugin-last-error

## Why

When a plugin's scheduled run fails, the exception's full detail exists only in the alarm email.
The server log carries a bare `'Unhandled exception <ClassName>'` line, the plugin's state keeps
showing the last *successful* run (the failure never touches it), and MQTT/`admin list` therefore
present a stale-healthy picture. kindle_gcal failed for two days on every scheduled run and the
only trace was email. Failures need a durable, per-plugin record that the existing observability
surfaces can show without leaving the system.

## What Changes

- `StateBase` gains two nullable common fields, `last_error` (a 255-character-bound exception
  summary, e.g. `'RuntimeError: asyncio.run() cannot be called from a running event loop'`) and
  `last_error_at`. Every plugin's state gains the fields; old state files decode unchanged with
  `None` defaults.
- `InformaPlugin.execute` records each caught `AppError`, marshmallow `ValidationError`, and
  generic exception best-effort before alarming. It applies the failure metadata to a freshly
  loaded copy of the last durable state, never to the mutable state a failed `main` may have partly
  changed, and clears both fields on success. An initial state-load failure is alarmed without
  replacing the unreadable file.
- The failure record is surfaced through existing channels: `plugin_list` carries
  `last_error`/`last_error_at`, `informa.cli.list_plugins` marks the status as a failed last run,
  `publish_plugin_run_to_mqtt` publishes a retained `informa/<plugin>/last_error` topic and clears
  it after recovery, `InformaPlugin.setup_mqtt` adds the matching autodiscovery sensor, and
  `InformaPlugin.last_run_impl` prints the recorded error under `last-run`.
- `raise_alarm` attaches `exc_info` whenever an exception is supplied, so server logs carry the
  traceback at INFO as well as DEBUG.
- An alarm-send failure (including `MailgunKeyMissing`, `MailgunSendFailed`, or a requests network
  error) can no longer escape `execute` and replace the original `ExecutionResult.error`.

BREAKING: none. The state schema change is additive and nullable; the admin API payload grows two
keys; MQTT grows a topic; the `admin list` table keeps its existing columns.

## Impact

- Affected code: `StateBase` and `InformaPlugin.execute` / `refresh_metadata` / `last_run_impl` /
  `setup_mqtt` / `publish_plugin_run_to_mqtt` in `informa/lib`, `plugin_list` in `informa/admin`,
  `informa.cli.list_plugins`, and `raise_alarm` in `informa/lib.utils`.
- Operational consequences: a failing plugin becomes visible in `admin list`, MQTT and `last-run`
  without email; every state file gains two nullable keys; captured failures with readable state
  also trigger an atomic, best-effort state write inside the plugin's execution guard. Plugin-owned
  fields retain their last durable values on failure rather than persisting partial work.
- Decision records: `0008`'s exhaustive topic/sensor description and `0005`'s description of
  `StateBase`'s common fields become stale and are amended; the new failure-record policy gets
  record `0019`. The success-only state sentences in `AGENTS.md` are corrected and the `README.md`
  state-file operating notes describe the failure record.
- Deliberately out of scope: failures in scheduled wrappers that bypass `InformaPlugin.execute`
  (which remain Rocketry/`Informa._handle_task_failure` alarms); alarm-email deduplication;
  tracebacks in state (email and logs keep those); new HTTP endpoints or `admin list` columns;
  activating `setup_mqtt` autodiscovery in production; the kindle_gcal `asyncio.run` fix already
  committed separately in `63e1e35`.
