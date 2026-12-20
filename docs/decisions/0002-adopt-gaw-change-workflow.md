# 2. Adopt GAW as the change workflow

Date: 2026-12-20

## Status

Accepted

## Context

Informa changes were previously driven ad hoc: no structured proposal → review → implement →
archive pipeline, no per-project configuration for the checks a change must pass, and no durable
record of why tooling choices were made. The GAW bundle (github.com/mafrosis/gaw) was installed
under `.opencode/` on 2026-12-20 and bootstrapped (`PROJECT.md`), and its own tests pass — but
without a record, the next contributor or the next assistant session has only the conversation to
consult and will re-litigate the adoption.

GAW's skills, commands and policy require a JS/TS runtime for their executable parts: opencode's
V2 binary embeds bun for its plugin host, but the counter (`changestat.ts`) and the bundle's test
suite are invoked through a shell and need a standalone `bun` on PATH.

## Decision

- GAW is this repository's change workflow. All non-trivial changes are proposed through the
  `wf-*` commands (proposal → proposal-review → implement → review → archive) and live in
  `changes/<name>/` until archived.
- The bundle is tracked verbatim in git, not as a submodule; updates arrive by re-copying from
  upstream as direct commits with the bundle's tests green.
- Bun is the runtime for workflow tooling — over nodejs+tsx (the bundle targets bun's runner and
  opencode's plugin host) and over a Go rewrite (forks upstream, needs a Go toolchain on every
  host). Bun is a documented development prerequisite, not a package dependency of informa.
- Harness note: opencode V2 registers the `todowrite` tool only behind
  `"experimental": { "todo": true }` (restored upstream in PR #56947; the later removal PR #63800
  was closed unmerged). The flag is enabled globally so GAW's tasks-mirror works; where a harness
  lacks the tool, `tasks.md` remains the sole authoritative record and the mirror is skipped
  explicitly.

## Consequences

- Every change runs the `{gate}` from `.opencode/workflow/PROJECT.md` before its commits:
  `make lint`, `make check`, `make test`, plus `make typecheck` for anything touching `informa/`.
- Meta-work (build tooling, workflow adoption) is capped at one change in flight, and its proposal
  opens with the cost it removes.
- A dev host without bun can run informa itself but not `make wf-test`; the target fails loudly
  rather than silently passing.
- The workflow's own files are edited directly (`docs(wf):` / `fix(wf):`), never proposed through
  the pipeline they define.
