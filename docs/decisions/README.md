# Architecture Decision Records

This directory holds the Architecture Decision Records (ADRs) for this project. An ADR captures a
single significant architectural decision along with its context and consequences, so the
reasoning behind the system's shape stays discoverable as it grows.

We use the lightweight format popularized by Michael Nygard: each record has a **Status**,
**Context**, **Decision**, and **Consequences**.

## Process

- Add a new record as `NNNN-short-title.md`, where `NNNN` is the next zero-padded sequence number.
- Copy the structure of `0001`, which is the simplest template.
- Set an initial **Status** of `Proposed`, then `Accepted` once agreed.
- A `Proposed` record may be **revised in place**; immutability begins at `Accepted`.
- **Numbers are not reused.** A withdrawn record leaves its number absent, and the absence is
  itself informative.
- An `Accepted` record should not depend on a `Proposed` one for longer than necessary; promote the
  dependency or leave the dependant `Proposed`.
- Keep each record focused on one decision; prefer several small records over one sprawling
  document.

**When a record is owed, when it must be amended, and how the amendment is marked are in
`.opencode/workflow/POLICY.md` — "A decision the next change would re-litigate gets a record".**

## Terminology

A project accumulates words that must mean exactly one thing across every record. Keep them in a
table here, with the meaning and what each is not to be confused with — it is cheaper than
correcting a record that used the wrong one.

| Term | Meaning | Not to be confused with |
|---|---|---|
| Plugin | A module under `informa.plugins` registered by `@app.task` or `@app.api` | Any imported Python file or a CLI-only module with no registered plugin object |
| Task | Scheduled plugin metadata registered with Rocketry when the plugin is enabled | A FastAPI endpoint, an `asyncio.Task`, or an arbitrary plugin function |
| State | Plugin-owned dataclass state persisted as JSON under `STATE_DIR` | Plugin YAML configuration or the app-level disabled list |
| Config | A plugin's dataclass-backed YAML configuration loaded from `CONFIG_DIR` | Plugin state, environment credentials, or `AppConfig` in the XDG directory |
| Enabled | The runtime lifecycle state in which enablement registers the plugin's tasks and HTTP surfaces | Module import, authentication, or a guarantee that every route is unique |
| Disabled | The lifecycle state that prevents startup enablement or removes tasks and selected API routes at runtime | Module unloading, removal of every CLI route, or an access-control boundary |
| Server | The process running uvicorn and Rocketry together, with one FastAPI application | The CLI client process or the external Caddy reverse proxy |
| CLI dispatch | A wrapped Click callback invoked over HTTP, or directly in process when `--local` is set | Scheduled Rocketry execution, stderr forwarding, or preservation of callback return values |

## Index

Every record has a row here, added or updated **in the same commit as the record itself**. Nothing
checks this, so a commit that adds a record without its row leaves the index wrong from that
moment.

| ADR | Title | Status |
|-----|-------|--------|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-adopt-gaw-change-workflow.md) | Adopt GAW as the change workflow | Accepted |
| [0003](0003-async-plugin-model-on-rocketry.md) | Async plugin model on Rocketry | Accepted (amended) |
| [0004](0004-fastapi-as-plugin-surface.md) | FastAPI as a plugin surface | Accepted (amended) |
| [0005](0005-plugin-state-as-dataclasses-and-json.md) | Plugin state as dataclasses and JSON | Accepted (amended by 0013, 0015, 0019) |
| [0006](0006-plugin-discovery-and-lifecycle.md) | Plugin discovery and lifecycle | Accepted (amended) |
| [0007](0007-cli-as-http-client-of-the-server.md) | CLI as an HTTP client of the server | Accepted (amended) |
| [0008](0008-alarms-and-telemetry.md) | Alarms and telemetry | Accepted (amended by 0015, 0019) |
| [0009](0009-plugin-authoring-contract.md) | Plugin authoring contract | Accepted (amended) |
| [0010](0010-configuration-and-secrets.md) | Configuration and secrets | Accepted (amended) |
| [0011](0011-deployment-and-network-trust-model.md) | Deployment and network trust model | Accepted |
| [0012](0012-vendored-libraries-and-distribution.md) | Vendored libraries and distribution | Accepted (amended) |
| [0013](0013-run-plugins-off-the-api-event-loop.md) | Run plugins off the API event loop | Accepted (amended) |
| [0014](0014-cli-client-server-contract.md) | Define the CLI client/server contract | Accepted |
| [0015](0015-server-owned-durable-plugin-state.md) | Server-owned, durable plugin state | Accepted |
| [0016](0016-isolate-plugin-load-and-lifecycle-failures.md) | Isolate plugin load and lifecycle failures | Accepted |
| [0017](0017-python-313-production-runtime.md) | Python 3.13 production runtime | Accepted |
| [0018](0018-plugin-shared-state-isolation.md) | Plugin shared-state isolation | Accepted |
| [0019](0019-plugin-failure-record.md) | Plugin failure record | Accepted |
