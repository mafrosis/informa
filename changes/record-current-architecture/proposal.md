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

Write six decision records in `docs/decisions/`, each describing the system as it stands at this
change, each with status `Accepted` and its row in `docs/decisions/README.md`:

- `0003` — the async plugin model as implemented with Rocketry: one asyncio process hosting uvicorn
  and Rocketry, plugins registered with `@app.task`, and a synchronous `main` called through
  `InformaPlugin.execute`, including where task code runs in relation to the event loop.
- `0004` — FastAPI as an alternate or dual-purpose plugin surface: a plugin may expose scheduled
  tasks, an HTTP API router, CLI commands or any combination, and one FastAPI application hosts
  every plugin router plus `/admin` and the `/cli/...` bridge.
- `0005` — dataclasses with JSON rendering for plugin state, and the filesystem conventions around
  it: `StateBase` and `ConfigBase`, `dataclasses-json`, one JSON file per plugin written with
  `orjson`, the type conversions, `STATE_DIR` / `CONFIG_DIR` / `TEMPLATE_DIR`, and the fact that
  `execute` runs plugin code with the state directory as the working directory.
- `0006` — plugin discovery and lifecycle: every plugin module is imported when the CLI starts so
  the command tree can be built, an `InformaPlugin` is created on task registration, enabling and
  disabling add and remove tasks and routes at runtime, and the disabled list is persisted.
- `0007` — the CLI as an HTTP client of the server: how plugin commands are marshalled into
  requests and their output returned, the `--server` default, the `LOCAL` in-process switch, the
  request timeouts, and how errors are currently surfaced.
- `0008` — alarm and telemetry channels: Mailgun for alerts and alarms, the retained MQTT
  publication of `last_run` and `last_count`, the hardcoded broker, and the suppression of both
  when the logger is in DEBUG.

Fill the terminology table in `docs/decisions/README.md` so the words these records share mean one
thing, and check every record against the code it describes.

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
