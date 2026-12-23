# Recommended Test Plan — plugin-last-error

All behaviour is pinned by the pytest suite; run the whole thing, then the narrower selections
below target the new failure-record surfaces directly. The suite is hermetic (no broker, no
Mailgun network calls — `mailgun.send` and `mqtt.Client` are mocked in the execution tests).

## Full suite and gate

```bash
make lint        # hatch fmt --preview (formats in place)
make check       # ruff check informa
make test        # pytest — expect 355 passed
make typecheck   # pytest --mypy informa — expect 26 passed
```

## Narrower runs for this change

```bash
# Failure recording, isolation and clearing (StateBase fields, execute contract)
hatch run test:test test/test_plugin.py -k "TestStateManagement or TestFailureRecord or TestFailureRecordIsolation" -q

# Failure surfaces: refresh_metadata, plugin_list rows, last-run output, MQTT topics/sensor
hatch run test:test test/test_plugin.py -k "TestFailureTelemetry or TestLastRunOutput or TestMqttDurability or TestMqttSetup or refresh_metadata or plugin_list" -q

# Alarm logging with exc_info at INFO and DEBUG
hatch run test:test test/test_plugin.py::TestRaiseAlarmLogging -q

# admin list failed-run status rendering
hatch run test:test test/test_cli.py -k "test_admin_list" -q

# Amended control contract (state keeps plugin-owned fields, records error metadata)
hatch run test:test test/test_plugin_tailscale_dns.py::test_execute_alarms_without_advancing_state -q
```

## Manual verification on a real server

1. `informa start` (or the running server) and force a plugin failure, e.g. `informa plugin tob run`
   with the plugin's dependency unavailable, or point a plugin's config at a bad URL.
2. `informa --local admin list` — the failing plugin's row reads `Enabled (last run failed)`.
3. `curl <server>/admin/plugins` — the row carries `last_error` (a `'<class>: <message>'` summary
   ≤255 characters) and `last_error_at`.
4. `informa plugin <name> last-run` — prints `Last error: <summary> (<when>)` under the run line.
5. Check the server log — the alarm line now carries the full traceback at INFO (`exc_info`),
   not only at DEBUG.
6. Inspect `state/informa.plugins.<name>.json` — `last_error`/`last_error_at` set, plugin-owned
   fields unchanged from the last successful run.
7. If MQTT is reachable, check the broker for the retained `informa/<plugin>/last_error` topic;
   after the next successful run it must be empty (payload cleared) and `admin list` healthy again.
8. With an unreadable state file (e.g. `{not json`), run the plugin: the alarm fires, `result`
   reports `StateJsonDecodeError`, and the file is left byte-for-byte unchanged.
