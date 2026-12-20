# gaw-setup — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 6/6 ✓ · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] Track the `.opencode/` bundle verbatim — over a submodule, because the bundle is designed to be a project's copy and a submodule adds clone friction including in the Docker build
- [propose] Bun is the workflow tooling runtime — over nodejs+tsx (bundle targets bun's runner) and a Go rewrite (forks upstream, needs a toolchain); recorded in `docs/decisions/0002-adopt-gaw-change-workflow.md`
- [propose] New `make check` target for `{lint}` — over folding ruff into `make lint`, which is this repo's formatter target and keeps that meaning
- [review-proposal] `{format}` runs path-scoped during this change; tree-wide lint debt is standing repo debt, out of scope
- [implement] `{format}` path-scoped on non-Python paths cannot run at all (hatch feeds every path to ruff's Python parser — 55 invalid-syntax on Makefile) — over treating it as a no-op; skipped and recorded as a deviation. `hatch fmt` is also deprecated upstream
- [implement] `make wf-test` prepends `~/.bun/bin` to PATH in the Makefile — over requiring users to export it, because make's `/bin/sh` does not read the user's shell rc
- [implement] Adoption record numbered `0002`, not `0001` as the task said — the bundle's bootstrap reserves `0001` for the "Record architecture decisions" meta-record; recorded as a deviation
- [orchestrator] `experimental.todo` enabled globally in `~/.config/opencode/opencode.json` — over leaving the todo mirror dead; upstream restored `todowrite` behind this flag in PR #56947 (removal PR #63800 was closed unmerged)

## Latest stage: implement

## Implementation Complete

**Change:** gaw-setup
**Progress:** 6/6 tasks complete ✓

### Completed This Session
- [x] 1.1 Bundle committed verbatim (`8892eda`), tree verified free of secrets and generated files
- [x] 2.1 `make check` target (`ruff check informa`) added
- [x] 2.2 `make wf-test` target (`cd .opencode && bun test tests/`) added, with PATH prepend for make's non-login shell
- [x] 2.3 `{lint}` pointed at `make check` — direct workflow commit `914eaeb`, bundle tests green first
- [x] 3.1 `README.md` development prerequisites + "Change workflow (GAW)" section
- [x] 3.2 `docs/decisions/` created from templates: `0001` (Nygard process), `0002` (adopt GAW), index rows in the same commit

### Recommended Test Plan
In `test_plan.md`: `{gate}` green at apply (`make check`, `make test` 115 passed; `{format}`
skipped on non-Python paths as a recorded deviation; `make typecheck` not owed), `make wf-test`
189 pass / 0 fail, counter `-verify` exits 0 at 6/6, plus two manual checks.

### Review Recommendation

**Skip the round — run `make wf-test` and `make check` instead** (`next-scope: targeted: make wf-test + make check`).

Conditions unmet: 0 of 4. No new mechanism, interface or module boundary was authored; no guards
were added; every promised behaviour is verified by running the project's own entry points (the
deliverable is targets, docs and records, each executed or read at apply); the production diff is
~20 lines across two files. No `informa/` code changed.

| Signal | This session |
|---|---|
| Production lines changed | 0 under `informa/`; ~20 in `Makefile` + `README.md` |
| New mechanism, interface or module boundary | none (two Makefile targets) |
| Guards added, and mutation-proven red | 0 of 0 |
| Behaviours promised, and pinned by a named test | n/a — no code behaviour promised; each target executed green |
| Provenance of this session's work | proposal's What Changes |
| Artifact volume | ~90 lines across the change's artifacts |

**What would change this:** a review finding that the ADR text or README misstates how the
workflow resolves here — a `docs` finding, one `RN.X` line.

All tasks complete. Next: review — targeted: `make wf-test` + `make check`.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 6 tasks | 90512e1 |
| 2026-12-20 | review-proposal | Refine — 4 findings closed in artifacts | 95b92be |
| 2026-12-20 | implement | 6/6; bundle tracked, tooling wired, docs + records written | 8892eda, 0f2a49a, 914eaeb, (group 3) |
