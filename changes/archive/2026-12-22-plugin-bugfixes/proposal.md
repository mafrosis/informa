# plugin-bugfixes

## Why

The `core-runtime-reliability` change fixed the core contracts, but the plugin-level defects found
in the same 2026-12-19 review were deliberately deferred: alert suppression leaking between Dan
Murphy's products and pruning that never prunes, TOB orders that alarm every 12 hours on a failed
extraction, mp3 artwork that cannot be served and album names it can never find, a HSBC log-handler
leak that grows every run, a Kindle capture that only works when the server listens on port 3000,
an f1torrents priority rule that matches every 2025 file, and a set of small return-value and
guard faults in slsk, megadl, ha_releases and tahbilk. Each is user-visible: duplicate or missing
alerts, broken CLI commands, or alarms that repeat forever.

## What Changes

- **dans**: alert history no longer leaks between products (a product never alerted could inherit
  another product's last-alert and be suppressed), and the 13-month prune actually removes old
  history.
- **tob**: a Gmail failure returns 0 instead of a phantom count of 1; a missing email body no
  longer raises `AttributeError`; a failed wine extraction is logged once per message instead of
  alarming on every 12-hour run while the email stays unread (tracked via a new
  `failed_extractions` state list); `plugin tob history` prints a message instead of a `KeyError`
  when there are no orders.
- **mp3**: embedded artwork is served from bytes instead of a `TemporaryDirectory` that is deleted
  before the response is sent; album names containing glob metacharacters (for example
  `Facelift [320]`) are found; `plugin mp3 art` prints the artwork URL instead of a Python object.
- **hsbc_statements**: the transto log-capture handler is removed after each import, via a shared
  contextmanager in `informa.lib.utils` that westpac_statements also adopts (no duplicate handlers
  accumulating across runs).
- **kindle_gcal**: the capture URL comes from `INFORMA_URL` (default `http://localhost:3000`)
  instead of a hardcoded `localhost:3000`.
- **f1torrents**: the session-part priority rule matches `.02.` instead of the substring `02`
  (which is inside `2025`, so every current-season file was marked high priority); a missing
  config file no longer raises outside `execute` and alarms every 15 minutes; the SCGI socket
  gets a bounded timeout.
- **slsk**: `view-files` and `view-completed` report a missing cache instead of raising
  `TypeError`; the `SLSKD_NUM_ALBUMS` fallback is 1, matching the documented default.
- **megadl**: the run is skipped with a warning when `MEGADLZ_DIR` is unset, instead of running
  `cd None && megadlz`.
- **ha_releases**: the version parse no longer uses a bare `except`.
- **tahbilk**: a request failure returns 0 instead of a phantom count of 1, and products missing
  their title or price elements are skipped instead of raising.

## Impact

- Affected: `informa/plugins/{dans,tob,mp3,hsbc_statements,kindle_gcal,f1torrents,slsk,megadl,ha_releases,tahbilk}.py`,
  `informa/lib/utils.py` (shared log-capture helper), `informa/plugins/westpac_statements.py`
  (adopts the shared helper), `tob`'s state gains a `failed_extractions` list, and the tests under
  `test/`.
- Dependencies: none added or changed.
- Gate: every task group touches `informa/`, so commits require `make typecheck`, which is green
  as of `core-runtime-reliability`.
- Operational: no deployment order needed; plugin state files written by the new code are readable
  by the old (`failed_extractions` is additive with a default).
- Deliberately out of scope: slsk remote-path semantics (documented in the core change's README
  section), the `tob` pack-in-pack extraction edge, the `hsbc` double mark-as-read (harmless),
  `slsk`'s one-second sleep between enqueues (acceptable under thread execution), endpoint
  authentication, and anything under `informa/` core beyond the shared helper. A further `dans`
  behavioural note — the exact 6-day alert window — is unchanged; only the leak and the prune are
  fixed.
