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
- `capture_plugin_logs` attaches a handler to the shared `'transto'` logger and sets its capture
  level without restoring the previous level. `westpac_statements.process_statement` and
  `hsbc_statements.process_statement` run at the same daily schedule and can each record the other's
  logs, or leave the logger at the capture level.

## Goals / Non-Goals

**Goals**: plugin-specific TLS verification reaches only the client that needs it; within one server
process, every writer of a plugin's state serialises with that plugin's execution; a CLI command's
stdout belongs to its own HTTP response; concurrent captures of a third-party logger stay isolated
and leave the logger's level as they found it; the contracts and their boundaries are recorded.

**Non-Goals**: changing the threaded execution model or reducing plugin concurrency; replacing the
CLI transport, `CliResponse`/error envelope, state format or plugin authoring contract; process
isolation through subprocesses; cross-process state locks between `--local` commands and the server;
making read-only slsk feather-cache reads atomic; fixing `pl.Config` global display settings or
import-time environment snapshots, which do not corrupt other plugins' data.

## Decisions

1. **`slsk.get_client` scopes its CA to its own client.** It constructs
   `SlskdClient(..., verify_ssl=os.environ.get('CA_CERT') or True)`, and
   `slskd_ca_context` and its two decorators are deleted along with the now-unused
   `contextlib`/`functools` imports. `slskd_api==0.2.4` assigns `verify_ssl` to the client's own
   `requests.Session`; an unset or empty `CA_CERT` leaves ordinary verification. *Alternative
   rejected*: locking the environment swap — `os.environ` is still process-global, so any other
   library reading it during the window still sees the wrong bundle.
2. **Direct state writers use a non-blocking, process-local execution guard.** A new
   `InformaPlugin.execution_guard` context manager acquires the plugin's existing lock without
   blocking and raises `PluginAlreadyRunning` when busy; `execute` and the direct state-mutating CLI
   commands use it. The CLI surface already maps that error to 409, and local dispatch keeps the same
   message and nonzero exit. Each listed command acquires the guard at entry, before its first state
   load or external side effect, and holds it through the complete load–modify–write sequence:
   `slsk.remove_completed`, `slsk.rename_user`, `slsk.rename_user_pattern`, `slsk.delete_cache`,
   `slsk.verify_completed` only when not `--dry-run`, `dans.validate` only when `--fix`, and
   `dans.delete`. Read-only JSON state commands need no lock because `write_state` replaces the
   destination atomically. `slsk.verify_completed --dry-run` also reads the non-atomically rewritten
   feather cache; that pre-existing read race is explicitly outside this direct-writer change and is
   recorded as residual risk rather than hidden by the JSON rationale. `dans.validate` without
   `--fix` discards its in-memory edits and likewise remains unlocked. `f1torrents.add_torrents`
   keeps using the blocking `execution_lock`, since this scheduled task may wait for an in-flight run
   rather than skip its state write. These locks coordinate only within one process: `--local` and
   server instances can still address the same state directory independently, and no cross-process
   lock is introduced. *Alternative rejected*: blocking on the lock from CLI commands — the
   15-second client timeout expires while the scheduled run continues, leaving a queued state edit.
3. **CLI stdout is captured per request, thread-scoped.** A new `capture_cli_output` context manager
   in `informa/lib/utils.py` uses a lock only to install or remove one routing stream and to maintain
   its active-capture count; neither callback execution nor stream writes hold that lock. The first
   capture saves the current stream. A `threading.local` associates each capture with its calling
   thread, so routing a write needs no shared-registry lookup: captured threads write to their own
   buffer and every other thread delegates to the saved underlying stream. Every capture clears its
   thread-local buffer in `finally`, and the last active capture restores the saved stream even when
   its callback raises. The yielded buffer remains open and readable after exit, preserving
   `cli_handler`'s success and error-path ordering. `InformaPlugin.cli_handler` uses the helper
   instead of `contextlib.redirect_stdout`, and its generated endpoint remains synchronous so FastAPI
   continues to run each invocation in a worker thread. Status mapping, partial output on errors and
   `CliResponse`/error bodies are unchanged.
   *Alternatives rejected*: serialising captures behind a lock — a long `run` would block every
   other CLI command — and asking every CLI command to return its output, which rewrites the whole
   CLI surface and loses partial output printed before a failure.
4. **Log capture is thread-scoped and level-safe.** `capture_plugin_logs` attaches its handler with a
   filter matching the capturing thread's `threading.get_ident()`, and coordinates the logger level
   under a lock: the first concurrent capture for a logger saves its exact original level, including
   `NOTSET`, and sets the capture level; the last one restores that saved value. Handler removal and
   level bookkeeping run in `finally` on the capturing thread, independently of which overlapping
   capture exits first, so no stale thread identifier or level reference remains. *Alternative
   rejected*: serialising the whole capture — one statement import would wait on the other's external
   import and email — and restoring the level per context, which races between overlapping captures.
5. **The shared-state contract is recorded and the standing sentence amended.** A new
   `docs/decisions/0018-plugin-shared-state-isolation.md` records decisions 1–4: plugin-specific
   configuration reaches the component that uses it rather than process-global state, per-plugin
   state writers share the execution lock, and CLI stdout/logger captures are thread-scoped. It
   amends `0010`'s sentence that `slsk` temporarily maps `CA_CERT` to `REQUESTS_CA_BUNDLE`. Those
   four contracts are durable; helper structure, implementation names and test cases remain local
   to this change.

### Record coverage

Records `0003`, `0004`, `0005`, `0006`, `0007`, `0008`, `0009`, `0010`, `0011`, `0012`, `0013`,
`0014`, `0015` and `0016` name symbols used above and were checked. Only `0010` contains a sentence
this change makes false, so it is the sole standing record amended. The threaded execution and
process-local lock in `0013`, CLI envelope and 409 mapping in `0014`, atomic state replacement in
`0015`, stdout response contract in `0007`, and CA mount in `0011` remain in force; the other checked
records need no change. Record `0018` must carry the process/thread boundaries and residual risks,
not merely the four mechanism summaries.

## Risks / Trade-offs

- [A third-party library writes directly to file descriptor 1, bypassing the routing stream] → the
  current CLI commands output through `print`, `click.echo` and `rich`; tests cover `print` and
  `click.echo`, and the fallback keeps other threads' output on the real stream.
- [A future library logs from helper threads inside a captured block] → those records are not
  captured by the thread filter. The current `transto` statement-import call path is synchronous and
  creates no helper threads; the record names this future extension point rather than inventing
  cross-thread attribution now.
- [Widening a shared logger's level also affects other handlers] → while a capture is active, records
  from other threads can pass the logger's level gate and reach its existing handlers or propagation,
  although they cannot enter the capture's buffer. The record limits the isolation claim to capture
  buffers and accepts this transient effect rather than serialising statement imports.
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
