# gaw-setup — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal — · implement 0/6 · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] Track the `.opencode/` bundle verbatim — over a submodule, because the bundle is designed to be a project's copy and a submodule adds clone friction including in the Docker build
- [propose] Bun is the workflow tooling runtime — over nodejs+tsx (bundle targets bun's runner) and a Go rewrite (forks upstream, needs a toolchain); folded into record `0001` (task 3.2)
- [propose] New `make check` target for `{lint}` — over folding ruff into `make lint`, which is this repo's formatter target and keeps that meaning

## Latest stage: propose

Meta-work change finishing GAW adoption: track the bundle, wire `make check` and `make wf-test`,
point `{lint}` at the target, document prerequisites in `README.md`, and write decision record
`0001` (creating `docs/decisions/`). No production code changes; CI coverage explicitly out of
scope (separate change if wanted). No existing decision records to account for; no universal
invariants introduced (`{invariants-index}` undeclared — rows not checked mechanically).

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 6 tasks | (this commit) |
