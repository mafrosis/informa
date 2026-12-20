# record-current-architecture — tasks

## 1. Runtime model, plugin surfaces, and state

- [ ] 1.1 Write `docs/decisions/0003-async-plugin-model-on-rocketry.md`, status `Accepted`, with its row in `docs/decisions/README.md`: one asyncio process hosting uvicorn and Rocketry, plugins registered with `@app.task`, `InformaPlugin.execute` calling a synchronous `main`, task code running on the shared event loop and what that costs, and the alternatives to Rocketry marked as reconstructed
- [ ] 1.2 Write `docs/decisions/0004-fastapi-as-plugin-surface.md`, status `Accepted`, with its row in the index: a plugin may expose scheduled tasks, an HTTP API router, CLI commands or any combination, an API-only plugin is valid, one FastAPI application hosts every plugin router plus `/admin` and the `/cli/...` bridge, and the alternatives to one application marked as reconstructed
- [ ] 1.3 Write `docs/decisions/0005-plugin-state-as-dataclasses-and-json.md`, status `Accepted`, with its row in the index: `StateBase` and `ConfigBase`, `dataclasses-json`, one JSON file per plugin written with `orjson`, the `Decimal`, `set`, `date` and `datetime` conversions, `STATE_DIR` / `CONFIG_DIR` / `TEMPLATE_DIR`, and `execute` running plugin code with the state directory as the working directory

## 2. Lifecycle, CLI transport, and telemetry

- [ ] 2.1 Write `docs/decisions/0006-plugin-discovery-and-lifecycle.md`, status `Accepted`, with its row in the index: every plugin module imported when the CLI starts so the command tree can be built, `InformaPlugin` created on task registration, enable and disable adding and removing tasks and routes at runtime, and the persisted disabled list
- [ ] 2.2 Write `docs/decisions/0007-cli-as-http-client-of-the-server.md`, status `Accepted`, with its row in the index: plugin commands marshalled into HTTP requests with their output returned, the `--server` default, the `LOCAL` in-process switch, the request timeouts, and how errors are surfaced, marking as accreted whatever no reason is recorded for
- [ ] 2.3 Write `docs/decisions/0008-alarms-and-telemetry.md`, status `Accepted`, with its row in the index: Mailgun for alerts and alarms, retained MQTT publication of `last_run` and `last_count`, the hardcoded broker, publication before the state write and what that costs, and suppression of both in DEBUG

## 3. Authoring contract, configuration, deployment, distribution

- [ ] 3.1 Write `docs/decisions/0009-plugin-authoring-contract.md`, status `Accepted`, with its row in the index: the module layout, `State` and `Config` discovered by class inspection, `main` returning an item count, the task wrapper calling `plugin.execute()`, the click group named `cli`, the `PluginAdapter` logger, and the lib-owned `run` and `last-run` commands
- [ ] 3.2 Write `docs/decisions/0010-configuration-and-secrets.md`, status `Accepted`, with its row in the index: per-plugin YAML reloaded on every execution, a config file mandatory where a `Config` class is declared, environment variables for credentials and paths, the app-level disabled list in the XDG config directory, and the environment-specific values kept as module constants
- [ ] 3.3 Write `docs/decisions/0011-deployment-and-network-trust-model.md`, status `Accepted`, with its row in the index: one container for scheduler and API, Caddy terminating TLS from an internal CA, state on a named volume with config and templates read-only, and no authentication on the HTTP surface so network reachability is the only access control
- [ ] 3.4 Write `docs/decisions/0012-vendored-libraries-and-distribution.md`, status `Accepted`, with its row in the index: `gmsa` and `transto` as editable submodules and git dependencies, the Docker multi-stage wheel build, and `uv tool` installing a snapshot of the CLI rather than tracking the checkout

## 4. Terminology and verification

- [ ] 4.1 Fill the terminology table in `docs/decisions/README.md` for the words these records share — plugin, task, state, config, enabled and disabled, server, CLI dispatch
- [ ] 4.2 Read each of the ten records against the code it describes and correct any statement the code contradicts; confirm every record has its index row and none prescribes a change
- [ ] 4.3 Run `{gate}` and commit this group
