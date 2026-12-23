# threaded-task-safety — test plan

## Automated checks

- **Full suite**: `make test` (pytest via hatch; 308 tests at implementation completion).
- **Narrower run of the touched surface**:
  ```bash
  hatch run test:test test/test_plugin_slsk.py test/test_plugin_dans.py \
      test/test_plugin.py test/test_plugin_f1torrents.py test/test_plugin_hsbc_statements.py
  ```
- **Typecheck** (the `informa/` conditional gate): `make typecheck`
- **Format + lint**: `make lint` then `make check`

## Behaviour pins worth a targeted look

- TLS scoping: `TestGetClient` and `TestApiCallsLeaveRequestsCaBundle` in
  `test/test_plugin_slsk.py` — the mocked slskd client observes `REQUESTS_CA_BUNDLE`
  *during* each API call, both initially unset and set to a sentinel.
- Direct-writer refusals: `TestExecutionGuardBlocksDirectWriters` in
  `test/test_plugin_slsk.py` and `test/test_plugin_dans.py`; `slsk.verify_completed
  --dry-run` and `dans.validate` without `--fix` proceed while busy.
- Blocking wait: `TestAddTorrentsWaitsOnExecutionLock` in `test/test_plugin_f1torrents.py`.
- Stdout isolation: `TestCliOutputIsolation` in `test/test_plugin.py` — concurrent
  `print`/`click.echo` handlers, fd-level check of an uncaptured thread's write,
  restoration on normal and exceptional exit, synchronous endpoint.
- Log capture: `TestCapturePluginLogsThreadScope` in `test/test_plugin_hsbc_statements.py`
  — per-thread records, exact level restoration in both exit orders, NOTSET, exceptional
  exits.
- Guard mutation evidence: removing or inverting `InformaPlugin.execution_guard`'s
  non-blocking acquire turns `TestConcurrentExecution`,
  `TestExecutionGuard::test_execute_raises_through_guard_while_lock_held` and all
  `TestExecutionGuardBlocksDirectWriters` tests red; dropping
  `capture_plugin_logs`' thread filter turns `test_each_capture_records_only_its_own_thread`
  red; dropping the level restore turns the `test_restores_*` tests red.

## Manual steps

1. Start the server (`informa start`) and let `slsk` begin a scheduled run, then issue
   `informa plugin slsk rename-user old new` — expect `Plugin informa.plugins.slsk is
   already running` (409) and no state change; retry after the run finishes and expect
   success.
2. `informa plugin slsk verify-completed USER PATTERN DIRECTORY --dry-run` while `slsk` is
   running — expect it to proceed (read-only).
3. Run two CLI commands against different plugins concurrently and confirm each response
   contains only its own output.
