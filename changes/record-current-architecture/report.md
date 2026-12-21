# record-current-architecture — report

**Last stage:** review · **Next:** archive · **State:** running
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine · implement 13/13 · review Approved with fixes applied · archive —

## Waiting on you

Nothing — the flow is running.

## Decisions and trade-offs

- ~~[propose] One record per standing decision, six records — over one architecture document, so a later change amends only the record it contradicts~~
- [update] Four further standing records are added — `0009` the plugin authoring contract, `0010` configuration and secrets, `0011` deployment and the network trust model, `0012` vendored libraries and distribution — so the baseline also covers how a plugin is written, where its settings come from, and how the system is deployed and installed; quality gates and per-plugin business logic are deliberately left out
- [propose] Records are written `Accepted`, describing the code as it stands — over a proposal period, because the purpose of this change is to accept the status quo and this change's review is where their accuracy is tested
- [propose] Behaviour that was never consciously chosen is recorded too and marked as accreted — over leaving it out, which would leave the gap this change exists to close; where no reason is known the record says so
- [propose] Alternatives and costs are reconstructed from the code and git history and labelled as reconstructed — the only option, since none was written down; no measurement or debate is invented
- [propose] Records state behaviour and its costs without prescribing a fix — the remedy belongs to `core-runtime-reliability`, which amends these records where it changes them
- [propose] Recording the current state is its own change, ahead of `core-runtime-reliability` — over folding it into that change, at the owner's suggestion, so it can be reviewed on its own and the change records have something to cite
- [review-proposal] Records distinguish framework requirements from conventions and normal paths from failure behaviour — over recording only the intended happy path, because existing exceptions and failure modes are part of the baseline later records amend
- [review-proposal] Development, Docker and host installation paths are recorded separately — over one editable-submodule account, because each resolves the vendored dependencies differently
- [review-proposal] Verification covers implementation, deployment and historical evidence plus every statement `core-runtime-reliability` expects to amend — over prose consistency alone, so the baseline is usable by its first dependent change
- [review-proposal] The baseline preserves the actual invalid-state, MQTT and route-lifecycle distinctions — over the dependent change's broader or stale statements, which `core-runtime-reliability` must reconcile when it consumes these records
- [review-proposal] The pre-existing format-gate debt was kept outside this change — over expanding it into Python lint fixes, preserving its documentation-only scope
- [review-proposal] Independent lint fixes cleared the format-gate precondition — the final route-lifecycle description was revalidated against the updated code before this checkpoint
- [implement] Final verification preserves the DEBUG publication qualifier and plugin-callback signature failures — over a simplified uniform account, because the write/read probe and named plugin callbacks demonstrated those distinctions
- [implement] Review is scoped to the ten records and index rather than skipped — the production diff is empty and no guards were added, but existing tests pin only a subset of the documented behaviour

## Latest stage: review

## Review 1 Complete: record-current-architecture

**Verdict:** Approved with fixes applied
**Findings:** 1 (Documentation: 1; all other focus areas: 0)
**Fixed in this commit:** 1 (route A — docs, gate green)
**Tasks written:** 0 (route B — bugs and proposal-adherence defects)
**Awaiting your decision:** 0 (route C — design, or the proposal itself)
**Review-derived:** 0 of 1 (against work no proposal asked for; user-observable: 0)
**Deferred:** 0 (structural cleanups; neither fixed nor tasked)
**Grounding:** gate green, 115 tests; coverage gaps not declared; conditional typecheck skipped; guards mutated 0
**Written:** review.md (Review 1) — 43 lines against design.md's 89

The Caddy binding in `0011` was corrected to the checked-in deployment and cited history. The two
pre-existing unrelated working-tree paths were excluded and left untouched.

Next: archive.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 3 groups, 9 tasks | 45ce9f3 |
| 2026-12-20 | update | four standing records added (0009–0012); 4 groups, 13 tasks | 5dc9eeb |
| 2026-12-22 | review-proposal | Refine; artifacts corrected, checkpoint blocked by `make lint` | none |
| 2026-12-22 | review-proposal | Refine; gate green after independent lint fixes; ready for implement | 6a03483 |
| 2026-12-22 | implement | runtime, surfaces, and state records; gate green | 4777197 |
| 2026-12-22 | implement | lifecycle, CLI, and telemetry records; gate green | 3da096e |
| 2026-12-22 | implement | authoring, configuration, deployment, and distribution records; gate green | 1fbcc28 |
| 2026-12-22 | implement | terminology and verification; 13/13 tasks complete; scoped review recommended | 89dd94e |
| 2026-12-22 | review | Approved with fixes applied; one ADR deployment correction; gate green | (this commit) |
