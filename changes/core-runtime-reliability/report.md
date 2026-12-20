# core-runtime-reliability — report

**Last stage:** propose · **Next:** review-proposal · **State:** stopped: bound
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

The run was stopped at your request after propose. Run `/wf-review-proposal` to continue.

- **Typecheck precondition.** `make typecheck` fails today with mypy errors in 17 files, and
  `PROJECT.md` requires it for every change touching `informa/`, so task groups 2–7 cannot commit
  until it passes. Recommended: a separate `typecheck-green` change first; the alternative is to fold
  that work into this change as a task group. Either way the review can proceed now.
- Two decisions are worth a look, because reversing either changes one task group: the remote server
  stays the default when neither `--server` nor `INFORMA_SERVER` is given, and `run` stays a single
  synchronous request with a 600-second default timeout rather than a polled job.

## Decisions and trade-offs

- [propose] Scheduled plugins run in threads through Rocketry's `execution` setting — over a hand-registered coroutine wrapper, because the framework already owns thread lifecycle and termination; recorded in `docs/decisions/0003` when task 1.1 runs
- [propose] Plugins stop relying on the process working directory — required by thread execution, since a process-wide directory change would redirect handler threads and other plugins; record `0003`
- [propose] `kindle_gcal.main` awaits its screenshot — over fire-and-forget scheduling, which has no loop to schedule onto off the event loop; record `0003`
- [propose] One execution per plugin at a time, a second call refused — over waiting on a lock, which would block a CLI `run` behind a scheduled run for an unbounded time; record `0003`
- [propose] Server chosen by `--server`, then `INFORMA_SERVER`, then the existing remote default — over defaulting to a local server, which silently redirects every existing unqualified command; record `0004`
- [propose] `LOCAL` replaced by an explicit `--local` flag (BREAKING) — over keeping an environment variable decide whether a command runs in-process; record `0004`
- [propose] Long commands stay synchronous with per-command timeouts (`--timeout` 15 s, `run` 600 s) — over a background-job model with run IDs and polling, which needs job storage and status routes a single-user scheduler does not need; record `0004`
- [propose] Server-side failures become status codes with a message the client prints (400, 422, 409, 500) — over bare 404/500 responses, which hid the cause; record `0004`
- [propose] CLI routes belong to a loaded plugin, not an enabled one; only `run` is refused on a disabled plugin — over refusing every command, since inspecting state is what a user does before enabling; record `0004`
- [propose] `execute` returns an outcome; the CLI reports it without an alarm email — over alarming on every failure, because the CLI user is watching the terminal; record `0004`
- [propose] State is written atomically and before MQTT, which becomes best-effort — over publishing first, which lost the state write whenever the broker was unreachable; record `0005`
- [propose] An unreadable state file is an error of its own plugin and is repaired by hand, never reset — over automatic reset, which would re-send alerts and re-download; record `0005`
- [propose] Import failures are collected and shown by `admin list` — over failing the whole command on the first broken plugin; record `0006`
- [propose] Enable and disable track the routes they add and remove them by identity — over matching by path prefix, which removes other plugins' routes and duplicates on re-enable; record `0006`
- [propose] The remaining plugin defects from the review go to a follow-up change, `plugin-bugfixes` — over folding them in here, so the core change stays reviewable
- [propose] The tree's existing mypy errors are a precondition met by a separate change, not a task group here — over folding a typing cleanup into a reliability change; the choice is yours to reverse

## Latest stage: propose

**Objective:** make the core runtime and CLI reliable — plugins off the API event loop, a defined
CLI client/server contract, durable per-plugin state, and isolation of plugin load and lifecycle
failures — recording the four contracts as decisions `0003`–`0006`.

**Task groups:** 7, 37 tasks — records first, then the contract violations and state-corrupting
commands they expose, then execution, the CLI contract, state, lifecycle, and operator
documentation with record acceptance.

**Out of scope:** the remaining plugin defects (follow-up `plugin-bugfixes`), endpoint
authentication, a volume for the persisted plugin config in `docker-compose.yml`, and a
background-job model for `run`.

**Checks:** `{format}` was not run for this stage's commit — its entry point (`hatch fmt`) parses
its paths as Python and cannot run on the Markdown-only diff. `{lint}` (`make check`) and `{test}`
(`make test`, 115 passed) passed. The `informa/` conditional gate does not apply to this commit,
which touches no Python; it was measured anyway and is red — `make typecheck` reports mypy errors
in 17 files, all predating this change — which is why the proposal carries a precondition. The todo
mirror was skipped: this harness has no `todowrite` tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 7 groups, 37 tasks | (this commit) |
