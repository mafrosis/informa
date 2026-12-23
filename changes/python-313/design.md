# python-313 — design

## Context

The hatch `test` environment and `default` environment already run Python 3.13, and the current
suite passes there (259 tests, typecheck and ruff clean). Production does not: `Dockerfile` builds
wheels in `python:3.12-slim` and runs them in `mcr.microsoft.com/playwright/python:v1.55.0-noble`,
whose Ubuntu noble base provides Python 3.12.3. The two stages must move together because the
runtime installs `/dist` wheels offline with `--no-index --no-deps`, so a builder moved to 3.13
against a 3.12 runtime would hand cp313 wheels to Python 3.12.

On Python 3.13 the suite passes but reports 379 warnings: roughly 377 pydantic `DeprecationWarning`s
from old `typing` call signatures, one `arrow` `datetime.utcnow()` deprecation, and two pre-existing
test-mock `RuntimeWarning`s about an unawaited `start` coroutine. `pydantic==1.10.16` predates
Python 3.13 support; `pydantic==1.10.24` and `arrow==1.4.0` both list Python 3.13 and remove those
warnings in a trial run. `legacy-cgi` is already installed conditionally for Python 3.13 because
`feedparser` imports `cgi`, which 3.13 removed.

Project metadata still advertises `requires-python = ">=3.11"`, only the Python 3.12 classifier,
and Python 3.11 in `README.md`/`AGENTS.md`. `docs/decisions/0012-vendored-libraries-and-distribution.md`
records the builder as `python:3.12-slim` and a Playwright-based runtime base image.

## Goals / Non-Goals

**Goals**

- Make Python 3.13 the production runtime and drop support for 3.12 and earlier in project metadata,
  documentation and the Docker image.
- Remove the Python 3.13 dependency deprecation warnings and move maintained dependencies forward in
  small, independently gated steps without letting a major migration block the runtime change.
- Provide a Debian Python 3.13 production image with Playwright Chromium available, keeping the
  two-stage wheel build and offline runtime install.
- Record the durable runtime and base-image decision and amend the accepted distribution record it
  contradicts.

**Non-Goals**

- Fixing or re-enabling `kindle_gcal`. It stays disabled and its existing tests stay as they are.
- Replacing Rocketry, `gcsa` or `eyeD3`, or moving them off their current pins.
- Migrating FastAPI, Starlette or Pydantic to Pydantic 2.
- Updating `gmsa` or `transto` submodules or moving pins they constrain (`pandas`, `click`,
  `google-api-python-client`).
- Adding CI test/typecheck jobs or automated container smoke tests.

## Decisions

1. **Python 3.13 is the only supported interpreter.** `pyproject.toml` sets
   `requires-python = ">=3.13"` and replaces the 3.12 classifier with `Programming Language ::
   Python :: 3.13`; `README.md` and `AGENTS.md` name Python 3.13+. `legacy-cgi` becomes an
   unconditional dependency because the platform marker is always true once 3.11/3.12 support is
   removed, and it is still needed for `feedparser` on every supported interpreter. Ruff infers
   its target version from `requires-python`; `--target-version py313` already passes, so no
   ruff configuration change is needed. *Alternative rejected*: leave `requires-python = ">=3.11"`
   while deploying 3.13 — the metadata would advertise untested versions the project no longer
   supports, and the user accepted dropping 3.12.

2. **Dependency updates are incremental and grouped by risk.** Keep the unmaintained or stable
   pins `rocketry==2.5.1`, `gcsa==2.3.0`, `eyeD3==0.9.8` and `dataclasses-json==0.6.7` unchanged;
   none blocks Python 3.13. Then:
   - `pydantic` `1.10.16` -> `1.10.24` and `arrow` `1.3.0` -> `1.4.0` remove the observed 3.13
     deprecation warnings; a trial run shows the suite passes under those versions.
   - `feedparser` `6.0.10` -> `6.0.14`, `paho-mqtt` `~=2.1.0` -> `~=2.2.0`, `playwright`
     `1.55.0` -> `1.66.1`, and `slskd_api` `0.1.5` -> `0.2.4` are the maintained minor/patch
     moves. `playwright` is bumped with the runtime image so the Python package and installed
     Chromium revision come from the same release.
   - `rich` `~=14.0` -> `~=15.0`, `paramiko` `~=3.4.0` -> `~=5.1`, `uvicorn` `0.35.0` ->
     `0.58.0`, `polars` `~=1.30.0` -> `~=2.2`, and `pyarrow` `~=23.0` -> `~=27.0` are the
     maintained major moves. Each is attempted separately with the gate; if it requires a
     migration beyond compatibility edits at its call sites (for example `informa/lib/pretty.py`,
     `informa/plugins/megadl.py`, `informa/main.py`, `informa/plugins/slsk.py`), that package is
     left at its previous pin and deferred rather than blocking the Python 3.13 runtime.
   *Alternative rejected*: leaving all pins untouched — it keeps known 3.13 warnings and leaves
   maintained packages behind. *Alternative rejected*: one all-at-once bump — failures cannot be
   attributed or reverted independently. *Alternative rejected*: moving unmaintained or
   submodule-constrained pins — that pulls in unrelated rewrites and upstream submodule work.

