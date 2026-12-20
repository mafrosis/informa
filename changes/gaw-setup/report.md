# gaw-setup — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 0/6 · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] Track the `.opencode/` bundle verbatim — over a submodule, because the bundle is designed to be a project's copy and a submodule adds clone friction including in the Docker build
- [propose] Bun is the workflow tooling runtime — over nodejs+tsx (bundle targets bun's runner) and a Go rewrite (forks upstream, needs a toolchain); folded into record `0001` (task 3.2)
- [propose] New `make check` target for `{lint}` — over folding ruff into `make lint`, which is this repo's formatter target and keeps that meaning
- [review-proposal] `{format}` runs path-scoped during this change — over running `make lint` tree-wide at apply, because `hatch fmt` uses hatch's internal config (broader than the repo's `ruff.toml`), is red tree-wide on pre-existing findings, and rewrites files in place even in check modes, including the user's unrelated untracked work; the tree-wide redness is standing repo debt, out of this change's scope

## Latest stage: Proposal Review Complete: gaw-setup

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 4 (assumptions ×2, tasks ×1, grounding ×1)
**Tasks:** +0 / −0
**Revisions:** proposal.md (impact wording: `PROJECT.md` already tracked), design.md (volatile
test count unpinned; decision 4: path-scoped `{format}`), tasks.md (1.1 verified-clean note;
2.3 separate `docs(wf):` commit within its group)
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (0/6)

Verified by measurement: `ruff check informa` clean; bundle tests green (189 pass / 0 fail);
bundle tree free of secrets and generated files; counter reads 0/6. The tree-wide `{format}`
gate (`make lint`) was measured red on pre-existing findings — see decision 4 for how apply
runs it; fixing that debt is a separate change if wanted.

Ready for /wf-implement.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 6 tasks | 90512e1 |
| 2026-12-20 | review-proposal | Refine — 4 findings closed in artifacts | (this commit) |
