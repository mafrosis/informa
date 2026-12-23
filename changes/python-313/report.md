# python-313 — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

Nothing — the flow is running or done.

## Decisions and trade-offs

- [propose] Target Python 3.13 only in metadata, documentation and production — over keeping `>=3.11` metadata, because Python 3.12 support is dropped and production must run 3.13
- [propose] Update dependencies incrementally in gated groups and keep the unmaintained or stable pins (`rocketry`, `gcsa`, `eyeD3`, `dataclasses-json`) — over leaving all pins or one all-at-once bump, because warnings and upgrades are isolated while no unrelated migration blocks the runtime change
- [propose] Keep FastAPI `~=0.92.0`/Starlette 0.25 with Pydantic `1.10.24` and defer the Pydantic 2 migration — over upgrading FastAPI/Pydantic now, because Rocketry 2.5.1 uses Pydantic v1 APIs and current FastAPI requires Pydantic >=2.9
- [propose] Base production on Debian `python:3.13-slim-bookworm` and install Chromium-only Playwright browsers — over official Playwright images or all/no browser sets, because `*-noble` ships Python 3.12 and `*-resolute` ships 3.14, and `kindle_gcal` uses only Chromium while remaining disabled and unfixed (record: 0017)
- [propose] Record the runtime decision as `0017` and amend `0012` for the builder/runtime base change — because `0012`'s builder and Playwright-runtime statements become false; no other record is contradicted

## Latest stage: propose

Proposed `python-313`: move project metadata and the production Docker image to Python 3.13 on Debian with Chromium installed via `playwright install --with-deps chromium`, bump pinned dependencies incrementally (pydantic 1.10.24, arrow 1.4.0, scheduled minor/patch and attempted major updates), leave `kindle_gcal` disabled and unfixed, and record the runtime decision as ADR `0017` while amending `0012`. Five task groups, 22 tasks.

Deliberately out of scope: fixing `kindle_gcal`; replacing Rocketry, `gcsa` or `eyeD3`; the FastAPI/Pydantic 2 migration; updating the `gmsa` or `transto` submodules; and adding CI test/typecheck jobs.

The project gate was not run for this proposal commit because it changes only Markdown artifacts under `changes/python-313/`; no production code, tests, dependencies, or pre-existing local edits were changed.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 5 groups, 22 tasks | (proposal commit) |