3. **FastAPI/Pydantic 2 migration is explicitly out of scope.** Keep `fastapi~=0.92.0` with
   transitive Starlette 0.25 and `pydantic==1.10.24`. Rocketry 2.5.1 imports Pydantic v1 APIs
   (`validator`, `root_validator`), while current FastAPI requires Pydantic >=2.9 and Starlette
   >=1.6. Upgrading that stack needs a Rocketry replacement or compatibility layer and belongs in
   its own change. *Alternative rejected*: bumping FastAPI and Pydantic 2 now — it does not unblock
   Python 3.13 and would break the pinned scheduler.

4. **Production runs on Debian `python:3.13-slim-bookworm`, not an official Playwright image.**
   Both Docker stages use the same base so the builder's cp313 wheels match the runtime ABI. The
   builder keeps its `pip wheel` resolution and the runtime keeps the offline `--no-index --no-deps`
   install from `/dist`. The runtime installs the `playwright` CLI from the installed wheel and runs
   `playwright install --with-deps chromium` after the wheel install, with
   `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright` making the browser location explicit. It retains the
   existing `curl`, `gnupg` and `xvfb` runtime utilities alongside the Chromium system dependencies.
   Only Chromium is installed because `kindle_gcal.capture` launches `p.chromium`, not Firefox or
   WebKit; `kindle_gcal` itself stays disabled and unfixed. The `PLAYWRIGHT_VERSION` build arg is
   removed from `Dockerfile` and `docker-compose.yml`; the `playwright` pin in `pyproject.toml`
   alone selects both the package and its matching browser build.

   The official Playwright images do not provide Python 3.13: `*-noble` (including v1.55.0 and
   v1.66.1) ships Ubuntu noble Python 3.12.3, and `*-resolute` ships Ubuntu 26.04 Python 3.14.3.
   *Alternative rejected*: staying on the Playwright noble image — production would remain Python
   3.12. *Alternative rejected*: the Playwright resolute image — it targets 3.14, not 3.13.
   *Alternative rejected*: installing all Playwright browsers — image bloat for no current caller.
   *Alternative rejected*: installing no browser binaries — `kindle_gcal` could not run when
   repaired. *Alternative rejected*: pinning a bare `python:3.13-slim` tag — the Debian release
   would drift between builds; `bookworm` is explicit.

5. **Record the runtime decision as ADR `0017` and amend ADR `0012`.** `0017` records the Python
   3.13-only target, the shared Debian `python:3.13-slim-bookworm` builder/runtime base, Chromium-only
   installation and the rejected Playwright-image/browser alternatives. It is created as `Proposed`
   and set `Accepted` once the image build and smoke check pass. Because it replaces the base-image
   statements in `0012` ("Docker's builder is `python:3.12-slim`" and the inherited Playwright
   runtime image), `0012` gains an amendment block under Status naming `0017` and what changes; its
   index row remains `Accepted (amended)`. The record and index row land in the same commit as the
   work they describe.

**Decision records accounted for.** `0001` and `0002` name none of the symbols this design names.
`0003`, `0004`, `0006`, `0007`, `0008`, `0009`, `0013`, `0014` and `0016` mention Rocketry,
FastAPI, uvicorn, `kindle_gcal`, Click or paho, all checked: their execution, route, plugin and
MQTT statements remain true because those pins and mechanisms are unchanged, or because a
maintained bump is kept only when the existing tests and typecheck pass. `0005` mentions
`dataclasses-json`, which stays pinned. `0010` and `0015` name none of the symbols named here and
their configuration/state decisions are unchanged. `0011` mentions `Dockerfile`,
`docker-compose.yml` and FastAPI; the single-container deployment, mounts, network binding and
trust boundary are untouched, so no amendment is owed. `0012` is the only contradicted record and
is amended by `0017`. No other durable decision requires a new record beyond `0017`.

**Invariants.** This change introduces or alters no universal invariant over the code set. The
project declares no invariants index, so no invariant rows were checked or added mechanically.

## Risks / Trade-offs

- [A maintained major bump breaks plugin behaviour in ways the suite misses] → attempt each package
  separately and keep it only when the full gate passes; revert and defer any migration beyond
  call-site compatibility edits.
- [The builder and runtime get different Python ABIs] → both stages use the same
  `python:3.13-slim-bookworm` base; the Docker build and runtime smoke test verify the cp313 wheel
  install.
- [Chromium and its system dependencies differ from the old Playwright base image] → use the
  installed Playwright package's `install --with-deps chromium` and smoke-test a headless Chromium
  launch and screenshot inside the built image; keep `kindle_gcal` disabled meanwhile.
- [Playwright's Debian dependency packages change or a pinned Debian release ages out] → the image
  build fails visibly on the pinned `bookworm` tag and the task requires updating this design and
  record `0017` if a different base is needed.
- [`docker-compose.yml` already has unrelated uncommitted local edits] → preserve them; stage and
  commit only the hunk that removes `PLAYWRIGHT_VERSION`.
- [A dependency bump changes user-visible behaviour outside the covered tests] → run the full
  `{gate}` including `make typecheck` after each group and keep compatibility changes to the
  smallest call-site edits.

## Migration Plan

1. Update metadata, docs and dependency pins in their gated groups; the local hatch environment
   already runs Python 3.13.
2. Rebuild the production image with `make build`, confirm Python 3.13 and Chromium smoke checks,
   then recreate the container from the new image. `kindle_gcal` remains disabled.
3. Roll back by restoring the previous image and `pyproject.toml`; state and configuration formats
   are unchanged, so no data migration is needed.
4. Reinstall a host `uv tool` CLI snapshot separately if the host CLI needs the new dependency pins.

## Open Questions

None.
