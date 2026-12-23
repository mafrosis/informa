# python-313

## Why

Development and tests already run Python 3.13, but production still runs Python 3.12: the Docker
builder is `python:3.12-slim` and the runtime is `mcr.microsoft.com/playwright/python:v1.55.0-noble`
(Ubuntu noble, Python 3.12). Production should move to Python 3.13 and 3.12 may be dropped.
Several pinned dependencies also emit Python 3.13 deprecation warnings, so the pins and runtime
need to move together.

## What Changes

- **BREAKING** Raise the minimum project target to Python 3.13: `pyproject.toml` sets
  `requires-python = ">=3.13"` and the 3.13 classifier, and `README.md` and `AGENTS.md` name
  Python 3.13+. Python 3.11 and 3.12 are no longer supported; production standardizes on 3.13.
- Update dependencies in gated groups, keeping the unmaintained or stable pins
  `rocketry==2.5.1`, `gcsa==2.3.0`, `eyeD3==0.9.8` and `dataclasses-json==0.6.7` unchanged:
  - `pydantic` 1.10.16 -> 1.10.24 and `arrow` 1.3.0 -> 1.4.0, removing the dependency
    `DeprecationWarning`s observed on Python 3.13.
  - `feedparser` 6.0.10 -> 6.0.14, `paho-mqtt` `~=2.1.0` -> `~=2.2.0`, `playwright` 1.55.0 ->
    1.66.1, and `slskd_api` 0.1.5 -> 0.2.4. Remove `legacy-cgi` with the Feedparser bump: 6.0.10
    needs it on Python 3.13, while 6.0.14 imports and parses without the removed `cgi` module.
  - Attempt `rich` `~=14.0` -> `~=15.0`, `paramiko` `~=3.4.0` -> `~=5.1`, `uvicorn` 0.35.0 ->
    0.58.0, and `polars` `~=1.30.0` -> `~=2.2` individually. A bump that requires a migration beyond
    its plugin or helper call sites is left at its previous pin and deferred instead of blocking the
    Python 3.13 runtime. Remove the unused direct `pyarrow` dependency instead of performing a
    cosmetic major bump; Polars IPC is verified without it.
  - Add focused tests that exercise the real Feedparser, paho-mqtt, `slskd_api`, Rich, Paramiko and
    Polars call surfaces rather than replacing those dependencies wholesale with mocks. Uvicorn and
    Playwright are exercised by the container server and Chromium smoke checks.
- **BREAKING** Replace the production Docker base with Debian `python:3.13-slim-bookworm` in both
  stages. Remove the `mcr.microsoft.com/playwright/python` runtime image and its
  `PLAYWRIGHT_VERSION` build arg; install Playwright Chromium and its system dependencies in the
  runtime stage with `playwright install --with-deps chromium`. Keep the two-stage wheel build and
  offline runtime wheel install. Remove the obsolete build arg from `docker-compose.yml`.
- Leave `kindle_gcal` unfixed and disabled; Chromium is installed so its Playwright screenshot
  path remains viable.
- Record the Python 3.13 Debian runtime decision as `0017` and amend
  `0012-vendored-libraries-and-distribution` for the builder and runtime base change.

## Impact

- Affected: `pyproject.toml`, `Dockerfile`, `docker-compose.yml`, `README.md`, `AGENTS.md`,
  `docs/decisions/0017-python-313-production-runtime.md`, `docs/decisions/README.md`,
  `docs/decisions/0012-vendored-libraries-and-distribution.md`, focused dependency tests under
  `test/`, and plugin or helper call sites only where a dependency bump requires a compatibility
  edit.
- Dependencies: moved as listed above; `legacy-cgi` and the unused direct `pyarrow` dependency are
  removed, and no direct dependencies are added. Transitive requirements are refreshed by dependency
  resolution and included in the builder's wheels for the offline runtime install. FastAPI stays on
  the existing `~=0.92.0` line with Starlette 0.25 and Pydantic 1.10.24:
  Rocketry 2.5.1 uses Pydantic v1 APIs and current FastAPI requires Pydantic >=2.9 and Starlette
  >=1.6. The submodule-constrained pins `pandas~=2.2.0`, `click==8.2.0`, and
  `google-api-python-client==2.185.0` stay unchanged because `transto` constrains them.
- Operational: the production image runs Python 3.13 and no longer inherits a Playwright base
  image; the image build installs its own Chromium. Because the app-disabled list is inside the
  container rather than on a mounted volume, production recreation preserves that file before the
  replacement starts so `kindle_gcal` remains disabled. Rollback is the previous image and previous
  pins; persisted state and configuration formats are unchanged. A host `uv tool` CLI snapshot picks
  up the dependency changes only when reinstalled.
- Deliberately out of scope: fixing `kindle_gcal`; replacing Rocketry, `gcsa` or `eyeD3`; the
  FastAPI/Pydantic 2 migration; updating the `gmsa` or `transto` submodules; and adding CI
  test/typecheck jobs. Those belong in separate changes.
