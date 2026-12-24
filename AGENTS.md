# Agent Conventions for Informa

This document defines coding conventions and guidelines for AI agents working on the Informa project. These conventions ensure consistency, quality, and maintainability.

## Project Overview

Informa is a Python-based task scheduling and automation framework built on Rocketry. It features:
- Plugin-based architecture for modular functionality
- Scheduled task execution with Rocketry
- FastAPI-based REST API for management
- Click-based CLI interface
- State persistence with JSON
- Configuration via YAML files
- MQTT integration for Home Assistant
- Google Workspace integrations (Gmail, Sheets)

## Python Version and Core Principles

- **Target Python version:** 3.13+
- **Build system:** Hatchling with uv installer
- **Package management:** All dependencies in `pyproject.toml` (never `requirements.txt`)
- **Linting/Formatting:** Ruff with configuration in `ruff.toml`
- **Type checking:** mypy with strict type hints
- **Testing:** pytest with pytest-sugar and pytest-mypy

## Code Quality Standards

### 1. Type Hints
- **Always use type hints** for function parameters and return values
- Use **PEP585** (standard collections) and **PEP604** (union types with `|`) conventions:
  ```python
  # Good
  def process_items(items: list[str] | None = None) -> dict[str, int]:
      pass
  
  # Bad
  from typing import List, Dict, Optional, Union
  def process_items(items: Optional[List[str]] = None) -> Dict[str, Union[str, int]]:
      pass
  ```
- Use `typing.TypeVar` for generic types when needed
- Leverage `from __future__ import annotations` if forward references are required

### 2. String Formatting
- **Use single quotes** for all strings and docstrings (not double quotes)
- **Use f-strings** for string formatting:
  ```python
  # Good
  message = f'Processing {count} items from {source}'
  
  # Bad
  message = 'Processing {} items from {}'.format(count, source)
  message = 'Processing %s items from %s' % (count, source)
  ```
- **Never use f-strings in logging functions**; use idiomatic string formatting:
  ```python
  # Good
  logger.info('Processing %s items from %s', count, source)
  
  # Bad
  logger.info(f'Processing {count} items from {source}')
  ```

### 3. Docstrings
- Use **Google-style docstrings** with single quotes
- Include type information for parameters and returns
- Example:
  ```python
  def extract_wines(item_url: str, order_line: OrderLine | None = None) -> list[Wine]:
      '''
      Extract the wines listed on a TOB product page
  
      Args:
          item_url: Product page URL
          order_line: Optional order line information for pricing
  
      Returns:
          List of Wine objects extracted from the page
  
      Raises:
          NoExtractionError: If wine data cannot be extracted
      '''
  ```

### 4. Function Design
- **Keep functions small:** Each function should do one thing well
- **Single Responsibility Principle:** Functions should have one clear purpose
- Use descriptive function names that indicate what they do
- Limit function parameters (prefer dataclasses for complex parameter groups)

### 5. Data Structures
- Use **list and dict comprehensions** for readability and efficiency:
  ```python
  # Good
  active_plugins = [p for p in plugins if p.enabled]
  
  # Avoid
  active_plugins = []
  for p in plugins:
      if p.enabled:
          active_plugins.append(p)
  ```
- Use **generators for large datasets** to save memory:
  ```python
  def process_messages():
      for msg in get_all_messages():  # Generator
          yield process(msg)
  ```

### 6. Error Handling
- **Implement robust error handling** when calling external dependencies
- **Avoid catching bare `Exception`**; catch only exceptions expected in the try block:
  ```python
  # Good
  try:
      resp = requests.get(url, timeout=5)
      resp.raise_for_status()
  except (requests.RequestException, requests.Timeout) as e:
      logger.error('Failed to fetch URL: %s', e)
  
  # Bad
  try:
      resp = requests.get(url, timeout=5)
  except Exception as e:
      logger.error('Something went wrong: %s', e)
  ```
- Respect the Ruff ignore rules in `ruff.toml` (e.g., TRY003, TRY400, TRY401)

