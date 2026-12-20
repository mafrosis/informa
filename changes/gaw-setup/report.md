# gaw-setup — report

**Last stage:** review · **Next:** archive · **State:** running
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 6/6 ✓ · review Approved ✓ · archive —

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

## Latest stage: review

## Review 1 Complete: gaw-setup

**Scope:** targeted — `make wf-test` + `make check`, per implement's recommendation
**Verdict:** Approved
**Findings:** 0
**Fixed in this commit:** 0 (route A)
**Tasks written:** 0 (route B)
**Awaiting your decision:** 0 (route C)
**Review-derived:** 0 of 0
**Deferred:** 0
**Grounding:** `make wf-test` 189 pass / 0 fail; `make check` all checks passed; counter `-verify` exit 0 at 6/6; `{test}` not rerun (no Python surface; green at apply); `{format}` skipped per recorded deviation

Next: archive.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 6 tasks | 90512e1 |
| 2026-12-20 | review-proposal | Refine — 4 findings closed in artifacts | 95b92be |
| 2026-12-20 | implement | 6/6; bundle tracked, tooling wired, docs + records written | 8892eda, 0f2a49a, 914eaeb, 431b0e0 |
| 2026-12-20 | review | Approved — targeted checks green, no findings | (this commit) |
