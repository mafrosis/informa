# plugin-bugfixes — design

## Context

The core contracts (`0013`–`0016`) and the typecheck gate are in place; this change is plugin-level
only. Each defect below was found in the 2026-12-19 review and deferred from
`core-runtime-reliability`, and each has been re-verified against the current tree: `dans.main`
carries `history_item` across products and `add_to_history` keeps items no older than
`now + 400 days` (so nothing is ever pruned); `tob.main` returns `None` on a Gmail failure,
`parse_email` dereferences a possibly-missing `#body_content_inner` and lets `NoExtractionError`
escape its item loop (the email stays unread, so the alarm repeats every 12 hours); `mp3` returns
a `FileResponse` into a deleted `TemporaryDirectory` and globs `**/{query}` unescaped;
`hsbc_statements._capture_transto_logging` adds a handler it never removes;
`kindle_gcal.capture` hardcodes `localhost:3000`; `f1torrents` matches `'02' in filename` (a
substring of `2025`), calls `plugin.load_config()` outside `execute`, and opens SCGI sockets with
no timeout; `slsk.view_files` reads a possibly-`None` cache path and the `SLSKD_NUM_ALBUMS`
fallback is 2 while the default is 1; `megadl` interpolates a possibly-`None` directory into the
SSH command; `ha_releases` uses a bare `except`; `tahbilk` returns `None` on request failure and
dereferences optional `h4`/price elements.

## Goals / Non-Goals

**Goals**: every listed defect fixed with a red-first test; no new mechanisms beyond the shared
log-capture helper; plugin state stays backward-compatible.

**Non-Goals**: core runtime work; authentication; slsk path semantics; the `tob` pack-in-pack
edge; changing alert windows or schedules; the `dans` stats output format.

## Decisions

1. **`dans` resets the alert lookup per product and prunes by age.** `history_item` is reset to
   `None` at the top of each product iteration, and `add_to_history` keeps items with
   `ts > now - 400 days`. *Alternative rejected*: keying the alert cache by product id — more
   state reshaping than the leak needs.
2. **`tob` distinguishes "nothing to do" from "processed".** `main` returns 0 when Gmail is
   unreachable; `parse_email` returns `None` when the body is missing or extraction fails, and
   `main` alarms only when the message id is not already in the new `failed_extractions` state
   list, then records it — whether the failure arrives as a raised `NoExtractionError` or a `None`
   result. The email stays unread so a later fix can retry it, without an alarm every 12 hours.
   *Alternative rejected*: marking failed messages read — loses the email.
3. **`mp3` serves artwork from bytes and escapes glob metacharacters.** The endpoint returns a
   `Response` with the image bytes and the tag's MIME type instead of a file inside a
   `TemporaryDirectory` that is closed before Starlette reads it; album-name globbing wraps each
   glob metacharacter (`*?[]`) in a character class so `[320]` matches literally. The `art` CLI
   command prints the deterministic artwork URL. *Alternative rejected*: writing artwork to the
   state directory — leaves files behind for no benefit.
4. **Log capture moves to `informa.lib.utils.capture_plugin_logs`.** A contextmanager that adds a
   handler to a named logger and always removes it; hsbc adopts it and westpac switches to it,
   removing the duplicated implementations. *Alternative rejected*: fixing only hsbc's helper —
   leaves the duplication that caused the leak.
5. **`kindle_gcal` builds its capture URL from `INFORMA_URL`.** Default `http://localhost:3000`
   keeps current behaviour; the docker deployment already serves on port 3000. `INFORMA_URL` is an
   addition to the environment-variable configuration described by record `0010`, not a change to
   it.
6. **`f1torrents` tightens the priority rule, guards the missing config, and bounds SCGI.** The
   rule matches `.02.` (the session-part marker) instead of `02`; `fetch_f1_calendar` catches
   `PluginRequiresConfigError` and returns `None` so `run` neither raises nor alarms; the SCGI
   transport sets a bounded socket timeout constant. *Alternative rejected*: moving
   `add_torrents`' state writes into `execute` — changes what the task does for no defect.
7. **Small guards in slsk, megadl, ha_releases and tahbilk.** Missing slsk cache prints a message;
   `SLSKD_NUM_ALBUMS` falls back to 1; `megadl` warns and returns 0 when `MEGADLZ_DIR` is unset;
   `ha_releases` catches `Exception` instead of a bare `except`; `tahbilk` returns 0 on request
   failure and skips products missing their `h4` or price element.

**Record obligations**: every decision here is local to the plugin it fixes — none constrains a
future change, none is evidenced by an absence, and none reverses an accepted record. `0010` and
`0012` are already amended; `INFORMA_URL` is an addition to the configuration model `0010`
describes, and the `tob` state field is additive with a default. No record is owed and none is
made false; `{invariants-index}` is not declared, so no index rows were checked mechanically.

## Risks / Trade-offs

- [The `.02.` rule could miss a differently-formatted session part] → it matches the naming
  pattern the task docstring describes (`02.Race.Session`, `02.Qualifying.Session`), and the test
  pins both a true match and the year false-positive it removes.
- [`failed_extractions` grows unbounded for permanently broken emails] → one entry per failed
  message; pruning it is not worth state churn, and entries are harmless after a fix lands.
- [Serving artwork from bytes loads the image into memory per request] → artwork files are small;
  the endpoint is single-user.
- [The shared log-capture helper changes westpac's import surface] → westpac's existing tests pin
  its behaviour and must stay green.
- [`INFORMA_URL` unset in the docker deployment] → the default keeps today's behaviour.

## Migration Plan

None needed: no deployment order, no state migration (`failed_extractions` defaults to empty and
old state files load unchanged). Rollback is reverting the change's commits.

## Open Questions

None. The `.02.` rule is the one judgement call worth a second look at proposal review; the rest
are mechanical corrections with tests.
