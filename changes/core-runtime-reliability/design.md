# core-runtime-reliability — design

## Context

`Informa.start` runs uvicorn and Rocketry's `serve` on one event loop, with the Rocketry session
configured `execution: 'async'`. Rocketry runs a non-coroutine task function directly on that loop,
so `InformaPlugin.execute` — and the plugin's `main` — blocks every HTTP request for its duration.
`execute` also changes the process working directory to the state directory for the duration of
`main`, which is only harmless because nothing else runs while it does.

Plugin CLI commands are dispatched by `InformaPlugin.wrap_cli` as an HTTP POST to a route that
`InformaPlugin.cli_handler` serves; `Informa.enable_plugin` creates those routes only when a plugin
is enabled. The handler has no error handling, the client posts with a two-second timeout and prints
only the HTTP status on failure, and whether a command runs in-process or over HTTP is decided by
the presence of a `LOCAL` environment variable.

`Informa.init` imports every plugin while `informa.cli` is being imported and tolerates only
`ModuleNotFoundError`. `InformaPlugin.__post_init__` reads the plugin's state file at that moment,
so an unreadable state file also fails the import. `disable_plugin` removes routes by path prefix,
which can match another plugin's router, and leaves CLI routes behind so that re-enabling
duplicates them. `execute` publishes to MQTT before `write_state`, and catches every exception
without reporting an outcome to a caller.

## Goals / Non-Goals

**Goals**: the API answers while plugins run; a CLI invocation ends in one of three outcomes the
user can tell apart — the command's output, a message saying what went wrong, or a message saying
the server is unreachable; one plugin's import, state or runtime failure is confined to that plugin;
a plugin's state survives a failed telemetry publish; and the next plugin written cannot silently
violate the contracts above.

