# 16. Isolate plugin load and lifecycle failures

Date: 2026-12-22

## Status

Proposed

## Context

Records `0004`, `0006`, and `0009` describe import-driven discovery that tolerates only
`ModuleNotFoundError`, route creation and removal coupled to enablement, and common commands added
without checking whether their implementation exists. One import exception can prevent every CLI
command from loading. A module can also register part of a plugin before failing. Prefix-based
route removal can affect another plugin, and re-enabling duplicates surviving routes. Invalid
callback signatures fail only when invoked.

## Decision

- `Informa.init` catches any ordinary exception raised by a plugin import, records the error, and
  continues loading the remaining plugins. A partially created `InformaPlugin` is removed, so a
  failed module cannot leave an enabled-looking entry behind. `plugin_list` includes the load
  error instead of aborting.
- `enable_plugin` records the API routes it adds. `disable_plugin` removes those route objects by
  identity, not by a path prefix that might overlap another router. CLI route registration belongs
  to loaded plugins and is not repeatedly added by enablement.
- `Informa.configure_cli` adds the lib-owned `run` and `last-run` commands only when the plugin
  defines `main`. A custom command whose underlying callback does not accept the plugin object as
  its first parameter is dropped at load with a logged error rather than failing at invocation.
- Contract tests derive their scope by walking the registered plugin set, so a future plugin
  cannot silently bypass the signature and `main` requirements.

These decisions amend `0004`, `0006`, and `0009`. They reject prefix-based route ownership and
fatal whole-CLI discovery in favour of per-plugin error reporting and identity-based lifecycle
tracking.

## Consequences

- A broken plugin is visible with its error while every healthy plugin and the rest of the CLI
  remain available.
- Repeated disable/enable cycles cannot accumulate routes or remove another plugin's endpoints.
- API-only plugins without `main` no longer expose a `run` command that can only fail.
- Invalid command signatures are corrected or excluded at load rather than surfacing later as a
  server error, and the walking test covers plugins added after this decision.
- Plugin failures remain isolated from one another; this is not an authentication boundary and
  does not change the network trust model in `0011`.
