# python-313 — design

## Context

The hatch `test` environment and `default` environment already run Python 3.13, and the current
suite passes there (259 tests, typecheck and ruff clean). Production does not: `Dockerfile` builds
wheels in `python:3.12-slim` and runs them in `mcr.microsoft.com/playwright/python:v1.55.0-noble`,
whose Ubuntu noble base provides Python 3.12. The two stages must move together because the
runtime installs `/dist` wheels offline with `--no-index --no-deps`, so a builder moved to 3.13
against a 3.12 runtime would hand cp313 wheels to Python 3.12.

On Python 3.13 the suite passes 259 tests but reports 379 warnings: 377 pydantic
`DeprecationWarning`s from old `typing` call signatures, one `arrow` `datetime.utcnow()`
deprecation, and one pre-existing test-mock `RuntimeWarning` about an unawaited `start` coroutine.
`pydantic==1.10.16` predates Python 3.13 support; `pydantic==1.10.24` and `arrow==1.4.0` remove
those dependency warnings in a trial run. `legacy-cgi` is currently installed conditionally for
Python 3.13 because `feedparser==6.0.10` imports `cgi`, which 3.13 removed. An isolated import and
parse check shows `feedparser==6.0.14` no longer imports `cgi` and needs no `legacy-cgi` shim.
`pyarrow` is declared directly but has no import in `informa/`, `test/`, `gmsa/` or `transto/`; an
isolated Polars 2.2 IPC round trip passes without `pyarrow` installed, so retaining and bumping that
direct dependency would add no verified capability.

Project metadata still advertises `requires-python = ">=3.11"`, only the Python 3.12 classifier,
and Python 3.11 in `README.md`/`AGENTS.md`. `docs/decisions/0012-vendored-libraries-and-distribution.md`
records the builder as `python:3.12-slim` and a Playwright-based runtime base image.

## Goals / Non-Goals

**Goals**

- Make Python 3.13 the production runtime and drop support for 3.12 and earlier in project metadata,
  documentation and the Docker image.
- Remove the Python 3.13 dependency deprecation warnings and move maintained dependencies forward in
  small, independently gated steps without letting a major migration block the runtime change. Test
  the real upgraded call surfaces that the existing suite mocks, and remove unused direct dependencies
  rather than bumping them without evidence.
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

1. **Python 3.13 is the minimum supported interpreter and the production version.**
   `pyproject.toml` sets `requires-python = ">=3.13"` and replaces the 3.12 classifier with
   `Programming Language :: Python :: 3.13`; `README.md` and `AGENTS.md` name Python 3.13+. This
   drops 3.11/3.12 without claiming that metadata excludes later interpreters. Ruff infers its
   target version from `requires-python`; `--target-version py313` already passes, so no ruff
   configuration change is needed. *Alternative rejected*: leave `requires-python = ">=3.11"`
   while deploying 3.13 — the metadata would advertise untested versions the project no longer
   supports, and the user accepted dropping 3.12.

2. **Dependency updates are incremental and grouped by risk.** Keep the unmaintained or stable
   pins `rocketry==2.5.1`, `gcsa==2.3.0`, `eyeD3==0.9.8` and `dataclasses-json==0.6.7` unchanged;
   none blocks Python 3.13. Then:
   - `pydantic` `1.10.16` -> `1.10.24` and `arrow` `1.3.0` -> `1.4.0` remove the observed 3.13
     deprecation warnings; a trial run shows the suite passes under those versions.
   - `feedparser` `6.0.10` -> `6.0.14`, `paho-mqtt` `~=2.1.0` -> `~=2.2.0`, `playwright`
     `1.55.0` -> `1.66.1`, and `slskd_api` `0.1.5` -> `0.2.4` are the maintained minor/patch
     moves. The Feedparser update also removes the now-unneeded `legacy-cgi` direct dependency.
     `playwright` is bumped with the runtime image so the Python package and installed Chromium
     revision come from the same release.
   - `rich` `~=14.0` -> `~=15.0`, `paramiko` `~=3.4.0` -> `~=5.1`, `uvicorn` `0.35.0` ->
     `0.58.0`, and `polars` `~=1.30.0` -> `~=2.2` are the maintained major moves. Each is attempted
     separately with the gate; if it requires a migration beyond compatibility edits at its call sites
     (for example `informa/lib/pretty.py`, `informa/plugins/megadl.py`, `informa/main.py`,
     `informa/plugins/slsk.py`), that package is left at its previous pin and deferred rather than
     blocking the Python 3.13 runtime. The unused direct `pyarrow` dependency is removed instead.
   Existing tests that replace an upgraded dependency wholesale with a mock cannot verify its API.
   Add focused coverage that parses real RSS with Feedparser, exercises real paho client/publish
   helpers with network I/O mocked, drives the real `slskd_api` client with HTTP transport mocked,
   renders through real Rich objects, exercises real Paramiko SSH setup with only network transport
   mocked, and covers the real Polars IPC and display-configuration paths. Uvicorn and Playwright are
   exercised by the real server and Chromium container smokes. A compatibility edit must also have a
   focused test that fails without it under the new dependency version; if a bump's call-site
   behaviour cannot be verified, restore its previous pin and defer it.
   The review's isolated Python 3.13 trial with all retained upgrade versions passed 259 tests with
   `DeprecationWarning` treated as an error and only the existing coroutine `RuntimeWarning`. The
   per-package typechecks, real-surface tests and container build/smoke checks remain required.
   *Alternative rejected*: leaving all pins untouched — it keeps known 3.13 warnings and leaves
   maintained packages behind. *Alternative rejected*: one all-at-once bump — failures cannot be
   attributed or reverted independently. *Alternative rejected*: moving unmaintained or
   submodule-constrained pins — that pulls in unrelated rewrites and upstream submodule work.
   *Alternative rejected*: bumping `pyarrow` — no caller or optional Polars IPC requirement uses it.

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
   v1.66.1) uses Ubuntu noble's Python 3.12 line, and `*-resolute` uses Ubuntu 26.04's Python 3.14
   line.
   *Alternative rejected*: staying on the Playwright noble image — production would remain Python
   3.12. *Alternative rejected*: the Playwright resolute image — it targets 3.14, not 3.13.
   *Alternative rejected*: installing all Playwright browsers — image bloat for no current caller.
   *Alternative rejected*: installing no browser binaries — `kindle_gcal` could not run when
   repaired. *Alternative rejected*: pinning a bare `python:3.13-slim` tag — the Debian release
   would drift between builds; `bookworm` is explicit.

