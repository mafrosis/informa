# python-313

## Why

Development and tests already run Python 3.13, but production still runs Python 3.12: the Docker
builder is `python:3.12-slim` and the runtime is `mcr.microsoft.com/playwright/python:v1.55.0-noble`
(Ubuntu noble, Python 3.12.3). Production should move to Python 3.13 and 3.12 may be dropped.
Several pinned dependencies also emit Python 3.13 deprecation warnings, so the pins and runtime
need to move together.

## What Changes

- **BREAKING** Raise the project target to Python 3.13: `pyproject.toml` sets
  `requires-python = ">=3.13"` and the 3.13 classifier, and `README.md` and `AGENTS.md` name
  Python 3.13+. Python 3.11 and 3.12 are no longer supported. `legacy-cgi` loses its
  `python_version >= '3.13'` marker because every supported interpreter now needs it.
- Update dependencies in gated groups, keeping the unmaintained or stable pins
  `rocketry==2.5.1`, `gcsa==2.3.0`, `eyeD3==0.9.8` and `dataclasses-json==0.6.7` unchanged:
  - `pydantic` 1.10.16 -> 1.10.24 and `arrow` 1.3.0 -> 1.4.0, removing the dependency
    `DeprecationWarning`s observed on Python 3.13.
  - `feedparser` 6.0.10 -> 6.0.14, `paho-mqtt` `~=2.1.0` -> `~=2.2.0`, `playwright` 1.55.0 ->
    1.66.1, and `slskd_api` 0.1.5 -> 0.2.4.
  - Attempt `rich` `~=14.0` -> `~=15.0`, `paramiko` `~=3.4.0` -> `~=5.1`, `uvicorn` 0.35.0 ->
    0.58.0, `polars` `~=1.30.0` -> `~=2.2`, and `pyarrow` `~=23.0` -> `~=27.0` individually. A
    bump that requires a migration beyond its plugin or helper call sites is left at its previous
    pin and deferred instead of blocking the Python 3.13 runtime.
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
  `docs/decisions/0012-vendored-libraries-and-distribution.md`, and plugin or helper call sites
  only where a dependency bump requires a compatibility edit.
- Dependencies: moved as listed above; none added or removed. FastAPI stays on the existing
  `~=0.92.0` line with Starlette 0.25 and Pydantic 1.10.24: Rocketry 2.5.1 uses Pydantic v1 APIs
  and current FastAPI requires Pydantic >=2.9 and Starlette >=1.6. The submodule-constrained pins
  `pandas~=2.2.0`, `click==8.2.0`, and `google-api-python-client==2.185.0` stay unchanged because
  `transto` constrains them.
- Operational: the production image runs Python 3.13 and no longer inherits a Playwright base
  image; the image build installs its own Chromium. `kindle_gcal` remains disabled. Rollback is
  the previous image and the previous pins; persisted state and configuration formats are
  unchanged. A host `uv tool` CLI snapshot picks up the dependency changes only when reinstalled.
- Deliberately out of scope: fixing `kindle_gcal`; replacing Rocketry, `gcsa` or `eyeD3`; the
  FastAPI/Pydantic 2 migration; updating the `gmsa` or `transto` submodules; and adding CI
  test/typecheck jobs. Those belong in separate changes.
