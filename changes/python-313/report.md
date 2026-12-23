# python-313 — report

**Last stage:** review · **Next:** archive · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal ✓ · implement 24/24 ✓ · review 1: Approved with fixes applied ✓ · archive —

Review 1 closed one test-only DNS-isolation finding in place. The full gate and container build/smokes
are green; no implementation tasks or review decisions remain. Production runs Python 3.13.18 with
Chromium installed in-image, and `kindle_gcal` remains Disabled.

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

## Latest stage: review

## Review 1 Complete: python-313

**Verdict:** Approved with fixes applied
**Findings:** 1 (Proposal: 0, Quality: 0, Security: 0, Tests: 1)
**Fixed in this commit:** 1 (route A — test-only DNS isolation, mutation-proven, gate green)
**Tasks written:** 0 (route B — none)
**Awaiting your decision:** 0 (route C — none)
**Review-derived:** 0 of 1 (against work no proposal asked for; user-observable: 0)
**Deferred:** 0 (structural cleanups; neither fixed nor tasked)
**Grounding:** gate green (275 tests, 26 mypy checks); coverage gaps unavailable and not declared for either scoped module; 0 added application guards, 1 pre-existing guard mutation-proven
**Written:** review.md (Review 1) — 32 lines against design.md's 194

Next: archive.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 5 groups, 22 tasks | (proposal commit) |
| 2026-12-23 | review-proposal | Refine; 7 findings closed, 5 groups, 24 tasks | 1bd83e3 |
| 2026-12-23 | implement | 24/24 tasks; 5 groups committed; gate green | 333ffbe, 99df6ef, fdcb737, fa92f84, (group 5) |
| 2026-12-23 | review | Review 1: Approved with fixes applied; 1 test-only finding closed; gate green | (this commit) |
