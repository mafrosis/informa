# core-runtime-reliability — tasks

## 1. Record the contracts built on the standing architecture

- [x] 1.1 Write `docs/decisions/0013-run-plugins-off-the-api-event-loop.md` (design decisions 1–4) with status `Proposed`, citing record `0003` and naming the sentences in it that this record changes, and add its row to `docs/decisions/README.md`
- [x] 1.2 Write `docs/decisions/0014-cli-client-server-contract.md` (decisions 5–9) with status `Proposed`, citing records `0004` and `0007`, and add its row to the index
- [x] 1.3 Write `docs/decisions/0015-server-owned-durable-plugin-state.md` (decisions 10–11) with status `Proposed`, citing records `0005`, `0006` and `0008`, and add its row to the index
- [x] 1.4 Write `docs/decisions/0016-isolate-plugin-load-and-lifecycle-failures.md` (decisions 12–13) with status `Proposed`, citing records `0004`, `0006` and `0009`, and add its row to the index

## 2. Make the typecheck gate green

- [x] 2.1 Run `make typecheck` and record the failing files and error count in this group's commit message, as the baseline every later group is measured against
- [x] 2.2 Fix the existing mypy errors in `informa/lib/` and `informa/main.py` with type annotations and narrowing only, changing no behaviour — among them `InformaPlugin.wrap_cli`, `Informa.task`, `InformaPlugin.__post_init__`, `PluginAdapter.process`, `raise_alarm` and `pretty.table` — and confirm `make test` still passes
- [x] 2.3 Fix the existing mypy errors in the plugins with annotations and narrowing only, changing no behaviour — chiefly `load_state` and `load_config` results used as the plugin's own `State` or `Config` class, and `None`-able BeautifulSoup results — and confirm `make test` still passes
- [x] 2.4 For any remaining error caused by the version of a type-stub or typechecking package rather than by this code, pin that package's version in the hatch `test` environment in `pyproject.toml` instead of working around it in code, and name it in this group's commit message
- [x] 2.5 Run `{gate}` in its declared order, `{format}` first, so that any change the formatter makes is typechecked before it is committed; commit this group with `make typecheck` green

## 3. Plugin contract violations and the state-corrupting commands

- [x] 3.1 Add a test that walks every plugin-owned command in `Informa.plugins`, excluding the lib-owned `run` and `last-run` whose underlying callbacks take the plugin as `self`, and asserts each remaining command's underlying callback takes `plugin` as its first parameter; confirm it fails on `dans.stats`, `tob.parse`, `f1torrents.get_torrents` and `kindle_gcal.capture_`
- [x] 3.2 Give those four commands the plugin object as first parameter (`tob.parse` takes the order number as a string) and confirm the test from 3.1 passes
- [x] 3.3 Add failing tests that `slsk.rename_user_pattern` moves the album list between patterns under `completed[username]` and leaves `State.users` unchanged, and that `slsk.remove_completed` removes an album from whichever pattern list holds it and raises `click.ClickException` when no list holds it
- [x] 3.4 Correct both `slsk` commands and confirm the tests from 3.3 pass
- [x] 3.5 Mark record `0009` `Accepted (amended)` for the four commands whose signatures this group corrects — including `kindle_gcal.capture_`, which the record's list of violators omits — with an amendment block naming `0016` and what it changes, and update its index row
- [x] 3.6 Run `{gate}` including `make typecheck`, and commit this group

## 4. Run plugins off the API event loop

- [x] 4.1 Add a failing deterministic test that calls a task registered through `Informa.enable_plugin` with `start_async`, records `threading.get_ident()` in the task function and on the calling event-loop thread, and asserts they differ — rather than relying on sleeps or timing tolerances
- [x] 4.2 Set the Rocketry session execution to `thread` in `Informa.__init__`, update `TestInformaInit.test_rocketry_config` to pin the new execution, and confirm the test from 4.1 passes
- [x] 4.3 Add a failing test that `InformaPlugin.execute` with a relative `STATE_DIR` leaves the process working directory unchanged, writes state under the resolved directory and creates no nested `state` directory; then remove the `contextlib.chdir` call and the hardcoded directory creation from `execute` and `write_state`, resolving `STATE_DIR` and `CONFIG_DIR` to absolute paths where they are read
- [x] 4.4 Add a failing test that `slsk.fetch_user_file_listing` writes its cache file under the plugin's state directory regardless of the working directory; then give it the state directory as a parameter and write the cache there
- [x] 4.5 Add a failing test that `kindle_gcal.main` runs `capture` to completion before returning; then replace `asyncio.ensure_future` with `asyncio.run`
- [x] 4.6 Mark records `0003` and `0005` `Accepted (amended)` wherever this group makes a sentence in them false — including the record's note that `TestInformaInit.test_rocketry_config` pins async execution — with an amendment block naming `0013` and what it changes, and update their index rows
- [x] 4.7 Run `{gate}` including `make typecheck`, and commit this group

