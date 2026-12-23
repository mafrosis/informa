# 12. Vendored libraries and distribution

Date: 2026-12-22

## Status

Accepted (amended)

Amended by `0017-python-313-production-runtime`: both Docker stages use the shared
`python:3.13-slim-bookworm` base and the runtime installs Playwright Chromium itself, so the
sentences naming the `python:3.12-slim` builder and the Playwright-based runtime stage image no
longer hold.

Amended by the operator documentation of `core-runtime-reliability` (commit `e8dc906`): the
README's Operating section now documents the `uv tool` installation procedure and its snapshot
caveat, so the sentence above saying no such procedure is documented no longer holds.

## Context

`gmsa` and `transto` exist both as local submodules and as project Git dependencies. Development,
Docker builds, and the host's installed CLI do not resolve those libraries through the same path.

This retrospective record uses `.gitmodules`, `pyproject.toml`, `.dockerignore`, `Dockerfile`,
`.github/workflows/build.yml`, `README.md`, and the host's `uv` receipt and installed
`direct_url.json` metadata. History shows local submodules in `7c7aaf6`, Git dependencies for
non-editable installs in `a002b2a`, and the wheel-stage Docker build in `580292e`. No single
reproducibility or distribution rationale is recorded.

## Decision

- `.gitmodules` defines local `gmsa` and `transto` submodules. Hatch's default-environment
  pre-install commands run `uv pip install -e transto` and `uv pip install -e gmsa`, so development
  uses those local checkouts editably.
- Project metadata also declares `gmsa @ git+https://github.com/mafrosis/gmsa.git` and
  `transto @ git+https://github.com/mafrosis/transto.git` without tags or commit hashes. Resolving
  project dependencies afresh therefore selects remote Git revisions rather than using the
  submodule gitlinks as constraints.
- `.dockerignore` excludes both submodule directories. The Docker build cannot package those local
  checkouts and instead resolves their unpinned Git dependencies.
- Docker's builder is `python:3.12-slim`. Its `pip wheel` invocation uses `--wheel-dir /dist` and
  `--no-build-isolation`, without `--no-deps`, so `/dist` contains the application and resolved
  dependency wheels.
- The Playwright-based runtime stage copies `/dist` and installs its wheels with `--no-index` and
  `--no-deps`. Dependency resolution has already happened in the builder; runtime installation is
  offline and uses only those wheels.
- CI checks out without enabling submodules and builds/pushes the Docker image. The workflow has no
  test or typecheck step.
- The current host's Informa CLI is a `uv tool` installation sourced from this checkout. Its
  `direct_url.json` has no editable marker and the package is copied into the tool environment, so
  the executable uses a snapshot rather than tracking subsequent checkout changes.
- That tool environment's `gmsa` and `transto` metadata identifies remote Git commits, not the local
  submodule paths; at the time of this record those commits differ from the checkout's gitlinks.
  The repository README documents Hatch for development, not an Informa `uv tool` installation
  procedure.

### Reconstructed alternatives

Building Docker from the local submodules, constraining Git dependencies to the gitlink revisions,
or installing the host CLI editably would align some or all environments with the checkout. None is
the standing distribution path. These alternatives are reconstructed from the observed metadata;
the inspected history records no comparison, and no reason is recorded for allowing the paths to
differ.

## Consequences

- Hatch development, a Docker image, and the host CLI can run different `gmsa` and `transto`
  revisions even when invoked from the same repository checkout.
- Unpinned Git dependencies make a fresh non-editable build depend on the remote repositories' state
  at resolution time rather than only on the Informa commit being built.
- The two-stage build avoids runtime dependency resolution, but does not make builder resolution
  reproducible.
- The host CLI does not automatically reflect edits to the checkout; its snapshot and its vendored
  dependency revisions are installation-time state.
- CI can publish an image without exercising the Python tests or typecheck and without using the
  repository's submodule revisions. No test pins these packaging and installation claims; the Docker
  and host metadata are their evidence.
