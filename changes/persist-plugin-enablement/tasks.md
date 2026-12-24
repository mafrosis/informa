# persist-plugin-enablement — tasks

## 1. A persisted enable or disable always reaches the saved list

- [ ] 1.1 Add an autouse fixture to `test/conftest.py` that sets `XDG_CONFIG_HOME` to a per-test temporary directory, and confirm the existing suite passes, including `test_load_config_uses_home_default`, which removes the variable itself
- [ ] 1.2 Add failing tests to `TestDisablePlugin` and `TestEnablePlugin` in `test/test_main.py`, using the real saved list rather than mocked `load_app_config` / `save_app_config`: disabling with `persist=True` a plugin already disabled in memory saves it without raising; the mirror case for enabling removes it without raising and without calling `create_task` or `include_router` again
- [ ] 1.3 In the same classes, add tests that a persisted call raises `PluginAlreadyDisabled` / `PluginAlreadyEnabled` when both the running state and the saved list already match, that a call with `persist=False` never writes the saved list, and that an unknown plugin raises `KeyError` with nothing written
- [ ] 1.4 Add failing tests that when `save_app_config` raises `OSError`, `disable_plugin` and `enable_plugin` propagate it and leave `plugin.enabled` and the registered Rocketry tasks unchanged
- [ ] 1.5 Rework `Informa.enable_plugin` and `Informa.disable_plugin` per design decisions 2 and 3: write the saved list first, change tasks and routes only when the running state differs, and raise the "already" error only when nothing changed. Keep the `persist=False` method default, update the docstrings, and confirm 1.2–1.4 pass
- [ ] 1.6 Run `{gate}` including `make typecheck`, and commit this group

## 2. Durable by default, on storage that lasts

- [ ] 2.1 Add failing tests in a new `test/test_admin.py` that call the endpoint functions directly with `informa.admin.app` patched to a test `Informa`, as the route tests in `test/test_main.py` do (`httpx`, which `TestClient` needs, is not a dependency): `plugin_disable` and `plugin_enable` with no `persist` argument update the saved list, and with `persist=False` leave it unchanged
- [ ] 2.2 Add failing tests to `TestAdminCommands` in `test/test_cli.py`: `admin disable` and `admin enable` send `persist` true with no flag and with `--persist`, and false with `--no-persist`; the output contains `until the server restarts` only with `--no-persist`, both against a server and with `--local`
- [ ] 2.3 Add a restart test to `test/test_main.py`: disable a plugin through `plugin_disable` with its default, build a fresh `Informa` holding the same plugin, patch it in as `informa.main.app`, run `informa.main.start` with `Server.serve` and the Rocketry `serve` stubbed, and assert the plugin is not enabled; assert that it is enabled when the disable used `persist=False`
- [ ] 2.4 Default `persist` to true in `plugin_enable` and `plugin_disable`, change the `enable` and `disable` CLI options to `--persist/--no-persist` defaulting to true with help text, and add the temporary wording to the success messages; confirm 2.1–2.3 pass
- [ ] 2.5 Add a failing `test/test_compose.py` that parses `docker-compose.yml` and asserts the `informa` service's `XDG_CONFIG_HOME` is at or beneath the target of a mount that is not read-only and whose source is a declared named volume; then set `XDG_CONFIG_HOME=/state` in `docker-compose.yml` and confirm it passes
- [ ] 2.6 Write `docs/decisions/0017-durable-plugin-enablement.md`, status `Accepted`, recording design decisions 1, 2 and 4 with their rejected alternatives and stating that it amends `0006`, `0010` and `0011`; add its row to `docs/decisions/README.md`
- [ ] 2.7 Amend `0006`, `0010` and `0011` with a block under Status naming `0017` and the sentences it changes, per the design's list; set `0011` to `Accepted (amended)` in the record and in its `docs/decisions/README.md` row
- [ ] 2.8 Update `README.md`: enablement is saved by default, `--no-persist` lasts until restart, a one-off run of a disabled plugin uses `admin enable --no-persist`, where the saved list lives locally and in the container, and that an older installed CLI must be reinstalled to get the new default. Update the enable/disable examples in the `AGENTS.md` commands reference to match
- [ ] 2.9 Run `{gate}` including `make typecheck`, and commit this group
