# threaded-task-safety — tasks

## 1. Scope `slsk` TLS to its own client

- [x] 1.1 Add failing tests in `test/test_plugin_slsk.py` for `slsk.get_client`, patching
  `informa.plugins.slsk.SlskdClient` where the constructor is looked up: with a `CA_CERT` path set,
  the client is constructed with that path as `verify_ssl`; with `CA_CERT` unset or empty,
  `verify_ssl` is `True`; a missing `SLSKD_API_KEY` still raises `MissingSlskdApiKey`; and
  constructing the client does not create or modify `REQUESTS_CA_BUNDLE`
- [x] 1.2 Add failing tests that `slsk.fetch_user_file_listing` and `slsk.enqueue_download` leave
  `REQUESTS_CA_BUNDLE` untouched while executing: with `CA_CERT` set, the mocked client observes the
  variable during each API call, both initially unset and set to a sentinel, rather than checking only
  after the old decorator would have restored it
- [x] 1.3 Implement the scoped verification in `slsk.get_client`, delete `slskd_ca_context` and its
  decorators from `fetch_user_file_listing` and `enqueue_download`, and remove the now-unused
  `contextlib` and `functools` imports; confirm the tests from 1.1 and 1.2 pass
- [x] 1.4 Write `docs/decisions/0018-plugin-shared-state-isolation.md` with status `Proposed`,
  covering design decisions 1–4, their process/thread boundaries and residual risks, and the design's
  record-coverage conclusion; name its amendment of `0010`'s `REQUESTS_CA_BUNDLE` sentence and add
  its row to `docs/decisions/README.md`
- [x] 1.5 Mark record `0010` `Accepted (amended)` with an amendment block naming `0018`, update its
  index row, and confirm the record's other environment claims stand
- [x] 1.6 Run `{gate}` including `make typecheck`, and commit this group

## 2. Serialise direct state writers with the plugin execution

- [x] 2.1 Add failing tests that each direct state-writing command raises
  `PluginAlreadyRunning` while the plugin's lock is held, before any state load or filesystem/network
  side effect, and leaves the original lock owner and state write untouched: `slsk.remove_completed`,
  `slsk.rename_user`, `slsk.rename_user_pattern`, `slsk.delete_cache`, `slsk.verify_completed`
  without `--dry-run`, `dans.validate` with `fix`, and `dans.delete`; confirm
  `slsk.verify_completed --dry-run` and `dans.validate` without `fix` still proceed
- [x] 2.2 Add regression tests that a second `InformaPlugin.execute` on a busy plugin still raises
  `PluginAlreadyRunning` through the same guard, and, using events plus a mocked rtorrent boundary,
  that the scheduled `f1torrents.add_torrents` task waits on the blocking `execution_lock` and
  completes after its owner releases
- [x] 2.3 Implement `InformaPlugin.execution_guard` as a non-blocking context manager raising
  `PluginAlreadyRunning`, use it in `execute`, and acquire it at command entry before the first load
  or side effect whenever a command from 2.1 is mutating, holding it through the full write; confirm
  the tests from 2.1 and 2.2 pass
- [x] 2.4 Run `{gate}` including `make typecheck`, and commit this group

## 3. Capture CLI stdout per request

- [x] 3.1 Add failing tests, synchronised with events rather than timing sleeps, that two concurrent
  `InformaPlugin.cli_handler` invocations each capture only their own output for callbacks using
  `print` and `click.echo`, while writes from an uncaptured thread reach the saved underlying stream
  asserted with fd-level capture; also verify that `sys.stdout` is restored after normal and
  exceptional exits, partial output is retained on the existing error path, and the generated
  endpoint remains synchronous
- [x] 3.2 Implement `capture_cli_output` in `informa/lib/utils.py` with lock-free write routing and a
  yielded buffer that remains readable after exit; use it in `InformaPlugin.cli_handler` in place of
  `contextlib.redirect_stdout` without changing the synchronous endpoint or return/error ordering,
  then confirm the tests from 3.1 and the existing `TestCliHandler` mapping tests pass
- [x] 3.3 Run `{gate}` including `make typecheck`, and commit this group

## 4. Scope shared logger capture to the capturing thread

- [x] 4.1 Add failing tests, synchronised with events rather than timing sleeps, that two concurrent
  `capture_plugin_logs` captures of one logger each record only their own thread's log records; start
  from concrete and `NOTSET` original levels different from the capture level and verify exact
  restoration after the last exit in either completion order and after exceptional exits, then
  confirm the existing `TestCapturePluginLogs` tests still pass
- [x] 4.2 Implement the thread filter and reference-counted level handling in
  `capture_plugin_logs`, and confirm the tests from 4.1 pass
- [x] 4.3 Run `{gate}` including `make typecheck`, and commit this group

## 5. Operator notes and record acceptance

- [x] 5.1 Update `README.md`: a direct state-mutating command reports the plugin as already running
  and can be retried after the current run finishes, and `CA_CERT` scopes `slsk`'s outbound client
  rather than the process trust store
- [x] 5.2 Set `0018` to `Accepted`, update its row in `docs/decisions/README.md`, and re-check the
  record-coverage list in this change's design against every standing record
- [x] 5.3 Run `{gate}` including `make typecheck`, and commit this group

## Review 1 Findings

Blocking: R1.2. Should-fix: R1.1.

- [ ] R1.1 Keep every overlapping logger capture's requested level effective until its own exit, with differing-level regression tests in both exit orders
- [ ] R1.2 Preserve uncaptured-thread writes through a routing-stream reference held across the last capture exit, with a synchronised regression test
