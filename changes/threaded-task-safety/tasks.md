# threaded-task-safety — tasks

## 1. Scope `slsk` TLS to its own client

- [ ] 1.1 Add failing tests in `test/test_plugin_slsk.py` for `slsk.get_client`: with a `CA_CERT`
  path set, `SlskdClient` is constructed with that path as `verify_ssl`; with `CA_CERT` unset or
  empty, `verify_ssl` is `True`; a missing `SLSKD_API_KEY` still raises `MissingSlskdApiKey`; and
  constructing the client does not create or modify `REQUESTS_CA_BUNDLE`
- [ ] 1.2 Add a failing test that `slsk.fetch_user_file_listing` and `slsk.enqueue_download` leave
  `REQUESTS_CA_BUNDLE` untouched while executing, with the client mocked
- [ ] 1.3 Implement the scoped verification in `slsk.get_client`, delete `slskd_ca_context` and its
  decorators from `fetch_user_file_listing` and `enqueue_download`, and remove the now-unused
  `contextlib` and `functools` imports; confirm the tests from 1.1 and 1.2 pass
- [ ] 1.4 Write `docs/decisions/0018-plugin-shared-state-isolation.md` with status `Proposed`,
  covering design decisions 1–4, naming its amendment of `0010`'s `REQUESTS_CA_BUNDLE` sentence, and
  add its row to `docs/decisions/README.md`
- [ ] 1.5 Mark record `0010` `Accepted (amended)` with an amendment block naming `0018`, update its
  index row, and confirm the record's other environment claims stand
- [ ] 1.6 Run `{gate}` including `make typecheck`, and commit this group

## 2. Serialise direct state writers with the plugin execution

- [ ] 2.1 Add failing tests that each direct state-writing command raises
  `PluginAlreadyRunning` and writes nothing while the plugin's lock is held:
  `slsk.remove_completed`, `slsk.rename_user`, `slsk.rename_user_pattern`, `slsk.delete_cache`,
  `slsk.verify_completed` without `--dry-run`, `dans.validate` with `fix`, and `dans.delete`; confirm
  `slsk.verify_completed --dry-run` and `dans.validate` without `fix` still proceed
- [ ] 2.2 Add a failing test that a second `InformaPlugin.execute` on a busy plugin still raises
  `PluginAlreadyRunning` through the same guard, and that `f1torrents.add_torrents` keeps waiting on
  the blocking `execution_lock`
- [ ] 2.3 Implement `InformaPlugin.execution_guard` as a non-blocking context manager raising
  `PluginAlreadyRunning`, use it in `execute` and in the state-mutating branches of the commands from
  2.1, and confirm the tests from 2.1 and 2.2 pass
- [ ] 2.4 Run `{gate}` including `make typecheck`, and commit this group

## 3. Capture CLI stdout per request

- [ ] 3.1 Add failing tests that two concurrent `InformaPlugin.cli_handler` invocations each capture
  only their own output for a callback using `print` and `click.echo`, while writes from an
  uncaptured thread reach the underlying stream, and that the underlying `sys.stdout` is restored
  after the captures
- [ ] 3.2 Implement `capture_cli_output` in `informa/lib/utils.py` and use it in
  `InformaPlugin.cli_handler` in place of `contextlib.redirect_stdout`; confirm the tests from 3.1
  and the existing `TestCliHandler` mapping tests pass
- [ ] 3.3 Run `{gate}` including `make typecheck`, and commit this group

## 4. Scope shared logger capture to the capturing thread

- [ ] 4.1 Add failing tests that two concurrent `capture_plugin_logs` captures of one logger each
  record only their own thread's log records, that the logger's original level is restored when the
  last capture exits, and that it is restored when a captured block raises; confirm the existing
  `TestCapturePluginLogs` tests still pass
- [ ] 4.2 Implement the thread filter and reference-counted level handling in
  `capture_plugin_logs`, and confirm the tests from 4.1 pass
- [ ] 4.3 Run `{gate}` including `make typecheck`, and commit this group

## 5. Operator notes and record acceptance

- [ ] 5.1 Update `README.md`: a direct state-mutating command reports the plugin as already running
  and can be retried after the current run finishes, and `CA_CERT` scopes `slsk`'s outbound client
  rather than the process trust store
- [ ] 5.2 Set `0018` to `Accepted`, update its row in `docs/decisions/README.md`, and check the
  amendment matrix in this change's design against every standing record
- [ ] 5.3 Run `{gate}` including `make typecheck`, and commit this group
