# threaded-task-safety — review

## Review 1

**Verdict:** Changes required

**Scope:** `InformaPlugin.execution_guard`, `capture_cli_output` / `_ThreadRoutingStream`,
`capture_plugin_logs`, their direct-writer call sites, and the new concurrency tests. TLS and unrelated
plugin internals were out of scope.

### Grounding

- Gate: `make lint`, `make check`, `make test` (313 passed), and conditional `make typecheck` (25 source files) all passed after the route-A fixes.
- Proposal, both directions: every scoped mechanism is present and no unrequested scoped mechanism was found; R1.1 and R1.2 are edge-case defects in the promised isolation.
- Coverage / coverage gaps: neither command is declared in `PROJECT.md`; not run for `informa.lib.plugin` or `informa.lib.utils`.
- Guard mutation: 14 added guards mutated. Execution acquire/release and the blocking-lock carve-out, stdout installation/routing/restoration, and logger filtering/level-save/final-restore/exception cleanup went red. Buffer removal and both stdout flush branches initially survived; their R1.3 pins then went red under the same mutations. Nested-routing, sibling-restoration, and local-bypass mutations also went red.
- Invariants: no index or checker is declared; skipped.
- Decisions: `0018` holds the new process/thread contracts; `0007`, `0013`, `0014`, and `0015` remain consistent with the intended code. No missing durable record or newly contradicted accepted record found.
- Prior findings: none; this is Review 1.
- `git status --short` before triage showed only pre-existing `docker-compose.yml` and `slsk_migrate.py` changes; every mutation was restored and rechecked.

### Bugs & Edge Cases

- **R1.1 — Should fix, correctness, production, route B.** `informa/lib/utils.py:45-58`: each entrant overwrites the shared logger level, while a non-last exit leaves that entrant's level in place. With A capturing at `DEBUG`, B overlapping at `INFO`, and B exiting first, A's subsequent `log.debug` was suppressed (`A=''`, level `INFO`); the original `WARNING` was restored only after A exited. Keep every overlapping capture's requested level effective until its own exit.
- **R1.2 — Blocking, correctness, production, route B.** `informa/lib/utils.py:78-84,125-131`: the last exit clears `_stdout_base`, so a thread that retained the router while a capture was active can subsequently write to it, hit `return len(s)`, and lose output. Reproduction: retain `sys.stdout` inside one capture, exit it, then call the retained stream's `write('stale-thread-output')`; it returned 19 while the saved base stayed empty.

### Testing Coverage

- **R1.3 — Non-blocking, verification, test-only, route A (fixed in this commit).** `test/test_plugin.py:831,1060-1160`: nested captures, first-exit sibling restoration, local dispatch, and both flush routes lacked named cases. Removing buffer cleanup or either flush guard left all six original `TestCliOutputIsolation` tests green. Five focused cases now pin those paths with mutation comments.

### Deferred — follow-up change

None.

Findings against review-derived work: 0 of 3.

### Recommended fixes

1. R1.1: preserve all active captures' requested levels through either exit order, with differing-level concurrency tests.
2. R1.2: preserve uncaptured-thread writes through a router reference held across the last capture exit, with a synchronised regression test.

## Review 2

**Verdict:** Approved

**Scope:** targeted R1.1–R1.3 verification using `hatch run test:test test/test_plugin_hsbc_statements.py test/test_plugin.py::TestCliOutputIsolation`; no other surface was reviewed.

### Grounding

- Targeted check: passed, 316 tests. The Hatch script includes the whole `test` directory in addition to the supplied paths.
- Gate: `make lint`, `make check`, `make test` (316 passed), and conditional `make typecheck` (25 source files) passed.
- Prior findings: R1.1's entry and non-last-exit level mutations each went red; R1.2's restored `_stdout_base = None` mutation went red; all six R1.3 routing/restoration/local-dispatch mutations went red. The two differing-level exit-order tests passed unmutated.
- Coverage / coverage gaps: neither command is declared in `PROJECT.md`; skipped.
- `git status --short` before triage showed only pre-existing `docker-compose.yml` and `slsk_migrate.py` changes; all nine mutations were restored and source diffs checked empty.

### Findings

None. R1.1 and R1.2 are genuinely fixed, R1.3's pins remain effective, and no new instance of either review class was found in those fixes.

### Deferred — follow-up change

None.

Findings against review-derived work: 0 of 0.

### Recommended fixes

None.
