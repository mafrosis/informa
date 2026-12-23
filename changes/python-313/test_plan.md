# python-313 — test plan

## Automated suite (run for every group this change touched)

```bash
make test                        # 275 tests, incl. the new real-dependency surface tests
make typecheck                   # mypy over informa/ (26 checks)
make check                       # ruff lint
make lint                        # ruff format (26 files unchanged expected)
```

- Suite with dependency deprecations promoted to errors (the pydantic/arrow warnings this
  change removed stay gone):
  ```bash
  hatch run test:pytest -W error::DeprecationWarning test
  ```
  Expected: 275 passed, only the two pre-existing `RuntimeWarning`s about unawaited `start`
  coroutines in test mocks.

## Real-dependency surface tests

`test/test_dependency_surfaces.py` drives the real packages with only the network transport
faked; `test/test_plugin_slsk.py::TestPolarsRealSurface` drives the real polars IPC/display
paths:

- Feedparser parses real RSS text (the f1torrents call-site attributes).
- paho-mqtt: a real `mqtt.Client` and `mqtt_publish.single` talk to a loopback fake MQTT
  broker; QoS 1 publish is PUBACKed, QoS 0 retain delivered.
- `slskd_api` 0.2.4: real `SlskdClient.users.browse` / `transfers.enqueue` with the URL
  construction asserted against a mocked `HTTPAdapter.send`.
- Rich 15: `informa.lib.pretty` renders through real Console/Table objects (strings, dicts,
  tuples, and a pandas DataFrame with the date-column formatting).
- Paramiko 5.1: `megadl.main` runs a real SSH handshake, public-key auth and exec channel
  against a real paramiko server on loopback; plus the refused-connection path returning 0.
- Uvicorn 0.58: real `uvicorn.Config`/`Server` construction and `informa.main.start` serving
  the real FastAPI app with `/health` returning `{"status": "healthy"}` on a loopback port.
- Polars 2.2: real IPC write/read round trip through `slsk.fetch_user_file_listing` (second
  call reads the cache without touching slskd), and `slsk.view_files` rendering a cached
  feather file through the `pl.Config` display settings.

## Environment checks

```bash
hatch run test:python -c "import importlib.metadata as md; [print(n, md.version(n)) for n in ('feedparser','paho-mqtt','playwright','slskd_api','rich','paramiko','uvicorn','polars')]"
```
Expected: feedparser 6.0.14, paho-mqtt 2.2.0, playwright 1.66.1, slskd_api 0.2.4, rich 15.0.0,
paramiko 5.1.0, uvicorn 0.58.0, polars 2.2.0.

```bash
hatch run test:python -c "import importlib.metadata as md; md.version('pyarrow')"
hatch run test:python -c "import importlib.metadata as md; md.version('legacy-cgi')"
```
Expected: both raise `PackageNotFoundError` (removed from the synced environment).

## Container checks (group 5)

```bash
make build                       # two-stage python:3.13-slim-bookworm build
```

Python and Chromium smoke in throwaway containers (removed afterwards):

```bash
docker run --rm --entrypoint python ghcr.io/mafrosis/informa:dev --version   # Python 3.13.x
docker run --rm --entrypoint python ghcr.io/mafrosis/informa:dev -c "import playwright; print(playwright.__version__ if hasattr(playwright, '__version__') else 'ok')"
# headless Chromium screenshot of a data: URL
docker run --rm --entrypoint python ghcr.io/mafrosis/informa:dev -c "
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto('data:text/html,<h1>hello</h1>')
    pg.screenshot(path='/tmp/x.png')
    b.close()
print('chromium screenshot ok')
"
```

Server smoke with `--plugins dans` on an ephemeral loopback port, `/health` JSON equivalent to
`{"status": "healthy"}`.

Production replacement: export the old container's `AppConfig`
(`/root/.config/informa/config.yaml`), `docker compose create` the replacement without
starting it, restore the file at that path, then start it and confirm
`informa admin list` reports `kindle_gcal` Disabled and `/health` is healthy.

## Rollback

Previous production image: `ghcr.io/mafrosis/informa:dev` with ID `ad67c56e8a59`
(sha256:ad67c56e…19ccd8; running container `b5aff8f53f3f`, Python 3.12.3). Roll back by
re-tagging that image and `docker compose up -d`; state and configuration formats are
unchanged by this change.
