# gaw-setup

Meta-work: delivers no behaviour a user of the software can observe. One meta-work change is
allowed in flight — this is it, and the cost it removes is below.

## Why

The GAW change workflow was adopted on 2026-12-20 (bundle installed under `.opencode/` from
github.com/mafrosis/gaw, `PROJECT.md` bootstrapped, bundle tests green), but the adoption is
invisible to the repository: the bundle is untracked, so a `git clean` or a fresh clone loses the
project's entire workflow; `{lint}` points at a bare `ruff check` with no project entry point; the
reasoning that this repo now runs changes through GAW lives only in this conversation, so the next
change or the next contributor re-litigates it. The cost removed is lost work and repeated
decisions.

## What Changes

- Track the `.opencode/` bundle verbatim in git: skills, commands, agent, plugin, workflow, tests.
- Add two Makefile targets: `check` (`ruff check informa` — the `{lint}` entry point) and
  `wf-test` (`cd .opencode && bun test tests/` — the bundle's own tests).
- Point `{lint}` in `.opencode/workflow/PROJECT.md` at `make check` (direct workflow edit,
  `docs(wf):` commit).
- Document in `README.md`: development prerequisites (uv + hatch, bun) and a short
  "Change workflow (GAW)" section.
- Write decision record `0001` — "Adopt GAW as the change workflow" — in `{decisions-dir}`
  (`docs/decisions/`), creating that directory and its index from the bundle's templates on
  first use.

## Impact

- Affected: `Makefile`, `README.md`, `.opencode/**` (newly tracked, except `workflow/PROJECT.md`, already
  tracked since bootstrap), `docs/decisions/**` (new).
  No production code under `informa/` changes.
- Dependencies: none added to the package. Bun becomes a documented development prerequisite —
  it is already installed and already required to run the bundle's tests.
- Operational: no runtime effect; the Docker image and the scheduled tasks are untouched.
- Deliberately out of scope: CI running pytest, mypy or the bundle tests (`.github/workflows/build.yml`
  stays image-only) — a separate change when wanted; an invariants index (no `{invariants}` slot
  declared); converting `gmsa/` or `transto/` tooling.
