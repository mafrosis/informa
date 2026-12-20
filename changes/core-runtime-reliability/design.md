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
so an unreadable state file also fails the import. `disable_plugin` removes routes by prefix while
iterating the route list. `execute` publishes to MQTT before `write_state`, and catches every
exception without reporting an outcome to a caller.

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
6. **Long commands stay synchronous, with per-command timeouts.** A root `--timeout` (default 15 s)
   applies to every request; the lib-owned `run` command carries its own `--timeout` (default
   600 s). *Alternative rejected*: a background-job model with run IDs and polling — it needs job
   storage, status routes and retained output, none of which a single-user scheduler needs yet.
7. **Server-side failures are HTTP status codes with a message, and the client prints the message.**
   `cli_handler` maps `click.ClickException` to 400, `AppError` to 422, `PluginAlreadyRunning` and
   `run` on a disabled plugin to 409, and anything else to 500 with the exception message in the
   response body and the traceback in the server log. Output already printed is returned with the
   error. The client exits 1 with `Error: <message>`.
8. **CLI routes are a property of a loaded plugin, not of an enabled one.** They are registered once
   at server start for every plugin; enabling and disabling touch only the plugin's API router and
   its Rocketry tasks. `run` is the one command refused on a disabled plugin. *Alternative
   rejected*: refusing every command on a disabled plugin — inspecting a plugin's state is exactly
   what a user wants to do before deciding to enable it.
9. **`execute` returns an outcome instead of only alarming.** It returns a result carrying the item
   count or the exception. The scheduled path alarms as today; the CLI path returns the failure to
   the caller and does not also send an alarm email, because the user is watching the terminal.
10. **State is written before telemetry, and atomically.** `write_state` writes a temporary file in
    the state directory and replaces the target with `os.replace`; MQTT publication follows and is
    best-effort, with the broker host read from `MQTT_HOST` (default `trevor`).
11. **An unreadable state file is an error of its own plugin.** `load_state` raises
    `StateJsonDecodeError` naming the plugin and file; `InformaPlugin` no longer reads state at
    construction, and `admin list` reports the plugin as having invalid state. No automatic reset:
    discarding state would re-send alerts and re-download, so repair is a documented manual step.
12. **Import failures are collected, not fatal.** `Informa.init` records any exception raised by a
    plugin's import against the plugin's name and continues; `admin list` shows those plugins with
    their error. A plugin command whose underlying callback does not take the plugin object as its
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
left here: decision 1–4 in record `0006` (run plugins off the API event loop), 5–9 in `0007` (the
CLI client/server contract), 10–11 in `0008` (server-owned, durable plugin state) and 12–13 in
`0009` (isolating plugin load and lifecycle failures).

Three further decisions were taken before this repository kept records and have nowhere but the
code to be read. They are recorded here as they stand, ahead of the records that build on them:

- **`0003` — the async plugin model as implemented with Rocketry.** One asyncio process hosts both
  uvicorn and Rocketry; a plugin is a module under `informa.plugins` that registers tasks with
  `@app.task`; each task calls `InformaPlugin.execute`, which calls the plugin's synchronous `main`.
  The record states where task code runs in relation to the event loop as a consequence with its
  cost, and leaves the placement to `0006`, so that no sentence in it is made false by this change.
- **`0004` — FastAPI as an alternate or dual-purpose plugin surface.** A plugin may expose
  scheduled tasks, an HTTP API router registered with `@app.api`, CLI commands, or any combination;
  an API-only plugin such as `mp3` is as valid as a scheduled one. One FastAPI application hosts
  every plugin router, the `/admin` routes and the `/cli/...` routes that carry CLI commands, so the
  CLI is itself an HTTP client of the same application. The record leaves which CLI routes exist for
  a disabled plugin to `0007`.
- **`0005` — dataclasses with JSON rendering for plugin state.** State and configuration are
  dataclasses deriving from `StateBase` and `ConfigBase`, serialised with `dataclasses-json`; each
  plugin's state is one JSON file under `STATE_DIR`, written with `orjson`, with defined conversions
  for `Decimal`, `set`, `date` and `datetime`. `0008` changes how and when that file is written, not
  its format, and does not amend `0005`.

For these three the alternatives considered are reconstructed from the code and the git history,
and each record says so: a record may state what was decided and what it cost, but must not invent
a measurement or a debate that was never written down.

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

- [The reasoning behind `0003`–`0005` was never written down, so their "alternatives considered"
  can only be reconstructed] → each record says which parts are reconstructed, and proposal review
  confirms or corrects them before they are accepted in task group 8.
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
