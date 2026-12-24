# persist-plugin-enablement — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-25

## Where it stands

propose ✓ · review-proposal — · implement 0/15 · review — · archive —

## Waiting on you

Nothing — the proposal is ready for review-proposal.

## Decisions and trade-offs

- [propose] Save enable and disable by default in the CLI and the admin endpoints, with `--no-persist` for a temporary change — over keeping `--persist` opt-in with a warning, because the user chose durable (record: 0017, to be written in task 2.6)
- [propose] Raise the "already" errors only when neither the running state nor the saved list would change — over silent success on every repeat, because the error is useful when it is true
- [propose] Write the saved list before changing the running state — over saving last, because a failed write would otherwise leave a change that is lost on restart
- [propose] Set `XDG_CONFIG_HOME=/state` in Compose — over resolving the path from `STATE_DIR` or `CONFIG_DIR` or adding a volume, because it needs no code change and leaves local paths alone
- [propose] Pin the Compose setting with a test — over documentation only, because record 0011 already documented the gap and it remained
- [propose] Leave atomic list writes, showing saved state in `admin list`, and the cause of the restarts out of scope — because none is needed for a disable to last

## Latest stage: propose

**Objective:** a plugin disabled at runtime stays disabled across server restarts and container recreation.
**Task groups:** 1. a persisted enable or disable always reaches the saved list (6 tasks); 2. durable by default, on storage that lasts (9 tasks).
**Breaking:** the default of `admin enable` / `admin disable` and of the endpoints behind them.
**Records:** creates 0017; amends 0006, 0010 and 0011.
**Skipped:** no invariants index is declared, so no invariant rows were considered. No gate was run, because no code changed.
**Not verified:** the cause was reproduced locally with a dummy plugin; the live deployment was not inspected.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-25 | propose | 3 artifacts written, 2 groups, 15 tasks | (this commit) |
