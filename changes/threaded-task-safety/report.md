# threaded-task-safety — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement — · review — · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- [propose] `slsk.get_client` passes `CA_CERT` to its own client's session — over keeping the temporary `REQUESTS_CA_BUNDLE` swap, because process environment is shared by every thread; record `0018`
- [propose] Direct state-writing CLI commands fail fast with `PluginAlreadyRunning` through a non-blocking guard — over blocking on the lock, which would queue an edit past the CLI's 15-second timeout behind a scheduled run; record `0018`
- ~~[propose] `slsk.verify_completed --dry-run` and read-only commands stay unlocked — over locking every state read, because atomic state reads are already safe~~
- [propose] CLI stdout is captured by a thread-scoped routing stream — over process-wide `redirect_stdout`, which lets concurrent commands capture each other's output, and over serialising captures, which would block other CLI commands behind a long `run`; record `0018`
- [propose] `capture_plugin_logs` filters log records to the capturing thread and reference-counts the logger level — over serialising whole captures, which would make one statement import wait on the other's import and email, and over per-context level restore, which races; record `0018`
- [propose] Decision `0018` is written and `0010` is amended for the `REQUESTS_CA_BUNDLE` sentence — the shared-state contract outlives this change, while the remaining implementation decisions are local to it
- [review-proposal] The execution guard is acquired before the first load or side effect and held through the full write, and its contract is process-local — over guarding only the write or implying coordination with `--local` and other processes, which would leave the stale-state race or overclaim the boundary; record `0018`
- [review-proposal] Only JSON-only reads rely on atomic replacement; dry-run feather-cache reads and cross-process writers remain explicit residual risks — over the struck-through claim that every unlocked read is already safe, with those reader/cross-process mechanisms staying outside the direct-writer objective; record `0018`
- [review-proposal] Stdout routing uses thread-local buffers with locks only around installation/teardown, preserves buffers and restoration on every exit, and keeps CLI endpoints synchronous — over shared-registry writes or an async endpoint, which would add contention or invalidate thread attribution; record `0018`
- [review-proposal] Logger capture restores the exact level, including `NOTSET`, after either completion order; transient widening of other handlers and future helper-thread exclusion are recorded trade-offs — over claiming whole-logger isolation; record `0018`
- [review-proposal] TLS regression tests observe `REQUESTS_CA_BUNDLE` during mocked API calls — over post-return assertions, which the old restoring decorator would satisfy without fixing the race
- [review-proposal] Record `0018` carries all four durable contracts plus their boundaries and risks, and `0010` is the sole amendment — the design now explicitly accounts for every standing record that names its symbols

## Proposal Review Complete: threaded-task-safety

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 8 (problem-fit, assumptions, tasks, verifiability, decisions, grounding)
**Tasks:** +0 / -0 (19)
**Revisions:** `proposal.md`, `design.md`, `tasks.md` — full-sequence process-local guards and
residual boundaries; deterministic TLS/concurrency tests; synchronous, lock-free, exception-safe
stdout routing; exact logger restoration; explicit decision-record coverage
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (19)

Ready for `/wf-implement`.

**Checks:** `make lint`, `make check` and `make test` passed (275 tests). `make typecheck` was
skipped for this docs-only checkpoint because its `informa/` conditional surface was not touched;
every implementation task group still requires it. No production code was edited.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | artifacts written, 19/19 tasks open | |
| 2026-12-23 | review-proposal | Refine; 8 findings corrected, 19/19 tasks open | |
