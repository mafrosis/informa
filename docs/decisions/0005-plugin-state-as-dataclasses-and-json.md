# 5. Plugin state as dataclasses and JSON

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0013](0013-run-plugins-off-the-api-event-loop.md): `InformaPlugin.execute` no longer
changes the process working directory for `main`, and `write_state` no longer creates a literal
`state` directory in the current working directory — `STATE_DIR` and `CONFIG_DIR` resolve to
absolute paths instead. A relative `TEMPLATE_DIR` used from inside `main` consequently resolves
beneath the server's working directory, not the state directory. The serialisation and format
descriptions above stand.

Also amended by [0015](0015-server-owned-durable-plugin-state.md): the write is atomic (serialise,
temporary file, `os.replace`), a state file that exists but cannot be decoded raises
`StateJsonDecodeError` naming the plugin and file instead of silently initialising fresh state,
and `last_run`/`last_count` are read on demand via `refresh_metadata` rather than eagerly at
plugin construction.

Also amended by [0019](0019-plugin-failure-record.md): `StateBase` gains two more nullable common
fields, `last_error` and `last_error_at`, and persistence is no longer success-only — a caught
run failure with readable state persists error metadata onto the last durable state (never the
mutated object `main` received), while a successful run clears both fields. The common-field and
persistence descriptions above stand for the fields and timing they name.

## Context

Plugin state and plugin configuration use dataclass-related base classes but different file formats
and serialization paths. Filesystem layout, eager state loading, and a process-wide working-directory
change are part of the effective persistence contract.

This retrospective record is grounded in `StateBase`, `ConfigBase`, `InformaPlugin.load_state`,
`InformaPlugin.load_config`, `InformaPlugin.write_state`, `InformaPlugin.execute`, and
`InformaPlugin.__post_init__`. History shows adoption of dataclasses-json in `a756d1e`, orjson in
`0814f97`, directory variables in `a3f63b2`, and the working-directory change in `43a3dbd`.
Except for the performance intent in the orjson commit title, no contemporary rationale is recorded.

## Decision

- `StateBase` is a dataclass using `DataClassJsonMixin`, with common `last_run` and `last_count`
  fields. `ConfigBase` combines `DataClassJsonMixin` with `abc.ABC`; concrete plugin configs are
  dataclasses. State is JSON, while configuration is YAML.
- `InformaPlugin.load_state` reads with `orjson.loads` and inflates the result with
  `state_cls.from_dict`. `InformaPlugin.load_config` reads YAML and calls `config_cls.from_dict`.
- `InformaPlugin.write_state` passes the dataclass directly to `orjson.dumps`; it does not call
  `to_dict` or `to_json`. The global dataclasses-json encoders configured in `informa.main` are not
  the write mechanism.
- The exact write representations are `Decimal` as a JSON string through the `default` callback,
  `set` as a JSON array through `list(obj)` with no ordering guarantee, and `date` / `datetime` as
  ISO-style strings through orjson's native handling. dataclasses-json restores annotated values on
  reads; `datetime.fromisoformat` preserves an offset but not the original `ZoneInfo` identity.
- State and config filenames use the fully qualified module name, such as
  `informa.plugins.tob.json` and `informa.plugins.dans.yaml`. Defaults are `STATE_DIR='./state'`,
  `CONFIG_DIR='./config'`, and `TEMPLATE_DIR='./templates'`. The app-level disabled list does not
  use `CONFIG_DIR`; its separate location is recorded in `0010`.
- `InformaPlugin.execute` loads state and config before creating the state directory and entering
  `contextlib.chdir(state_dir)`. Only the `main(...)` call runs inside that context. The directory
  change is process-wide, not thread-local, and the original directory is restored before MQTT
  publication and `write_state`.
- A relative `TEMPLATE_DIR` used from inside `main` consequently resolves beneath the state
  directory. Independently of `STATE_DIR`, `write_state` checks and creates a literal `state`
  directory in the current working directory.
- State is also loaded eagerly by `InformaPlugin.__post_init__` to snapshot `last_run` and
  `last_count`. A missing file or JSON syntax error silently initializes `state_cls()`. Falsy
  decoded data raises `StateJsonDecodeError`; dataclass validation errors and other I/O errors
  propagate. These are distinct current behaviours, not one general corrupt-file outcome.
- After a successful `main`, unless MQTT is suppressed by DEBUG, publication precedes a direct
  overwrite of the destination JSON file. The write does not use a temporary file and atomic
  replacement. Publication failure modes and their effect on this write are recorded in `0008`.

### Reconstructed alternatives

A single store for state and configuration, handwritten serializers, or routing writes through
`StateBase.to_dict` would produce different format and conversion boundaries. None describes the
standing implementation. These alternatives are reconstructed from the two current read/write
paths; the inspected history contains no recorded comparison of them, and no reason is recorded for
the split read/write mechanism or filesystem conventions.

## Consequences

- Dataclasses provide a compact schema, but direct orjson writes and dataclasses-json reads are
  separate mechanisms whose conversion details cannot be assumed to be symmetrical.
- Set order is not stable, and a datetime round trip retains its offset rather than its original
  timezone object.
- Process-wide `chdir` couples plugin execution to every other thread in the process and makes
  relative paths inside `main` resolve differently from paths before and after it.
- Silent fallback on missing or syntax-invalid JSON can make a plugin run with fresh state, while
  other state failures can escape during decorator-driven plugin construction.
- Direct overwrite can expose a partial file after a write failure. Because publication happens
  first, some publish failures skip persistence, while a later disk failure can leave retained MQTT
  newer than disk.
- `test_write_state_with_custom_types` checks that a file exists, not the `Decimal` or `set`
  contents or a round trip. Those conversion claims come from `write_state` and orjson's native
  dataclass handling, not from that test.
