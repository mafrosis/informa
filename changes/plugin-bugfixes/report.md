# plugin-bugfixes — report

**Last stage:** propose · **Next:** review-proposal · **State:** stopped: bound
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

The run is paused after propose, as with the earlier stages. Run `/wf-review-proposal` to continue.

## Decisions and trade-offs

- [propose] `tob` alarms once per failed message via a `failed_extractions` state list, leaving the email unread — over marking it read, which would lose the email; and over no tracking, which repeats the alarm every 12 hours
- [propose] mp3 artwork is served from bytes with the tag's MIME type — over writing artwork into the state directory, which leaves files behind for no benefit
- [propose] Log capture moves to a shared `informa.lib.utils.capture_plugin_logs` contextmanager adopted by both statement plugins — over fixing only hsbc's helper, which leaves the duplication that caused the leak
- [propose] `kindle_gcal` reads `INFORMA_URL` (default `http://localhost:3000`) — an addition to the env-var configuration record `0010` describes, not a change to it
- [propose] The f1torrents priority rule matches `.02.` — the session-part marker; the substring `02` is inside `2025`, so every current-season file was marked high priority
- [propose] The `dans` 6-day alert window and stats output are unchanged — only the product leak and the prune are fixed; the exact window is a behavioural choice, not a defect
- [propose] slsk remote-path semantics, the `tob` pack-in-pack edge, the `hsbc` double mark-as-read, and `slsk`'s enqueue sleep are deliberately out of scope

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
| 2026-12-22 | propose | 3 artifacts written, 8 groups, 24 tasks | (this commit) |