### 7. Logging
- Use the **PluginAdapter** for plugin-specific logging
- **Avoid print statements** unless displaying CLI output to users
- Use appropriate log levels: DEBUG, INFO, WARNING, ERROR
- Never use f-strings in log calls (see String Formatting above)

### 8. Datetime Handling
- **Always pass a timezone** to `datetime.now()`:
  ```python
  from zoneinfo import ZoneInfo
  
  # Good
  now = datetime.now(ZoneInfo('Australia/Melbourne'))
  
  # Bad
  now = datetime.now()
  ```
- Use `arrow` for human-readable datetime formatting
- Use `pytz` for timezone handling when needed

### 9. Whitespace
- **Never change unrelated whitespace**
- Respect existing indentation style (spaces vs tabs)
- Follow PEP 8 for new code

## Informa-Specific Conventions

### Plugin Development

A plugin is a module in `informa/plugins/<name>.py`. The full authoring contract is in
`docs/decisions/0009-plugin-authoring-contract.md`; `0004`, `0006` and `0013`-`0018` cover the
surfaces it touches.

#### Registration

- A module becomes a plugin only when it runs `@app.task(...)` or `@app.api(...)` at import time.
  A module with only a Click group is imported but never registered, so its CLI never appears
  (`0004`, `0009`).
- Discovery imports every `informa/plugins/*.py`, converting dashes in the filename to underscores.
  Name the file and the CLI group after the plugin: `external_ip.py` ↔ `external-ip`.
- A failed import is isolated: the plugin is rolled back and listed with its error while every
  other plugin still loads (`0016`). Check `informa --local admin list` for load errors.
- The `informa` on PATH must be an editable install of this repo (or the repo venv), or
  `informa plugin --help` shows the plugins from whenever it was last installed. Refresh it with
  `uv tool install --force --editable .`.

#### Module shape

```python
import logging
from dataclasses import dataclass, field

import click

from informa import app
from informa.lib import ConfigBase, PluginAdapter, StateBase
from informa.lib.plugin import InformaPlugin

logger = PluginAdapter(logging.getLogger('informa'))

@dataclass
class Config(ConfigBase):  # optional
    some_setting: str = 'default'

@dataclass
class State(StateBase):
    seen: list[str] = field(default_factory=list)

@app.task('every 12 hours')
def run(plugin):
    plugin.execute()

def main(state: State, config: Config | None = None) -> int:
    # Plugin logic here
    return processed_count

@click.group(name='my-plugin')
def cli():
    'My plugin CLI'

@cli.command
def current(plugin: InformaPlugin):
    'Inspect state without running the plugin'
```

- `logger = PluginAdapter(...)` is required: `execute` dereferences it (`0009`).
- `State` and `Config` are conventions, not requirements: discovery takes the first sorted
  subclass of `StateBase`/`ConfigBase` in the module (`0009`). Never import another plugin's
  `State`/`Config` into yours, or sorted inspection may select it.
- `main` accepts `state` first, and `config` only when the plugin declares a `Config`. An empty
  config file makes `execute` call `main(state)`, so give the config parameter a default if the
  file can be empty (`0010`).
- `main` returns an integer item count. `execute` turns `None` into `1`, but never rely on that.

#### Scheduled execution

- The scheduled wrapper should call `plugin.execute()`. It loads state and config, runs `main`
  under the plugin's execution lock, persists state and publishes telemetry (`0003`, `0013`,
  `0015`).
- `execute` alarms on `AppError`, dataclasses `ValidationError` and unexpected exceptions, then
  records `last_run`/`last_count` on success (`0008`, `0014`).
- A task that writes state without `execute` must hold `plugin.execution_guard()` across its whole
  load-modify-write sequence, or it can race a scheduled run (`0018`).
- Scheduled work runs in Rocketry worker threads. Do not rely on the process working directory or
  mutate process-global state (environment variables, `sys.stdout`, logger levels) without scoping
  and restoring it (`0013`, `0018`).
