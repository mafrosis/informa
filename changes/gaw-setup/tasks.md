# gaw-setup — tasks

## 1. Track the bundle

- [ ] 1.1 Commit the `.opencode/` bundle verbatim as installed from github.com/mafrosis/gaw (tree confirmed free of secrets and generated files at review; `workflow/PROJECT.md` is already tracked, so staging `.opencode` picks up the remainder)

## 2. Wire the tooling

- [ ] 2.1 Add a `check` Makefile target running `ruff check informa`, the `{lint}` entry point
- [ ] 2.2 Add a `wf-test` Makefile target running `cd .opencode && bun test tests/`
- [ ] 2.3 Point `{lint}` in `.opencode/workflow/PROJECT.md` at `make check` (direct workflow edit — its own `docs(wf):` commit, separate from this group's tooling commit; bundle tests green first)

## 3. Document and record

- [ ] 3.1 Add to `README.md`: development prerequisites (uv + hatch for `{test}`, bun for the workflow) and a "Change workflow (GAW)" section
- [ ] 3.2 Create `{decisions-dir}` (`docs/decisions/`) from the bundle's templates and write record `0001` — "Adopt GAW as the change workflow" — with its row in `{decisions-index}` (`docs/decisions/README.md`)
