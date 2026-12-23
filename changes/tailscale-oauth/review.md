# tailscale-oauth — review

## Review 1

**Verdict:** Approved with fixes applied
**Scope:** surface `informa/plugins/tailscale_dns.py` and `test/test_plugin_tailscale_dns.py`; the listed Gandi/DNS defects and the pre-existing worktree files were out of scope.

### Grounding

- Gate: `make lint`, `make check`, and `make typecheck` (25 source files) passed before and after the fixes; `make test` passed 256 tests before and 259 after.
- Proposal fidelity: every *What Changes* item is implemented, with no unrequested production behaviour. The exchange also matches Tailscale's documented form-encoded credentials, token endpoint, bearer authentication, and `devices:core:read` scope.
- Coverage for `informa/plugins/tailscale_dns.py`: `{coverage}` and `{coverage-gaps}` are not declared; unavailable and not run.
- Coverage for `test/test_plugin_tailscale_dns.py`: `{coverage}` and `{coverage-gaps}` are not declared; unavailable and not run.
- Mutation: 12 targeted mutations covered both `check_auth` call sites, its status guards and 429 boundary, credential and token-shape guards, JSON conversion, request timeout, and exception bases. Seven initially failed the 33-test file; five survived and produced R1.1–R1.4. After the fixes, all 12 failed the now-36-test file and every production mutation was restored.
- `git status --short` before triage showed only the pre-existing `docker-compose.yml`, `slsk_migrate.py`, and `tailscale-oauth.patch`; all production mutations were restored and `git diff` for the reviewed source was empty.
- Invariants: `{invariants}` and `{invariants-index}` are not declared; no mechanical check or rows were available.
- Decisions: `0010` and its index row reflect the OAuth amendment. The records named by the design were checked in both directions; none is contradicted and no new durable decision is owed.
- Review 1 has no prior-round items to re-judge.

### Findings — Testing Coverage

- **R1.1 — Should fix · verification · test-only · route A, fixed.** `test/test_plugin_tailscale_dns.py:75`: removing the missing-credential guard left all 33 tests green because the test made an unmocked token request which could produce the expected authentication error for the wrong reason. Mock the exchange and assert that missing credentials make no HTTP request.
- **R1.2 — Should fix · verification · test-only · route A, fixed.** `informa/plugins/tailscale_dns.py:84`, `test/test_plugin_tailscale_dns.py:31`: changing the permanent-status upper bound to include 500 left all tests green despite the promised transient 5xx behaviour. Add HTTP 500 to both transient-failure parameterizations.
- **R1.3 — Should fix · verification · test-only · route A, fixed.** `informa/plugins/tailscale_dns.py:25`, `test/test_plugin_tailscale_dns.py:197`: removing either promised exception base left all tests green; the execute test also passes through the generic-exception alarm path. Add an explicit `AppError`/`TailscaleApiError` hierarchy test.
- **R1.4 — Should fix · verification · test-only · route A, fixed.** `test/test_plugin_tailscale_dns.py:58`: deleting the new token request's timeout left all tests green. Pin `timeout=10` in the OAuth exchange test.

### Deferred — follow-up change

None.
