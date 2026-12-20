# record-current-architecture — report

**Last stage:** update · **Next:** review-proposal · **State:** stopped: bound
**Updated:** 2026-12-20

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

The run is paused before proposal review. Run `/wf-review-proposal` to continue. Nothing is blocked.
`core-runtime-reliability` waits on this change: its contract records cite and amend the records
written here.

## Decisions and trade-offs

- [propose] One record per standing decision, six records — over one architecture document, so a later change amends only the record it contradicts
- [update] Four further standing records are added — `0009` the plugin authoring contract, `0010` configuration and secrets, `0011` deployment and the network trust model, `0012` vendored libraries and distribution — so the baseline also covers how a plugin is written, where its settings come from, and how the system is deployed and installed; quality gates and per-plugin business logic are deliberately left out
- [propose] Records are written `Accepted`, describing the code as it stands — over a proposal period, because the purpose of this change is to accept the status quo and this change's review is where their accuracy is tested
- [propose] Behaviour that was never consciously chosen is recorded too and marked as accreted — over leaving it out, which would leave the gap this change exists to close; where no reason is known the record says so
- [propose] Alternatives and costs are reconstructed from the code and git history and labelled as reconstructed — the only option, since none was written down; no measurement or debate is invented
- [propose] Records state behaviour and its costs without prescribing a fix — the remedy belongs to `core-runtime-reliability`, which amends these records where it changes them
- [propose] Recording the current state is its own change, ahead of `core-runtime-reliability` — over folding it into that change, at the owner's suggestion, so it can be reviewed on its own and the change records have something to cite

## Latest stage: update

**Objective:** record the architecture as it stands in ten accepted decision records (`0003`–`0012`)
— execution model, HTTP surface, state and files, lifecycle, CLI transport, telemetry, authoring
contract, configuration, deployment, and distribution — so future changes are made deliberately
against a written baseline.

**What this update changed:** added four standing records (authoring contract, configuration,
deployment, distribution). The contract records in `core-runtime-reliability` are now referred to by
title and numbered at write time, so growing this set no longer renumbers them; `0009` is among the
records that change amends, because `run` and `last-run` will no longer be added to every plugin.

**Task groups:** 4, 13 tasks — records in three groups, then terminology and verification against
the code.

**Out of scope:** changing the architecture, setting a direction for any of these decisions,
per-plugin business logic, the quality gates (already in `.opencode/workflow/PROJECT.md`), and the
change workflow.

**Checks:** `{format}` was not run — its entry point (`hatch fmt`) parses its paths as Python and
cannot run on the Markdown-only diff. `{lint}` (`make check`) and `{test}` (`make test`) were run
for the commit. The `informa/` conditional gate does not apply: no Python changes. The todo mirror
was skipped: this harness has no `todowrite` tool, so `tasks.md` is the sole record.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-20 | propose | 3 artifacts written, 3 groups, 9 tasks | 45ce9f3 |
| 2026-12-20 | update | four standing records added (0009–0012); 4 groups, 13 tasks | (this commit) |
