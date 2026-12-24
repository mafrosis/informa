# persist-plugin-enablement — design

## Context

`informa.main.start` enables every plugin that is not excluded by `--plugins` or named in
`AppConfig.disabled_plugins`, which `Informa` loads once at construction. Only
`Informa.enable_plugin` and `Informa.disable_plugin` write that list, and only when called with
`persist=True`. Three things follow:

- The CLI and the admin endpoints default `persist` to false, so an ordinary disable is lost on
  restart.
- `_get_app_config_path` resolves to `${XDG_CONFIG_HOME:-~/.config}/informa/config.yaml`. The compose
  service sets no `XDG_CONFIG_HOME`, so the file is in the container's writable layer. It survives a
  container restart but not a recreation.
- Both methods raise the "already" error before reaching the save step, so a plugin disabled
  temporarily cannot then be disabled persistently without enabling it first.

All three were reproduced before this proposal by running the current `informa.main`,
`informa.admin` and `informa.cli` with a dummy plugin and restarting the server between commands;
container recreation was simulated by deleting the home directory. The live deployment was not
inspected, so what restarts it is not known.

## Goals / Non-Goals

**Goals**

- An enable or disable issued with no flags holds across a process restart and across container
  recreation.
- A temporary change remains possible, and says that it is temporary.
- A persisted command always leaves the saved list matching what was asked for, whatever the running
  state was.

**Non-Goals**

- Changing the saved list's file format, or moving it into plugin state or plugin `CONFIG_DIR`.
- Making the file write atomic, or changing how an invalid file is handled.
- Changing which plugins `start` enables, or the meaning of `--plugins`.
- Changing what an enabled or disabled plugin can do; `PluginDisabled` and the CLI routes are
  untouched.

## Decisions

1. **Enablement is durable by default at both public surfaces.** The Click commands `enable` and
   `disable` take `--persist/--no-persist` with a default of true, and the `persist` query parameter
   of `plugin_enable` and `plugin_disable` defaults to true. The methods `Informa.enable_plugin` and
   `Informa.disable_plugin` keep `persist=False`, because `start` calls `enable_plugin` for every
   plugin and startup must not write the saved list.
   *Alternative rejected*: keep `--persist` opt-in and only warn in the output — the user chose
   durable, since the expected meaning of "disable" is that it stays disabled.
   *Alternative rejected*: change only the CLI default — a direct HTTP caller would then silently get
   different semantics from the same operation.

2. **"Already" means nothing would change.** Each method works out whether the running state differs
   and, when persisting, whether the saved list differs. It raises `PluginAlreadyEnabled` /
   `PluginAlreadyDisabled` only when neither does. Tasks and API routes are touched only when the
   running state differs, so a save-only call cannot register a Rocketry task or a router twice.
   Without persistence, the behaviour is exactly today's.
   *Alternative rejected*: make every repeat a silent success — it drops a useful error and changes
   the HTTP 400 callers see today.

3. **The saved list is written before the running state changes.** If the write fails, the error
   propagates and the plugin is left as it was. An unknown plugin still raises `KeyError` before
   anything is written.
   *Alternative rejected*: today's order, saving last — a failed write would report an error after
   the plugin had already been disabled in memory, which is the lost-on-restart state again.

4. **Compose sets `XDG_CONFIG_HOME=/state`.** The existing `_get_app_config_path` then resolves to
   `/state/informa/config.yaml` on the `informa-data` volume, with no code change, and development
   machines keep `~/.config/informa/config.yaml`.
   *Alternative rejected*: use `CONFIG_DIR` — it is mounted read-only and holds operator-authored
   YAML. *Alternative rejected*: resolve the path from `STATE_DIR` in code — it moves the file for
   every local user to fix one deployment. *Alternative rejected*: a second named volume — another
   thing to back up, for one small file.

