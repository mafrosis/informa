# 18. Plugin shared-state isolation

Date: 2026-12-23

## Status

Accepted

## Context

Record `0013` moved scheduled plugin work onto threads and gave each plugin an execution lock, but
the rest of the shared process state was not made thread-safe at the same time. Four classes of
plugin code still mutate state other threads read:

- `slsk` swapped `os.environ['REQUESTS_CA_BUNDLE']` to `CA_CERT` around `fetch_user_file_listing`
  and `enqueue_download`. Because `requests` reads that variable per HTTPS request, other plugins
  calling public HTTPS hosts during the window verified certificates against the slsk CA instead of
  the system trust store.
- Direct state-mutating CLI commands in `slsk` and `dans` loaded, modified and wrote plugin state
  without the plugin's execution lock, so a command concurrent with a scheduled run could overwrite
  the run's state, and two same-plugin writers could race `write_state`'s fixed temporary file.
- `InformaPlugin.cli_handler` captured command output with `contextlib.redirect_stdout`, which swaps
  `sys.stdout` for the whole process; concurrent CLI handlers captured each other's output.
- `capture_plugin_logs` attached a handler to the shared `transto` logger and set its level without
  restoring it, so the concurrent statement imports recorded each other's logs and the logger could
  stay at the capture level.

## Decision

- **Plugin-specific configuration reaches the component that uses it, not process-global state.**
  `slsk.get_client` passes `verify_ssl=os.environ.get('CA_CERT') or True` to `SlskdClient`, whose
  session carries the value; the environment swap and its decorators are removed. An unset or empty
  `CA_CERT` leaves ordinary verification.
- **Every writer of a plugin's state shares that plugin's execution lock, within one process.**
  `InformaPlugin.execution_guard` acquires the plugin's existing lock without blocking and raises
  `PluginAlreadyRunning` when busy; `execute` and the direct state-mutating CLI commands
  (`slsk.remove_completed`, `slsk.rename_user`, `slsk.rename_user_pattern`, `slsk.delete_cache`,
  `slsk.verify_completed` without `--dry-run`, `dans.validate` with `--fix`, `dans.delete`) hold it
  across the complete load–modify–write sequence. `f1torrents.add_torrents` keeps the blocking
  `execution_lock`, because a scheduled task may wait for an in-flight run. `dans.validate` without
  `--fix` discards its edits and stays unlocked.
- **CLI stdout is captured per request, scoped to the calling thread.** A routing stream in
  `capture_cli_output` sends writes from the capturing thread to its own buffer and delegates every
  other thread's writes to the saved underlying stream. Locks cover only capture installation and
  teardown, never writes.
- **Logger capture is scoped to the capturing thread and restores the level it found.**
  `capture_plugin_logs` filters its handler to the capturing thread's identifier, saves the logger's
  exact original level (including `NOTSET`) on the first concurrent capture, and restores it on the
  last one exiting, in `finally`, in either completion order and after exceptional exits.

These contracts are **process-local**. `--local` CLI commands and a separately started server can
still address the same state directory without a shared lock; no cross-process coordination is
introduced, and none is claimed.

## Residual risks

- `slsk.verify_completed --dry-run` and read-only JSON state commands stay unlocked. JSON reads are
  safe because `write_state` replaces the destination atomically (record `0015`), but a dry run also
  reads the feather cache, which is rewritten non-atomically; that pre-existing read race remains.
- A third-party library writing directly to file descriptor 1 bypasses the routing stream; the CLI
  surface outputs through `print`, `click.echo` and `rich`.
- While a logger capture is active, the widened level lets records from other threads pass the
  logger's gate to its existing handlers or propagation — they cannot enter the capture's buffer.
- Log records emitted from helper threads inside a captured block are not captured; the statement
  import call path is synchronous today. Extending attribution to helper threads is the named
  future extension point, not invented now.

## Consequences

- Other plugins' HTTPS calls are no longer affected by `slsk`'s CA configuration.
- A direct state-mutating CLI command issued while a plugin runs reports `PluginAlreadyRunning`
  (HTTP 409) instead of racing the scheduled run; the command can be retried after the run finishes.
- Each CLI command's output belongs to its own HTTP response.
- Concurrent statement imports no longer record each other's logs, and the `transto` logger's level
  survives every capture.
- The consequences of record `0010` describing `slsk`'s temporary `REQUESTS_CA_BUNDLE` mapping no
  longer describe the mechanism; that record is amended accordingly.
- `TestGetClient`, `TestApiCallsLeaveRequestsCaBundle`, `TestCliHandler`, the `capture_cli_output`
  concurrency tests, `TestCapturePluginLogs` and the execution-guard tests pin these contracts.
