# threaded-task-safety

## Why

Scheduled plugins run concurrently in worker threads, but four classes of plugin code still mutate
shared process state. In production, `slsk` temporarily overwrote `REQUESTS_CA_BUNDLE`, so other
plugins' HTTPS calls during that window failed certificate verification against the wrong trust
store. The remaining shared-state work that decision `0013`'s consequences call for is small and
concrete: direct state-writing CLI commands, process-wide CLI stdout capture, and a shared log
capture helper.

## What Changes

- `slsk.get_client` verifies TLS through its own client. It passes
  `verify_ssl=os.environ.get('CA_CERT') or True` to `SlskdClient`, whose session carries the value;
  `slskd_ca_context`, its decorators and the environment mutation are removed. Unset or empty
  `CA_CERT` keeps normal verification.
- Within one server process, a state-mutating CLI command acquires its plugin's execution lock
  without blocking before its complete load–modify–write sequence, and reports
  `PluginAlreadyRunning` when the plugin is busy: `slsk.remove_completed`, `slsk.rename_user`,
  `slsk.rename_user_pattern`, `slsk.delete_cache`, `slsk.verify_completed` without `--dry-run`,
  `dans.validate` with `--fix`, and `dans.delete`. The HTTP surface already maps that error to 409.
- `InformaPlugin.cli_handler` stops redirecting process-wide stdout. A thread-scoped capture keeps
  each CLI command's `print`, `click.echo` and rendered output in its own response.
- `capture_plugin_logs` captures only the records emitted by the capturing thread and restores the
  logger's original level when its last concurrent capture exits.
- BREAKING: a state-mutating CLI command issued while that plugin is running now reports the plugin
  as already running instead of racing the scheduled run.

## Impact

- Affected: `informa/lib/plugin.py`, `informa/lib/utils.py`, `informa/plugins/slsk.py`,
  `informa/plugins/dans.py`, the tests covering them, `docs/decisions/0010` (amended) and a new
  `0018` shared-state record, plus the operator notes in `README.md`.
- Dependencies: none. `slskd_api==0.2.4` already assigns `verify_ssl` to the client's own session.
- Operational: the CLI/server pair is unchanged in shape; only the busy-plugin behaviour of direct
  state-mutating commands changes. The server image is rebuilt and restarted with the change.
- Out of scope: reverting or weakening threaded execution; a subprocess or per-plugin isolation
  model; cross-process state locks between `--local` commands and the server; making read-only slsk
  feather-cache reads atomic; authentication; changing plugin state files, CLI transport or response
  shapes; `dans` and `slsk` state schemas; `pl.Config` display state and import-time environment
  snapshots such as `mp3.MP3HOME`, which do not affect other plugins' correctness.
