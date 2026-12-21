# 4. FastAPI as a plugin surface

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0014](0014-cli-client-server-contract.md): the generated `/cli/...` routes are
registered once at server start for every loaded plugin, enabled or not, so a disabled plugin keeps
its CLI routes and only `run` is refused. The sentence above that a startup-disabled plugin
receives neither API nor CLI routes now holds only for the plugin's API router.

Also amended by [0016](0016-isolate-plugin-load-and-lifecycle-failures.md): the lib-owned `run` and
`last-run` commands are added only to plugins that define `main`, and a custom command whose
callback does not take the `InformaPlugin` first is dropped at load with a logged error.

## Context

Plugins can contribute scheduled work, HTTP endpoints, and Click commands to Informa. The way those
surfaces are discovered is not symmetrical, and the running HTTP application contains only the
routes enabled at a particular point in its lifecycle.

This retrospective record uses `Informa.task`, `Informa.api`, `Informa.configure_cli`,
`Informa.enable_plugin`, `informa.main.start`, and `InformaPlugin.cli_handler` as its evidence.
Git history shows FastAPI arriving in `9d4d00b` and plugin CLI-over-HTTP in `434206f`; no
contemporary comparison of application topologies is recorded.

## Decision

- `@app.task` and `@app.api` both lazily create an `InformaPlugin` in `Informa.plugins`. A plugin
  with an API router need not define a scheduled task or `main`; `mp3` is a standing taskless and
  mainless API/CLI example.
- Scheduled tasks and API routers may therefore appear independently or together. CLI commands are
  not an independent registration mechanism: a module exposing only a Click group is imported, but
  never enters `Informa.plugins`, so `Informa.configure_cli` cannot discover it.
- One `FastAPI` instance owns the root and health endpoints, FastAPI's generated documentation
  routes, enabled plugin API routers, the admin API, and generated `/cli/...` routes.
- `informa.main.start` enables plugins that are not excluded or disabled. `Informa.enable_plugin`
  includes the plugin API router and builds a router for its Click commands. A plugin disabled at
  startup receives neither API nor CLI routes.
- The admin router is included by `informa.main.start`, after plugin enablement, rather than when
  the `FastAPI` object is constructed.

### Reconstructed alternatives

Separate FastAPI applications or processes per plugin would isolate route namespaces and lifecycles.
A mandatory scheduled-task surface for every plugin would make registration uniform but invalidate
the existing taskless API model. Neither is standing. These are retrospective alternatives only; no
reason is recorded for choosing one shared application in the inspected history.

## Consequences

- A shared application gives every enabled surface one network entry point and one route namespace.
- The supported combinations are not literally every combination of task, API, and CLI: a CLI-only
  module lacks the decorator-driven registration required for discovery.
- HTTP availability follows plugin lifecycle rather than module import alone. Runtime disablement
  has different effects on API and CLI routes, recorded in `0006`.
- Common `run` and `last-run` commands are added to every discovered CLI group, including `mp3`
  where no `main` exists; that authoring consequence is recorded in `0009`.
- `TestApiDecorator.test_api_decorator_registers_plugin` pins plugin creation through `@app.api`.
  The full set of surface combinations is derived from the registration code, not from an
  exhaustive test matrix.
