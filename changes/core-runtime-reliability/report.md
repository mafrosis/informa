# core-runtime-reliability — report

**Last stage:** update · **Next:** review-proposal · **State:** stopped: parked
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

The run is stopped at your request. Run `/wf-review-proposal` to continue.

- **Parked behind `record-current-architecture`.** That change writes records `0003`–`0008`, which
  this change's records cite and amend. Work on that change first; this one's review can still be
  read now, but its implementation waits.
- Two decisions are worth a look, because reversing either changes one task group: the remote server
  stays the default when neither `--server` nor `INFORMA_SERVER` is given, and `run` stays a single
  synchronous request with a 600-second default timeout rather than a polled job.

## Decisions and trade-offs

- [propose] Scheduled plugins run in threads through Rocketry's `execution` setting — over a hand-registered coroutine wrapper, because the framework already owns thread lifecycle and termination; recorded in `docs/decisions/0009` when task 1.1 runs
- [propose] Plugins stop relying on the process working directory — required by thread execution, since a process-wide directory change would redirect handler threads and other plugins; record `0009`
- [propose] `kindle_gcal.main` awaits its screenshot — over fire-and-forget scheduling, which has no loop to schedule onto off the event loop; record `0009`
- [propose] One execution per plugin at a time, a second call refused — over waiting on a lock, which would block a CLI `run` behind a scheduled run for an unbounded time; record `0009`
- [propose] Server chosen by `--server`, then `INFORMA_SERVER`, then the existing remote default — over defaulting to a local server, which silently redirects every existing unqualified command; record `0010`
- [propose] `LOCAL` replaced by an explicit `--local` flag (BREAKING) — over keeping an environment variable decide whether a command runs in-process; record `0010`
- [propose] Long commands stay synchronous with per-command timeouts (`--timeout` 15 s, `run` 600 s) — over a background-job model with run IDs and polling, which needs job storage and status routes a single-user scheduler does not need; record `0010`
- [propose] Server-side failures become status codes with a message the client prints (400, 422, 409, 500) — over bare 404/500 responses, which hid the cause; record `0010`
- [propose] CLI routes belong to a loaded plugin, not an enabled one; only `run` is refused on a disabled plugin — over refusing every command, since inspecting state is what a user does before enabling; record `0010`
- [propose] `execute` returns an outcome; the CLI reports it without an alarm email — over alarming on every failure, because the CLI user is watching the terminal; record `0010`
- [propose] State is written atomically and before MQTT, which becomes best-effort — over publishing first, which lost the state write whenever the broker was unreachable; record `0011`
- [propose] An unreadable state file is an error of its own plugin and is repaired by hand, never reset — over automatic reset, which would re-send alerts and re-download; record `0011`
- [propose] Import failures are collected and shown by `admin list` — over failing the whole command on the first broken plugin; record `0012`
- [propose] Enable and disable track the routes they add and remove them by identity — over matching by path prefix, which removes other plugins' routes and duplicates on re-enable; record `0012`
- [propose] The remaining plugin defects from the review go to a follow-up change, `plugin-bugfixes` — over folding them in here, so the core change stays reviewable
- ~~[propose] The tree's existing mypy errors are a precondition met by a separate change, not a task group here — over folding a typing cleanup into a reliability change~~
- [update] The existing mypy errors are fixed in this change as task group 2, ahead of the behavioural work — over a separate `typecheck-green` change, because the gate blocks every other group and serialising a typing-only change first delays all reliability work; the owner chose to fold it in. Annotation-only, with a type-stub or typechecking package pinned when its version is the cause
- ~~[update] Three records of the standing architecture are added — `0003` the async plugin model on Rocketry, `0004` FastAPI as a plugin surface, `0005` dataclasses with JSON state — over contracts alone, at the owner's request, so the reasoning behind the existing model stops living only in the code; the four contract records move from `0003`–`0006` to `0006`–`0009` so the records describing the model precede those changing it~~
- [update] Recording the standing architecture is split out into `record-current-architecture`, which lands first and writes six records (`0003`–`0008`: execution model, HTTP surface, state and files, lifecycle, CLI transport, telemetry) — over keeping them in this change, at the owner's suggestion, so the baseline is reviewed on its own and this change's records cite and amend it; the contract records are `0009`–`0012`, and groups 4–7 each carry an amendment task for the standing records they contradict

## Latest stage: update

**Objective:** make the core runtime and CLI reliable — plugins off the API event loop, a defined
CLI client/server contract, durable per-plugin state, and isolation of plugin load and lifecycle
failures — recording the four contracts as `0009`–`0012`, each citing the standing record it changes
and amending it where a sentence becomes false.

**What this update changed:** split recording the current architecture out into
`record-current-architecture` (six records, `0003`–`0008`), which now lands first; renumbered the
contract records to `0009`–`0012`; and added an amendment task to each behavioural group for the
standing records that group contradicts.

**Task groups:** 8, 46 tasks — contract records, then the typecheck gate, then the contract
violations and state-corrupting commands they expose, then execution, the CLI contract, state,
lifecycle, and operator documentation with record acceptance.

**Out of scope:** recording the current architecture (`record-current-architecture`), the remaining
plugin defects (follow-up `plugin-bugfixes`), endpoint authentication, a volume for the persisted
plugin config in `docker-compose.yml`, a background-job model for `run`, and changing which plugin
model is primary.

**Checks:** `{format}` was not run for this stage's commit — its entry point (`hatch fmt`) parses
its paths as Python and cannot run on the Markdown-only diff. `{lint}` (`make check`) and `{test}`
(`make test`, 115 passed) passed. The `informa/` conditional gate does not apply to this commit,
which touches no Python; it was measured at propose and is red — `make typecheck` reports mypy
errors in 17 files, all predating this change — which task group 2 now exists to clear. The todo
mirror was skipped: this harness has no `todowrite` tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 7 groups, 37 tasks | 937d38d |
| 2026-12-20 | update | typecheck fixes folded in as group 2; records 0003–0005 added; 8 groups, 45 tasks | c1973b0 |
| 2026-12-20 | update | current-state recording split into record-current-architecture; contract records 0009–0012; amendment tasks added; 8 groups, 46 tasks | (this commit) |
