# Review of plugin-bugfixes

## Review 1

**Verdict:** Approved with fixes applied — all five findings were test-only or cleanup and are
closed in this commit. No production correctness blocker found.

### Grounding

- **Gate:** `make lint`, `make check`, `make test` (223 passed) and `make typecheck` (25 source
  files clean) all pass after the fixes.
- **Proposal, both directions:** every promised production fix is present; no unrequested
  production mechanism. The only loss was a previously-written CLI parity test, now restored
  separately.
- **Mutations by the deep review:** 27 mutations across the new guards, 23 red; the 4 not-red are
  the findings below (tob first-alarm and raised-path, kindle `capture()`'s use of the URL,
  tahbilk's title half-guard, and the lost local `HTTPException` parity case). Tree restored;
  final `git status --short` matches round start.
- **Coverage:** `{coverage}`/`{coverage-gaps}` not declared in `PROJECT.md`; not run.
- **Invariants:** not declared. The signature walking test and the scheduled-`main` walking test
  both exist.
- **Decisions directory:** no new durable decision needs a record; `INFORMA_URL` follows `0010`'s
  environment-configuration model. No accepted sentence was made false by these fixes.
- **Provenance:** 0 of 5 findings against review-derived work.

### Findings by focus area

**Testing coverage**

- `test/test_plugin_tob.py:80-108` — **route A, closed**. The alarm-once test discarded the first
  two alarm mocks and exercised only `parse_email → None`; deleting the first alarm or the raised
  `NoExtractionError` handler left all 20 TOB tests green. Rewritten: one shared mock across two
  runs asserts exactly one alarm for a new message, and a separate raised-`NoExtractionError` case
  covers `main`'s handler.
- `test/test_plugin_kindle_gcal.py:13-21` — **route A, closed**. `capture_url()` was pinned but
  its use by `capture()` was not; restoring a hardcoded `page.goto` left tests green. Added a
  mocked-Playwright integration test asserting `goto` receives the `INFORMA_URL`-derived URL.
- `test/test_plugin_tahbilk.py:18-36` — **route A, closed**. The malformed-product fixture lacked
  only a price, so removing the `title is None` half of the guard left tests green. Parameterized
  over missing-title and missing-price.
- `test/test_cli.py:415-423` — **route A, closed**. The old parity test had been repurposed into
  another mp3 success assertion, losing the only in-process `HTTPException` error-output parity
  case. Restored independently as `TestLocalDispatchParity` in `test_plugin.py` (local dispatch
  maps `HTTPException.detail` to a ClickException), while the new artwork-URL assertion stays.
- `informa/plugins/tob.py:76` — **route A, closed (cleanup)**. `main` was still annotated
  `int | None` although every return is an integer; narrowed to `int` per the plugin `main()`
  contract.

### Deferred — follow-up change

None.
