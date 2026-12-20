# record-current-architecture — design

## Context

`docs/decisions/` holds `0001` (record architecture decisions) and `0002` (adopt GAW), both written
on 2026-12-20. Nothing else about the system is recorded. The reading for these records is the code
under `informa/` and the git history; there is no earlier design document to draw on.

## Goals / Non-Goals

**Goals**: a later change can cite what the system does today instead of re-deriving it; the words
the records share are defined once; and a record that a later change contradicts can be amended
rather than argued about.

**Non-Goals**: judging or improving the architecture; documenting individual plugins; choosing a
direction for any of these decisions.

## Decisions

1. **One record per standing decision, not one architecture document.** Ten records, so that a later
   change amends the one it contradicts and leaves the others alone. The split follows the seams a
   change is most likely to cut along: execution model, HTTP surface, state and files, lifecycle,
   CLI transport, telemetry, authoring contract, configuration, deployment, and distribution.

   Two candidates are deliberately *not* given records. The quality gates are already declared in
   `.opencode/workflow/PROJECT.md` and the workflow in `0002`, so a record would repeat them; and
   per-plugin business logic — which spreadsheet a plugin writes, which host it scrapes — belongs
   with the plugin, not in the architecture's baseline. Details that are real but small are folded
   into the record they belong to: the scheduler's timezone and the ten-second cycle into `0003`,
   the Jinja template directory into `0005` and `0008`, the `PluginAdapter` log prefix into `0009`.
2. **Records are written `Accepted`, dated, describing the code as it stands.** The purpose of this
   change is to accept the status quo, so there is no proposal period for the records themselves;
   the review of this change is where their accuracy is tested.
3. **Behaviour that was never consciously chosen is recorded too, and marked as such.** A short
   timeout or an environment variable that grew rather than was decided is still the standing
   behaviour a later change must amend. Leaving it out would leave the gap this change exists to
   close. Where a record knows no reason, it says "no reason is recorded" rather than inventing one.
4. **Alternatives and costs are reconstructed and labelled as reconstructed.** The code shows the
   branch that was taken; the git history shows when it changed. Neither shows a measurement that
   was never made, so none is claimed.
5. **Records state behaviour, including its costs, without prescribing a fix.** Where the current
   behaviour has a known cost — task code on the event loop blocks the API, state is published to
   MQTT before it is saved — the record names the cost as a consequence. The remedy belongs to
   `core-runtime-reliability`, which will amend these records where it changes them.

**Record obligations**: this change creates records; it decides nothing about the running system, so
it needs no record of its own beyond the six it writes. `0001` is followed, not contradicted: the
index row travels with each record. `0002` is accounted for — this change is the one allowed
meta-work change in flight, and its proposal opens with the cost it removes. No sentence in either
record is made false.

**Invariants**: none introduced. `{invariants-index}` is not declared, so no index rows were checked
mechanically.

## Risks / Trade-offs

- [A reconstructed record reads as if the reasoning was contemporary] → each record carries the
  reconstruction note, and "no reason is recorded" is used where that is the truth.
- [Ten records is more reading than one document] → each is short, and a later change amends only
  the one it contradicts.
- [The records drift from the code immediately after they are written] → that is the expected life
  of a record: `core-runtime-reliability` amends the ones it changes, and the index shows which.
- [A statement about the code turns out to be wrong] → task 4.2 checks each record against the code
  it describes, and this change's review checks them again.

## Migration Plan

None. Documentation only; rollback is reverting the change's commits.

## Open Questions

None. The owner has confirmed that reconstructed reasoning is the only option available and that
accepting the status quo, including accreted behaviour, is the intent of the exercise.
