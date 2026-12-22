# Review of core-runtime-reliability

## Review 1

**Verdict:** Changes required — 8 production tasks (`RN.1`–`RN.8`); 3 route-A fixes applied in this commit.

### Grounding

- **Gate:** `make lint`, `make check`, `make test` (175 passed) and `make typecheck` (25 source files clean) all passed at round start.
- **Proposal, both directions:** MQTT still published before `write_state`, contradicting the durable-state clause; `load_state` did not fail closed on all read/decode/inflate failures; `f1torrents.add_torrents` bypassed the execution lock; the Westpac directory default was left relative after the chdir removal; `kwargs.pop('timeout')` hit every command, not just `run`; success responses were not shape-validated; `rename_user_pattern` could overwrite a destination pattern.
- **Mutations run by the deep review (all restored; tree unchanged):** CLI 409 mapping removed → 2 red; timeout `pop`→`get` → 2 red; disabled guard inverted → 1 red; lock made blocking → 1 red; direct non-atomic overwrite restored → 1 red; invalid JSON returning fresh state → 2 red; import rollback removed → 1 red; route removal disabled → 2 red; common-command condition forced true → 1 red. Temp-file cleanup mutation → **not red**, hence `RN.A1` below.
- **Coverage:** `{coverage}`/`{coverage-gaps}` not declared in `PROJECT.md`; not run.
- **Invariants:** not declared. The signature walking test exists; a scheduled-`main` walking test did not — added below.
- **Decisions directory:** `0003`–`0009` are amended and `0013`–`0016` accepted. `0014` describes `expose_value=False`, which the implementation does not use — corrected directly (it is this change's own record, not an amendment). `0010` says config reloads "before changing directory" — amended by `0013`. `0012` says README lacks a `uv tool` procedure — now false since the Operating section; marked amended against the operator-docs commit. `0008`/`0015` remain false until the MQTT ordering and failure-handling tasks land.
- **Provenance:** one finding (dans pruning form) is against work from an earlier session (`2a75a08`), not this change — deferred, not tasked. All other findings are against the proposal's own groups.

### Findings by focus area

**Proposal promises and correctness**

- `informa/lib/plugin.py:417-422` — **RN.1** (correctness, production). MQTT publication still precedes `write_state`, contradicting `proposal.md` and ADR `0015`.
- `informa/lib/plugin.py:276-302`, `informa/admin.py:31-34` — **RN.2** (correctness, production). Only selected exceptions are converted: raw `decimal.InvalidOperation`, `UnicodeDecodeError` and `IsADirectoryError` escape `plugin_list`'s `AppError` catch and can abort the whole listing.
- `informa/plugins/f1torrents.py:174-179`, `informa/main.py:53-56` — **RN.3** (correctness, production). Scheduled `add_torrents` loads and writes state without `execute` or its lock, so it can overlap another execution despite the at-most-once contract.
- `informa/plugins/westpac_statements.py:42` — **RN.4** (correctness, production). `WESTPAC_STATEMENTS_DIR` stays relative; after `chdir` was removed, `./statements` no longer means the state directory.
- `informa/lib/plugin.py:505-517` — **RN.5** (correctness, production). Paho `ValueError` escapes instead of being logged, and a `wait_for_publish` timeout passes silently with no warning.
- `informa/lib/plugin.py:140-146` — **RN.6** (correctness, production). `kwargs.pop('timeout')` fires for every plugin command, silently deleting a legitimate callback argument locally and remotely; only the lib-owned `run` option was meant to be transport-only.
- `informa/lib/plugin.py:169-186` — **RN.7** (correctness, production). A `{}` 2xx response exits 0 with blank output and JSON arrays/scalars raise an uncaught `AttributeError`, contrary to the invalid-success-response contract.
- `informa/plugins/slsk.py:406-407` — **RN.8** (correctness, production). Renaming onto an existing pattern overwrites that pattern's albums; the destination is lost.

**Verification**

- `test/test_plugin.py:346-360` — **route A, applied** (verification, test-only). The atomic-write failure case serialises before a temporary file exists, so cleanup after a failed replace was unpinned; a failure injected after temp-file creation still showed 48 passed.
- `docs/decisions/0016-isolate-plugin-load-and-lifecycle-failures.md:30-31`, `test/test_main.py` — **route A, applied** (verification, test-only). The record claims walking tests cover both the signature and scheduled-`main` requirements; only the signature test walked `Informa.plugins`.

**Operator docs and decision records**

- `docs/decisions/0014-cli-client-server-contract.md:23-26` — **route A, applied** (docs). The record describes `expose_value=False` and a Click-context read that the implementation does not do; corrected in place, since it is this change's own record.
- `docs/decisions/0010-configuration-and-secrets.md:26-27` — **route A, applied** (docs). "Reloads before changing directory" is now false; marked `Accepted (amended)` by `0013`, with the index row.
- `docs/decisions/0012-vendored-libraries-and-distribution.md:44-45` — **route A, applied** (docs). The record says README lacks a `uv tool` installation procedure, which the new Operating section supplies; marked `Accepted (amended)` against the operator-docs commit, with the index row.

### Deferred — follow-up change

- `informa/plugins/dans.py:121-124` — the history-pruning form keeps only items no older than `now + 400 days`, so old history is still never pruned. The form predates this change (commit `2a75a08`) and belongs in `plugin-bugfixes`; the proposal explicitly puts it out of scope here. Not tasked in this change.

## Review 2

**Verdict:** Approved — every `R1.x` finding from Review 1 is genuinely fixed; nothing further to act on.

### Grounding

- **Gate:** `make lint`, `make check`, `make test` (192 passed) and `make typecheck` (25 source files clean) all pass.
- **R1.x judged by mutation, not by checkbox:** each guard was removed or inverted, the relevant test went red, and the file was restored — ordering test red when publication precedes the write again; failure-mode tests red when the `OSError`/`UnicodeError`/`DecimalException` clauses are dropped; lock test red when `add_torrents` no longer uses the lock; Westpac default test red when the relative default returns; timeout, scoping and response-validation tests red when their guards are removed (6 failures); slsk collision test red when the guard is removed. Final `git status --short` matches the tree at round start except for the user's own unrelated files.
- **No new instances of either class:** the new `execution_lock` property and the response envelope both have red-first tests; the initial method-call misuse of the property was itself caught by the lock test and corrected, with the test left in place.
- **Coverage:** not declared in `PROJECT.md`; no profile produced. **Invariants:** not declared. **Decisions directory:** the fixes bring the code back in line with `0013`–`0016`; no new durable decision needs a record.
- **Findings this round:** none. **Route C:** none. **Deferred:** the `dans` pruning form remains deferred to `plugin-bugfixes`, unchanged from Review 1.
