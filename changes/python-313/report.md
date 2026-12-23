# python-313 — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine · implement 0/24 · review — · archive —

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

## Latest stage: review-proposal

## Proposal Review Complete: python-313

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 7 (problem-fit, assumptions, tasks, decisions, grounding)
**Tasks:** +2 / -0 (24 total)
**Revisions:** proposal.md, design.md, tasks.md
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓

**Findings closed:**
- Aligned `requires-python = ">=3.13"`, documentation and ADR `0017` on a Python 3.13 minimum rather than an upper-bounded “only” claim.
- Corrected the Feedparser migration to remove `legacy-cgi`, and replaced the unverifiable PyArrow major bump with removal of an unused dependency.
- Replaced reliance on mocked dependency gates with focused real-surface tests and retained real Uvicorn/Chromium container smokes.
- Allowed compatibility edits at all affected `informa/` call sites and required a test that fails without each edit.
- Added preservation and verification of the unmounted app-disabled list so production recreation cannot silently enable `kindle_gcal`.
- Corrected decision accounting for `0010`, `0011`, `0012` and `0015`, including the `0017` amendment backlink.
- Re-derived the warning/test evidence and removed unneeded exact image-patch claims; an isolated trial of all retained upgrades passed 259 tests with dependency deprecations promoted to errors.

**Gate:** `make lint` ✓ · `make check` ✓ · `make test` ✓ (259 passed) · `make typecheck` ✓ (26 passed)

Ready for /wf-implement.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 5 groups, 22 tasks | (proposal commit) |
| 2026-12-23 | review-proposal | Refine; 7 findings closed, 5 groups, 24 tasks | (review-proposal commit) |
