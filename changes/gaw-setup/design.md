# gaw-setup — design

## Context

The bundle is installed and its tests run green (0 fail, re-verified at review — the case count is
upstream's and is not pinned here; `make wf-test` re-runs it), but the bundle is untracked. `PROJECT.md` is
bootstrapped and committed with `{lint}` = `ruff check informa`, `{test}` = `make test`, a
conditional `make typecheck` gate on `informa/`, and `{decisions-dir}` = `docs/decisions`. The
Makefile today has `lint` (the formatter), `typecheck`, `test`, `dist`, `build` — no ruff-check
target and no workflow-test target. `ruff check informa` passes clean as of today.

## Goals / Non-Goals

**Goals**: the adoption survives a fresh clone; every `{gate}` slot has a project-owned entry
point; the adoption decision is recorded where the next change will find it.

**Non-Goals**: CI coverage of tests or typecheck (separate change); an invariants index; any
change to how `informa` itself builds or runs.

## Decisions

1. **Track the bundle verbatim, not as a submodule.** A submodule would keep upstream updates one
   command away but adds clone friction and an init step for every consumer of this checkout,
   including the Docker build. The bundle is small, self-contained, and per its own design meant
   to be a project's copy. Bundle updates therefore arrive by re-copying from upstream —
   direct-commit class, tests green.
2. **Bun is the workflow tooling runtime.** The bundle's tests run under `bun test`, and the
   counter (`changestat.ts`) is invoked as `bun .opencode/workflow/changestat.ts`. Alternatives
   considered: nodejs + tsx/vitest (the bundle is written for bun's runner and opencode's
   plugin host; retooling the bundle defeats adopting it) and a Go rewrite (forks upstream and
   needs a Go toolchain; rejected). This decision is folded into record `0001` rather than
   standing alone — it is a consequence of adopting GAW.
3. **Lint gets its own `make check` target** rather than being folded into `make lint`, which is
   the formatter per this repo's convention (`hatch fmt --preview`). Keeping the two names
   distinct preserves the existing meaning of `make lint` and gives `{lint}` an entry point.
4. **`{format}` runs path-scoped during this change** (`hatch fmt --preview <paths>`), never
   tree-wide. Measured at review: the two lint configs are not interchangeable — `ruff check`
   reads the repo's `ruff.toml` (clean on `informa/`), while `hatch fmt` uses hatch's internal
   static-analysis config with a broader ruleset and is currently red tree-wide (pre-existing
   findings in tracked files as of 2026-12-20), and it fixes files in place even in some check
   modes. Run tree-wide it would rewrite the user's unrelated untracked work. This change's
   touched files are non-Python (Makefile, README, markdown), so the scoped check is a no-op.
   The tree-wide redness is standing repo debt, not this change's; fixing it is a separate
   change if wanted.

**Record obligations**: no decision records exist yet, so nothing is contradicted and no
amendments are owed. The change creates `{decisions-dir}` on first use (task 3.2) and writes
`0001` there — test 1 of the record tests applies: "this repo runs changes through GAW" constrains
every change nobody has proposed yet.

**Invariants**: the change introduces no universal invariant; `{invariants-index}` is not
declared, so no index rows were checked mechanically.

## Risks / Trade-offs

- [A dev host without bun cannot run `make wf-test`] → the README documents bun as a prerequisite
  and the target fails loudly rather than silently passing.
- [`make check` could gate commits on pre-existing violations] → verified clean before proposing;
  any future finding is fixed or suppressed inline with a reason, never by broadening `ruff.toml`.
- [The bundle adds files some contributors will never need] → it is small, path-scoped to
  `.opencode/`, and excluded from nothing the build reads.

## Migration Plan

Files only; no deployment order. Rollback is reverting the change's commits.

## Open Questions

None — the scope was confirmed with the user at proposal time.
