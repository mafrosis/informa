# record-current-architecture — report

**Last stage:** implement · **Next:** review · **State:** running
**Updated:** 2026-12-22

## Where it stands

propose ✓ · review-proposal Refine · implement 13/13 · review — · archive —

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

## Latest stage: implement

## Implementation Complete

**Change:** record-current-architecture
**Progress:** 13/13 tasks complete ✓

### Completed This Session

- [x] `1.1` ADR `0003`: async Rocketry execution model
- [x] `1.2` ADR `0004`: FastAPI plugin surfaces
- [x] `1.3` ADR `0005`: dataclass state, files, and persistence
- [x] `2.1` ADR `0006`: plugin discovery and lifecycle
- [x] `2.2` ADR `0007`: CLI HTTP transport
- [x] `2.3` ADR `0008`: alarms and telemetry
- [x] `3.1` ADR `0009`: actual plugin authoring contract
- [x] `3.2` ADR `0010`: configuration and secrets
- [x] `3.3` ADR `0011`: deployment and network trust
- [x] `3.4` ADR `0012`: vendored libraries and distribution
- [x] `4.1` Shared terminology in the decisions index
- [x] `4.2` Evidence, history, structure, and downstream-amendment verification
- [x] `4.3` Full gate and final group checkpoint

### Recommended Test Plan

- Run `make lint`, `make check`, `make test`, and `git diff --check`.
- Run the ADR structure/index audit and stale-citation searches in `test_plan.md`.
- Recheck each ADR against its named code, configuration, deployment, host, and git-history evidence.
- Confirm every behaviour `core-runtime-reliability` expects to amend has a precise standing-record statement.

Test plan written to `test_plan.md`, staged with this session's last task-group commit.
The `informa/` conditional typecheck gate was skipped: no Python changed. The full repository gate
passed in every group, with 115 tests passing on the final run.

### Review Recommendation

**Review, scoped to the ten ADRs and decisions index against their named evidence**

Conditions unmet: 1 of 4 — existing named tests do not pin every clause of the documented current
behaviour. The other conditions hold: no production mechanism or guard was added, and the production
diff is empty.

| Signal | This session |
|---|---|
| Production lines changed | 0 — documentation only |
| New mechanism, interface or module boundary | none |
| Guards added, and mutation-proven red | 0 of 0 |
| Behaviours promised, and pinned by a named test | not exhaustively pinned; code, configuration, history, and a direct probe cover the remainder |
| Provenance of this session's work | proposal's What Changes |
| Artifact volume | 1,057 lines across the ten ADRs and change artifacts, excluding the index |

**What would change this:** any production-code delta or finding outside the ten records and their
index would expand the review beyond the named surface.

All tasks complete. Next: review — scoped to the ten ADRs and decisions index against their named
evidence.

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
| 2026-12-22 | implement | terminology and verification; 13/13 tasks complete; scoped review recommended | (this commit) |
