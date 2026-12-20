# gaw-setup — tasks

## 1. Track the bundle

- [x] 1.1 Commit the `.opencode/` bundle verbatim as installed from github.com/mafrosis/gaw (tree confirmed free of secrets and generated files at review; `workflow/PROJECT.md` is already tracked, so staging `.opencode` picks up the remainder)

## 2. Wire the tooling

- [x] 2.1 Add a `check` Makefile target running `ruff check informa`, the `{lint}` entry point
- [x] 2.2 Add a `wf-test` Makefile target running `cd .opencode && bun test tests/`
- [x] 2.3 Point `{lint}` in `.opencode/workflow/PROJECT.md` at `make check` (direct workflow edit — its own `docs(wf):` commit, separate from this group's tooling commit; bundle tests green first)

## 3. Document and record

- [x] 3.1 Add to `README.md`: development prerequisites (uv + hatch for `{test}`, bun for the workflow) and a "Change workflow (GAW)" section
- [x] 3.2 Create `{decisions-dir}` (`docs/decisions/`) from the bundle's templates and write record `0001` — "Adopt GAW as the change workflow" — with its row in `{decisions-index}` (`docs/decisions/README.md`)

### Deviations from the plan

- Design decision 4 said `{format}` runs path-scoped as "a no-op for its non-Python files". Measured at apply: `hatch fmt --preview Makefile` errors out (55 invalid-syntax) because hatch runs ruff's Python parser over whatever path it is given — on non-Python paths it is not a no-op, it cannot run at all. `{format}` is therefore **skipped** for this change's non-Python surfaces (Makefile, README.md, docs/decisions/), reported here rather than silently passed over. `hatch fmt` is also deprecated upstream; a later change may want to move the formatter entry point to `hatch check fmt`.
- Task 3.2 said "write record `0001` — Adopt GAW as the change workflow". The bundle's own bootstrap reserves `0001` for the "Record architecture decisions" meta-record (`0001-template.md` is that record, copied verbatim with its date filled), so the adoption record is `0002-adopt-gaw-change-workflow.md`. Substance unchanged; both rows are in the index.