- Task functions run with a running event loop on their thread (Rocketry's `_run_as_thread` wraps
  the task function in `asyncio.run`); use `informa.lib.utils.run_coro_blocking` to run a coroutine
  to completion, never `asyncio.run` directly (`0013`).

#### State and configuration

- `State` is JSON at `<STATE_DIR>/informa.plugins.<name>.json`; `Config` is YAML at
  `<CONFIG_DIR>/informa.plugins.<name>.yaml` (`0005`).
- `STATE_DIR` defaults to `./state`, `CONFIG_DIR` to `./config` and `TEMPLATE_DIR` to `./templates`.
  Resolve every path against these absolute directories; never call `os.chdir` (`0013`).
- State is written atomically — after a successful run, and best-effort on a caught run failure
  with readable state (error metadata only, never a failed `main`'s partial work; `0019`). An
  existing but invalid state file raises `StateJsonDecodeError` instead of resetting (`0015`), and
  an unreadable file is not replaced by failure recording.
- Do not read state at import time; `load_state()` is on demand (`0015`).

#### Querying plugin failures

- A run failure caught by `InformaPlugin.execute` is recorded in the plugin's state as
  `last_error` / `last_error_at` on `StateBase` (`0019`); a later successful run clears both.
- Quickest check: `informa plugin <name> last-run`, which prints
  `Last error: <class>: <message> (<when>)` when one is recorded.
- `admin list` marks the failure in its status column (`Enabled (last run failed)`); the message
  itself is in the API payload — `GET /admin/plugins` rows carry `last_error` and `last_error_at`.
- MQTT carries a retained `informa/<plugin>/last_error` topic, readable after the fact:
  `mosquitto_sub -t 'informa/+/last_error' -v`.
- The raw record is in the state file, and the server log carries the full traceback (`raise_alarm`
  logs `exc_info` at every level).
- Not recorded: a scheduled wrapper that bypasses `execute` (those alarm through Rocketry's central
  handler), and a `main` that returns `0` after logging a missing-config condition — that is a
  successful run to the framework, so raise `AppError` instead when configuration is required.

#### CLI commands

- Define one Click group per plugin; the group name is what `informa plugin` lists (`my-plugin`,
  with `my_plugin` accepted as an alias).
- Every custom command callback must take `plugin: InformaPlugin` as its first parameter, or
  `configure_cli` drops the command at load with a logged error (`0016`). The dispatcher injects the
  plugin; do not add `@click.pass_obj`, which hides that parameter.
- `run` and `last-run` are added automatically only when the module defines `main` (`0016`).
- Commands normally execute on the server over HTTP. Use `click.echo` for user-visible output:
  stdout is captured per request and returned to the client, while return values are discarded
  (`0007`, `0014`, `0018`).

#### API routes

- `@app.api(router)` attaches a FastAPI `APIRouter`; the prefix should match the plugin name.
- API-only plugins need neither `main` nor a scheduled task (`0004`).

#### Testing

- Add `test/test_plugin_<name>.py` covering `main`, its failure paths and a state round trip.
- Contract tests walk every registered plugin, so a new plugin must satisfy the CLI signature and
  `main` conventions, not just its own tests (`0016`).
- Run `make test`, `make check`, `make lint` and `make typecheck` before committing.

### Error Handling in Plugins

- Use `raise_alarm()` for critical errors that need attention
- Handle expected exceptions gracefully with appropriate logging
- The plugin execution wrapper catches:
  - `AppError` (application-specific errors)
  - `ValidationError` (dataclass validation)
  - Generic exceptions (logged as unhandled)

### Dependencies

- Add to `pyproject.toml` under `[project.dependencies]`
- Pin major versions with `~=` or specific versions with `==`
- For Git dependencies, use: `package @ git+https://github.com/user/repo.git`
- Test dependencies go in `[tool.hatch.envs.test]`

### Testing

- Place tests in `test/` directory
- Use pytest with fixtures in `conftest.py`
- Fixtures for test data in `test/fixtures/`
- Run tests: `make test` or `hatch run test:test`
- Run type checking: `make typecheck` or `hatch run test:mypy`

### Code Style

- Format code: `make lint` or `hatch fmt --preview`
- Respect `ruff.toml` configuration:
  - Line length: 120 characters
  - Quote style: preserve (use single quotes)
  - Ignore rules are explicitly defined (see ruff.toml)

## Design Patterns

### 1. Dataclasses
- Use `@dataclass` for data structures
- Use `field(default_factory=list)` for mutable defaults
- Leverage `dataclasses-json` for (de)serialization

### 2. Object-Oriented Design
- Use inheritance where appropriate (StateBase, ConfigBase)
- Favor composition over inheritance for complex behaviors
- Use abstract base classes (`abc.ABC`) for interfaces

### 3. Async/Await
- Main application uses asyncio for concurrent task execution
- Plugin `main()` functions are synchronous (called from async context)
- Use `async`/`await` only when necessary for I/O-bound operations

### 4. Dependency Injection
- Plugins receive their configuration and state as parameters
- CLI command callbacks receive the `InformaPlugin` as their first argument from the dispatcher; do not use `@click.pass_obj`
- FastAPI handles dependency injection for API routes

## External Integrations

### Google Workspace
- Use service account credentials from `GSUITE_OAUTH_CREDS` env var
- Use `gmsa` library for Gmail operations
- Use `gspread` for Google Sheets operations

### MQTT/Home Assistant
- Publish plugin state to MQTT topics
- Use autodiscovery for HA sensor configuration
- Broker: `MQTT_HOST`, defaulting to `trevor:1883`

### Web Scraping
- Use `requests` with proper timeouts (default: 5 seconds)
- Use `beautifulsoup4` for HTML parsing
- Use `playwright` for JavaScript-rendered pages
- Include User-Agent headers with `fake-useragent`

## Common Gotchas

1. **Module names:** Convert dashes to underscores in plugin file names
2. **Plugin naming:** Full plugin names are `informa.plugins.{name}`
3. **Registration:** A Click group alone does not register a plugin; it needs `@app.task` or `@app.api`
4. **Stale CLI:** A new plugin missing from `informa plugin --help` usually means the `informa` on PATH is an old install; refresh it with `uv tool install --force --editable .`
5. **State persistence:** State is saved after successful execution, and a caught run failure with readable state persists only error metadata (`last_error`/`last_error_at`, `0019`); plugin-owned fields keep their last durable values on failure
6. **Config reload:** Configuration is reloaded on every plugin execution; an empty config file calls `main(state)` without a config
7. **Working directory:** The server does not change directory; resolve paths against `STATE_DIR`, `CONFIG_DIR` and `TEMPLATE_DIR`
8. **Return values:** Always return an integer from `main()`, never None
9. **CLI arguments:** The first callback parameter must be the `InformaPlugin`, which the dispatcher passes

## Commands Reference

```bash
# Start Informa server
informa start --host 127.0.0.1 --port 3000

# Start with specific plugins
informa start --plugins tob,kindle_gcal

# List plugins (add --local to inspect this checkout instead of a server)
informa --local admin list

# Enable/disable plugins
informa --local admin enable plugin_name --persist
informa --local admin disable plugin_name --persist

# Run plugin CLI commands
informa plugin {plugin_name} {command}
informa plugin {plugin_name} last-run
informa plugin {plugin_name} run

# Development
uv tool install --force --editable .  # Refresh the CLI after adding a plugin
make lint      # Format code with ruff
make check     # Ruff lint checks
make typecheck # Run mypy type checking
make test      # Run pytest
make dist      # Build distribution
```

## Resources

- Rocketry: https://rocketry.readthedocs.io/
- FastAPI: https://fastapi.tiangolo.com/
- Click: https://click.palletsprojects.com/
- Ruff: https://docs.astral.sh/ruff/
