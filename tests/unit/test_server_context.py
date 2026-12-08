"""Tests for punt_zspec.server_context."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from punt_zspec.server_context import ServerContext

if TYPE_CHECKING:
    from pathlib import Path


def _bare_context(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ServerContext:
    """Construct one real ServerContext for this test.

    Resets the singleton guard first: the real ``punt_zspec.server`` module
    already constructed the process's one ``ServerContext`` at import time
    (``tests/unit/test_server.py`` triggers that import), so without the reset
    every test here would trip the guard on a construction it never asked
    for. ``EnablementGate`` and ``ZSpecLuxSession`` are cheap and
    lazily-connecting to build for real (see their own docstrings) — no
    network touched by construction alone.
    """
    monkeypatch.setattr(ServerContext, "_constructed", False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    return ServerContext()


# ---------------------------------------------------------------------------
# project_dir
# ---------------------------------------------------------------------------


def test_project_dir_is_the_str_of_the_project_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ctx = _bare_context(monkeypatch, tmp_path)

    assert ctx.project_dir == str(tmp_path)


def test_project_dir_has_no_separate_stored_field(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``project_dir`` derives from ``_project_root`` on every call.

    ``__slots__`` is the proof there's no duplicate cached field — a second
    stored string would need its own slot.
    """
    ctx = _bare_context(monkeypatch, tmp_path)

    assert ServerContext.__slots__ == ("_gate", "_project_root", "_session")
    assert ctx.project_dir == str(ctx._project_root)  # pyright: ignore[reportPrivateUsage]


# ---------------------------------------------------------------------------
# construction order
# ---------------------------------------------------------------------------


def test_gate_is_constructed_before_session_and_wired_to_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The session's constructor needs the gate's ``is_open`` — gate goes first."""
    order: list[str] = []
    gate_instance = MagicMock(name="gate_instance")

    def _fake_gate(directory: Path, wire: object) -> MagicMock:
        del directory, wire
        order.append("gate")
        return gate_instance

    def _fake_session(is_open: object, entries: object) -> MagicMock:
        del is_open, entries
        order.append("session")
        return MagicMock(name="session_instance")

    monkeypatch.setattr("punt_zspec.server_context.EnablementGate", _fake_gate)
    monkeypatch.setattr("punt_zspec.server_context.ZSpecLuxSession", _fake_session)
    monkeypatch.setattr(ServerContext, "_constructed", False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))

    ServerContext()

    assert order == ["gate", "session"]


# ---------------------------------------------------------------------------
# singleton guard
# ---------------------------------------------------------------------------


def test_a_second_construction_in_the_same_process_raises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _bare_context(monkeypatch, tmp_path)

    with pytest.raises(RuntimeError, match="already constructed"):
        ServerContext()


def test_a_failed_construction_resets_the_guard_and_a_retry_can_succeed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A raise mid-``__new__`` must not brick the singleton guard forever.

    Without the reset, ``_constructed`` stays ``True`` after the failed
    attempt and every subsequent call raises "already constructed" instead
    of the real underlying error — the class can never be retried.
    """
    monkeypatch.setattr(ServerContext, "_constructed", False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setattr(
        "punt_zspec.server_context.EnablementGate",
        MagicMock(side_effect=RuntimeError("gate init failed")),
    )

    with pytest.raises(RuntimeError, match="gate init failed"):
        ServerContext()

    assert ServerContext._constructed is False  # pyright: ignore[reportPrivateUsage]

    monkeypatch.undo()  # restore the real EnablementGate for the retry
    monkeypatch.setattr(ServerContext, "_constructed", False)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))

    ServerContext()  # succeeds now that the guard was reset


# ---------------------------------------------------------------------------
# guard / session — the collaborators the server reaches
# ---------------------------------------------------------------------------


def test_guard_asks_the_context_s_gate_on_every_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ctx = _bare_context(monkeypatch, tmp_path)
    gate = MagicMock()
    gate.is_open.side_effect = [False, True]
    monkeypatch.setattr(ctx, "_gate", gate)  # pyright: ignore[reportPrivateUsage]
    tool = MagicMock(return_value='{"ok": true}')
    tool.__name__ = "tool"

    gated = ctx.guard(tool)

    assert json.loads(gated())["ok"] is False
    tool.assert_not_called()
    assert gated() == '{"ok": true}'
    assert gate.is_open.call_count == 2


def test_session_is_the_lux_session_it_built(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ctx = _bare_context(monkeypatch, tmp_path)

    assert ctx.session is ctx._session  # pyright: ignore[reportPrivateUsage]
