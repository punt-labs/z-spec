"""The one gate: the MCP surface answers only where the marker is present."""

from __future__ import annotations

from pathlib import Path

from punt_zspec.commands.disable import DisableCommand
from punt_zspec.commands.enable import EnableCommand
from punt_zspec.commands.gate import EnablementGate
from punt_zspec.enablement_wiring import RepoWiring


def _bare_repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# Project\n", encoding="utf-8")
    return tmp_path


def test_a_repo_with_no_marker_is_shut(tmp_path: Path) -> None:
    assert not EnablementGate(_bare_repo(tmp_path), RepoWiring).is_open()


def test_a_repo_with_the_marker_is_open(tmp_path: Path) -> None:
    root = _bare_repo(tmp_path)
    EnableCommand(RepoWiring).run(root)

    assert EnablementGate(root, RepoWiring).is_open()


def test_disabling_shuts_the_gate_again(tmp_path: Path) -> None:
    root = _bare_repo(tmp_path)
    gate = EnablementGate(root, RepoWiring)
    EnableCommand(RepoWiring).run(root)

    DisableCommand(RepoWiring).run(root)

    assert not gate.is_open()


def test_outside_a_repository_the_gate_is_shut(tmp_path: Path) -> None:
    assert not EnablementGate(Path(tmp_path.anchor), RepoWiring).is_open()
