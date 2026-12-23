# 17. Python 3.13 production runtime

Date: 2026-12-23

## Status

Accepted

## Context

Development and the test suite run on Python 3.13 (hatch `default` and `test` environments,
Python 3.13 installed with uv), but production still ran Python 3.12: the Docker builder was
`python:3.12-slim` and the runtime was `mcr.microsoft.com/playwright/python:v1.55.0-noble`, whose
Ubuntu noble base provides Python 3.12. Project metadata now sets `requires-python = ">=3.13"`,
so production must match the supported interpreter.

The two Docker stages must move together: the builder produces cp313 wheels and the runtime
installs them offline with `--no-index --no-deps`, so a builder/runtime interpreter mismatch
would hand cp313 wheels to Python 3.12.

The official Playwright Python images do not provide Python 3.13. The `*-noble` line (including
`v1.55.0` and `v1.66.1`) ships Ubuntu noble's Python 3.12, and the `*-resolute` line targets
Ubuntu 26.04's Python 3.14. The only consumer of Playwright in this project is
`kindle_gcal.capture`, which launches `p.chromium`; Firefox and WebKit are never launched, and
`kindle_gcal` remains disabled and unfixed by design.

## Decision

- Python 3.13 is the minimum supported interpreter and the production version. `pyproject.toml`
  sets `requires-python = ">=3.13"` and carries the `Programming Language :: Python :: 3.13`
  classifier; `README.md` and `AGENTS.md` name Python 3.13+.
- Both Docker stages use the shared Debian base `python:3.13-slim-bookworm`, so the builder's
  cp313 wheels match the runtime ABI and the Debian release is explicit rather than drifting
  with the mutable `python:3.13-slim` tag.
- The runtime no longer inherits a Playwright base image. After the offline wheel install, the
  runtime runs `playwright install --with-deps chromium` with `PLAYWRIGHT_BROWSERS_PATH=/ms-playwright`,
  using the `playwright` wheel pinned in `pyproject.toml` (currently 1.66.1) so the Python package
  and the installed browser revision come from the same release. Only Chromium is installed.
- The `PLAYWRIGHT_VERSION` build arg is removed from the Dockerfile and `docker-compose.yml`.

## Consequences

- Production runs Python 3.13 and the image carries its own Chromium rather than inheriting one
  from a base image; the image build owns the browser install.
- The Playwright browser and system dependencies are fetched at image-build time, so an image
  build reaches the network for browsers as well as wheels. A pinned `bookworm` release ages out
  visibly: the build fails on it, and a different base would require revisiting this record.
- `kindle_gcal` stays disabled and unfixed, but its Playwright screenshot path remains viable
  because Chromium is present.
- Rollback for a bad production deploy is the previous image and the previous pins; persisted
  state and configuration formats are unchanged.

## Alternatives rejected

- Staying on the Playwright `noble` image: production would remain Python 3.12.
- The Playwright `resolute` image: it targets Python 3.14, not 3.13.
- Installing all Playwright browsers: image bloat with no current caller.
- Installing no browser binaries: `kindle_gcal` could not run when repaired.
- Pinning the bare `python:3.13-slim` tag: the Debian release would drift between builds.
