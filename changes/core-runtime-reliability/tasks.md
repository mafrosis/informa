# core-runtime-reliability — tasks

## 1. Record the architectural contracts

- [ ] 1.1 Write decision record `0003` "Run plugins off the API event loop" (design decisions 1–4) in `docs/decisions/` with status `Proposed`, and add its row to `docs/decisions/README.md`
- [ ] 1.2 Write decision record `0004` "Define the CLI client/server contract" (decisions 5–9) with status `Proposed`, and add its row to the index
- [ ] 1.3 Write decision record `0005` "Server-owned, durable plugin state" (decisions 10–11) with status `Proposed`, and add its row to the index
- [ ] 1.4 Write decision record `0006` "Isolate plugin load and lifecycle failures" (decisions 12–13) with status `Proposed`, and add its row to the index

## 2. Plugin contract violations and the state-corrupting commands

- [ ] 2.1 Add a test that walks every command of every plugin in `Informa.plugins` and asserts the command's underlying callback takes `plugin` as its first parameter; confirm it fails on `dans.stats`, `tob.parse` and `f1torrents.get_torrents`
- [ ] 2.2 Give `dans.stats`, `tob.parse` and `f1torrents.get_torrents` the plugin object as first parameter (`tob.parse` takes the order number as a string) and confirm the test from 2.1 passes
- [ ] 2.3 Add failing tests that `slsk.rename_user_pattern` moves the album list between patterns under `completed[username]` and leaves `State.users` unchanged, and that `slsk.remove_completed` removes an album from whichever pattern list holds it and raises `click.ClickException` when no list holds it
- [ ] 2.4 Correct both `slsk` commands and confirm the tests from 2.3 pass
- [ ] 2.5 Run `{gate}` and commit this group

## 3. Run plugins off the API event loop

- [ ] 3.1 Add a failing test that starts a Rocketry session configured as `Informa` configures it with a task whose function sleeps, and asserts a coroutine on the session's loop keeps running throughout the sleep
- [ ] 3.2 Set the Rocketry session execution to `thread` in `Informa.__init__` and confirm the test from 3.1 passes
- [ ] 3.3 Add a failing test that `InformaPlugin.execute` with a relative `STATE_DIR` leaves the process working directory unchanged, writes state under the resolved directory and creates no nested `state` directory; then remove the `contextlib.chdir` call and the hardcoded directory creation from `execute` and `write_state`, resolving `STATE_DIR` and `CONFIG_DIR` to absolute paths where they are read
- [ ] 3.4 Add a failing test that `slsk.fetch_user_file_listing` writes its cache file under the plugin's state directory regardless of the working directory; then give it the state directory as a parameter and write the cache there
- [ ] 3.5 Add a failing test that `kindle_gcal.main` runs `capture` to completion before returning; then replace `asyncio.ensure_future` with `asyncio.run`
- [ ] 3.6 Run `{gate}` including `make typecheck`, and commit this group

## 4. CLI client/server contract

- [ ] 4.1 Add failing tests against `InformaPlugin.cli_handler`: `click.ClickException` produces 400 with its message, `AppError` 422, an unexpected exception 500 with the exception message, and output printed before the error is returned with it
- [ ] 4.2 Implement the status mapping in `cli_handler` and confirm the tests from 4.1 pass
- [ ] 4.3 Add failing tests that a plugin's CLI routes exist at server start whether the plugin is enabled or not, that `run` against a disabled plugin produces 409 with a message naming `informa admin enable`, and that any other command executes
- [ ] 4.4 Move CLI route registration out of `Informa.enable_plugin` into server start, implement the 409 for `run`, and confirm the tests from 4.3 pass
- [ ] 4.5 Add failing client tests in `test_cli.py`: the request timeout comes from a root `--timeout` option (default 15) and from `run`'s own `--timeout` (default 600); an error response prints the server's message to stderr and exits 1; `INFORMA_SERVER` is used when `--server` is absent; `--local` runs the command in-process; the `LOCAL` variable is ignored; an empty `CA_CERT` leaves TLS verification on
- [ ] 4.6 Implement the `--timeout`, `INFORMA_SERVER` and `--local` options in `informa/cli.py` and `InformaPlugin.wrap_cli`, replacing every `LOCAL` check including the `admin` commands, and update the `runner` fixture in `test/conftest.py` accordingly
- [ ] 4.7 Make the `admin` commands use the root timeout, report a non-JSON error body as its status line instead of raising, and show load-error and invalid-state plugins in `admin list`
- [ ] 4.8 Add a failing test that `InformaPlugin.execute` returns the item count on success and the exception on failure; then make `run` print `Ran <plugin>: N items` or the error and exit 1 on failure, without sending an alarm email when started from the CLI
- [ ] 4.9 Run `{gate}` including `make typecheck`, and commit this group

## 5. Durable, server-owned plugin state

- [ ] 5.1 Add a failing test that `InformaPlugin.write_state` replaces the state file via a temporary file in the same directory, leaving the previous file intact when the write fails
- [ ] 5.2 Implement the atomic write and confirm the test from 5.1 passes
- [ ] 5.3 Add a failing test that a refused MQTT connection does not prevent `write_state` from completing and is logged as a warning; then publish to MQTT after the state write and read the broker host from `MQTT_HOST`, defaulting to the current host
- [ ] 5.4 Add a failing test that a corrupt state file makes `load_state` raise `StateJsonDecodeError` naming the plugin and file, while importing `informa.cli`, listing plugins and loading every other plugin still succeed; then remove the state read from `InformaPlugin.__post_init__` and read `last_run` and `last_count` on demand
- [ ] 5.5 Add a failing test that a second `InformaPlugin.execute` on the same plugin while one is running raises `PluginAlreadyRunning`, and that the CLI surface reports it as 409; then add the per-plugin lock and the exception
- [ ] 5.6 Run `{gate}` including `make typecheck`, and commit this group

## 6. Plugin loading and lifecycle isolation

- [ ] 6.1 Add a failing test that a plugin module raising `ImportError` on import is recorded with its error on `Informa`, is shown by `plugin_list`, and does not prevent the remaining plugins from loading; then make `Informa.init` tolerate any import exception
- [ ] 6.2 Add a failing test that disabling then re-enabling `kindle_gcal` three times leaves exactly one copy of each of its API routes and no CLI routes are removed; then record the routes `enable_plugin` adds on the plugin and remove those objects in `disable_plugin`
- [ ] 6.3 Add a failing test that `run` and `last-run` are absent from a plugin without `main` (such as `mp3`) and that a command failing the parameter check is dropped with a logged error; then implement both in `Informa.configure_cli`
- [ ] 6.4 Run `{gate}` including `make typecheck`, and commit this group

## 7. Operator documentation and record acceptance

- [ ] 7.1 Add an operator section to `README.md`: choosing a server (`--server`, `INFORMA_SERVER`, the default), `--local`, `--timeout` and `run`'s timeout, exit codes and error output, behaviour on a disabled plugin, `MQTT_HOST`, that remote command paths refer to the server, and how to repair an unreadable state file including the `slsk` case
- [ ] 7.2 Set records `0003`–`0006` to `Accepted` and update their rows in `docs/decisions/README.md`
- [ ] 7.3 Run `{gate}`, and commit this group
