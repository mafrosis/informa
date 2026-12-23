# python-313 — tasks

## 1. Python 3.13 metadata and development documentation

- [x] 1.1 Update `pyproject.toml`: set `requires-python = ">=3.13"` and replace the
  `Programming Language :: Python :: 3.12` classifier with `Programming Language :: Python :: 3.13`;
  leave the existing `legacy-cgi` marker in place until the Feedparser update removes that dependency
- [x] 1.2 Update `README.md` Development and `AGENTS.md` Python version guidance to Python 3.13+ and
  remove the stale "currently 3.14" note
- [x] 1.3 Run `{gate}` including `make typecheck`, confirm Ruff accepts the source with Python 3.13 as
  the inferred target, and commit this group

## 2. Remove Python 3.13 dependency deprecation warnings

- [x] 2.1 Bump `pydantic` from `1.10.16` to `1.10.24` and `arrow` from `1.3.0` to `1.4.0` in
  `pyproject.toml`
- [x] 2.2 Run `make test` and run the suite with `DeprecationWarning` treated as an error (for example
  `hatch run test:pytest -W error::DeprecationWarning test`), confirming the pydantic and arrow warnings
  are gone and the Rocketry, gcsa, eyeD3 and dataclasses-json pins are unchanged
- [x] 2.3 Run `{gate}` including `make typecheck` and commit this group

## 3. Maintained minor and patch dependency bumps

- [x] 3.1 Bump `feedparser` to `6.0.14`, `paho-mqtt` to `~=2.2.0`, `playwright` to `1.66.1`, and
  `slskd_api` to `0.2.4` in `pyproject.toml`, and remove the `legacy-cgi` dependency that Feedparser
  6.0.14 no longer needs
- [x] 3.2 Add focused tests that parse real RSS through Feedparser, exercise real paho client/publish
  helpers with network I/O mocked, and drive the real `slskd_api` `users.browse` and
  `transfers.enqueue` surfaces with HTTP transport mocked; do not replace the dependency under test
  with a wholesale mock
- [x] 3.3 Run `make test` and `make typecheck` with `legacy-cgi` absent; make only the compatibility
  edits needed in `informa/` if a bumped package changed an API, with a focused test that fails without
  each such edit under the new version. If a bump requires a broader or unverifiable migration, keep its
  previous pin, restore any superseded compatibility dependency, and record the deferral in the group
  commit message
- [x] 3.4 Run `{gate}` including `make typecheck`, rerun the suite with `DeprecationWarning` treated as
  an error, and commit this group

## 4. Maintained major dependency bumps and unused dependency removal

- [x] 4.1 Attempt `rich` `~=15.0` in `pyproject.toml`; add real Console/Table rendering coverage for
  `informa/lib/pretty.py`, run `make test` and `make typecheck`, and make only required compatibility
  edits with focused regression tests. Keep the bump only with that evidence; otherwise restore
  `rich~=14.0` and record the deferral
- [x] 4.2 Attempt `paramiko` `~=5.1`; exercise `informa/plugins/megadl.py` SSH setup with a real
  `SSHClient` and policy while mocking only network transport, run `make test` and `make typecheck`, and
  make only required compatibility edits with focused regression tests. Keep the bump only with that
  evidence; otherwise restore `paramiko~=3.4.0` and record the deferral
- [x] 4.3 Attempt `uvicorn` `0.58.0`; add real `uvicorn.Config`/`Server` construction coverage for
  `informa.main.start`, run `make test` and `make typecheck`, and make only required compatibility edits
  with focused regression tests. Keep the bump only with that evidence; otherwise restore
  `uvicorn==0.35.0` and record the deferral. The container server smoke remains a final verification
- [x] 4.4 Attempt `polars` `~=2.2`; cover the real IPC round trip and display-configuration call sites
  in `informa/plugins/slsk.py`, run `make test` and `make typecheck`, and make only required compatibility
  edits with focused regression tests. Keep the bump only with that evidence; otherwise restore
  `polars~=1.30.0` and record the deferral
