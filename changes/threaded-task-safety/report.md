# threaded-task-safety — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] `slsk.get_client` passes `CA_CERT` to its own client's session — over keeping the temporary `REQUESTS_CA_BUNDLE` swap, because process environment is shared by every thread; record `0018`
- [propose] Direct state-writing CLI commands fail fast with `PluginAlreadyRunning` through a non-blocking guard — over blocking on the lock, which would queue an edit past the CLI's 15-second timeout behind a scheduled run; record `0018`
- [propose] `slsk.verify_completed --dry-run` and read-only commands stay unlocked — over locking every state read, because atomic state reads are already safe
- [propose] CLI stdout is captured by a thread-scoped routing stream — over process-wide `redirect_stdout`, which lets concurrent commands capture each other's output, and over serialising captures, which would block other CLI commands behind a long `run`; record `0018`
- [propose] `capture_plugin_logs` filters log records to the capturing thread and reference-counts the logger level — over serialising whole captures, which would make one statement import wait on the other's import and email, and over per-context level restore, which races; record `0018`
- [propose] Decision `0018` is written and `0010` is amended for the `REQUESTS_CA_BUNDLE` sentence — the shared-state contract outlives this change, while the remaining decisions are local to it

## Latest stage: propose

**Change:** threaded-task-safety
**Artifacts:** `proposal.md`, `design.md`, `tasks.md` written; 19 tasks across 5 groups

The change closes the remaining shared-process-state gaps left by threaded plugin execution: slsk
verifies TLS through its own `SlskdClient` session instead of mutating `REQUESTS_CA_BUNDLE`; direct
state-writing CLI commands serialise with the plugin's execution and report busy as 409; CLI stdout
capture and shared `transto` log capture become thread-scoped. Decision `0018-plugin-shared-state-isolation.md`
records the contract, and `0010` is amended where the old environment-mapping sentence no longer
holds.

Deliberately out of scope: reverting threaded execution, subprocess isolation, `pl.Config` display
state, import-time environment snapshots, authentication, and changes to state schemas or CLI
transport.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
