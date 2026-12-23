# 8. Alarms and telemetry

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0015](0015-server-owned-durable-plugin-state.md): publication now happens after the
state write and is best-effort with bounded waits (paho `connect_timeout` and
`wait_for_publish(timeout=...)` with the network loop managed explicitly); any connection or
publication failure is logged and the state write still occurs, so retained MQTT can no longer be
newer than disk because a publish failure skipped persistence. The broker host is read from
`MQTT_HOST` (default `trevor`) in both publication paths. The test named below as misnamed has
been renamed to `test_execute_plugin_no_mqtt_at_debug_level`.

Also amended by [0019](0019-plugin-failure-record.md): the retained topics are now
`informa/<plugin>/last_run`, `informa/<plugin>/last_count` and `informa/<plugin>/last_error`; the
autodiscovery setup publishes a third sensor; a first run can publish with `last_run` null; a
zero-length `last_error` payload clears the broker's retained error after recovery; and failure
publication follows a successful failure-state write under the same DEBUG gate. The publication
order, bounded waits, and DEBUG suppression described above stand for the success path.

## Context

Informa has two external notification channels: Mailgun email and retained MQTT state. Alerts and
alarms do not all take the same path, and MQTT publication occurs inside the state-persistence
sequence rather than after a durable write.

This retrospective record uses `informa.lib.mailgun.send`, `informa.lib.mailgun._send`,
`raise_alarm`, `Informa._handle_task_failure`, `InformaPlugin.execute`,
`informa.lib.plugin.publish_plugin_run_to_mqtt`, and `InformaPlugin.setup_mqtt`. History shows
Mailgun in `848772a`, `raise_alarm` in `2cead08`, MQTT
state in `9e12856` and `2834ebd`, DEBUG suppression in `60ea559`, autodiscovery in `2443dac`, and
the unresolvable-broker path in `ac7138d`. No broader channel-selection rationale is recorded.

## Decision

- Plugin-specific alerts call `mailgun.send` directly. Central alarms use `raise_alarm` from
  `InformaPlugin.execute` for `AppError`, dataclasses `ValidationError`, and generic exceptions, and
  from `Informa._handle_task_failure` for Rocketry task failures. `raise_alarm` logs and sends an
  email whose subject is prefixed with `ERROR`.
- Mailgun reads `MAILGUN_KEY`. It renders requested templates with Jinja2 and autoescape from
  `TEMPLATE_DIR`, defaulting to `./templates`; string content can instead be sent directly.
- Delivery is fixed to `https://api.eu.mailgun.net/v2/mailgun.mafro.net/messages`, with sender
  `Informa <informa@mafro.net>`, recipient `informa@mafro.net`, a ten-second request timeout, and
  the same body in the text and HTML fields. Non-2xx responses raise `MailgunSendFailed`.
- After a successful `main`, `InformaPlugin.execute` sets `last_run` using `now_aest()` and stores
  the item count. Unless the plugin logger's effective level is exactly `logging.DEBUG`, it calls
  `publish_plugin_run_to_mqtt` before `write_state`.
- The broker is hardcoded to `trevor:1883`. With the fully qualified plugin name, the retained state
  topics are `informa/<plugin>/last_run` and `informa/<plugin>/last_count`, for example
  `informa/informa.plugins.tob/last_run`.
- `InformaPlugin.setup_mqtt` can also publish retained Home Assistant autodiscovery configuration
  for those two sensors. It has no production caller in the current tree; only its test invokes it.
- A `socket.gaierror` while connecting to MQTT is caught, logged, and returned from normally, so the
  subsequent state write still occurs. Other connection or publication exceptions can reach
  `execute`'s generic alarm path and skip that write. A disk failure after successful publication
  instead leaves retained MQTT newer than disk.
- `mailgun.send` returns without sending when the logger's effective level is exactly DEBUG. MQTT
  publication is skipped under the same condition, but `write_state` still runs. This is a logger
  level check, not a synchronous/asynchronous execution switch.

### Reconstructed alternatives

Log-only alarms, a configurable broker, inactive telemetry during local development, or persistence
before publication would give the channels different side effects and failure ordering. None is the
standing design. These alternatives are retrospective; no reason is recorded for the fixed Mailgun
identity, broker address, or publication order.

## Consequences

- Alerts, execution alarms, and scheduler alarms share Mailgun but originate at different layers;
  plugin authors can also create independent alert behaviour.
- Fixed delivery and broker settings make the channels environment-specific, while DEBUG changes
  external side effects without changing the state write.
- An unreachable broker does not have one universal outcome: caught DNS failure preserves the state
  write, while other publish failures can prevent it.
- Retained MQTT can be newer than disk after a disk failure, or absent despite a successful `main`
  when publication raises before the write.
- The presence of `setup_mqtt` does not mean Home Assistant discovery is active in production.
- `test_execute_plugin_no_mqtt_when_sync` is misnamed and does not pin a synchronous/asynchronous
  branch; publication depends only on logger level. Existing tests do not pin the retain flags,
  broker identity, Mailgun suppression, or publish/write ordering.