5. **The deployment half is pinned by a test.** `test/test_compose.py` parses `docker-compose.yml`
   and asserts that the service's `XDG_CONFIG_HOME` lies at or beneath the target of a writable mount
   whose source is a declared named volume. It derives the mount from the file, not a literal path,
   so moving the volume without moving the variable fails.
   *Alternative rejected*: rely on the record alone — `0011` already documented this gap and the
   gap remained.

6. **Tests never touch the developer's saved list.** With persistence on by default, a test that
   drives an admin command in process would write to the real `~/.config/informa/config.yaml`. An
   autouse fixture in `test/conftest.py` points `XDG_CONFIG_HOME` at a temporary directory.
   The endpoint defaults are tested by calling the endpoint functions, because FastAPI takes the query
   default from the signature and its `TestClient` would add an `httpx` dependency.

**Decision records.** Decision 1 reverses a recorded default and binds any later admin surface, so
it gets a record: `0017-durable-plugin-enablement.md`, which also holds decisions 2 and 4 because
they are what make the default true in practice. Decisions 3, 5 and 6 are local to this change.

Records this change makes partly false, each marked `Accepted (amended)` with a block naming `0017`:

- `0006-plugin-discovery-and-lifecycle` — that the set is written only with `persist=True` and
  otherwise memory only, and that persistence is opt-in per operation.
- `0010-configuration-and-secrets` — that only operations with `persist=True` save, read as an opt-in
  flag, and its pointer to the container consequence in `0011`.
- `0011-deployment-and-network-trust-model` — that Compose sets no `XDG_CONFIG_HOME` and the list is
  not on the state volume, that it may not survive container replacement, and that no test verifies
  any part of the compose file. Currently `Accepted`, so its index row changes too.

Checked and not owed:

- `0003`, `0004`, `0016` name `enable_plugin`, `disable_plugin` or `start`. Task and router
  registration, rollback, and removal by identity are unchanged.
- `0005` names `STATE_DIR` and says the disabled list does not use `CONFIG_DIR` and points to `0010`
  for its location. Both remain true.
- `0014` names `PluginAlreadyDisabled`, `PluginDisabled` and the `informa admin enable <plugin>`
  instruction. The error remains the admin operation's own, the instruction still works, and its
  "CLI and server must be upgraded together" consequence applies here as written.
- `0012` describes `uv tool` installation. The migration plan relies on it and does not change it.
- `0009`, `0013`, `0015` name `kindle_gcal` or `plugin_list` only. Neither changes.

`PROJECT.md` declares no `{invariants-index}`, so there is no invariant row to add.

## Risks / Trade-offs

- [An older `uv tool` CLI sends `persist=False` explicitly, so the fix appears not to work] → the
  migration plan reinstalls it, and `README.md` says so.
- [Someone enabling a plugin for a one-off run now enables it permanently] → `--no-persist` covers
  it, and the README entry for disabled plugins names it.
- [`XDG_CONFIG_HOME` is read by other programs in the container, such as the Chromium that
  `kindle_gcal` launches, which may create directories under `/state`] → plugin state is addressed by
  exact filename, so extra directories do not affect it. Check `/state` once after deploying.
- [A command can now fail because the saved list cannot be written] → intended: reporting success for
  a change that will not last is the fault being fixed. `--no-persist` still works in that case.

## Migration Plan

1. Before recreating the container, record what is disabled now with `informa admin list`, and any
   saved list with `docker compose exec informa sh -c 'cat ~/.config/informa/config.yaml'` (no such
   file means nothing was ever saved in this container).
2. Pull, rebuild the image, and recreate the container: `docker compose up -d --build`. Every
   plugin is enabled at this point.
3. Reinstall the CLI from the checkout: `uv tool install --force .`.
4. Disable each plugin that should be off: `informa admin disable kindle_gcal`.
5. Confirm with `docker compose up -d --force-recreate`, then `informa admin list`: the plugins from
   step 4 are still `Disabled`.

Rollback: restore the previous image and CLI. The file format is unchanged. Keeping
`XDG_CONFIG_HOME=/state` lets the previous version read the same list; removing it returns to an
empty one.

## Open Questions

None.
