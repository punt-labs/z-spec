"""RepoWiring: a repository's enablement built from its real per-repo paths."""

from __future__ import annotations

from pathlib import Path

import pytest

from punt_zspec.commands.enablement import IMPORT_LINE
from punt_zspec.enablement_wiring import RepoWiring


def _repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# Project\n\nProse.\n")
    return tmp_path


def test_for_repo_writes_under_the_repo_s_own_paths(tmp_path: Path) -> None:
    root = _repo(tmp_path)

    RepoWiring.for_repo(root).enable()

    subtree = root / ".punt-labs" / "z-spec"
    assert (subtree / "enabled").is_file()
    assert (subtree / "CLAUDE.md").is_file()
    assert IMPORT_LINE in (root / "CLAUDE.md").read_text()
    assert (root / ".claude" / "settings.json").is_file()


def test_for_directory_finds_the_root_from_a_subdirectory(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    nested = root / "src" / "deep"
    nested.mkdir(parents=True)

    assert RepoWiring.for_directory(nested).root == root.resolve()


def test_for_directory_accepts_a_git_file_worktree(tmp_path: Path) -> None:
    root = tmp_path / "wt"
    root.mkdir()
    (root / ".git").write_text("gitdir: /elsewhere/.git/worktrees/wt\n")

    assert RepoWiring.for_directory(root).root == root.resolve()


def test_for_directory_rejects_a_non_repo(tmp_path: Path) -> None:
    # The filesystem root is the one directory guaranteed to be outside a git
    # repo; a tmp_path is not, since TMPDIR lives inside this checkout.
    with pytest.raises(ValueError, match="not inside a git repository"):
        RepoWiring.for_directory(Path(tmp_path.anchor))
