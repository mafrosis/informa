# threaded-task-safety — design

## Context

The server hosts uvicorn and Rocketry in one process, with Rocketry's session configured
`execution='thread'` and `InformaPlugin.execute` holding a per-plugin lock. Plugin `main` functions
therefore run concurrently with each other and with FastAPI CLI handlers. Most plugin-specific state
became thread-safe in `0013` — the working-directory change is gone and each execution is serialised
— but the consequences of that record call for the remaining shared state to be reviewed, and that
review found four offenders still standing:

- `slsk.slskd_ca_context` mutates `os.environ['REQUESTS_CA_BUNDLE']` around `fetch_user_file_listing`
  and `enqueue_download`. Because `requests` reads that variable per HTTPS request, other plugins
  calling public HTTPS hosts during the window trust the `slsk` CA instead of the system store.
- `slsk` and `dans` CLI commands load, mutate and call `write_state` directly without the plugin lock.
  Concurrent with a scheduled `execute`, a command's older loaded state can overwrite the scheduled
  run, and two same-plugin writers can race `write_state`'s fixed temporary file.
- `InformaPlugin.cli_handler` captures command output with `contextlib.redirect_stdout`, which swaps
  `sys.stdout` for the whole process. Concurrent CLI handlers can write into each other's capture,
  and a `print` from another thread lands in the wrong response.
- `capture_plugin_logs` attaches a handler to the shared `'transto'` logger and raises its level
  without restoring it. `westpac_statements.process_statement` and
  `hsbc_statements.process_statement` run at the same daily schedule and can each record the other's
  logs, or leave the logger at the capture level.

## Goals / Non-Goals

**Goals**: plugin-specific TLS verification reaches only the client that needs it; every writer of a
plugin's state serialises with that plugin's execution; a CLI command's stdout belongs to its own
HTTP response; concurrent captures of a third-party logger stay isolated and leave the logger's
level as they found it; the contracts are recorded.

**Non-Goals**: changing the threaded execution model or reducing plugin concurrency; replacing the
CLI transport, `CliResponse`/error envelope, state format or plugin authoring contract; process
isolation through subprocesses; fixing `pl.Config` global display settings or import-time
environment snapshots, which do not corrupt other plugins' data.

## Decisions

1. **`slsk.get_client` scopes its CA to its own client.** It constructs
   `SlskdClient(..., verify_ssl=os.environ.get('CA_CERT') or True)`, and
   `slskd_ca_context` and its two decorators are deleted along with the now-unused
   `contextlib`/`functools` imports. `slskd_api==0.2.4` assigns `verify_ssl` to the client's own
   `requests.Session`; an unset or empty `CA_CERT` leaves ordinary verification. *Alternative
   rejected*: locking the environment swap — `os.environ` is still process-global, so any other
   library reading it during the window still sees the wrong bundle.
2. **Direct state writers use a non-blocking execution guard.** A new
   `InformaPlugin.execution_guard` context manager acquires the plugin's existing lock without
   blocking and raises `PluginAlreadyRunning` when busy; `execute` and the direct state-mutating CLI
   commands use it. The CLI surface already maps that error to 409, and in-process dispatch keeps the
   same message and nonzero exit. The listed commands wrap their load–modify–write sequences:
   `slsk.remove_completed`, `slsk.rename_user`, `slsk.rename_user_pattern`,
   `slsk.delete_cache`, `slsk.verify_completed` only when not `--dry-run`,
   `dans.validate` only when `--fix`, and `dans.delete`. Read-only commands need no lock, because
   `write_state` replaces the destination atomically. `f1torrents.add_torrents` keeps using the
   blocking `execution_lock`, since a scheduled task may wait for an in-flight run rather than skip
   its state write. *Alternative rejected*: blocking on the lock from CLI commands — the 15-second
   client timeout expires while the scheduled run continues, leaving a queued state edit.
3. **CLI stdout is captured per request, thread-scoped.** A new `capture_cli_output` context manager
   in `informa/lib/utils.py` keeps one routing stream installed under a lock while any capture is
   active. The routing stream sends the calling thread's writes to that thread's buffer and
   delegates every other thread's writes to the underlying `sys.stdout`; when the last active
   capture exits, the original stream is restored. `InformaPlugin.cli_handler` uses it instead of
   `contextlib.redirect_stdout`; status mapping and `CliResponse`/error bodies are unchanged.
   *Alternatives rejected*: serialising captures behind a lock — a long `run` would block every
   other CLI command — and asking every CLI command to return its output, which rewrites the whole
   CLI surface and loses partial output printed before a failure.
4. **Log capture is thread-scoped and level-safe.** `capture_plugin_logs` attaches its handler with a
   filter matching the capturing thread's `threading.get_ident()`, and coordinates the logger level
   under a lock: the first concurrent capture for a logger saves and raises the level, the last one
   restores the original value, and both are done in `finally`. *Alternative rejected*: serialising
   the whole capture — one statement import would wait on the other's external import and email —
   and restoring the level per context, which races between overlapping captures.
5. **The shared-state contract is recorded and the standing sentence amended.** A new
   `docs/decisions/0018-plugin-shared-state-isolation.md` records decisions 1–4: plugin-specific
   configuration reaches the component that uses it rather than process-global state, per-plugin
   state writers share the execution lock, and CLI stdout/logger captures are thread-scoped. It
   amends `0010`'s sentence that `slsk` temporarily maps `CA_CERT` to `REQUESTS_CA_BUNDLE`. The
   change's decisions beyond that amendment are local to this implementation.

## Risks / Trade-offs

- [A third-party library writes directly to file descriptor 1, bypassing the routing stream] → the
  current CLI commands output through `print`, `click.echo` and `rich`; tests cover `print` and
  `click.echo`, and the fallback keeps other threads' output on the real stream.
- [A future library logs from helper threads inside a captured block] → those records are not
  captured by the thread filter; that is the current transto behaviour and the record names the
  extension point rather than inventing cross-thread attribution now.
- [A state-mutating CLI command that previously succeeded during a scheduled run now returns 409] →
  the operator notes say what is running and that the command can be retried after it finishes; the
  refusal is preferable to losing the scheduled run's state or racing the temporary file.
- [The routing stream is new machinery in a small project] → it is confined to one helper with
  concurrency tests, and the alternative of locking every CLI command is worse operationally.
- [Existing tests pin current stdout/logger capture] → the groups name them: `TestCliHandler`'s
  output assertions, and `TestCapturePluginLogs`' handler count, exception and capture tests.

## Migration Plan

Deploy the rebuilt server; the CLI and server continue to use the existing HTTP envelope, and the
only new visible behaviour is a busy-plugin 409 for direct state edits. No state migration is
needed; rollback is reverting this change's commits.

## Open Questions

None. The decisions most worth contesting at proposal review are 2 (fail-fast 409 rather than
waiting) and 3 (thread-routed capture rather than serialised capture); each is one task group.
