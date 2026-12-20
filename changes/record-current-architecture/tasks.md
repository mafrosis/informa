# record-current-architecture — tasks

## 1. Runtime model, plugin surfaces, and state

- [ ] 1.1 Write `docs/decisions/0003-async-plugin-model-on-rocketry.md`, status `Accepted`, with its row in `docs/decisions/README.md`: one asyncio process hosting uvicorn and Rocketry, plugins registered with `@app.task`, `InformaPlugin.execute` calling a synchronous `main`, task code running on the shared event loop and what that costs, and the alternatives to Rocketry marked as reconstructed
- [ ] 1.2 Write `docs/decisions/0004-fastapi-as-plugin-surface.md`, status `Accepted`, with its row in the index: a plugin may expose scheduled tasks, an HTTP API router, CLI commands or any combination, an API-only plugin is valid, one FastAPI application hosts every plugin router plus `/admin` and the `/cli/...` bridge, and the alternatives to one application marked as reconstructed
- [ ] 1.3 Write `docs/decisions/0005-plugin-state-as-dataclasses-and-json.md`, status `Accepted`, with its row in the index: `StateBase` and `ConfigBase`, `dataclasses-json`, one JSON file per plugin written with `orjson`, the `Decimal`, `set`, `date` and `datetime` conversions, `STATE_DIR` / `CONFIG_DIR` / `TEMPLATE_DIR`, and `execute` running plugin code with the state directory as the working directory

## 2. Lifecycle, CLI transport, and telemetry

- [ ] 2.1 Write `docs/decisions/0006-plugin-discovery-and-lifecycle.md`, status `Accepted`, with its row in the index: every plugin module imported when the CLI starts so the command tree can be built, `InformaPlugin` created on task registration, enable and disable adding and removing tasks and routes at runtime, and the persisted disabled list
- [ ] 2.2 Write `docs/decisions/0007-cli-as-http-client-of-the-server.md`, status `Accepted`, with its row in the index: plugin commands marshalled into HTTP requests with their output returned, the `--server` default, the `LOCAL` in-process switch, the request timeouts, and how errors are surfaced, marking as accreted whatever no reason is recorded for
- [ ] 2.3 Write `docs/decisions/0008-alarms-and-telemetry.md`, status `Accepted`, with its row in the index: Mailgun for alerts and alarms, retained MQTT publication of `last_run` and `last_count`, the hardcoded broker, publication before the state write and what that costs, and suppression of both in DEBUG

## 3. Terminology and verification

- [ ] 3.1 Fill the terminology table in `docs/decisions/README.md` for the words these records share — plugin, task, state, config, enabled and disabled, server, CLI dispatch
- [ ] 3.2 Read each of the six records against the code it describes and correct any statement the code contradicts; confirm every record has its index row and none prescribes a change
- [ ] 3.3 Run `{gate}` and commit this group
