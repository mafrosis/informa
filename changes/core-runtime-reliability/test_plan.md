# core-runtime-reliability — test plan

## Automated gate

```bash
make lint        # hatch fmt --preview; formats the source
make check       # ruff check informa
make test        # pytest suite (175 tests at implementation end)
make typecheck   # pytest --mypy informa; must be green from group 2 onward
```

## Targeted runs for this change's new behaviour

```bash
hatch run test:python -m pytest test/test_cli.py::TestPluginCliSignature -q
hatch run test:python -m pytest test/test_plugin_slsk.py -q
hatch run test:python -m pytest test/test_main.py::TestThreadExecution -q
hatch run test:python -m pytest test/test_main.py::TestRegisterCliRoutes -q
hatch run test:python -m pytest test/test_main.py::TestImportFailureIsolation -q
hatch run test:python -m pytest test/test_main.py::TestRouteLifecycle -q
hatch run test:python -m pytest test/test_main.py::TestCommonCommands -q
hatch run test:python -m pytest test/test_plugin.py::TestCliHandler -q
hatch run test:python -m pytest test/test_plugin.py::TestExecutionResult -q
hatch run test:python -m pytest test/test_plugin.py::TestRunNowImpl -q
hatch run test:python -m pytest test/test_plugin.py::TestAtomicWriteState -q
hatch run test:python -m pytest test/test_plugin.py::TestInvalidState -q
hatch run test:python:python -m pytest test/test_plugin.py::TestConcurrentExecution -q
hatch run test:python -m pytest test/test_plugin.py::TestMqttDurability -q
hatch run test:python -m pytest test/test_plugin_kindle_gcal.py -q
hatch run test:python -m pytest test/test_cli.py::TestClientContract -q
```

## Manual checks against a local server

1. Start a sandboxed server:
   `STATE_DIR=/tmp/informa-test/state CONFIG_DIR=/tmp/informa-test/config informa start --port 3999 --plugins external-ip`
2. Talk to it: `informa --server http://127.0.0.1:3999 admin list` — external-ip shows `Enabled`.
3. `informa --server http://127.0.0.1:3999 plugin external-ip last-run` — prints `Last run: ...`.
4. `informa --server http://127.0.0.1:3999 plugin external-ip run` — prints `Ran informa.plugins.external_ip: N items`.
5. Disable and retry: `informa --server http://127.0.0.1:3999 admin disable external-ip`, then
   `run` again — 409 message naming `informa admin enable`; `current` still works.
6. Client timeout semantics: `informa --timeout 1 --server http://127.0.0.1:3999 plugin external-ip run`
   against a slow plugin reports the timeout while the server continues; an immediate retry reports
   `Plugin ... is already running`.
7. Corrupt a state file: write `{bad` into `/tmp/informa-test/state/informa.plugins.external_ip.json`,
   then `admin list` — the plugin shows `Invalid state` with the file named; other plugins unaffected.
   Repair the file and confirm recovery.
8. MQTT: run with `MQTT_HOST=unreachable.invalid` and confirm the warning is logged and state still
   persists.

## Coverage

`PROJECT.md` declares neither `{coverage}` nor `{coverage-gaps}`; no coverage profile was produced.
