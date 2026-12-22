# plugin-bugfixes — report

**Last stage:** propose · **Next:** review-proposal · **State:** stopped: bound
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement — · review — · archive —

## Waiting on you

Nothing — proposal review is complete with verdict **Refine**; the tasks are now precise about
mocks and expected outcomes. Run `/wf-implement` to start at task group 1.

## Decisions and trade-offs

- [propose] `tob` alarms once per failed message via a `failed_extractions` state list, leaving the email unread — over marking it read, which would lose the email; and over no tracking, which repeats the alarm every 12 hours
- [propose] mp3 artwork is served from bytes with the tag's MIME type — over writing artwork into the state directory, which leaves files behind for no benefit
- [propose] Log capture moves to a shared `informa.lib.utils.capture_plugin_logs` contextmanager adopted by both statement plugins — over fixing only hsbc's helper, which leaves the duplication that caused the leak
- [propose] `kindle_gcal` reads `INFORMA_URL` (default `http://localhost:3000`) — an addition to the env-var configuration record `0010` describes, not a change to it
- [propose] The f1torrents priority rule matches `.02.` — the session-part marker; the substring `02` is inside `2025`, so every current-season file was marked high priority
- [propose] The `dans` 6-day alert window and stats output are unchanged — only the product leak and the prune are fixed; the exact window is a behavioural choice, not a defect
- [propose] slsk remote-path semantics, the `tob` pack-in-pack edge, the `hsbc` double mark-as-read, and `slsk`'s enqueue sleep are deliberately out of scope

- [review-proposal] `tob`'s alarm-once covers both a raised `NoExtractionError` and a `None` result — a `parse_email` early return must not skip the once-per-message alarm
- [review-proposal] mp3 embedded art uses a starlette `Response` with the tag's MIME type; `folder.jpg` keeps `FileResponse`
- [review-proposal] `fetch_f1_calendar`'s missing-config guard converts `PluginRequiresConfigError`, and the test mocks `GoogleCalendar` so `load_config` is actually reached
- [review-proposal] `slsk.view_completed`'s guard is missing `completed` entries, not a missing cache — only `view_files` reads the feather file
- [review-proposal] The SCGI timeout is proven against an unresponsive local port with `SCGI_TIMEOUT_S` monkeypatched short, rather than untestable timing claims
- [review-proposal] `megadl`'s missing-directory test asserts no SSH connection is attempted, not just a zero return

## Proposal Review Complete: plugin-bugfixes

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 10 (assumptions, tasks, grounding)
**Tasks:** +0 / -0 (24)
**Revisions:** `tasks.md`, `design.md` — precise mocks and expected outcomes per test, the
`parse_email` early return on a missing body, alarm-once covering both failure paths, the mp3
`Response` shape, the `GoogleCalendar` mock needed to reach the config guard, the SCGI timeout
probe, and the `view_completed` guard's actual subject
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓ (24)

Ready for `/wf-implement`.

**Out of scope:** core runtime work, authentication, slsk path semantics, the `tob` pack-in-pack
edge, the `hsbc` double mark-as-read, `slsk`'s enqueue sleep, and alert windows/schedules.

**Checks:** `{format}` was not run — its entry point (`hatch fmt`) parses its paths as Python and
cannot run on the Markdown-only diff. `{lint}`, `{test}` and the `informa/` conditional gate do not
apply to this commit, which touches no Python; they were green at the close of
`core-runtime-reliability` (192 tests). The todo mirror was skipped: this harness has no
`todowrite` tool, so `tasks.md` is the sole record.

## Latest stage: propose

**Objective:** fix the ten plugin-level defects deferred from `core-runtime-reliability`, each
with a red-first test, without touching the core beyond the shared log-capture helper.

**Task groups:** 8, 24 tasks — dans, tob, mp3, the statement plugins' shared log capture,
kindle_gcal, f1torrents, slsk, and the three small loose ends.

**Out of scope:** core runtime work, authentication, slsk path semantics, the `tob` pack-in-pack
edge, the `hsbc` double mark-as-read, `slsk`'s enqueue sleep, and alert windows/schedules.

**Checks:** `{format}` was not run — its entry point (`hatch fmt`) parses its paths as Python and
cannot run on the Markdown-only diff. `{lint}`, `{test}` and the `informa/` conditional gate do not
apply to this commit, which touches no Python; they were green at the close of
`core-runtime-reliability` (192 tests). The todo mirror was skipped: this harness has no
`todowrite` tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-22 | propose | 3 artifacts written, 8 groups, 24 tasks | 80cec50 |
| 2026-12-22 | review-proposal | Refine — 10 findings closed in artifacts; 8 groups, 24 tasks | (this commit) |
