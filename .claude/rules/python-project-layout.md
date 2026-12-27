---
paths:
  - "**/*.py"
  - "pyproject.toml"
---

# Project Layout Standards

**Updated:** 2026-12-01

## PL-PL-1: Source Layout

**Statement**: Use the `src/` layout. All package code lives under `src/<package>/`.
Tests live in `tests/` at the project root. See
[PL-TT-8](python-testing.md#pl-tt-8-lay-out-tests-by-kind) for layout by kind.

**Layout**:

```text
<project>/
  pyproject.toml
  uv.lock
  Makefile
  src/<package>/
    __init__.py         # Public API (__all__)
    __main__.py         # CLI entry point
    py.typed            # PEP 561 marker
    cli.py              # Typer app
    server.py           # FastMCP server
    core.py             # Core logic
    types.py            # Protocols, dataclasses, type aliases
    commands/           # (optional) Command functions
  tests/
    unit/<package>/
      test_core.py
  CLAUDE.md
  CHANGELOG.md
  README.md
```

**Criterion**:

- Pass: code under `src/<package>/`; tests under `tests/`
- Fail: flat layout (package at repo root); tests mixed with source

**Tooling**:

- Check: `test -d src/` and `test -d tests/`

## PL-PL-2: pyproject.toml Required Sections

**Statement**: Every `pyproject.toml` must include `[project]` with name, version,
description, requires-python, authors, and license. Must include `[project.urls]`
with Homepage, Repository, and Bug Tracker. Must use hatchling build backend.

**Naming**: PyPI package uses `punt-<name>` prefix. CLI entry point uses the
short name. Python import uses underscores.

| Repo | PyPI | CLI | Import |
|------|------|-----|--------|
| quarry | `punt-quarry` | `quarry` | `quarry` |
| biff | `punt-biff` | `biff` | `biff` |
| langlearn-tts | `punt-langlearn-tts` | `langlearn-tts` | `langlearn_tts` |

**Criterion**:

- Pass: all required sections present; punt- prefix on PyPI name
- Fail: missing version, description, or URLs; no punt- prefix

**Tooling**:

- `punt repo audit` checks pyproject.toml compliance

## PL-PL-3: Test Structure

**Statement**: Follow [PL-TT-8](python-testing.md#pl-tt-8-lay-out-tests-by-kind).
For example, unit tests for `src/<package>/core.py` live in
`tests/unit/<package>/test_core.py`.

**Criterion**:

- Pass: unit and component tests have a directory matching their source package
- Fail: unit and component tests are grouped by entry point rather than source package

**Tooling**:

- `uv run pytest --co -q` — zero collected = fail
