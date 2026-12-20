Informa
==========

A python project for running jobs on schedule. Built on the magic of
[rocketry](https://github.com/Miksus/rocketry).

Development
-----------

- Python 3.11+ with [hatch](https://hatch.pypa.io/) as the project manager (installed with
  `uv tool install hatch`). `make test` runs the pytest suite, `make typecheck` runs mypy,
  `make lint` formats the source, and `make check` lints it (`ruff check informa`).
- [bun](https://bun.sh/) is required for the change workflow's own tooling (`make wf-test`
  runs the bundle's test suite).

Change workflow (GAW)
---------------------

Changes follow the [GAW](https://github.com/mafrosis/gaw) change workflow, installed under
`.opencode/`: propose a change with `/wf-propose`, and the pipeline carries it through proposal
review, implementation, code review and archive. Each change lives in `changes/<name>/` with its
proposal, design and task list; decision records live in `docs/decisions/`. The checks every
change must pass are declared in `.opencode/workflow/PROJECT.md`.
