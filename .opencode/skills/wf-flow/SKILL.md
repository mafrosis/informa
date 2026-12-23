---
name: wf-flow
description: Carry an existing change on through the workflow, stage by stage, until a human decision is needed. Use when another wf-* skill or command says to, or the user wants to continue a change. For a new change use wf-propose-change, which comes here by itself.
license: MIT
metadata:
  author: mafrosis
  version: "2.3"
---

Run the change workflow from a stage, and keep going until a human is needed.

**A new change does not start here.** With nothing in `changes/` for what the user is asking for, load
`wf-propose-change`: it runs in this session, and comes back here at `review-proposal`.

> **Read `.opencode/workflow/POLICY.md` and `.opencode/workflow/PROJECT.md` first.** POLICY.md
> holds the workflow's rules; PROJECT.md resolves every `{slot}` below into this project's actual
> command or path. **If PROJECT.md is missing, or names paths this project does not have, run POLICY.md's
> "Bootstrap" first.** A slot left empty or `none` is **skipped, and you say it was skipped** — an
> unrun check and a passing one must never read alike.

You are the **orchestrator**. You do not do any stage's work yourself: each stage runs in its own
subagent, and you read only what it hands back and the change's `report.md`. Keeping code out of
this context is the point — it is what lets a long run stay coherent.

The flow, its stop conditions and the transitions are in `POLICY.md`'s "The pipeline". Read the
diagram and both tables there before starting; this skill is the procedure that applies them.

**Input**: a starting stage (`review-proposal`, `implement`, `review`, `archive`,
`update`, or `continue`), and the user's argument — a change name or a revision
request. Optionally a **bound**: "only", "stop after <stage>", "up to <stage>".

## Steps

1. **Bootstrap, here.** If `PROJECT.md` needs bootstrapping, do it now, in this session: it asks
   the user questions, and a stage subagent cannot. Then do the same for
   `POLICY.md`'s "Agent models", which also applies to a project that already has a `PROJECT.md`.

2. **Resolve the change and the starting stage.**
   - Straight after `wf-propose-change`: it is the change just proposed.
   - Otherwise resolve the change name from the argument or the conversation. If more than
     one active change fits, list them with `bun .opencode/workflow/changestat.ts` and ask with the
     **question** tool. Never guess.
   - `continue`: read `changes/<name>/report.md` and start at its **Next**. With no `report.md`,
     ask which stage to start at, recommending one from the change's artifacts and task progress.
   - Record the bound, if the user gave one.

3. **Show the run.** Where **todowrite** is available, call it with one todo per stage this run expects to reach, from the
   starting stage to `archive` or the bound — `wf: review-proposal`, `wf: implement`, and so on.
   Never label one with a task identifier: the task-level list belongs to the implement stage's own
   session, and a label like `2.1` here would be compared against `tasks.md`. Where it is not
   available, print the same list once and skip the todo updates below.

4. **Run the stage.** Mark its todo `in_progress` and launch it with the **subagent** tool. The
   agent depends on the stage:
   - `review-proposal` and `review` — `agent: "gaw-reviewer"`;
   - every other stage — `agent: "gaw-worker"`.

   Never pass `model`: which model an agent runs on is the user's configuration. The prompt carries:
   - the skill to load: `wf-review-proposal`, `wf-implement-change`,
     `wf-review-change`, `wf-archive-change` or `wf-update-change`;
   - the change name;
   - `next-scope` from the previous hand-off, when there is one — a task group for
     review-proposal, the review's scope for review;
   - the user's own words for this run, verbatim, and any answers already given;
   - that it runs as a `wf-flow` stage and returns a `WF-HANDOFF` block.

   If the agent does not exist, the bundle is only partly installed: stop, and name the missing
   file. Do not substitute another agent or run the stage in this session.

   The subagent runs in the background. Say in one line which stage started, then **end your
   turn**; its result arrives as a message and starts your next one. Do not poll, and do not begin
   another stage meanwhile.

5. **Read the hand-off.** A result that lists background work still running is a stage waiting on a
   subagent of its own, not a finished one: end your turn again and wait for the next result.
   Otherwise take only the `WF-HANDOFF` block from the subagent's reply; ignore the
   rest. Mark the stage's todo `completed`, and print one line: the stage, its outcome and its
   commit.

   If the reply has no hand-off block, read `report.md` to establish what happened, and treat the
   stage as **blocked** unless the report shows it completed.

6. **Decide, by the tables in `POLICY.md`.** In this order:
   - `stop: needs-input` — ask the questions with the **question** tool, one question each, the
     stage's recommendation first. Then **resume the same subagent** — the subagent
     tool with the `sessionID` it returned and the same `agent` — passing the answers, and wait for
     its result as in step 4.
   - `stop: parked`, `blocked` or `done` — stop.
   - **Loop guard** — the stage was review round 3 or later and its verdict is `Changes required`:
     stop.
   - **Bound** — the stage just run is the one the user said to stop after: stop.
   - Otherwise take `next` and `next-scope`, add a todo if `next` is a stage the list does not have
     (a second review round, an implement pass for `RN.X` tasks), and go to step 4.

   Do not stop for any other reason. A finished stage, a clean commit and a long run are not stop
   conditions; stopping on one hands the user a question that has only one answer.

7. **When the run stops, report once.** Print the change's `report.md` as it now stands, then one
   line naming the stop and what the user can do: answer, `/wf-continue <name>`, or nothing. That
   report is cumulative — a reader who sees only this message knows every decision and trade-off
   the run made. Do not add a separate summary of your own.

## Guardrails

- **Never do a stage's work in this context.** Propose, which runs before this skill, is the only
  one that belongs here. Read `report.md` and hand-offs; do not read code, diffs or the other artifacts.
- **Ask only what a stage returned as `needs-input`**, plus step 2's change selection. Everything
  else either continues or is one of `POLICY.md`'s stops.
- **Resume, do not restart.** An answered question goes back to the subagent that asked it, so the
  stage keeps the reading it had.
- **One stage at a time.** Stages share a branch and commit as they go; never run two in parallel.
- **`/wf-explore` is not a stage.** If the user wants to explore, load `wf-explore` in this
  session; when it ends in "start a proposal", load `wf-propose-change`.
- Never push, and never open a pull request.