**Non-Goals**: the plugin defects listed as out of scope in `proposal.md`; authentication;
changing plugin `main` signatures or the `@app.task` / `@app.api` decorators; a job queue;
rewriting the CLI transport (it stays an HTTP POST of the command's parameters per command).

## Decisions

1. **Scheduled plugin work runs in threads via Rocketry's own execution setting.** The session is
   configured `execution: 'thread'`, so Rocketry starts each task in a worker thread and keeps
   owning its lifecycle and termination. *Alternative rejected*: keeping `execution: 'async'` and
   registering a coroutine that calls `asyncio.to_thread` — it re-implements what the framework
   provides and leaves the loop-thread assumption in place for the next task registered without
   the wrapper.
2. **Plugins stop depending on the process working directory.** `execute` no longer calls
   `contextlib.chdir`; `STATE_DIR` and `CONFIG_DIR` are resolved to absolute paths when read, and
   `slsk.fetch_user_file_listing` writes its cache file under the plugin's state directory instead
   of the current directory. This is a consequence of decision 1: with plugin code on other threads,
   a process-wide directory change would redirect FastAPI handler threads and other plugins.
3. **`kindle_gcal.main` awaits its screenshot.** It calls `capture` to completion with
   `asyncio.run` instead of `asyncio.ensure_future`. Under thread execution there is no running
   loop to schedule onto, and a fire-and-forget capture could already be abandoned when the loop
   closed. The state is now saved only after the image exists.
4. **Each plugin executes at most once at a time.** `execute` holds a per-plugin lock; a second
   concurrent call raises `PluginAlreadyRunning`, which the CLI surface reports as 409. *Alternative
   rejected*: waiting for the lock — it makes a CLI `run` block for an unbounded time behind a
   scheduled run, which is the timeout problem in another form.
5. **The server is chosen by `--server`, then `INFORMA_SERVER`, then the current remote default.**
   *Alternative rejected*: defaulting to a local server — it silently changes where every existing
   unqualified command goes. The `LOCAL` variable is replaced by an explicit `--local` root flag,
   which keeps in-process execution for development without an environment variable deciding it.
6. **Long commands stay synchronous, with per-command, transport-only timeouts.** A root
   `--timeout` (default 15 s) applies to every request; the lib-owned `run` command carries its own
   `--timeout` (default 600 s). These values configure the HTTP request only and are never added to
   the kwargs delivered to a plugin callback: `run`'s option uses `expose_value=False`, and dispatch
   reads its value from the Click context while the root value travels in `CliOpts`. A client timeout
   does not cancel work already running on the server; a retry while that work continues can
   therefore receive `PluginAlreadyRunning`. *Alternative rejected*: a background-job model with run
   IDs and polling — it needs job storage, status routes and retained output, none of which a
   single-user scheduler needs yet.
7. **Server-side failures are HTTP status codes with a message and any captured output, and local
   failures have the same visible outcome.** `cli_handler` maps `click.ClickException` to 400,
   `AppError` and dataclasses `ValidationError` to 422, `PluginAlreadyRunning` and a new
   `PluginDisabled` to 409, and anything else to 500 with the exception message and traceback in the server
   log. Success keeps the `CliResponse(output=...)` shape; failure returns a `JSONResponse` with
   `output` and `detail`, so the client can print partial output before `Error: <detail>`.
   `PluginAlreadyRunning` and `PluginDisabled` are matched before the generic `AppError` rule, or
   they would be reported as 422. `run_now_impl` raises `PluginDisabled` with a message naming
   `informa admin enable <plugin>`; the existing `PluginAlreadyDisabled` remains the admin
   disable-operation error and keeps its existing 400 response. The client exits 1 on an error, and a 2xx response that is
   not the expected JSON is an error rather than a silent success — today a nonempty invalid response
   is swallowed. In-process dispatch catches the callback exception and raises `ClickException` with
   the same message rather than leaking a traceback. The same 404-with-a-message rule applies to
   `plugin_enable` and `plugin_disable` when they name a plugin the server does not know, which
   currently raises `KeyError`.
8. **CLI routes are a property of a loaded plugin, not of an enabled one.** They are registered once
   by a new `Informa.register_cli_routes`, called from `informa.main.start` for every loaded plugin;
   keeping registration in its own method lets the route tests run without serving uvicorn or
   Rocketry. Enabling and disabling touch only the plugin's API router and its Rocketry tasks. `run`
   is the one command refused on a disabled plugin. The guard lives in `run_now_impl`, which both
   the HTTP handler and in-process dispatch call, so `--local` cannot bypass it; only an explicit
   `enabled is False` refuses, leaving local development's unstarted `enabled=None` usable.
   *Alternative rejected*: refusing every command on a disabled plugin — inspecting a plugin's state
   is exactly what a user wants to do before deciding to enable it.
9. **`execute` returns an outcome instead of only alarming.** It returns an `ExecutionResult`
   carrying the item count or the exception, and takes `alarm: bool = True`. The scheduled wrapper
   keeps the default and alarms as today. `run_now_impl` calls `execute(alarm=False)`, prints
   `Ran <plugin>: N items` on success, and raises the captured exception on failure so decision 7
   gives the CLI caller the error without also sending an alarm email.
10. **State is written before telemetry, and atomically.** `write_state` writes a temporary file in
    the state directory and replaces the target with `os.replace`; MQTT publication follows and is
    best-effort, with the broker host read from `MQTT_HOST` (default `trevor`) in both the publish
    helper and `setup_mqtt`. The client sets paho's `connect_timeout`, starts its network loop, and
    calls `wait_for_publish(timeout=...)` on each returned message info, stopping the loop and
    disconnecting in `finally`: the pinned paho client exposes both bounds, while only DNS failure
    is caught today and a black-holed broker could otherwise hang the task.
11. **An unreadable state file is an error of its own plugin.** `load_state` raises
    `StateJsonDecodeError` naming the plugin and file; `InformaPlugin` no longer reads state at
    construction, and `admin list` reports the plugin as having invalid state. This removes two
    behaviours the records distinguish: a JSON *syntax* error currently initialises fresh state
    silently, and a schema or I/O error currently propagates during plugin construction. Both become
    one reported error confined to the plugin. No automatic reset: discarding state would re-send
    alerts and re-download, so repair is a documented manual step. A new `refresh_metadata` method
    reads state on demand into the existing `last_run` and `last_count` fields; `plugin_list` calls it
   per plugin and records a state error instead of aborting the listing, and a successful `execute`
   refreshes the same fields after persistence. This avoids turning the dataclass fields into
   properties that would fight their existing definitions.
12. **Import failures are collected, not fatal.** `Informa.init` records any exception raised by a
    plugin's import against the plugin's name and continues; `admin list` shows those plugins with
    their error. If decorators ran before the failure, the partially created plugin is removed from
    `Informa.plugins`, so a failed module cannot leave an enabled-looking but broken entry behind.
   A plugin command whose underlying callback does not take the plugin object as its
    first parameter is dropped from the CLI at load with a logged error, and `run` / `last-run` are
    added only to plugins that define `main`.
13. **Enable and disable track their own routes.** After `include_router`, `enable_plugin` records
    the routes it added on the plugin; `disable_plugin` removes those route objects by identity.
    *Alternative rejected*: matching by path prefix, which removes another plugin's routes when one
    prefix is a prefix of the other and cannot be repeated without duplicates.
14. **The existing typecheck debt is cleared inside this change, in its own group, before any
    behavioural work.** `PROJECT.md` makes `make typecheck` a condition of every commit that touches
    `informa/`, so no later group can land while it is red. The fixes are annotations and narrowing
    with no behaviour change, committed alone so they are reviewable as such; an error that comes
    from a type-stub or typechecking package's version is answered by pinning that package in
    `pyproject.toml`, not by a workaround in code. *Alternative rejected*: a separate
    `typecheck-green` change first — it serialises a typing-only change ahead of all reliability
    work, and the owner chose to fold it in.

**Record obligations**: decisions 1–4, 5–9, 10–11 and 12–13 each constrain changes nobody has
proposed yet and each rejects an alternative the code cannot show, so each is recorded rather than
left here: decision 1–4 in record `0013` (run plugins off the API event loop), 5–9 in `0014` (the
CLI client/server contract), 10–11 in `0015` (server-owned, durable plugin state) and 12–13 in
`0016` (isolating plugin load and lifecycle failures).

The standing architecture these decisions change is recorded in `docs/decisions/`, written and
archived by `record-current-architecture`: `0003` the execution model, `0004` the HTTP surface,
`0005` state and files, `0006` discovery and lifecycle, `0007` the CLI transport, `0008` alarms and
telemetry, `0009` the authoring contract, `0010` configuration, `0011` deployment and `0012`
distribution. Every one was read against this design. This change therefore owes **amendments**, not
just new records:

- `0009`, amended in group 3 — the four commands whose signatures are corrected no longer stand
  without the plugin parameter, and the record's list omits `kindle_gcal.capture_`; `0016` amends it.
- `0003` and `0005`, amended in group 4 — task code no longer runs on the shared event loop, and
  `execute` no longer changes the working directory; `0013` amends them.
- `0004` and `0007`, amended in group 5 — a disabled plugin no longer lacks CLI routes, and the
  `LOCAL` switch, timeouts and error semantics are replaced; `0014` amends them. The `CLI dispatch`
  row of the terminology table is updated in the same group.
- `0005`, `0006` and `0008`, amended in group 6 — the silent reset on invalid JSON and the eager
  state load at construction are gone, the state write is atomic and precedes MQTT publication, and
  the broker is no longer hardcoded; `0015` amends them. `0005`'s statements about the on-disk
  format stand, so only the file-handling sentences are amended.
- `0004`, `0006` and `0009`, amended in group 7 — an import failure is no longer fatal to the CLI,
  routes are tracked and removed by identity, and `run` and `last-run` are no longer added to
  plugins without `main`; `0016` amends them.

`0010`, `0011` and `0012` are read and not contradicted: the new `INFORMA_SERVER` and `MQTT_HOST`
variables are additions to the environment-based configuration the records describe, not changes to
it, and the deployment and distribution models are untouched.

Decision 14 is local to this change: how its own gate is cleared constrains no later change.

Of the existing records, `0001` names no
symbol this design names, and `0002` is accounted for: this change is not meta-work (it changes what
a user of the CLI and server observes), and because it touches `informa/` it runs the `make
typecheck` conditional gate that record declares. No sentence in either record is made false, so no
amendment is owed.

**Invariants**: the change introduces two universal claims — every plugin CLI command takes the
plugin object as its first parameter, and every plugin with scheduled tasks defines `main`. Each is
enforced by a test that derives its scope by walking `Informa.plugins`, so a plugin added later
cannot escape it. `{invariants-index}` is not declared in `PROJECT.md`, so no index rows were
checked mechanically.

## Risks / Trade-offs

- [The baseline records were written after this plan, and the code has had a lint pass since] → the
  whole design was re-read against `0003`–`0012` at proposal review; the amendment matrix above is
  the result, and it includes `0004`, which an earlier draft wrongly said needed no amendment.
- [Existing tests pin the behaviour being changed] → the groups name them:
  `TestInformaInit.test_rocketry_config` in group 4, `test_execute_plugin_returns_none` in group 5,
  `test_execute_plugin_no_mqtt_when_sync` and the fixtures patching `__post_init__` in group 6, and
  the `LOCAL`-based `runner` fixture and `test_server_option` in group 5.
- [A timeout added naively to `run` would be posted as a callback kwarg and break its signature] →
  decision 6 makes both timeouts transport-only and gives the client tests an explicit assertion
  that they are absent from the JSON body.
- [Fixing only the HTTP error path would leave `--local` with different behaviour and tracebacks] →
  the disabled guard is in `run_now_impl` and error translation is shared in decision 7, with local
  and remote cases tested in group 5.
- [CLI commands that mutate state directly (`slsk.remove_completed`, `dans.delete`) are not
  serialised with `execute`] → out of scope here: decision 4 covers concurrent *executions* of a
  plugin. The limitation is recorded rather than fixed, and belongs with the state work in
  `plugin-bugfixes` if it proves to matter.
- [Annotation fixes drift into behaviour changes] → task group 2 is limited to annotations and
  narrowing, is committed on its own with `make test` unchanged, and records its baseline error
  count in the commit message.
- [A type-stub or typechecking package updates out of band and turns the gate red between runs] →
  such an error is answered by pinning the package's version in the hatch `test` environment, and
  `{gate}` runs `{format}` before `make typecheck` so a formatter's change is never committed
  un-typechecked.
- [Thread execution surfaces latent shared-state bugs in plugins that assumed nothing else ran] →
  the working-directory assumption is removed in this change (decision 2); other shared state is
  confined to the per-plugin lock (decision 4) and reviewed per plugin in `plugin-bugfixes`.
- [`kindle_gcal` now waits for its screenshot, so its task takes longer] → it ran every 15 minutes
  with a two-hour off-hours interval; a capture of one page is seconds, and the task no longer
  reports success before the image exists.
- [`run` refusing a disabled plugin may surprise a user who wants a one-off run] → the message
  names `informa admin enable <plugin>`, and enabling without `--persist` lasts until restart.
- [A 600-second `run` holds an HTTP connection and a server worker thread] → acceptable for a
  single-user server; the connection and thread are released when `run` returns.
- [Removing `LOCAL` breaks any script that sets it] → called out as BREAKING in `proposal.md`;
  `--local` is the documented replacement and `INFORMA_SERVER` covers the local-server case.
- [Existing `slsk` state with a stray pattern key under `users`] → `load_state` now reports it
  rather than crashing the CLI; repair is a one-line edit documented in `README.md`.
- [Tests that construct `InformaPlugin` with a mocked module and no `main`] → `run` / `last-run`
  are added only when `main` exists; existing tests are updated alongside the behaviour.

## Migration Plan

Deploy server and CLI together. Before first start with the new server, repair a `slsk` state file
corrupted by `rename_user_pattern`: move the stray `<pattern>: [albums]` entry from `users` to
`completed[<username>]`. Rollback is reverting the change's commits; state files written by the new
code are readable by the old.

## Open Questions

None. The two decisions most worth contesting at proposal review are 5 (the remote default is kept)
and 6 (synchronous `run` with a long timeout); each is a one-group change if reversed.
