# persist-plugin-enablement

## Why

A plugin disabled with `informa admin disable` comes back after the next server restart, because the
command changes memory only unless `--persist` is given, and nothing in its output says so. Passing
`--persist` is not a fix in the checked-in deployment: the saved disabled list lives in the
container's home directory, which is discarded when the container is recreated, and adding
`--persist` to an already-disabled plugin fails before it saves anything.

## What Changes

- **BREAKING** `informa admin enable` and `informa admin disable` save the choice by default, so it
  survives a restart. `--no-persist` gives the previous until-restart behaviour. `--persist` is
  still accepted and is now the default.
- **BREAKING** The admin HTTP endpoints behind them (`plugin_enable`, `plugin_disable`) default
  `persist` to true, so a direct HTTP caller gets the same behaviour as the CLI.
- A persisted enable or disable succeeds when it changes either the running state or the saved
  list. `PluginAlreadyEnabled` / `PluginAlreadyDisabled` are raised only when neither would change.
- The CLI says when a change is temporary: with `--no-persist` the success message reads
  `... until the server restarts`.
- `docker-compose.yml` sets `XDG_CONFIG_HOME=/state`, which puts the saved list on the
  `informa-data` volume at `/state/informa/config.yaml`, where it survives container recreation.
- A new decision record, `0017`, records durable-by-default enablement. Records `0006`, `0010` and
  `0011` are amended where this change makes their sentences false.

## Impact

- Affected: `informa/main.py`, `informa/admin.py`, `informa/cli.py`, `docker-compose.yml`,
  `test/conftest.py`, `test/test_main.py`, `test/test_cli.py`, new `test/test_admin.py` and
  `test/test_compose.py`, `README.md`, `AGENTS.md`, and `docs/decisions/`.
- Dependencies: none added or changed.
- Operational: the container must be recreated to pick up the new environment. Any list already
  saved inside the old container is lost unless copied, so plugins must be disabled again once after
  deploying. A `uv tool` CLI install is a snapshot that sends `persist=False` explicitly, so it must
  be reinstalled or it keeps the old behaviour against the new server.
- Local use: `informa --local admin disable` now writes the caller's own saved list by default,
  which a later local `informa start` honours.
- Deliberately out of scope, each for a follow-up change if wanted:
  - Atomic writes and invalid-file handling for the saved list (`save_app_config`,
    `load_app_config`).
  - Showing in `admin list` whether a plugin's current state is saved or temporary.
  - `informa start --plugins` failing on a fully qualified plugin name.
  - Whatever is restarting the server. This change makes a restart harmless to the disabled list; it
    does not investigate the restarts.