- [x] 4.5 Remove the unused direct `pyarrow` dependency from `pyproject.toml`, confirm it is absent from
  the synchronized test environment, and run the real Polars IPC tests plus `make test` and
  `make typecheck` without it
- [x] 4.6 Confirm every compatibility edit has a focused test that fails without it under the new
  dependency version, run `{gate}` including `make typecheck` and the suite with `DeprecationWarning`
  treated as an error, name any deferred packages and their retained pins in the commit message, and
  commit this group

### Deviations from the plan

- Task 5.1/design prescribed the runtime utilities as `curl`, `gnupg` and `xvfb` with the
  remaining system dependencies coming from `playwright install --with-deps chromium`. The
  first image build failed (`exit code: 127`) because the Playwright node driver
  (`/usr/local/lib/python3.13/site-packages/playwright/driver/node`) needs `libatomic.so.1`,
  which the slim-bookworm base does not ship and `--with-deps` does not install before the
  driver runs. `libatomic1` was added to the runtime apt-get install list, after which the
  build succeeded.
- Task 5.6/the design assumed the production `AppConfig` file already existed with
  `kindle_gcal` disabled. Inspection of the running production container showed the opposite:
  no `config.yaml` existed and `kindle_gcal` was Enabled (last run 2026-12-22). To reach the
  task's required end state, `kindle_gcal` was disabled with `admin disable --persist` in the
  old container first, which created the file; it was then exported and restored into the
  replacement before start as planned.

## 5. Debian Python 3.13 runtime with Chromium and decision records

- [x] 5.1 Update `Dockerfile`: use `FROM python:3.13-slim-bookworm` for both builder and runtime,
  remove `ARG PLAYWRIGHT_VERSION` and the `mcr.microsoft.com/playwright/python` runtime image, keep the
  builder wheel build and runtime `--no-index --no-deps` install, set
  `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`, and run `playwright install --with-deps chromium` after
  the runtime wheels are installed while retaining the existing `curl`, `gnupg` and `xvfb` utilities
- [x] 5.2 Remove the obsolete `PLAYWRIGHT_VERSION` build arg from `docker-compose.yml` while
  preserving the unrelated pre-existing uncommitted edits in that file, and stage only the build-arg
  hunk for this group's commit
- [x] 5.3 Write `docs/decisions/0017-python-313-production-runtime.md` with status `Proposed` and
  Status, Context, Decision and Consequences sections, recording the Python 3.13 minimum target, shared
  `python:3.13-slim-bookworm` builder/runtime, Chromium-only Playwright installation, rejected official
  Playwright image and browser alternatives, and consequences; declare that it amends `0012` and add its
  row to `docs/decisions/README.md`
- [x] 5.4 Amend `docs/decisions/0012-vendored-libraries-and-distribution.md`: add an amendment block
  under Status naming `0017` and the builder/runtime base change, and verify its
  `docs/decisions/README.md` row remains `Accepted (amended)`
- [x] 5.5 Record the current production image ID for rollback, build with `make build`, and smoke-test
  `ghcr.io/mafrosis/informa:dev` in temporary containers: use `docker run --entrypoint python` to
  confirm Python 3.13 and `import playwright`, launch headless
  Chromium and screenshot a `data:` URL, then start the server with `--plugins dans` on an ephemeral
  loopback port and confirm `/health` returns JSON equivalent to `{"status": "healthy"}`; stop and remove
  the temporary containers
- [x] 5.6 Export the old production container's `AppConfig` file, create the replacement without starting
  it, restore the file at `_get_app_config_path`, and only then start the replacement. Confirm
  `docker compose exec informa informa --server http://localhost:3000 admin list` reports `kindle_gcal`
  as Disabled and `/health` is healthy
- [x] 5.7 Set record `0017` status to `Accepted` and update its row in `docs/decisions/README.md`
- [x] 5.8 Run `{gate}` including `make typecheck` and commit this group, staging only the
  `docker-compose.yml` hunk from 5.2
