# record-current-architecture — recommended test plan

This change adds documentation only. It introduces no runtime behaviour, production-code guard, or
new automated-test path. Verification therefore combines the repository gate with structural checks
and a record-by-record evidence review.

## Repository gate

Run from the repository root:

1. `make lint` — expected to pass without modifying files.
2. `make check` — expected to pass.
3. `make test` — expected to pass; the implementation run passed 115 tests.
4. `git diff --check` — expected to produce no output.

`make typecheck` was skipped for every group because no file under `informa/` changed. It was not a
passing check for this change. The coverage slots are not declared in `PROJECT.md`; no review-fix
coverage check applies. No invariants index is declared, so no invariant rows were checked
mechanically.

## ADR structure and index audit

Run this script and expect `all-ten-records-and-index-rows-verified`:

```sh
python3 - <<'PY'
from pathlib import Path
root = Path('docs/decisions')
index = (root / 'README.md').read_text()
for number in range(3, 13):
    path = next(root.glob(f'{number:04d}-*.md'))
    text = path.read_text()
    normalized = ' '.join(text.split())
    for marker in (
        'Date: 2026-12-22', '## Status\n\nAccepted', '## Context', '## Decision',
        '### Reconstructed alternatives', '## Consequences',
    ):
        assert marker in text, (path, marker)
    assert 'no reason is recorded' in normalized, path
    assert index.count(f'| [{number:04d}](') == 1, number
    row = next(line for line in index.splitlines() if line.startswith(f'| [{number:04d}]('))
    assert row.endswith('| Accepted |'), (number, row)
print('all-ten-records-and-index-rows-verified')
PY
```

Also search the new records for stale line citations and prescriptive language:

```sh
rg '\.(py|md|toml|ya?ml):[0-9]+' docs/decisions/00*.md
rg '\b(should|shall|must)\b' docs/decisions/00{03,04,05,06,07,08,09,10,11,12}-*.md
```

Both commands should produce no matches. The second deliberately excludes existing records `0001`
and `0002`, which are outside this change.

## Evidence review

Read each record against the symbols and files it names. In particular:

| Record | Evidence to recheck |
|---|---|
| `0003` | `informa.cli.start`, `informa.main.start`, `Informa.__init__`, `Informa.enable_plugin`, Rocketry `Task._run_as_async`, and `kindle_gcal.main` |
| `0004` | `Informa.task`, `Informa.api`, `Informa.configure_cli`, `informa.main.start`, and `mp3` |
| `0005` | `StateBase`, `ConfigBase`, and `InformaPlugin`'s state/config load, execution, and write methods |
| `0006` | `Informa.init`, decorator-driven construction, `enable_plugin`, `disable_plugin`, and `cli_handler` |
| `0007` | `InformaPlugin.wrap_cli`, `InformaPlugin.cli_handler`, root CLI options, and admin request functions |
| `0008` | `mailgun.send`, `mailgun._send`, `raise_alarm`, `InformaPlugin.execute`, `publish_plugin_run_to_mqtt`, and `setup_mqtt` |
| `0009` | Module inspection in `InformaPlugin`, common-command setup, `mp3`, `dans.stats`, `tob.parse`, and `f1torrents` scheduled tasks |
| `0010` | Plugin config tests, `AppConfig` helpers, environment access in plugin modules, and `persist=True` writes |
| `0011` | `docker-compose.yml`, uvicorn proxy settings, the admin router, and the XDG disabled-list path |
| `0012` | `.gitmodules`, `pyproject.toml`, `.dockerignore`, `Dockerfile`, `.github/workflows/build.yml`, and host `uv` / `direct_url.json` metadata |

Historical claims should be checked with `git log` and `git show` for the commit IDs named in each
record. Confirm that alternatives are labelled reconstructed and that no commit title is presented as
a contemporary design debate.

Finally, read `changes/core-runtime-reliability/design.md` and confirm the standing records contain
the behaviours it plans to amend: shared-loop execution and `chdir`; CLI transport semantics;
non-atomic persistence and MQTT ordering; import and route lifecycle; and unconditional common
commands. Where its narrative generalises or predates the current code, the standing record's precise
statement is authoritative evidence for its later `/wf-update` review.

## Supplemental runtime evidence

During implementation, an isolated `InformaPlugin.write_state` probe under `/tmp/opencode` confirmed:
`Decimal` writes as a JSON string, `set` writes as an array, datetime writes with its offset, and
`Probe.from_dict(orjson.loads(...))` restores a fixed-offset `datetime.timezone` rather than the
original `ZoneInfo`. No repository state or production code was created by the probe.
