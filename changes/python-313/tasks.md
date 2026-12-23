# python-313 — tasks

## 1. Python 3.13 metadata and development documentation

- [ ] 1.1 Update `pyproject.toml`: set `requires-python = ">=3.13"`, replace the
  `Programming Language :: Python :: 3.12` classifier with `Programming Language :: Python :: 3.13`,
  and make `legacy-cgi` unconditional by removing its `python_version >= '3.13'` marker
- [ ] 1.2 Update `README.md` Development and `AGENTS.md` Python version guidance to Python 3.13+ and
  remove the stale "currently 3.14" note
- [ ] 1.3 Run `{gate}` including `make typecheck`, confirm Ruff accepts the source with Python 3.13 as
  the inferred target, and commit this group

## 2. Remove Python 3.13 dependency deprecation warnings

- [ ] 2.1 Bump `pydantic` from `1.10.16` to `1.10.24` and `arrow` from `1.3.0` to `1.4.0` in
  `pyproject.toml`
- [ ] 2.2 Run `make test` and run the suite with `DeprecationWarning` treated as an error (for example
  `hatch run test:pytest -W error::DeprecationWarning test`), confirming the pydantic and arrow warnings
  are gone and the Rocketry, gcsa, eyeD3 and dataclasses-json pins are unchanged
- [ ] 2.3 Run `{gate}` including `make typecheck` and commit this group

## 3. Maintained minor and patch dependency bumps

- [ ] 3.1 Bump `feedparser` to `6.0.14`, `paho-mqtt` to `~=2.2.0`, `playwright` to `1.66.1`, and
  `slskd_api` to `0.2.4` in `pyproject.toml`
- [ ] 3.2 Run `make test` and `make typecheck`; make only the compatibility edits needed in `informa/`
  if a bumped package changed an API, and if a bump requires a behaviour migration beyond that, keep its
  previous pin and record the deferral in the group commit message
- [ ] 3.3 Run `{gate}` including `make typecheck` and commit this group

## 4. Maintained major dependency bumps

- [ ] 4.1 Attempt `rich` `~=15.0` in `pyproject.toml`; run `make test` and `make typecheck`, update
  `informa/lib/pretty.py` only for required API compatibility, and keep the bump only if tests and
  typecheck pass; otherwise restore `rich~=14.0` and record the deferral
- [ ] 4.2 Attempt `paramiko` `~=5.1`; run `make test` and `make typecheck`, update
  `informa/plugins/megadl.py` only for required API compatibility, and keep the bump only if tests and
  typecheck pass; otherwise restore `paramiko~=3.4.0` and record the deferral
- [ ] 4.3 Attempt `uvicorn` `0.58.0`; run `make test` and `make typecheck`, update `informa/main.py`
  only for required API compatibility, and keep the bump only if tests and typecheck pass; otherwise
  restore `uvicorn==0.35.0` and record the deferral
- [ ] 4.4 Attempt `polars` `~=2.2`; run `make test` and `make typecheck`, update
  `informa/plugins/slsk.py` only for required API compatibility, and keep the bump only if tests and
  typecheck pass; otherwise restore `polars~=1.30.0` and record the deferral
- [ ] 4.5 Attempt `pyarrow` `~=27.0`; run `make test` and `make typecheck`, and keep the bump only if
  tests and typecheck pass; otherwise restore `pyarrow~=23.0` and record the deferral
- [ ] 4.6 Run `{gate}` including `make typecheck`, name any deferred packages and their retained pins in
  the commit message, and commit this group

## 5. Debian Python 3.13 runtime with Chromium and decision records

- [ ] 5.1 Update `Dockerfile`: use `FROM python:3.13-slim-bookworm` for both builder and runtime,
  remove `ARG PLAYWRIGHT_VERSION` and the `mcr.microsoft.com/playwright/python` runtime image, keep the
  builder wheel build and runtime `--no-index --no-deps` install, set
  `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`, and run `playwright install --with-deps chromium` after
  the runtime wheels are installed while retaining the existing `curl`, `gnupg` and `xvfb` utilities
- [ ] 5.2 Remove the obsolete `PLAYWRIGHT_VERSION` build arg from `docker-compose.yml` while
  preserving the unrelated pre-existing uncommitted edits in that file, and stage only the build-arg
  hunk for this group's commit
- [ ] 5.3 Write `docs/decisions/0017-python-313-production-runtime.md` with status `Proposed` and
  Status, Context, Decision and Consequences sections, recording the Python 3.13-only target, shared
  `python:3.13-slim-bookworm` builder/runtime, Chromium-only Playwright installation, rejected official
  Playwright image and browser alternatives, and consequences; add its row to
  `docs/decisions/README.md`
- [ ] 5.4 Amend `docs/decisions/0012-vendored-libraries-and-distribution.md`: add an amendment block
  under Status naming `0017` and the builder/runtime base change, and verify its
  `docs/decisions/README.md` row remains `Accepted (amended)`
- [ ] 5.5 Build with `make build` and smoke-test the image: `python --version` reports Python 3.13,
  `import playwright` succeeds, headless Chromium launches and screenshots a `data:` URL, and the
  server starts with `/health` returning `{"status": "healthy"}`; confirm `kindle_gcal` remains
  disabled
- [ ] 5.6 Set record `0017` status to `Accepted` and update its row in `docs/decisions/README.md`
- [ ] 5.7 Run `{gate}` including `make typecheck` and commit this group, staging only the
  `docker-compose.yml` hunk from 5.2