5. **Record the runtime decision as ADR `0017` and amend ADR `0012`.** `0017` records the Python
   3.13 minimum target, the shared Debian `python:3.13-slim-bookworm` builder/runtime base,
   Chromium-only installation and the rejected Playwright-image/browser alternatives. It declares
   that it amends `0012`, is created as `Proposed`, and is set `Accepted` once the image build,
   smoke checks and disabled-state migration check pass. Because it replaces the base-image
   statements in `0012` ("Docker's builder is `python:3.12-slim`" and the inherited Playwright
   runtime image), `0012` gains an amendment block
   under Status naming `0017` and what changes; its index row remains `Accepted (amended)`. The
   record and index row land in the same commit as the work they describe.

6. **Preserve the app-disabled list across the production container replacement.**
   `_get_app_config_path` stores `AppConfig.disabled_plugins` under the container's XDG config home,
   which Compose does not mount; `informa.main.start` enables every loaded plugin absent from that set.
   Export the existing config before recreation, create the replacement without starting it, restore
   the config at the same path, and only then start it and verify `kindle_gcal` is disabled. This
   preserves the current storage model rather than adding an XDG volume or changing Compose.
   *Alternative rejected*: disabling `kindle_gcal` after a normal recreate — it starts enabled first.
   *Alternative rejected*: moving XDG config onto `/state` — that is a separate persistence change
   and is not needed for this one-time migration.

**Decision records accounted for.** `0001` and `0002` name none of the symbols this design names.
`0003`, `0004`, `0006`, `0007`, `0008`, `0009`, `0013`, `0014` and `0016` mention Rocketry,
FastAPI, uvicorn, `kindle_gcal`, Click or paho, all checked: their execution, route, plugin and
MQTT statements remain true because those pins and mechanisms are unchanged, or because a
maintained bump is kept only when its real-surface tests and full gate pass. `0005` mentions
`dataclasses-json`, which stays pinned. `0010` and `0015` both mention `slsk`; their environment
configuration, state ownership and corruption-recovery decisions are unchanged by the `slskd_api`
and Polars bumps, so neither is amended. `0011` mentions `Dockerfile`, `docker-compose.yml`,
`_get_app_config_path` and FastAPI; the single-container deployment, mounts, network binding and
trust boundary are untouched. The migration copies the disabled-list file into the replacement but
does not change its unmounted storage model, so no amendment is owed. `0012` is the only contradicted
record and is amended by `0017`. No other
durable decision requires a new record beyond `0017`.

**Invariants.** This change introduces or alters no universal invariant over the code set. The
project declares no invariants index, so no invariant rows were checked or added mechanically.

## Risks / Trade-offs

- [A maintained bump breaks behaviour that mocked tests miss] → attempt each package separately,
  exercise its real call surface in focused tests or the container smoke, and keep it only with that
  evidence and the full gate; revert and defer any unverified or broader migration.
- [The builder and runtime get different Python ABIs] → both stages use the same
  `python:3.13-slim-bookworm` base; the Docker build and runtime smoke test verify the cp313 wheel
  install.
- [Chromium and its system dependencies differ from the old Playwright base image] → use the
  installed Playwright package's `install --with-deps chromium` and smoke-test a headless Chromium
  launch and screenshot inside the built image; keep `kindle_gcal` disabled meanwhile.
- [Playwright's Debian dependency packages change or a pinned Debian release ages out] → the image
  build fails visibly on the pinned `bookworm` tag and the task requires updating this design and
  record `0017` if a different base is needed.
- [Container recreation loses the unmounted app-disabled list and enables `kindle_gcal`] → restore
  `AppConfig` into the replacement before it starts, then verify the admin plugin list.
- [`docker-compose.yml` already has unrelated uncommitted local edits] → preserve them; stage and
  commit only the hunk that removes `PLAYWRIGHT_VERSION`.

## Migration Plan

1. Update metadata, docs and dependency pins in their gated groups; the local hatch environment
   already runs Python 3.13.
2. Record the current image ID for rollback, rebuild the production image with `make build`, and
   confirm the Python, server and Chromium smoke checks. Export the old container's `AppConfig`,
   create the replacement without starting it, restore the config at `_get_app_config_path`, then
   start it and verify `kindle_gcal` remains disabled.
3. Roll back by restoring the previous image and `pyproject.toml`; state and configuration formats
   are unchanged, so no data migration is needed.
4. Reinstall a host `uv tool` CLI snapshot separately if the host CLI needs the new dependency pins.

## Open Questions

None.
