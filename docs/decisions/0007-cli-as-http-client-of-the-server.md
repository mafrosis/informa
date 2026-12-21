# 7. CLI as an HTTP client of the server

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0014](0014-cli-client-server-contract.md): the one- and two-second timeouts are
replaced by a root `--timeout` (default 15) and `run`'s own `--timeout` (default 600), both
transport-only; the `LOCAL` environment switch is replaced by an explicit `--local` flag with
`INFORMA_SERVER` selecting a server; failures return an `output`/`detail` envelope with mapped
status codes that the client prints; `run` reports its outcome instead of an empty 200; and admin
commands report a non-JSON error body as a status line. The server default and transport shape
stand.

## Context

Plugin Click commands normally execute through HTTP against the running Informa server. A local
escape hatch and several small timeout and error behaviours accumulated around that transport without
a separately documented client/server contract.

This retrospective record uses `Informa.configure_cli`, `InformaPlugin.wrap_cli`,
`InformaPlugin.cli_handler`, the root `informa.cli.cli` options, and the admin command functions in
`informa.cli`. History shows plugin CLI-over-HTTP in `434206f`, transport refinement in `46abc8e`,
common-command redirection in `da37786`, local dispatch in `6f1858e`, and empty-response handling in
`9f0d5d7`. No rationale for the server default or timeout values is recorded.

## Decision

- The root `--server` default is exactly `https://informa.mafro.net/`.
  `Informa.configure_cli` wraps plugin commands, then adds and wraps the common `run` and `last-run`
  commands.
- Remote dispatch sends Click kwargs as a JSON POST to
  `/cli/{fully.qualified.plugin.name}/{command}` with `CA_CERT` used for TLS verification when set.
  `pathlib.Path` values become strings client-side; `InformaPlugin.cli_handler` reconstructs them
  from Click `Path` parameter types.
- The server captures stdout around the underlying callback and returns `CliResponse(output=...)`.
  The client prints `resp.json()['output'].strip()`. Stderr, logs, callback return values, and
  leading/trailing output whitespace are not preserved in that response path.
- Plugin-command POSTs use `timeout=2`. Admin list, enable, and disable requests use `timeout=1`.
  These client timeouts do not cancel work already running on the server.
- Any nonempty `LOCAL` value, including `0`, selects in-process execution; an empty value selects
  HTTP. Plugin callbacks write directly to the terminal in this mode, without HTTP stdout capture or
  client-side `.strip()`. Admin commands also use in-process function calls when `LOCAL` is set.
- For plugin commands, connection failures become a `ClickException` with the message `It appears
  that Informa is currently down`; other request and HTTP failures become `ClickException(str(e))`,
  normally the requests status message rather than a FastAPI response `detail`.
- The plugin response decoder raises `Empty response from the server` for an empty invalid response,
  but silently swallows a JSON decoding error when nonempty invalid text is present. The server CLI
  handler performs no exception translation.
- Admin enable and disable attempt to surface a JSON `detail` value, admin list uses the message
  `Failed to fetch plugins` for request failures, and all three use the same connection-down message.
  These paths are not identical to plugin-command error handling.
- Because `InformaPlugin.execute` alarms and swallows normal plugin failures, remote `run` can return
  HTTP 200 with empty output even though `main` failed. `run` has no success output of its own.

### Reconstructed alternatives

Always-local execution, a structured error envelope carrying stderr and exception details, or a
background-job protocol for long commands would create different client semantics. None is standing.
These alternatives are reconstructed from the current transport; no contemporary comparison is
recorded, and the short timeout values are treated as accreted behaviour for which no reason is
recorded.

## Consequences

- An unqualified plugin command depends on a remote production server unless `LOCAL` is nonempty.
- A client can time out while the server continues side effects, and two surfaces have different
  timeout and error semantics.
- Output is a stdout string rather than a complete process result; stderr and useful return values
  disappear, whitespace is trimmed, and nonempty invalid responses can look like empty success.
- A failed plugin run can be indistinguishable from a successful run that printed nothing.
- CLI routes left active by disablement remain subject to this transport, as recorded in `0006`.
- `test_server_option` covers a custom admin URL, not the default server, plugin stdout marshalling,
  timeout values, or `LOCAL` dispatch. Those behaviours are code-derived rather than test-pinned.