## 5. CLI client/server contract

- [x] 5.1 Add failing tests against `InformaPlugin.cli_handler`: `click.ClickException` produces 400 with its message, `AppError` and dataclasses `ValidationError` 422, `PluginAlreadyRunning` and `PluginDisabled` 409 rather than 422, an unexpected exception 500 with the exception message, and every error body contains both `output` and `detail` so output printed before the error is preserved
- [x] 5.2 Implement the status mapping in `cli_handler`, returning `JSONResponse` error bodies while retaining `CliResponse(output=...)` on success and matching `PluginAlreadyRunning` and the disabled-plugin case before the generic `AppError` rule, and confirm the tests from 5.1 pass
- [x] 5.3 Add failing tests against a new `Informa.register_cli_routes` that a plugin's CLI routes exist whether the plugin is enabled or not, that `run_now_impl` raises a new `PluginDisabled` naming `informa admin enable` for an explicitly disabled plugin for both HTTP and in-process callers, and that any other command executes
- [x] 5.4 Implement `Informa.register_cli_routes`, call it from `informa.main.start` for every loaded plugin, remove CLI route creation from `Informa.enable_plugin`, and confirm the tests from 5.3 pass without running uvicorn or Rocketry
- [x] 5.5 Add failing client tests in `test_cli.py`: the request timeout comes from a root `--timeout` option (default 15) and from `run`'s own `--timeout` (default 600), neither timeout is included in the JSON callback kwargs, an error response prints captured output then the server's message to stderr and exits 1, a 2xx response that is not the expected JSON is an error rather than silent success, `INFORMA_SERVER` is used when `--server` is absent, `--local` runs the command in-process with the same error message and nonzero exit as HTTP (including when disabled), the `LOCAL` variable is ignored, and an empty `CA_CERT` leaves TLS verification on
- [x] 5.6 Implement the `--timeout`, `INFORMA_SERVER` and `--local` options in `informa/cli.py` and `InformaPlugin.wrap_cli`, carrying the root options in `CliOpts`, making `run`'s timeout `expose_value=False` and reading it from the Click context so it never reaches the callback, and replacing every `LOCAL` check including the `admin` commands; update the `runner` fixture in `test/conftest.py` and `test_server_option` accordingly
- [x] 5.7 Make the `admin` commands use the root timeout, report a non-JSON error body as its status line instead of raising, return 404 with a message when `plugin_enable` or `plugin_disable` names a plugin the server does not know instead of raising `KeyError`, and render the load-error and invalid-state entries supplied by `plugin_list` in `admin list` rather than assuming every entry is an ordinary enabled or disabled plugin
- [x] 5.8 Add failing tests that `InformaPlugin.execute` returns an `ExecutionResult` with the item count on success and the exception on failure, keeping the `None`-to-`1` count fallback that `test_execute_plugin_returns_none` pins, and that `alarm=False` suppresses `raise_alarm`; then make `run_now_impl` use that flag, print `Ran <plugin>: N items` on success, and raise the captured exception on failure
- [x] 5.9 Mark records `0004` and `0007` `Accepted (amended)` wherever this group makes a sentence in them false — `0004`'s claim that a disabled plugin receives no CLI routes no longer holds — with an amendment block naming `0014` and what it changes, update their index rows, and update the `CLI dispatch` row of the terminology table, which names `LOCAL`
- [x] 5.10 Run `{gate}` including `make typecheck`, and commit this group

## 6. Durable, server-owned plugin state

