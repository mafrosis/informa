# core-runtime-reliability

## Why

A review of the core on 2026-12-19 found that the runtime is unreliable in ways every plugin
inherits: the API server stops answering while any plugin runs; the CLI gives up after two seconds
and reports nearly every server-side failure as a bare 404 or 500; one plugin that fails to import,
or one corrupt state file, stops the whole `informa` command from loading; and plugin state is not
saved when the MQTT broker is unreachable. Fixing plugins one at a time would bake these behaviours
in, so the contracts behind the fixes are recorded first and the core is repaired against them.

## What Changes

- **The typecheck gate is made green first.** `make typecheck` currently fails with mypy errors in
  17 files, none of them from this change, and `PROJECT.md` requires it for every change touching
  `informa/`. The existing errors are fixed with type annotations and narrowing only, in their own
  task group ahead of the behavioural work. Where an error comes from the version of a type-stub or
  typechecking package rather than from this code, that package is pinned instead.
- **Plugins run off the API event loop.** Scheduled plugin executions run in worker threads, so
  health checks, `admin` and `/cli/...` requests are answered while a plugin is busy. Plugins no
  longer rely on the process working directory: `execute` stops changing directory and every
  plugin path resolves against an absolute state or config directory.
- **A defined CLI client/server contract.**
  - **BREAKING**: the `LOCAL` environment variable no longer selects in-process execution. Use the
    new `--local` flag on the root command.
  - The server is chosen by `--server`, then `INFORMA_SERVER`, then the existing remote default.
  - Requests time out after `--timeout` seconds (default 15) instead of 1–2 seconds; `run` has its
    own `--timeout` defaulting to 600.
  - Server-side failures come back as a message and any captured output, with a non-zero exit code:
    usage errors 400, plugin errors 422, `run` on a disabled or busy plugin 409, anything else 500.
    `--local` reports the same outcomes without a traceback, and a client timeout does not cancel
    work already running on the server.
  - Plugin CLI routes are registered for every loaded plugin at server start, so state-inspection
    commands work on a disabled plugin; `run` on a disabled plugin is refused with a message that
    says how to enable it.
  - `run` reports what happened (`Ran <plugin>: N items` or the error) instead of always exiting 0
    silently.
- **Durable, server-owned plugin state.** State files are written atomically, before any MQTT
  publication, and an MQTT failure is logged rather than raised, with a bounded wait so a
  black-holed broker cannot hang the task. The MQTT broker host comes from `MQTT_HOST` (default
  unchanged). A state file that cannot be read or parsed disables only its own plugin, with an error
  naming the file — today a JSON syntax error silently initialises fresh state, which re-sends
  alerts and re-downloads; that silent reset is removed. `admin list` reads run metadata on demand,
  and a successful run refreshes it in memory. A plugin runs at most once at a time, whether started
  by the schedule or the CLI.
- **Plugin loading and lifecycle isolation.** A plugin that fails to import is reported by
  `admin list`, has any partial registration rolled back, and no longer prevents the rest of the CLI
  or server from loading. Disabling a plugin
  removes exactly the routes enabling it added; re-enabling leaves no duplicates. `run` and
  `last-run` are added only to plugins that define `main`, and a CLI command whose first parameter
  is not the plugin object is dropped with a logged error instead of failing at invocation.
- **The plugin contract violations the new checks expose are fixed**: `dans.stats`,
  `tob.parse`, `f1torrents.get_torrents` and `kindle_gcal.capture_` take the plugin object, and the
  two `slsk` commands that corrupt or mis-read state (`rename_user_pattern`, `remove_completed`)
  are corrected.
- Four decision records, `0013`–`0016`, are written for the contracts above, each citing the record
  of the standing architecture it changes, and accepted once their tests pass. The standing records
  this change contradicts — `0003`, `0004`, `0005`, `0006`, `0007`, `0008` and `0009` — are marked
  `Accepted (amended)` in the task group whose work contradicts them, and the `CLI dispatch` row of
  the terminology table is updated when `LOCAL` is removed.

## Impact

- Affected: `informa/main.py`, `informa/cli.py`, `informa/admin.py`,
  `informa/lib/plugin.py`, `informa/lib/utils.py`, `informa/lib/pretty.py`, `informa/exceptions.py`,
  every plugin for annotation-only typecheck fixes, the four plugins named below for behaviour,
  `informa/plugins/kindle_gcal.py` (its screenshot is awaited instead of scheduled on a loop that is
  about to close), `pyproject.toml` (only if a type-stub or typechecking package needs pinning),
  `README.md`, `docs/decisions/`, and the tests under `test/`.
- Dependencies: none added; a type-stub or typechecking package may have its version pinned.
- Gate: every task group from 2 onward touches `informa/` and therefore commits only with
  `make typecheck` green. Group 2 exists to make that true; later groups must keep it true, and
  `{gate}` runs `{format}` first so a formatter change is typechecked before it is committed.
- Operational: the server and the CLI must be upgraded together, because the CLI's error handling
  depends on the server's response codes; an older CLI against the new server keeps working but
  shows the old bare error text. `INFORMA_SERVER=http://127.0.0.1:3000` replaces the `LOCAL`
  workaround for talking to a local server. The `uv tool` CLI install is a snapshot and must be
  reinstalled to pick up the new options.
- Deliberately out of scope, for a follow-up change (`plugin-bugfixes`): the remaining plugin
  defects from the same review — `dans` history pruning and alert carry-over between products, the
  `tob` empty-history and failed-extraction handling, the `mp3` artwork response and album-name
  matching, the `hsbc_statements` log-handler leak, the `kindle_gcal` capture URL, and the small
  `ha_releases` and `tahbilk` return-value faults.
- Also out of scope: authentication for the admin and CLI-over-HTTP endpoints, a persistent volume
  for the persisted enable/disable config in `docker-compose.yml`, and a background-job model for
  long-running `run`.
- Also out of scope: recording the architecture as it stands, done and archived as
  `record-current-architecture`; and changing which plugin model is primary. Making FastAPI the
  primary model, or replacing Rocketry, would be a new decision and its own record.
