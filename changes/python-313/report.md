# python-313 — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal ✓ · implement 24/24 ✓ · review — · archive —

All five task groups implemented and committed. Production now runs `ghcr.io/mafrosis/informa:dev`
on Python 3.13.18 with Chromium installed in-image; `kindle_gcal` is Disabled and its disabled-list
config survives recreation.

## Waiting on you

Nothing — the flow is running or done.

## Decisions and trade-offs

- ~~[propose] Target Python 3.13 only in metadata, documentation and production — over keeping `>=3.11` metadata, because Python 3.12 support is dropped and production must run 3.13~~
- [propose] Update dependencies incrementally in gated groups and keep the unmaintained or stable pins (`rocketry`, `gcsa`, `eyeD3`, `dataclasses-json`) — over leaving all pins or one all-at-once bump, because warnings and upgrades are isolated while no unrelated migration blocks the runtime change
- [propose] Keep FastAPI `~=0.92.0`/Starlette 0.25 with Pydantic `1.10.24` and defer the Pydantic 2 migration — over upgrading FastAPI/Pydantic now, because Rocketry 2.5.1 uses Pydantic v1 APIs and current FastAPI requires Pydantic >=2.9
- [propose] Base production on Debian `python:3.13-slim-bookworm` and install Chromium-only Playwright browsers — over official Playwright images or all/no browser sets, because `*-noble` ships Python 3.12 and `*-resolute` ships 3.14, and `kindle_gcal` uses only Chromium while remaining disabled and unfixed (record: 0017)
- [propose] Record the runtime decision as `0017` and amend `0012` for the builder/runtime base change — because `0012`'s builder and Playwright-runtime statements become false; no other record is contradicted
- [review-proposal] Set Python 3.13 as the minimum supported interpreter and the production version — over describing `>=3.13` as Python 3.13-only, because the metadata drops 3.11/3.12 without excluding later interpreters
- [review-proposal] Remove `legacy-cgi` with Feedparser 6.0.14 and remove the unused direct `pyarrow` dependency — over making the shim permanent and bumping PyArrow, because isolated Python 3.13 checks prove Feedparser needs no `cgi` shim and Polars IPC needs no PyArrow
- [review-proposal] Require focused real-dependency tests plus the full gate and container smokes — over accepting wholesale-mocked tests as upgrade evidence, because those tests cannot detect API drift in Feedparser, paho, `slskd_api`, Rich, Paramiko or Uvicorn
- [review-proposal] Preserve `AppConfig.disabled_plugins` in the replacement container before it starts — over disabling `kindle_gcal` after startup or moving XDG config onto `/state`, because a normal recreate would otherwise enable it and the storage-model change is separate scope
- [review-proposal] Declare that `0017` amends `0012` and explicitly account for `0010`/`0015` — over leaving those relationships implicit, because both records name `slsk` and the ADR backlink/index must remain coherent
- [implement] Every attempted major bump was kept (rich 15.0.0, paramiko 5.1.0, uvicorn 0.58.0, polars 2.2.0) — over deferring any of them, because each passed the full gate with new real-surface tests at its own call sites; no compatibility edits to `informa/` were needed
- [implement] Bake the migrated `AppConfig` into the image via a committed helper container and recreate through compose — over `docker cp` into the created container, because the target directory does not exist in the image and `docker cp` cannot create intermediate parents; the file is verifiably present before `informa start` enables plugins
- [implement] Record the production rollback point as image `ad67c56e8a59` (sha256:ad67c56e…19ccd8, Python 3.12.3; running container at migration time `b5aff8f53f3f`) — rollback by re-tagging that image and `docker compose up -d`; state and configuration formats are unchanged

## Latest stage: implement

## Implementation Complete

**Change:** python-313
**Progress:** 24/24 tasks complete ✓

### Completed This Session
- [x] Group 1: Python 3.13 metadata (`requires-python = ">=3.13"`, 3.13 classifier) and docs (`README.md`, `AGENTS.md`)
- [x] Group 2: pydantic 1.10.24 + arrow 1.4.0; suite green with `DeprecationWarning` as error (379 → 2 warnings, the two pre-existing mock `RuntimeWarning`s)
- [x] Group 3: feedparser 6.0.14, paho-mqtt 2.2.0, playwright 1.66.1, slskd_api 0.2.4; `legacy-cgi` removed; real-surface tests added (`test/test_dependency_surfaces.py`)
- [x] Group 4: rich 15.0.0, paramiko 5.1.0, uvicorn 0.58.0, polars 2.2.0 all kept with real-surface evidence; `pyarrow` removed; no `informa/` compatibility edits needed; no deferrals
- [x] Group 5: Dockerfile on `python:3.13-slim-bookworm` both stages with `playwright install --with-deps chromium` (+ `libatomic1`); compose build arg removed; ADR `0017` written and set Accepted, `0012` amended; image built and smoke-tested; production container migrated with `AppConfig` preserved

### Recommended Test Plan
See `test_plan.md` (staged with the final commit). Key commands: `make test` (275 passed),
`make typecheck`, `hatch run test:pytest -W error::DeprecationWarning test`, the
real-dependency surface tests, and the container smokes documented there.

### Review Recommendation

**Review, scoped to `test/test_dependency_surfaces.py` and the Dockerfile**

Conditions unmet: 1 of 4 — the new mechanism test (the fake MQTT broker and the paramiko SSH
server are small concurrent-socket mechanisms with interleaving-sensitive behaviour; the paho
tests needed a race fix during this session) and the production diff (Dockerfile + dependency
set) are not otherwise provable by the author alone. The paho test race was found and fixed
here, which is itself evidence a second reading pays.

- Deviations recorded in `tasks.md`: `libatomic1` added to the runtime image (Playwright's node
  driver needs it; `--with-deps` does not install it first), and `kindle_gcal` disabled
  persistently before migration (production actually had it enabled and no `AppConfig` file).
- Behaviours promised by the proposal are pinned by named tests (275 total); the container
  smokes were run manually, not automated.
- Provenance: this session implemented the proposal's *What Changes* — a round reviews
  proposed work, which argues against skipping.

| Signal | This session |
|---|---|
| Production lines changed | ~120 across pyproject.toml, Dockerfile, docs; tests +~500 |
| New mechanism, interface or module boundary | none in `informa/`; test-side fake MQTT broker + paramiko SSH server |
| Guards added, and mutation-proven red | 0 guards (compatibility edits: none); real-surface tests, not guards |
| Behaviours promised, and pinned by a named test | all dependency surfaces and smokes named; container smokes manual |
| Provenance of this session's work | proposal's What Changes |
| Artifact volume | ~600 lines across the change's artifacts |

**What would change this:** a finding that the fake broker/SSH-server tests are flaky under
parallel execution, or that the Dockerfile's Chromium install misses a system dependency that
only shows at runtime.

All tasks complete. Next: review — scoped to `test/test_dependency_surfaces.py` and the Dockerfile.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 5 groups, 22 tasks | (proposal commit) |
| 2026-12-23 | review-proposal | Refine; 7 findings closed, 5 groups, 24 tasks | 1bd83e3 |
| 2026-12-23 | implement | 24/24 tasks; 5 groups committed; gate green | 333ffbe, 99df6ef, fdcb737, fa92f84, (group 5) |
