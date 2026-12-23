# 3. Async plugin model on Rocketry

Date: 2026-12-22

## Status

Accepted (amended)

Amended by [0013](0013-run-plugins-off-the-api-event-loop.md): scheduled synchronous plugin work
no longer runs on the loop shared with uvicorn — Rocketry is configured `execution='thread'` and
`TestInformaInit.test_rocketry_config` now pins that instead of async execution. The standing
exception for `kindle_gcal.main` is also gone: it now completes `capture()` with
`run_coro_blocking` on a fresh loop thread before returning.

## Context

Informa combines scheduled plugin execution and an HTTP API in one Python process. Before this
record, the execution boundary between those two responsibilities existed only in the implementation.
This is a retrospective account of the standing architecture, not a claim that it was selected after a
documented comparison.

The current evidence is `informa.cli.start`, `informa.main.start`, `Informa.__init__`,
`Informa.task`, `Informa.enable_plugin`, `InformaPlugin.execute`, and Rocketry 2.5.1's
`Task._run_as_async`. Git history shows `c37031f` switching Rocketry to asyncio and `7b5d0f1`
moving task registration to server start, but records no contemporary rationale or performance
measurement.

## Decision

- The `start` CLI command calls `asyncio.run(informa.main.start(...))`. `informa.main.start`
  constructs a uvicorn `Server` with `loop='asyncio'` and gathers `Server.serve()` and
  `app.rocketry.serve()` on the same event loop.
- Rocketry is configured with `execution='async'`, `ZoneInfo('Australia/Melbourne')`, and
  `cycle_sleep=10` in `Informa.__init__`.
- `@app.task` lazily creates an `InformaPlugin` and appends `InformaTask` metadata. It does not
  register a Rocketry task at import time. `Informa.enable_plugin` later calls
  `rocketry.session.create_task`, passing the plugin object as a task parameter.
- Under the pinned Rocketry implementation, a non-coroutine task is called directly by
  `Task._run_as_async`, without an executor. A synchronous scheduled wrapper therefore runs
  `InformaPlugin.execute` and the plugin's synchronous `main` on the loop shared with uvicorn.
- This loop-resident rule is specific to the scheduled Rocketry path. Synchronous FastAPI endpoint
  functions, including the generated CLI handler, use FastAPI's synchronous-handler threadpool.
- `kindle_gcal.main` is a standing exception to completion being synchronous from the caller's
  perspective: it schedules `capture()` with `asyncio.ensure_future` and returns without awaiting
  it. `InformaPlugin.execute` can consequently update, publish, and save state before capture has
  completed.

### Reconstructed alternatives

A separate scheduler and API process, explicit worker threads or processes, or a different scheduler
would put different boundaries around plugin work. None is the standing design. These alternatives
are reconstructed from the current execution boundary; the inspected history contains no record that
they were compared, and no reason is recorded for the original Rocketry selection.

## Consequences

- One process and one loop keep deployment small, but a busy synchronous plugin `main` prevents
  loop-dependent HTTP progress, including health, admin, and CLI-over-HTTP requests.
- Code cannot infer that every synchronous HTTP handler has the same blocking behaviour as a
  scheduled task: FastAPI may run that handler in its threadpool while Rocketry runs a task on the
  loop.
- Deferred registration means importing a plugin defines its schedule, while enabling it controls
  whether Rocketry actually owns a task.
- The unawaited Kindle capture can outlive the state transition that appears to describe its run.
- `TestInformaInit.test_rocketry_config` pins async execution and the ten-second cycle, but checks
  only that the timezone is a `ZoneInfo`. No test pins loop or thread identity; that account comes
  from the named implementation path.
