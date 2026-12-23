# 13. Run plugins off the API event loop

Date: 2026-12-22

## Status

Accepted (amended)

Amended on 2026-12-24: the premise that there is no running event loop to schedule onto under
thread execution was wrong. Rocketry 2.5.1's `Task._run_as_thread` starts a worker thread that
runs `asyncio.run(self._run_as_async(...))`, so a synchronous task function executes with a
running event loop already on its thread. Calling `asyncio.run` directly from a task function
consequently raised `RuntimeError: asyncio.run() cannot be called from a running event loop` in
every scheduled kindle_gcal run since this record was written. Task functions must not call
`asyncio.run` directly; `run_coro_blocking` in `informa.lib.utils` runs coroutines to completion
on a fresh loop thread.

## Context

Record `0003` describes scheduled synchronous plugin work running on the same event loop as
uvicorn. A slow plugin therefore prevents health, admin, and CLI-over-HTTP requests from making
progress. Record `0005` also describes `InformaPlugin.execute` changing the process working
directory for the duration of `main`, which is unsafe once other threads can run concurrently.
`kindle_gcal.main` schedules its screenshot without awaiting it, so state can be saved before the
image exists. No execution ownership prevents a scheduled and interactive run of one plugin from
overlapping.

## Decision

- Rocketry uses its native `execution='thread'` setting for scheduled tasks. Plugin work runs in
  worker threads rather than through a hand-registered coroutine wrapper around
  `asyncio.to_thread`, leaving task lifecycle and termination with the scheduler.
- Plugins do not depend on the process working directory. `execute` does not call
  `contextlib.chdir`; state and configuration directories resolve to absolute paths, and the slsk
  cache is written beneath the plugin's state directory.
- `kindle_gcal.main` completes `capture` with `run_coro_blocking` before returning. A successful
  state transition consequently means that the screenshot exists.
- `InformaPlugin.execute` holds a per-plugin lock. A concurrent second execution raises
  `PluginAlreadyRunning` rather than waiting indefinitely; the CLI contract maps this to HTTP 409.

These decisions replace the loop-resident execution and working-directory behaviour recorded in
`0003` and `0005`. They reject both loop-resident synchronous execution and a bespoke coroutine
wrapper that would reproduce Rocketry's existing thread support.

## Consequences

- Health checks, admin operations, and CLI requests can progress while a plugin is busy.
- Plugin code can no longer use a directory change to establish where its files live; relative
  paths inside `main` resolve against the server's actual working directory only.
- The Kindle task takes the time required to finish its capture, but cannot report success before
  the output is complete.
- A client timeout does not cancel server work. A caller who retries while that work continues can
  receive `PluginAlreadyRunning` instead of starting duplicate side effects.
- Existing code that assumed no other thread ran during `main` must be reviewed for other shared
  state; the working-directory assumption is removed here rather than preserved.
