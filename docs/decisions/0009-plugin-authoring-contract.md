# 9. Plugin authoring contract

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0016](0016-isolate-plugin-load-and-lifecycle-failures.md): custom Click callbacks must
accept the `InformaPlugin` as their first parameter, and a command that does not is dropped at
load with a logged error instead of failing at invocation. The violator list above also omitted
`kindle_gcal.capture_`, which `0016` covers alongside `dans.stats`, `tob.parse` and
`f1torrents.get_torrents`. The unconditional common-command rule is also narrowed: `run` and
`last-run` are added only to plugins that define `main`.

## Context

Plugin authors follow a mixture of framework-enforced discovery and conventions. Not every plugin
has every surface, and some existing scheduled tasks and return paths do not follow the usual
wrapper contract.

This retrospective record uses `Informa.init`, `Informa.task`, `Informa.api`,
`Informa.configure_cli`, `InformaPlugin.get_class_attr`, `InformaPlugin.state_cls`,
`InformaPlugin.config_cls`, `InformaPlugin.cli`, `InformaPlugin.logger`,
`InformaPlugin.main_func`, and `InformaPlugin.execute`, with `mp3` and `f1torrents` as standing
examples. History shows `last-run` automation in `62a4b10` and plugin-object injection in `0844e07`;
no single contemporary authoring specification is recorded.

## Decision

- A plugin is a module under `informa.plugins`; discovery converts dashes in filenames to underscores
  for import. Task or API decorator registration, not the mere presence of a Click group, puts the
  module in `Informa.plugins`.
- `InformaPlugin.get_class_attr` uses sorted module inspection and returns the first subclass of the
  requested base other than that base itself. It does not require the class to be named `State` or
  `Config`, or verify where the class was defined. `state_cls` falls back to `StateBase`;
  `config_cls` has no fallback.
- The CLI property similarly returns the first Click `Group` found by module inspection.
  `Informa.configure_cli` subsequently dereferences `plugin.module.cli`, making the `cli` name an
  effective convention even though the property itself does not search by that name.
- `PluginAdapter` is discovered as the first matching logger instance and is not validated during
  plugin construction. `InformaPlugin.execute` dereferences that logger, so scheduled execution
  effectively requires it. Its default prefix is the calling module's final component, uppercased.
- Custom Click callbacks conventionally accept the `InformaPlugin` as their first parameter.
  Registration does not inspect that signature. `dans.stats`, `tob.parse`, and
  `f1torrents.get_torrents` stand without it, while `InformaPlugin.cli_handler` supplies the plugin
  at invocation; those commands fail at invocation rather than being rejected during discovery.
- The usual `main` contract is `main(state)` or `main(state, config)` returning an integer item
  count. `execute` passes config when `load_config` returned an object and otherwise calls
  `main(state)`. A `None` return is converted to `1`; other return types are not validated by this
  path. `main` is optional for API-only plugins, not universal to every module.
- The usual scheduled wrapper calls `plugin.execute()`, which loads state and config, updates common
  state, publishes telemetry, saves state, and alarms on failure. Standing exceptions include
  `f1torrents.set_torrent_file_priorities`, which performs its own work, and
  `f1torrents.add_torrents`, which loads and writes state directly.
- For every discovered CLI group, `Informa.configure_cli` wraps custom commands and adds the
  lib-owned `run` and `last-run` commands. This happens even for `mp3`, which has no `main`; its
  generated `run` path therefore reaches an absent `main_func`.

### Reconstructed alternatives

An explicit plugin base class or typed registry could replace module inspection. Requiring every
scheduled wrapper to call `execute`, or adding common commands only where `main` exists, would make
the authoring contract more uniform. Neither is standing. These alternatives are reconstructed from
current variation; no reason is recorded for the inspection-based or unconditional-command choices.

## Consequences

- The contract is conditional on the surfaces a plugin exposes; a single mandatory-module checklist
  would describe the code incorrectly.
- Sorted inspection can select an imported subclass, group, or logger rather than a locally defined
  object, and construction does not reject that selection.
- The `None`-to-`1` fallback hides a missing count, while tasks that bypass `execute` also bypass its
  common state, telemetry, and alarm sequence.
- Common CLI commands are not evidence that their implementation exists, as the `mp3` `run` command
  demonstrates.
- `test_execute_plugin_returns_none` pins the count fallback. Existing tests do not derive every
  plugin's compliance with the authoring conventions from the full plugin set.