- [x] 6.1 Add a failing test that `InformaPlugin.write_state` replaces the state file via a temporary file in the same directory, leaving the previous file intact and no temporary file behind when the write fails
- [x] 6.2 Implement the atomic write and confirm the test from 6.1 passes
- [x] 6.3 Add a failing test that a refused MQTT connection does not prevent `write_state` from completing and is logged as a warning, and that a broker which accepts no connection within a bounded wait cannot hang the task; then publish to MQTT after the state write using paho's `connect_timeout` and `wait_for_publish(timeout=...)` with its network loop started and stopped in `finally`, read the broker host from `MQTT_HOST` in both the publish helper and `setup_mqtt`, and rename `test_execute_plugin_no_mqtt_when_sync` to name the DEBUG-level condition it actually tests
- [x] 6.4 Add a failing test that a state file with invalid JSON syntax raises `StateJsonDecodeError` naming the plugin and file instead of silently initialising fresh state, that a schema-invalid file does the same, and that importing `informa.cli`, listing plugins and loading every other plugin still succeed; then remove the state read from `InformaPlugin.__post_init__`, add `refresh_metadata` to read `last_run` and `last_count` on demand for `plugin_list` and after a successful `execute`, and update the fixtures in `test_plugin.py` that patch `__post_init__`
- [x] 6.5 Add a failing test that a second `InformaPlugin.execute` on the same plugin while one is running raises `PluginAlreadyRunning`, and that the CLI surface reports it as 409; then add the per-plugin lock and the exception, subclassing `AppError`
- [x] 6.6 Mark records `0005`, `0006` and `0008` `Accepted (amended)` wherever this group makes a sentence in them false — the silent reset on invalid JSON, the eager state load at plugin construction, and publication before the state write — with an amendment block naming `0015` and what it changes, update their index rows, and review the MQTT test named in `0008` as misnamed
- [x] 6.7 Run `{gate}` including `make typecheck`, and commit this group

## 7. Plugin loading and lifecycle isolation

- [x] 7.1 Add a failing test that a plugin module which registers a task and then raises `ImportError` is recorded with its error on `Informa`, has its partial `InformaPlugin` removed, is shown by `plugin_list`, and does not prevent the remaining plugins from loading; then make `Informa.init` tolerate any import exception and roll back that partial registration
- [x] 7.2 Add failing tests that disabling then re-enabling `kindle_gcal` three times leaves exactly one copy of each of its routes, and that disabling a plugin whose API prefix is a prefix of another plugin's router removes none of the other plugin's routes; then record the routes `enable_plugin` adds on the plugin and remove those objects in `disable_plugin`
- [x] 7.3 Add a failing test that `run` and `last-run` are absent from a plugin without `main` (such as `mp3`) and that a command failing the parameter check is dropped with a logged error; then implement both in `Informa.configure_cli`
- [x] 7.4 Mark records `0004`, `0006` and `0009` `Accepted (amended)` wherever this group makes a sentence in them false, with an amendment block naming `0016` and what it changes, and update their index rows
- [x] 7.5 Run `{gate}` including `make typecheck`, and commit this group

## 8. Operator documentation and record acceptance

- [x] 8.1 Add an operator section to `README.md`: choosing a server (`--server`, `INFORMA_SERVER`, the default), `--local`, `--timeout` and `run`'s timeout, that a client timeout does not cancel server work and a retry can report `PluginAlreadyRunning`, exit codes and error output, behaviour on a disabled plugin, `MQTT_HOST`, that remote command paths refer to the server, how to repair an unreadable state file including the `slsk` case, and that a `uv tool` CLI install is a snapshot which must be reinstalled to pick up these changes
- [x] 8.2 Set records `0013`–`0016` to `Accepted` and update their rows in `docs/decisions/README.md`, checking that every standing record this change contradicted is marked amended
- [x] 8.3 Run `{gate}`, and commit this group

## Review 1 Findings

- [x] R1.1 Persist state before MQTT publication, with an ordering test that fails when publication precedes the write
- [x] R1.2 Convert all state read/decode/inflate failures to `StateJsonDecodeError`; test invalid decimals, invalid UTF-8 and I/O errors through `plugin_list`
- [x] R1.3 Serialize `f1torrents.add_torrents` through the per-plugin execution lock
- [x] R1.4 Resolve the Westpac statements directory absolutely after the chdir removal, with a relative-default test
- [x] R1.5 Handle paho `ValueError` and log publish timeouts; test both outcomes and persistence
- [x] R1.6 Restrict timeout removal to the lib-owned `run` command; test a custom callback with its own `timeout` argument
- [x] R1.7 Validate CLI response envelope shape and required fields; test `{}`, arrays and scalar JSON
- [x] R1.8 Reject `slsk.rename_user_pattern` onto an existing destination pattern, with a collision test

### Deviations from the plan

- Task 5.6 planned for `run`'s `--timeout` to use `expose_value=False` with the value read from the
  Click context. Measured during apply: Click excludes an `expose_value=False` parameter from
  `ctx.params` as well, so there is no value in the context to read. The option is exposed
  normally and `InformaPlugin.wrap_cli` pops `timeout` from the callback kwargs before anything
  else; the invariant (no timeout in the callback kwargs or the JSON body) holds and is pinned by
  tests asserting `timeout` is absent from the POST body.
