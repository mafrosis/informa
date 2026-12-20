# gaw-setup — test plan

Recommended verification, using the project's own entry points as declared in
`.opencode/workflow/PROJECT.md`:

1. **`{gate}`** — already run green at apply:
   - `make check` → `ruff check informa`, all checks passed
   - `make test` → 115 passed
   - `make typecheck` not owed (no `informa/` surface touched by any group)
   - `{format}` (`hatch fmt`) skipped for this change's non-Python surfaces — recorded under
     "Deviations from the plan" in `tasks.md`; it cannot run on Makefile/Markdown paths
2. **`make wf-test`** — the bundle's own suite: 189 pass / 0 fail
3. **Counter** — `bun .opencode/workflow/changestat.ts -change gaw-setup -verify` exits 0 at 6/6
4. **Manual** — from a fresh shell, confirm the documented prerequisites resolve:
   `bun --version` (PATH includes `~/.bun/bin`), `hatch --version`
5. **Manual** — read `README.md`'s "Change workflow (GAW)" section and
   `docs/decisions/0002-adopt-gaw-change-workflow.md` against the code they describe
