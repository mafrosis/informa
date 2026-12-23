# python-313 — review

## Review 1

**Verdict:** Approved with fixes applied
**Scope:** `test/test_dependency_surfaces.py` and `Dockerfile`; other implementation and documentation surfaces were out of scope except for proposal/decision grounding. Pre-existing `docker-compose.yml` edits and untracked `slsk_migrate.py` were not reviewed or changed.

### Grounding

- **Gate:** `make lint`, `make check`, `make test` (275 passed) and `make typecheck` (26 passed) passed. A planted F821 probe made `make check` fail and was removed.
- **Focused checks:** the 14 dependency-surface tests passed 10 consecutive runs and with `DeprecationWarning` as an error. `make build`, Python 3.13.18, Playwright import, Chromium screenshot and container `/health` smokes passed.
- **Proposal fidelity:** the scoped real-dependency tests, shared Python 3.13 Debian base, offline wheel install and Chromium installation are present; no unrequested scoped production behaviour was found.
- **Coverage:** `{coverage}` and `{coverage-gaps}` are not declared. They were unavailable and not run separately for `test/test_dependency_surfaces.py` or `Dockerfile`.
- **Guards:** the scoped change adds no application guards. Replacing the pre-existing `NoValidConnectionsError` handler with `socket.timeout` made R1.1 fail with the uncaught refused-connection exception; the handler was restored and the test passed.
- **Tree before triage:** `git status --short` showed only pre-existing `M docker-compose.yml` and `?? slsk_migrate.py`; all probes and mutations were restored.
- **Invariants:** `{invariants}` and `{invariants-index}` are not declared; no mechanical checks or rows were available.
- **Decisions:** relevant records `0003`–`0017` were checked in both directions. `0017` and the `0012` amendment match the Dockerfile; no scoped durable decision is unrecorded and no other accepted record is contradicted.
- **Prior findings:** none; this is Review 1.

### Testing coverage

- **R1.1 — Should fix · verification · test-only · Route A, fixed:** `test/test_dependency_surfaces.py:474` did not apply `resolve_jorg`. On a host where `jorg` does not resolve, `megadl.main` returns 0 through `socket.gaierror`, so the test passed without exercising its named `NoValidConnectionsError` path. Loopback DNS is now forced and the guard mutation is recorded on the test.

### Recommended fixes

1. Fixed: applied `resolve_jorg` to the refused-connection test and proved it red by replacing the `NoValidConnectionsError` handler with a non-matching exception.

**Findings against review-derived work:** 0 of 1.

### Deferred — follow-up change

None.
