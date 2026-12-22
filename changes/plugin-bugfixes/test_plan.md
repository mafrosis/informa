# plugin-bugfixes — test plan

## Automated gate

```bash
make lint        # hatch fmt --preview; formats the source
make check       # ruff check informa
make test        # pytest suite (219 tests at implementation end)
make typecheck   # pytest --mypy informa; must stay green
```

## Targeted runs per fix

```bash
hatch run test:python -m pytest test/test_plugin_dans.py -q
hatch run test:python -m pytest test/test_plugin_tob.py -q
hatch run test:python -m pytest test/test_plugin_mp3.py -q
hatch run test:python -m pytest test/test_plugin_hsbc_statements.py test/test_plugin_westpac_statements.py -q
hatch run test:python -m pytest test/test_plugin_kindle_gcal.py -q
hatch run test:python -m pytest test/test_plugin_f1torrents.py -q
hatch run test:python -m pytest test/test_plugin_slsk.py -q
hatch run test:python -m pytest test/test_plugin_megadl.py test/test_plugin_tahbilk.py test/test_plugin_ha_releases.py -q
```

## Manual spot checks

1. `plugin dans stats` still renders after a run that prunes.
2. `plugin tob history` on a fresh state prints `No orders`.
3. `plugin mp3 art "Artist - Album"` prints `https://informa.mafro.net/mp3/art/<b64>`.
4. With `INFORMA_URL` set, the Kindle image refreshes from that host.
5. With `SLSKD_NUM_ALBUMS=abc`, slsk downloads one album per run rather than two.

## Coverage

`PROJECT.md` declares neither `{coverage}` nor `{coverage-gaps}`; no coverage profile was produced.
