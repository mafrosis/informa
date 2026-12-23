Informa
==========

A python project for running jobs on schedule. Built on the magic of
[rocketry](https://github.com/Miksus/rocketry).

Operating
---------

The `informa` command runs the server and talks to one:

- **Starting the server**: `informa start [--host 127.0.0.1] [--port 3000] [--plugins tob,slsk]`
  enables the named plugins only. Without `--plugins`, every plugin not in the persisted disabled
  list is enabled. Scheduled plugin work runs in worker threads, so the API stays responsive while
  plugins run.
- **Choosing a server** for `plugin` and `admin` commands: `--server <url>`, then the
  `INFORMA_SERVER` environment variable, then the default `https://informa.mafro.net/`. To talk to
  a local server: `informa --server http://127.0.0.1:3000 ...` or
  `INFORMA_SERVER=http://127.0.0.1:3000 informa ...`.
- **Running without a server**: `informa --local plugin <x> <command>` executes the command in
  this process, against this directory's `state/` and `config/`. The old `LOCAL` environment
  variable is no longer read.
- **Timeouts**: `--timeout` (default 15s) applies to every request; `plugin <x> run` has its own
  `--timeout` (default 600s). A client timeout does **not** cancel work already running on the
  server; a retry while that work continues reports `Plugin <x> is already running`.
- **Busy plugins**: a state-mutating command (`slsk remove-completed`, `slsk rename-user`,
  `slsk rename-user-pattern`, `slsk delete-cache`, `slsk verify-completed`, `dans validate --fix`,
  `dans delete`) reports `Plugin <x> is already running` (HTTP 409) while that plugin's scheduled
  run is in progress, instead of racing it. Check what is running with `admin list` or the plugin's
  `last-run`, and retry the command after the run finishes. Read-only commands and dry runs
  (`slsk verify-completed --dry-run`, `dans validate` without `--fix`) keep working while a plugin
  is busy.
- **CA_CERT**: scopes the outbound TLS verification of the `slsk` plugin's slskd client only. It no
  longer changes the process trust store, so other plugins' HTTPS calls always use the system
  certificate store.
- **Errors**: command failures print the server's message to stderr and exit nonzero. Remote
  command paths (for example `slsk verify-completed DIRECTORY`) are read on the **server**, not
  the client.
- **Disabled plugins**: state-inspection commands (`history`, `current`, `seen`, `list-users`, ...)
  work on a disabled plugin; `run` is refused with the enable command in the message.
- **State files**: one JSON file per plugin under `STATE_DIR` (default `./state`), named
  `informa.plugins.<name>.json`. Writes are atomic. MQTT publication is best-effort after the
  state write, with the broker from `MQTT_HOST` (default `trevor`).
- **Failed runs**: a caught run failure with readable state is recorded on disk as a bounded
  `last_error`/`last_error_at` summary (255 characters, no traceback) and published to a retained
  `informa/<plugin>/last_error` MQTT topic, which clears on the next successful run. It is visible
  through `admin list` (status `Enabled/Disabled (last run failed)`), the admin API, `informa
  plugin <name> last-run`, and server logs (which now carry the traceback at INFO) — without
  waiting for the alarm email. Plugin-owned state keeps its last durable values; partial work from
  the failed run is discarded, and an unreadable state file is left untouched.
- **Repairing unreadable state**: an unreadable state file disables only its own plugin, and
  `admin list` shows the error naming the file. There is no automatic reset — fix the JSON by hand.
  The known `slsk` corruption caused by an old `rename-user-pattern` puts a `<pattern>: [albums]`
  entry under `users`; move it to `completed[<username>]`.
- **Installation**: a `uv tool` CLI install is a snapshot of this checkout at install time; run
  `uv tool install --force .` from the checkout to pick up these changes.

Development
-----------

- Python 3.13+ with [hatch](https://hatch.pypa.io/) as the project manager (installed with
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
