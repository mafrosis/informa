# plugin-bugfixes — tasks

## 1. dans

- [x] 1.1 Add failing tests that a second in-target product is alerted even when the first was alerted recently (A is skipped, B is counted and alerted), and that `add_to_history` drops an item older than 13 months while keeping a recent one and the newly appended item
- [x] 1.2 Reset the alert lookup per product in `dans.main` and make `add_to_history` keep items with `ts > now - 400 days`; confirm the tests from 1.1 pass
- [x] 1.3 Run `{gate}` including `make typecheck`, and commit this group

## 2. tob

- [x] 2.1 Add failing tests that `tob.main` returns 0 when Gmail is unreachable (mocking `gspread.service_account` and `check_for_email`), that `parse_email` early-returns `None` when `#body_content_inner` is missing (the cast does not guard it), that an item-loop `NoExtractionError` returns `None`, and that `main` alarms only for message ids not already in the new `failed_extractions` state list — including both the raised-`NoExtractionError` and returned-`None` paths; plus a test that `plugin tob history` prints a message instead of raising on empty state
- [x] 2.2 Implement the guards: `main` returns 0 for unreachable Gmail, `parse_email` returns `None` on a missing body and on `NoExtractionError`, `main` raises the alarm only when `msg.id` is not already in `failed_extractions` and then appends it (state is persisted by `execute`), and `history` prints a message instead of raising on empty state; confirm the tests from 2.1 pass
- [x] 2.3 Run `{gate}` including `make typecheck`, and commit this group

## 3. mp3

- [ ] 3.1 Add failing tests that `get_mp3_album_art` returns a starlette `Response` carrying the embedded image bytes and the tag's MIME type (no temporary file, `folder.jpg` still served by `FileResponse`), that `find_album_path` matches an album name containing glob metacharacters via a per-character-class escape, and that the `art` CLI command prints the deterministic query-derived artwork URL rather than a Python object
- [ ] 3.2 Implement the byte response, a glob-metacharacter escaper used by `find_album_path`, and the URL-printing `art` command (base64 of the query string, matching the `/mp3/art/` route's encoding); confirm the tests from 3.1 pass
- [ ] 3.3 Run `{gate}` including `make typecheck`, and commit this group

## 4. hsbc_statements and westpac_statements

- [ ] 4.1 Add a failing test that capturing transto logs twice in one process leaves no duplicate handlers on the `transto` logger, and that `capture_plugin_logs` removes the handler it added even when the wrapped code raises
- [ ] 4.2 Move the log-capture contextmanager to `informa.lib.utils.capture_plugin_logs`, use it from `hsbc_statements` in place of `_capture_transto_logging`, switch `westpac_statements`' own `capture_transto_logs` to it, and confirm the tests from 4.1 and the existing westpac suite pass
- [ ] 4.3 Run `{gate}` including `make typecheck`, and commit this group

## 5. kindle_gcal

- [ ] 5.1 Add a failing test that the capture URL is built from `INFORMA_URL` with the `http://localhost:3000` default, rather than hardcoded
- [ ] 5.2 Extract a `capture_url` helper used by `capture` and confirm the test from 5.1 passes
- [ ] 5.3 Run `{gate}` including `make typecheck`, and commit this group

## 6. f1torrents

- [ ] 6.1 Add failing tests that the priority rule marks only a `.02.` session-part file high priority and never marks files whose only `02` substring is inside `2025`, that `run` returns `None` without raising when the plugin config file is missing (mock `GoogleCalendar` so the code reaches `load_config`, and assert `PluginRequiresConfigError` is converted), and that the SCGI transport raises `socket.timeout` against an unresponsive local port with `SCGI_TIMEOUT_S` monkeypatched short
- [ ] 6.2 Implement the `.02.` rule, the `PluginRequiresConfigError` guard in `fetch_f1_calendar`, and `sock.settimeout(SCGI_TIMEOUT_S)` in `SCGITransport.single_request`; confirm the tests from 6.1 pass
- [ ] 6.3 Run `{gate}` including `make typecheck`, and commit this group

## 7. slsk

- [ ] 7.1 Add failing tests that `view_files` reports a missing cache file instead of raising `TypeError` (distinct from its 'Unknown user' message), that `view_completed` handles a user with no `completed` entries instead of raising `KeyError`, and that an invalid `SLSKD_NUM_ALBUMS` falls back to 1
- [ ] 7.2 Implement the cache guards and the fallback, and confirm the tests from 7.1 pass
- [ ] 7.3 Run `{gate}` including `make typecheck`, and commit this group

## 8. megadl, ha_releases and tahbilk

- [ ] 8.1 Add failing tests that `megadl.main` warns and returns 0 without attempting an SSH connection when `MEGADLZ_DIR` is unset, that `ha_releases.fetch_ha_releases` returns `None` with `raise_alarm` patched when the page has no version element (no bare except), and that `tahbilk` returns 0 on request failure and skips products missing their title or price elements
- [ ] 8.2 Implement the three guards and confirm the tests from 8.1 pass
- [ ] 8.3 Run `{gate}` including `make typecheck`, and commit this group
