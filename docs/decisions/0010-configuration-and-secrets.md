# 10. Configuration and secrets

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0013](0013-run-plugins-off-the-api-event-loop.md): `InformaPlugin.execute` no longer
changes the process working directory, so the sentence above saying it reloads config "before
changing directory" no longer describes the mechanism. Config is still reloaded on every
execution, and directories resolve to absolute paths.

Amended by [0018](0018-plugin-shared-state-isolation.md): the `slsk` sentence saying it
"temporarily maps `CA_CERT` to `REQUESTS_CA_BUNDLE` around its API calls" no longer describes the
mechanism. `CA_CERT` is now passed as `verify_ssl` to `slsk`'s own `SlskdClient`, and the
environment swap is removed. The other environment examples stand.

Amended by the `tailscale-oauth` change (2026-12-23): the `TAILSCALE_API_KEY` environment example is
replaced by `TAILSCALE_OAUTH_CLIENT_ID` and `TAILSCALE_OAUTH_CLIENT_SECRET`, which the
`tailscale_dns` plugin exchanges on every run for a one-hour access token. The other environment
examples stand.

## Context

Informa combines per-plugin YAML configuration, environment-provided paths and credentials, an
app-level disabled list, and environment-specific values embedded in modules. These stores have
different reload and persistence semantics.

This retrospective record uses `InformaPlugin.load_config`, `InformaPlugin.execute`,
`InformaPlugin.get_class_attr`, `AppConfig`, `load_app_config`, `save_app_config`,
`_get_app_config_path`, `Informa.enable_plugin`, `Informa.disable_plugin`, and the environment access
in current plugin modules. History shows per-plugin configuration in `80318eb`, dynamic loading in
`ae83e0b`, directory variables in `a3f63b2`, missing-file handling in `51d2e81`, and Docker secrets
in `e6a0279`; no comprehensive configuration rationale is recorded.

## Decision

- A discovered `ConfigBase` subclass makes `InformaPlugin.load_config` read
  `<CONFIG_DIR>/<fully.qualified.plugin>.yaml`. The default `CONFIG_DIR` is `./config`.
- `InformaPlugin.execute` reloads that file on every invocation before changing directory. A missing
  file raises `PluginRequiresConfigError` when loading is attempted, not at module import. Existing
  empty or otherwise falsy YAML returns `None`, after which `execute` calls `main(state)` without a
  config argument.
- Some plugin functions also call `load_config` outside `execute`, so the every-execution reload rule
  does not describe every possible configuration read.
- Credentials and service paths come from environment variables. Current examples include
  `MAILGUN_KEY`, `GSUITE_OAUTH_CREDS`, `GANDI_API_KEY`, `TAILSCALE_OAUTH_CLIENT_ID`,
  `TAILSCALE_OAUTH_CLIENT_SECRET`, `IBKR_FLEX_TOKEN`, `SLSKD_API_KEY`, `JORG_SSH_KEY`, `CA_CERT`,
  `MEGADLZ_DIR`, `WESTPAC_STATEMENTS_DIR`, and `MP3HOME`, alongside `STATE_DIR`, `CONFIG_DIR`,
  `TEMPLATE_DIR`, and `XDG_CONFIG_HOME`.
  `SLSKD_NUM_ALBUMS` is non-secret runtime configuration, and `slsk` temporarily maps `CA_CERT` to
  `REQUESTS_CA_BUNDLE` around its API calls. *(Amended by `0018`: `slsk` now scopes `CA_CERT` to its
  own client's TLS verification, and no longer touches `REQUESTS_CA_BUNDLE`.)*
- Environment values are not all read at the same time: `mp3.MP3HOME` is captured at module import,
  whereas values read inside functions follow invocation-time environment state.
- Other environment-specific settings remain module constants or inline literals, including
  `RTORRENT_HOST`, spreadsheet identifiers, `slsk.mafro.net`, `jorg`, the `mafro` username, and
  Tailscale/Gandi domain values.
- The app disabled list is separate from plugin `CONFIG_DIR`. `_get_app_config_path` creates and
  returns `${XDG_CONFIG_HOME:-~/.config}/informa/config.yaml`; `Informa` loads it at construction.
  Missing or empty app config produces an empty disabled set, and only admin operations with
  `persist=True` call `save_app_config`.

### Reconstructed alternatives

A single application configuration file, environment-only configuration, or mandatory nonempty
plugin YAML would give these values different ownership and failure semantics. None is standing.
These alternatives are reconstructed from the current stores; the inspected history contains no
recorded comparison, and no reason is recorded for the mixed environment and inline-literal approach.

## Consequences

- Editing plugin YAML affects the next `execute`, but editing the disabled-list file does not reload
  an already constructed `Informa` object.
- A missing required file and an empty file are not equivalent: one raises when loaded, while the
  other silently changes the `main` call's arity.
- Import-time environment capture can retain an old value after the process environment changes.
- Credentials are injected without becoming dataclass fields, while other environment-specific
  values require a code edit rather than a configuration change.
- The disabled list's XDG location creates a persistence boundary independent of plugin config and
  state; its container consequence is recorded in `0011`.
- `TestConfigManagement.test_load_config_file_not_found` and `test_load_config_empty_file` pin the
  plugin-file distinction. `TestLoadAppConfig`, `TestSaveAppConfig`, and
  `test_save_then_load_roundtrip` pin the XDG path and YAML round trip.
