# tailscale-oauth — report

**Last stage:** propose · **Next:** review-proposal · **State:** running
**Updated:** 2026-12-23

## Where it stands

propose ✓ · review-proposal — · implement — · review — · archive —

## Waiting on you

Nothing — the flow is running or done.

## Decisions and trade-offs

- [propose] Exchange OAuth client credentials on every run with no token cache — over keeping the static API key or caching a one-hour token, because the task runs every 30 minutes and caching adds expiry state for little benefit
- [propose] Represent permanent failures as `TailscaleApiError`/`TailscaleAuthError` `AppError` subclasses and keep network/retryable HTTP failures on the `None`/0 path — over direct `raise_alarm` or a generic `AppError`, because the framework then alarms without advancing state while outages wait for the next run
- [propose] Test the authentication failure through `InformaPlugin.execute` — over `main`-only tests, because it proves the alarm is called and `last_run`/`last_count` do not advance
- [propose] Leave alarm throttling and auto-disable out of scope — over stateful suppression, because that is a separate operational design; a revoked client will email every 30 minutes until fixed
- [propose] Amend `0010-configuration-and-secrets` for the OAuth environment variables and owe no new durable record — because the decisions stay local to the Tailscale plugin and the existing alarm/configuration contracts stand

## Latest stage: propose

Proposed `tailscale-oauth`: replace `TAILSCALE_API_KEY` with a Tailscale OAuth client exchanged for a one-hour token each run, make missing/rejected credentials and permanent non-auth failures alarm through `AppError`, keep transient failures quiet, and cover the behavior at `main` and `InformaPlugin.execute`. One task group, four tasks. Deliberately out of scope: Gandi credential/silent-failure work, duplicate hostname collisions, missing-IPv4 devices, stale records, live-DNS reconciliation, and alarm throttling.

The project gate was not run for this proposal commit because it changes only Markdown artifacts under `changes/tailscale-oauth/`; no production code, tests, or dependencies changed.

## Log

| Date | Stage | Outcome | Commit |
|---|---|---|---|
| 2026-12-23 | propose | 3 artifacts written, 1 group, 4 tasks | (proposal commit) |
