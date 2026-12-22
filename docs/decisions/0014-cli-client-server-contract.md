# 14. Define the CLI client/server contract

Date: 2026-12-22

## Status

Accepted

## Context

Records `0004` and `0007` describe a CLI that marshals Click parameters into HTTP requests, with a
remote production default, a `LOCAL` environment escape hatch, one- and two-second timeouts, and
little error translation. CLI routes exist only while a plugin is enabled, so a disabled plugin's
state-inspection commands return a bare 404. Server-side exceptions generally become an opaque 500,
and `run` can return HTTP 200 with no output even when the plugin failed.

## Decision

- The server is selected by `--server`, then `INFORMA_SERVER`, then the existing remote default.
  The default does not silently move existing unqualified commands to a different server. The
  `LOCAL` environment variable is replaced by an explicit root `--local` flag for in-process
  development.
- Requests use a root `--timeout` of 15 seconds by default. The lib-owned `run` command has its own
  `--timeout`, defaulting to 600 seconds. These are transport-only values: the run option is
  exposed normally and dispatch pops `timeout` from the callback kwargs before anything else, so
  no timeout reaches a plugin callback or the request JSON body. A client timeout does not cancel
  server work.
- Successful responses retain `CliResponse(output=...)`. Errors return a `JSONResponse` containing
  `output` and `detail`: Click usage errors map to 400, `AppError` and dataclasses
  `ValidationError` to 422, `PluginAlreadyRunning` and `PluginDisabled` to 409, and unexpected
  exceptions to 500. `PluginAlreadyRunning` and `PluginDisabled` match before the generic
  `AppError` rule. The client prints captured output before `Error: <detail>` and exits nonzero.
  Invalid success responses are errors rather than silent successes. In-process dispatch reports
  the same message and exit code without a traceback.
- `run_now_impl` owns the disabled-plugin guard used by both HTTP and in-process dispatch. It
  raises `PluginDisabled` with an `informa admin enable <plugin>` instruction only when
  `enabled is False`; an unstarted local plugin with `enabled=None` remains usable.
  `PluginAlreadyDisabled` remains the separate admin disable-operation error.
- `Informa.register_cli_routes` registers CLI routes once at server start for every loaded plugin,
  regardless of enabled state. Only `run` is refused on a disabled plugin. Enabling and disabling
  affect Rocketry tasks and plugin API routers, not these CLI routes.
- `InformaPlugin.execute` returns an `ExecutionResult` and takes `alarm=True`. Scheduled execution
  keeps the alarm behaviour. `run_now_impl` uses `alarm=False`, prints `Ran <plugin>: N items` on
  success, and raises the captured exception on failure so the interactive caller receives it
  without a duplicate alarm email.
- Admin enable and disable return a useful 404 for an unknown plugin, and admin output handles
  load-error and invalid-state entries as well as ordinary plugin states.

These decisions replace the relevant transport and lifecycle behaviour in `0004` and `0007`. A
polled background-job protocol is rejected for now: it would add job storage, status routes, and
retained output without addressing a requirement this single-user server currently has.

## Consequences

- CLI and server must be upgraded together for the new error envelope to be understood; an older
  client still works but shows the older, less useful error text.
- `INFORMA_SERVER=http://127.0.0.1:3000` selects a local server without the ambiguous `LOCAL`
  environment switch. `--local` executes against the caller's own filesystem and state.
- State-inspection commands remain available on disabled plugins; execution still requires an
  explicitly enabled plugin.
- A timed-out request can leave work running. Retrying while it continues can return 409 rather
  than duplicating side effects.
- Long commands retain one HTTP connection and one server worker thread for their duration. This
  is accepted for the current single-user deployment.
- CLI and admin failures produce actionable output and nonzero exits instead of bare status text
  or Python tracebacks.
