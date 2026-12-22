# plugin-bugfixes — tasks

## 1. dans

- [ ] 1.1 Add failing tests that alert suppression does not carry between products (a second product within target is alerted even when the first was alerted recently) and that `add_to_history` drops history older than 13 months while keeping recent items
- [ ] 1.2 Reset the alert lookup per product in `dans.main` and make `add_to_history` keep items with `ts > now - 400 days`; confirm the tests from 1.1 pass
- [ ] 1.3 Run `{gate}` including `make typecheck`, and commit this group

## 2. tob

- [ ] 2.1 Add failing tests that `tob.main` returns 0 when Gmail is unreachable, that `parse_email` returns `None` instead of raising when the email body is missing, that a `NoExtractionError` from the item loop returns `None` with the alarm recorded once per message id in the new `failed_extractions` state list, and that `plugin tob history` prints a message instead of raising on empty state
- [ ] 2.2 Implement the four guards and the `failed_extractions` state field, alarm only for message ids not already recorded, and confirm the tests from 2.1 pass
- [ ] 2.3 Run `{gate}` including `make typecheck`, and commit this group

## 3. mp3

- [ ] 3.1 Add failing tests that `get_mp3_album_art` streams embedded artwork bytes with the tag's MIME type without a temporary directory, that an album name containing glob metacharacters (for example `Facelift [320]`) is found, and that the `art` CLI command prints the artwork URL rather than a Python object
- [ ] 3.2 Implement the byte response, a glob-metacharacter escaper used by `find_album_path`, and the URL-printing `art` command; confirm the tests from 3.1 pass
- [ ] 3.3 Run `{gate}` including `make typecheck`, and commit this group

## 4. hsbc_statements and westpac_statements

- [ ] 4.1 Add a failing test that capturing transto logs twice in one process leaves no duplicate handlers on the `transto` logger, and that the helper always removes the handler it added
- [ ] 4.2 Move the log-capture contextmanager to `informa.lib.utils.capture_plugin_logs`, use it from `hsbc_statements`, switch `westpac_statements` to it, and confirm the tests from 4.1 and the existing westpac suite pass
- [ ] 4.3 Run `{gate}` including `make typecheck`, and commit this group

## 5. kindle_gcal

- [ ] 5.1 Add a failing test that the capture URL is built from `INFORMA_URL` with the `http://localhost:3000` default, rather than hardcoded
- [ ] 5.2 Extract a `capture_url` helper used by `capture` and confirm the test from 5.1 passes
- [ ] 5.3 Run `{gate}` including `make typecheck`, and commit this group

## 6. f1torrents

- [ ] 6.1 Add failing tests that the priority rule matches a `.02.` session part and does not match a filename containing only `2025`, that `run` returns `None` without raising when the plugin config file is missing, and that the SCGI transport times out a silent connection
- [ ] 6.2 Implement the `.02.` rule, the `PluginRequiresConfigError` guard in `fetch_f1_calendar`, and a bounded socket timeout in `SCGITransport`; confirm the tests from 6.1 pass
- [ ] 6.3 Run `{gate}` including `make typecheck`, and commit this group

## 7. slsk

- [ ] 7.1 Add failing tests that `view_files` and `view_completed` print a message instead of raising when the user has no cached file, and that an invalid `SLSKD_NUM_ALBUMS` falls back to 1
- [ ] 7.2 Implement the cache guards and the fallback, and confirm the tests from 7.1 pass
- [ ] 7.3 Run `{gate}` including `make typecheck`, and commit this group

## 8. megadl, ha_releases and tahbilk

- [ ] 8.1 Add failing tests that `megadl.main` warns and returns 0 when `MEGADLZ_DIR` is unset, that `ha_releases` returns `None` without a bare except when the page has no version element, and that `tahbilk` returns 0 on request failure and skips products missing their title or price elements
- [ ] 8.2 Implement the three guards and confirm the tests from 8.1 pass
- [ ] 8.3 Run `{gate}` including `make typecheck`, and commit this group
