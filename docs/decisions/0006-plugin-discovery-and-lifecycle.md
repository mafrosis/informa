# 6. Plugin discovery and lifecycle

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0016](0016-isolate-plugin-load-and-lifecycle-failures.md): import failures of any kind
are recorded per plugin instead of aborting discovery, a partially registered plugin is rolled
back, and `plugin_list` reports the error.

Also amended by [0015](0015-server-owned-durable-plugin-state.md): `InformaPlugin` no longer reads
state during construction, so a corrupt state file can no longer abort the import path; a state
error is confined to its plugin and reported by `plugin_list`.

Also amended by [0016](0016-isolate-plugin-load-and-lifecycle-failures.md): discovery tolerates any
import exception and records the error against the plugin, rolling back partial decorator
registration; `enable_plugin` records the routes it adds and `disable_plugin` removes those route
objects by identity instead of matching by prefix.

## Context

Informa discovers plugins by importing modules, creates plugin objects through decorators, and
activates their surfaces separately. The disabled list can persist across restarts, but runtime
lifecycle operations do not remove every surface cleanly.

This retrospective record uses `informa.cli`'s module-level `app.init()` and `app.configure_cli()`,
`Informa.init`, `Informa.task`, `Informa.api`, `InformaPlugin.__post_init__`,
`Informa.enable_plugin`, `Informa.disable_plugin`, and `InformaPlugin.cli_handler`. Git history shows
dynamic imports in `0f09784` and runtime enable/disable in `dea62f0`; no contemporary rationale for
the discovery or route-removal mechanisms is recorded.

## Decision

- Importing `informa.cli` immediately runs `app.init()` and `app.configure_cli(...)` before command
  dispatch. `Informa.init` attempts to import every `informa/plugins/*.py` module so decorators can
  populate `Informa.plugins` and the Click tree can be built.
- Only `ModuleNotFoundError` is tolerated during discovery; it is logged and iteration continues.
  Other import exceptions can abort CLI loading. Decorator-driven `InformaPlugin` construction also
  calls `load_state` and snapshots `last_run` and `last_count`, so propagating state errors can abort
  the same import path. Missing and JSON-syntax-invalid state instead fall back silently, as `0005`
  records.
- `@app.task` and `@app.api` both create or retrieve the plugin. Server start enables every plugin
  not excluded by `--plugins` or named in the loaded disabled set.
- `Informa.enable_plugin` registers Rocketry tasks, includes the API router when present, and builds
  `/cli/<fully.qualified.plugin>/<command>` routes when a Click group is present.
- `Informa.disable_plugin` removes Rocketry task registrations, ignoring a missing task name. For an
  API router, it first collects every current route whose path starts with the router prefix, then
  removes those route objects. This is prefix matching, not identity tracking; an overlapping
  prefix can select another plugin's routes.
- Disablement does not remove generated CLI routes, and `InformaPlugin.cli_handler` does not check
  `plugin.enabled`. Those routes remain callable, including `run`. Re-enabling adds the CLI router
  again, duplicating routes that survived disablement.
- The disabled set contains fully qualified plugin names. It is written as YAML only when an admin
  operation uses `persist=True`; otherwise the operation changes memory only. The path is
  `${XDG_CONFIG_HOME:-~/.config}/informa/config.yaml`, separate from plugin `CONFIG_DIR`.

### Reconstructed alternatives

An explicit plugin registry would avoid import-driven discovery. Registering surfaces once at server
start, or tracking and removing route objects by identity, would produce a different lifecycle from
prefix matching and enable-time CLI creation. None is the standing design. These alternatives are
retrospective; the inspected history contains no recorded comparison, and no reason is recorded for
the current mechanisms.

## Consequences

- The CLI depends on every plugin importing successfully enough to reach command dispatch, not just
  on the plugin named by the invocation.
- Import-time state loading couples CLI discovery to the contents of plugin state files, with the
  precise failure distinctions described in `0005`.
- Disabled status is not an access-control boundary for CLI-over-HTTP routes that were created while
  a plugin was enabled.
- Prefix-based API removal can affect routes outside the intended router, and repeated disable /
  enable cycles can accumulate duplicate CLI routes.
- Persistence is opt-in per admin operation; an operator can observe a runtime state that a restart
  does not preserve.
- `TestDisablePlugin.test_disable_plugin_removes_api` checks that disablement does not crash, not
  which routes remain. The lifecycle account above comes from the named implementation paths.
