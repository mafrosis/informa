# record-current-architecture

Meta-work: delivers no behaviour a user of the software can observe. One meta-work change is
allowed in flight — this is it, and the cost it removes is below.

## Why

The repository's architecture exists only as code: the plugin model, the state format, the CLI's
relationship to the server, and the alarm and telemetry channels were never written down, so every
new change has to reconstruct them before it can say what it is changing. The cost removed is that
reconstruction, and the re-litigating of decisions that were never recorded. `core-runtime-reliability`
is the first change that needs this: its records would otherwise each have to describe the old system
in their own context, with nothing to cite or amend.

This change accepts the status quo. It does not argue that the current architecture is right, and it
does not change any of it; it records what is standing, including behaviour that was never
consciously chosen, so that future changes are made deliberately.

## What Changes

Write ten decision records in `docs/decisions/`, each describing the system as it stands at this
change, each with status `Accepted` and its row in `docs/decisions/README.md`:

- `0003` — the async plugin model as implemented with Rocketry: one asyncio process hosting uvicorn
  and Rocketry, the scheduler's execution / timezone / cycle settings, deferred Rocketry
  registration on enablement, synchronous scheduled work running on the shared loop in contrast to
  FastAPI's synchronous-handler threadpool, and fire-and-forget asynchronous work that can outlive
  a synchronous plugin `main`.
- `0004` — FastAPI as an alternate or dual-purpose plugin surface: scheduled tasks and API routers
  may appear independently or together, while CLI commands attach only to a plugin registered by
  `@app.task` or `@app.api` rather than making a CLI-only module discoverable; one FastAPI
  application hosts enabled plugin routers, `/admin` at server start, and the `/cli/...` bridge.
- `0005` — dataclass-based state and configuration with different file formats: JSON state and YAML
  configuration, `StateBase` / `ConfigBase` and dataclasses-json decoding, direct `orjson` dataclass
  serialization and its exact type conversions, fully qualified filenames and directory variables,
  the scope and process-wide cost of `execute` changing directory only around `main`, eager state
  loading and its failure distinctions, and direct non-atomic state writes after MQTT publication.
- `0006` — plugin discovery and lifecycle: every plugin module imported while the CLI module itself
  is imported, only `ModuleNotFoundError` tolerated, an `InformaPlugin` created and its state loaded
  by task or API registration, optional disabled-list persistence, and the actual enable / disable
  behaviour including surviving CLI routes, prefix-based API-route removal that can cross plugin
  boundaries, and duplicate CLI routes on re-enablement.
- `0007` — the CLI as an HTTP client of the server: Click kwargs marshalled into JSON requests,
  stdout-only responses stripped by the client, the exact `--server` default and per-surface request
  timeouts, the truthiness-based `LOCAL` in-process switch, and the distinct connection, HTTP,
  response-decoding and swallowed plugin-failure behaviour.
- `0008` — alarm and telemetry channels: direct Mailgun alerts and central `raise_alarm` paths,
  Mailgun templates and fixed delivery settings, retained MQTT publication of `last_run` and
  `last_count` through the hardcoded broker, the different MQTT and disk failure consequences of
  publication before the state write, DEBUG suppression with state still saved, and the dormant
  Home Assistant autodiscovery helper.
- `0009` — the plugin authoring contract as actually implemented and conventionally followed: a
  module under `informa.plugins`, optional `State` and `Config` subclasses discovered by module
  inspection, the conditional `main` / task / Click / logger conventions, the item-count convention
  and its `None` fallback, scheduled tasks that bypass `plugin.execute()`, and the lib-owned `run`
  and `last-run` commands added to every discovered CLI group even where no `main` exists.
- `0010` — configuration and secrets: per-plugin YAML files reloaded on every execution, missing
  and empty files behaving differently when configuration is loaded, environment variables for
  credentials and paths, the app-level disabled list in the XDG config directory rather than
  `CONFIG_DIR`, and environment-specific values held as module constants or inline literals.
- `0011` — deployment and the network trust model: one Informa container running scheduler and API
  together, an external Caddy reverse proxy obtaining TLS from an internal CA, state on a named
  volume alongside the other mounts with their actual read/write modes, the disabled-list file's
  lack of persistence on that volume, and an unauthenticated HTTP surface — including plugin,
  documentation, `admin` and `/cli/...` routes — so network reachability is the only access control.
- `0012` — vendored libraries and distribution: the distinction between editable submodule installs
  for Hatch development and fresh, unpinned Git dependency resolution for the Docker multi-stage
  wheel build, plus the host's non-editable `uv tool` snapshot installation rather than a CLI that
  tracks the checkout.

Fill the terminology table in `docs/decisions/README.md` so the words these records share mean one
thing, and check every record against the code, configuration, packaging, deployment and history it
describes.

## Impact

- Affected: `docs/decisions/` only. No production code, no tests, no dependencies.
- Operational: none. The records describe the code as it stands; they are not a change to it.
- The alternatives considered in each record are reconstructed from the code and the git history,
  because none was written down at the time. Each record says so. A record states what was decided
  and what it costs; it does not invent a measurement or a debate that never happened.
- Deliberately out of scope: any change to the architecture itself, which is
  `core-runtime-reliability`; setting a direction such as making FastAPI the primary plugin model;
  per-plugin business logic, which belongs with each plugin; and the change workflow, already
  recorded in `0001` and `0002`.
