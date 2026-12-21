# 15. Server-owned, durable plugin state

Date: 2026-12-22

## Status

Proposed

## Context

Records `0005`, `0006`, and `0008` describe direct, non-atomic JSON overwrites, MQTT publication
before persistence, and a JSON syntax error silently producing fresh state. A publish failure can
therefore skip the state write and repeat alerts or downloads, while a syntax error can cause the
same repetition without any error at all. Eager state loading during plugin construction also lets
one bad file prevent the entire CLI from loading. The broker is hardcoded, and only DNS failure is
handled.

## Decision

- `write_state` serialises to a temporary file in the resolved state directory and replaces the
  destination with `os.replace`. A failed write leaves the previous state intact and removes the
  temporary file. State and config directories resolve absolutely; no incidental nested `state`
  directory is created.
- State is persisted before telemetry. MQTT publication is best-effort and cannot prevent a
  successful state write. The broker comes from `MQTT_HOST`, defaulting to `trevor`, in both the
  publish helper and `setup_mqtt`. Paho's `connect_timeout` and `wait_for_publish(timeout=...)`
  bound the waits, with its network loop started and stopped in `finally`.
- A state file that cannot be read, decoded, or inflated raises `StateJsonDecodeError` naming the
  plugin and file. Missing files alone initialise empty state. There is no silent reset on invalid
  JSON and no automatic deletion or replacement of invalid state: repair is a documented manual
  operation.
- `InformaPlugin.__post_init__` no longer reads state. `refresh_metadata` reads `last_run` and
  `last_count` on demand for `plugin_list` and after successful persistence; a state error is
  reported for its own plugin rather than aborting discovery or the whole admin listing.

These decisions amend the file-handling parts of `0005`, the eager-construction and
CLI-availability parts of `0006`, and the publication ordering and fixed-broker parts of `0008`.
The dataclass and JSON representations in `0005` are unchanged.

## Consequences

- An unavailable, refused, or black-holed broker is logged but cannot discard a successful plugin
  run's state or hang its task indefinitely.
- An interrupted serialisation cannot expose a truncated destination file, and a failed write
  cannot destroy the only previous copy.
- Invalid state fails closed for that plugin instead of silently reprocessing external items.
  Other plugins, CLI discovery, and `admin list` remain usable.
- Run metadata is current both immediately after execution and on later admin reads, without
  turning the existing dataclass fields into competing property definitions.
- Recovering a corrupt file, including the known slsk pattern-under-users corruption, requires an
  explicit operator edit rather than an implicit state reset.
