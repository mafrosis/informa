# record-current-architecture — report

**Last stage:** propose · **Next:** review-proposal · **State:** stopped: bound
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

The run is paused before proposal review. Run `/wf-review-proposal` to continue. Nothing is blocked.
`core-runtime-reliability` waits on this change: its contract records cite and amend the six records
written here.

## Decisions and trade-offs

- [propose] One record per standing decision, six records — over one architecture document, so a later change amends only the record it contradicts
- [propose] Records are written `Accepted`, describing the code as it stands — over a proposal period, because the purpose of this change is to accept the status quo and this change's review is where their accuracy is tested
- [propose] Behaviour that was never consciously chosen is recorded too and marked as accreted — over leaving it out, which would leave the gap this change exists to close; where no reason is known the record says so
- [propose] Alternatives and costs are reconstructed from the code and git history and labelled as reconstructed — the only option, since none was written down; no measurement or debate is invented
- [propose] Records state behaviour and its costs without prescribing a fix — the remedy belongs to `core-runtime-reliability`, which amends these records where it changes them
- [propose] Recording the current state is its own change, ahead of `core-runtime-reliability` — over folding it into that change, at the owner's suggestion, so it can be reviewed on its own and the change records have something to cite

## Latest stage: propose

**Objective:** record the architecture as it stands in six accepted decision records (`0003`–`0008`)
— execution model, HTTP surface, state and files, lifecycle, CLI transport, telemetry — so future
changes are made deliberately against a written baseline.

**Task groups:** 3, 9 tasks — records in two groups, then terminology and verification against the
code.

**Out of scope:** changing the architecture, setting a direction for any of these decisions,
per-plugin business logic, and the change workflow.

**Checks:** `{format}` was not run — its entry point (`hatch fmt`) parses its paths as Python and
cannot run on the Markdown-only diff. `{lint}` (`make check`) and `{test}` (`make test`) were run
for the commit. The `informa/` conditional gate does not apply: no Python changes. The todo mirror
was skipped: this harness has no `todowrite` tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 3 groups, 9 tasks | (this commit) |
