# record-current-architecture — report

**Last stage:** review-proposal · **Next:** implement · **State:** running
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine · implement 0/13 · review — · archive —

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

## Latest stage: review-proposal

### Proposal Review Complete: record-current-architecture

**Verdict:** Refine
**Precondition:** none
**Scope reviewed:** whole proposal
**Findings:** 12 (problem-fit, assumptions, task completeness, grounding)
**Tasks:** +0 / -0
**Revisions:** `proposal.md`, `design.md`, `tasks.md` and `report.md`; corrected the standing behaviour to be recorded, added the missing failure semantics and downstream amendment checks, fixed the record-count inconsistency, and revalidated route lifecycle after the independent lint fixes
**Artifacts:** coherent; tasks countable by `bun .opencode/workflow/changestat.ts` ✓

**Checks:** `make lint` passed with 26 files unchanged; `make check` passed; `make test` passed with
115 tests. The `informa/` conditional typecheck gate was skipped because this review changed no
Python.

Ready for `/wf-implement`.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 3 groups, 9 tasks | 45ce9f3 |
| 2026-12-20 | update | four standing records added (0009–0012); 4 groups, 13 tasks | 5dc9eeb |
| 2026-12-22 | review-proposal | Refine; artifacts corrected, checkpoint blocked by `make lint` | none |
| 2026-12-22 | review-proposal | Refine; gate green after independent lint fixes; ready for implement | (this commit) |
