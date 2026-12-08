"""ToolGuard: a gated MCP tool answers only where the marker is present."""

from __future__ import annotations

import json
from pathlib import Path

from punt_zspec.commands.enable import EnableCommand
from punt_zspec.commands.gate import EnablementGate
from punt_zspec.commands.tool_guard import ToolGuard
from punt_zspec.enablement_wiring import RepoWiring


def _ok() -> str:
    """A stand-in tool that succeeds whenever the gate lets it run."""
    return '{"ok": true}'


def _bare_repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# Project\n", encoding="utf-8")
    return tmp_path


def test_the_refusal_names_the_enable_command(tmp_path: Path) -> None:
    wire = json.loads(ToolGuard.decline())

    assert wire["ok"] is False
    assert "z-spec enable" in wire["error"]
    assert "/z-spec:enable" in wire["error"]


def test_guard_declines_without_calling_the_tool(tmp_path: Path) -> None:
    calls: list[str] = []

    def tool(file: str) -> str:
        calls.append(file)
        return '{"ok": true}'

    gated = ToolGuard(EnablementGate(_bare_repo(tmp_path), RepoWiring)).guard(tool)

    assert json.loads(gated("s.tex"))["ok"] is False
    assert calls == []


def test_guard_never_self_enables(tmp_path: Path) -> None:
    # §2.3: an invocation in an unmarked repo is a graceful no-op, never a
    # trigger to write the marker the user did not ask for.
    root = _bare_repo(tmp_path)
    gated = ToolGuard(EnablementGate(root, RepoWiring)).guard(_ok)

    gated()

    assert not (root / ".punt-labs").exists()


def test_guard_passes_through_once_the_marker_exists(tmp_path: Path) -> None:
    def echo(file: str) -> str:
        return f'{{"file": "{file}"}}'

    root = _bare_repo(tmp_path)
    gated = ToolGuard(EnablementGate(root, RepoWiring)).guard(echo)
    EnableCommand(RepoWiring).run(root)

    assert json.loads(gated("s.tex"))["file"] == "s.tex"


def test_guard_reads_the_marker_on_every_call(tmp_path: Path) -> None:
    # No caching: enabling mid-session must take effect on the next call, not
    # on the next server restart.
    root = _bare_repo(tmp_path)
    gated = ToolGuard(EnablementGate(root, RepoWiring)).guard(_ok)
    assert json.loads(gated())["ok"] is False

    EnableCommand(RepoWiring).run(root)

    assert json.loads(gated())["ok"] is True


def test_guard_keeps_the_name_and_docstring_fastmcp_reads(tmp_path: Path) -> None:
    def check(file: str) -> str:
        """Type-check a Z specification."""
        return file

    gated = ToolGuard(EnablementGate(_bare_repo(tmp_path), RepoWiring)).guard(check)

    assert gated.__name__ == "check"
    assert gated.__doc__ == "Type-check a Z specification."
