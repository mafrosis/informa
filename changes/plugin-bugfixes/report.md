# plugin-bugfixes — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine ✓ · implement 24/24 ✓ · review 1: Approved with fixes applied · archive ✓

## Waiting on you

Nothing — Review 1 returned **Approved with fixes applied**: all five findings were test-only or
cleanup and are closed in this round's commit. The gate is green (223 tests) and the change is
archived.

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

## Review 1 Complete: plugin-bugfixes

**Verdict:** Approved with fixes applied
**Findings:** 5 (Verification: 4, Cleanup: 1)
**Fixed in this commit:** 5 (route A — strengthened TOB alarm-once plus its raised-exception case,
the Kindle `capture()` integration test, the Tahbilk missing-title case, the restored local
`HTTPException` parity test, and the narrowed `tob.main` annotation; gate green at 223 tests)
**Tasks written:** 0 (route B)
**Awaiting your decision:** 0 (route C)
**Review-derived:** 0 of 5
**Deferred:** 0
**Grounding:** gate green; coverage not declared; 27 mutations, 23 red, and the 4 not-red were the
findings closed here
**Written:** review.md (Review 1) — 45 lines against design.md's 109

## Archive Complete

**Change:** plugin-bugfixes
**Archived to:** changes/archive/2026-12-22-plugin-bugfixes/
**Tasks:** 24/24
**Review:** review.md present (Review 1, Approved with fixes applied, 0 findings remaining)
**Decisions:** no new durable decision needs a record; `INFORMA_URL` follows `0010`'s model, and no
accepted sentence was made false by these fixes.

No warnings outstanding.

## Latest stage: Implementation Complete

**Change:** plugin-bugfixes
**Progress:** 24/24 tasks complete ✓

### Completed This Session

All eight groups, each task red-first: dans per-product alert reset and real pruning; tob's four
guards plus the `failed_extractions` state field; mp3 artwork byte response, glob escaping and the
URL-printing `art` command; the shared `capture_plugin_logs` helper adopted by both statement
plugins; kindle_gcal `capture_url` from `INFORMA_URL`; f1torrents anchored `.02.` rule, config
guard and bounded SCGI timeout; slsk cache guards and the `_num_albums` fallback; and the
megadl/ha_releases/tahbilk guards (including a KeyboardInterrupt test proving the bare except is
gone).

### Recommended Test Plan

See `test_plan.md` (staged with this commit): the full gate plus targeted runs for every fix.
Coverage remains undeclared, so no profile was produced.

### Review Recommendation

**Review, scoped to the eight plugin fixes and their tests** — each fix is small and
mutation-proven, but `westpac_statements` adopted the shared helper and `test_cli.py` carries a
legitimate contract update for the `mp3 art` command, which a scoped round should confirm.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-22 | propose | 3 artifacts written, 8 groups, 24 tasks | 80cec50 |
| 2026-12-22 | review-proposal | Refine — 10 findings closed in artifacts; 8 groups, 24 tasks | 50d5652 |
| 2026-12-22 | implement | 8 groups: all ten plugin defects fixed red-first; 24/24 | 0f025de |
| 2026-12-22 | review | Approved with fixes applied — 5 test/cleanup findings closed in place | (this commit) |
| 2026-12-22 | archive | moved to changes/archive/2026-12-22-plugin-bugfixes | (this commit) |
