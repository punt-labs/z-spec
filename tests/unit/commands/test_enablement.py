"""The §2.3 state machine: enable, disable, and the §2.11 biconditional."""

from __future__ import annotations

from pathlib import Path

import pytest

from punt_zspec.commands.enablement import (
    IMPORT_LINE,
    DepositedGuide,
    RepoEnablement,
)
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.enablement import EnablementAction
from punt_zspec.domain.markdown_fence import UnclosedFenceError
from punt_zspec.enablement_wiring import RepoWiring


def _repo(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# Project\n\nProse.\n")
    return tmp_path


def test_a_fresh_repo_is_not_enabled(tmp_path: Path) -> None:
    assert not RepoWiring.for_repo(_repo(tmp_path)).is_enabled()


def test_enable_writes_marker_guide_and_import(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)

    enablement.enable()

    assert enablement.is_enabled()
    assert (root / ".punt-labs" / "z-spec" / "enabled").is_file()
    assert (root / ".punt-labs" / "z-spec" / "CLAUDE.md").read_text().startswith("#")
    assert (root / "CLAUDE.md").read_text().endswith(f"{IMPORT_LINE}\n")


def test_enable_is_idempotent(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)

    enablement.enable()
    enablement.enable()

    assert (root / "CLAUDE.md").read_text().count(IMPORT_LINE) == 1


def test_enable_redeposits_an_edited_guide(tmp_path: Path) -> None:
    # §2.2: the vendored zone is overwritten wholesale, so re-running enable is
    # the upgrade path and a local edit inside it is out of contract.
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    enablement.enable()
    guide = root / ".punt-labs" / "z-spec" / "CLAUDE.md"
    guide.write_text("stale\n")

    enablement.enable()

    assert guide.read_text() != "stale\n"


def test_a_failed_redeposit_leaves_the_existing_guide_whole(tmp_path: Path) -> None:
    # Re-enable is the upgrade path, so the deposit runs against an existing
    # guide. A truncate-then-write dying midway would leave half a guide behind
    # a marker that still reads enabled; the atomic rename must leave the old
    # bytes in place instead.
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    enablement.enable()
    guide = root / ".punt-labs" / "z-spec" / "CLAUDE.md"
    deposited = guide.read_text(encoding="utf-8")
    guide.parent.chmod(0o500)  # no new file in the directory: staging fails

    try:
        with pytest.raises(OSError):
            enablement.enable()
    finally:
        guide.parent.chmod(0o700)

    assert guide.read_text(encoding="utf-8") == deposited


def test_enable_refuses_a_claude_md_ending_in_an_open_fence(tmp_path: Path) -> None:
    # The appended import would be inert, so enable refuses before it writes
    # any settings rule, the guide, or the marker.
    root = _repo(tmp_path)
    text = "# Project\n\n```text\nnever closed\n"
    (root / "CLAUDE.md").write_text(text)
    enablement = RepoWiring.for_repo(root)

    with pytest.raises(UnclosedFenceError):
        enablement.enable()

    assert not enablement.is_enabled()
    assert not (root / ".claude").exists()
    assert not (root / ".punt-labs").exists()
    assert (root / "CLAUDE.md").read_text() == text


def test_perform_reports_an_open_fence_as_a_failure(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "CLAUDE.md").write_text("```\nnever closed\n")

    result = RepoEnablement.apply(
        EnablementAction.enable, root, RepoWiring.for_directory
    )

    assert result.error is not None
    assert result.error.kind is CommandFailure.enablement_failed
    assert "unclosed code fence" in result.error.message


def test_enable_leaves_the_user_s_prose_untouched(tmp_path: Path) -> None:
    root = _repo(tmp_path)

    RepoWiring.for_repo(root).enable()

    assert (root / "CLAUDE.md").read_text().startswith("# Project\n\nProse.\n")


def test_disable_removes_the_marker_and_the_import(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    enablement.enable()

    enablement.disable()

    assert not enablement.is_enabled()
    assert not (root / ".punt-labs" / "z-spec" / "enabled").exists()
    assert IMPORT_LINE not in (root / "CLAUDE.md").read_text()


def test_disable_leaves_the_subtree_dormant(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    enablement.enable()

    enablement.disable()

    assert (root / ".punt-labs" / "z-spec" / "CLAUDE.md").is_file()


def test_disable_is_idempotent_on_a_never_enabled_repo(tmp_path: Path) -> None:
    root = _repo(tmp_path)

    RepoWiring.for_repo(root).disable()

    assert (root / "CLAUDE.md").read_text() == "# Project\n\nProse.\n"


def test_enable_after_disable_returns_to_enabled(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)

    enablement.enable()
    enablement.disable()
    enablement.enable()

    assert enablement.is_enabled()
    assert (root / "CLAUDE.md").read_text().count(IMPORT_LINE) == 1


def test_a_symlinked_marker_is_not_the_signal(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    marker = enablement.marker_path
    marker.parent.mkdir(parents=True)
    (tmp_path / "elsewhere").touch()
    marker.symlink_to(tmp_path / "elsewhere")

    assert not enablement.is_enabled()


def test_enable_replaces_a_symlinked_marker(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)
    marker = enablement.marker_path
    marker.parent.mkdir(parents=True)
    (tmp_path / "elsewhere").touch()
    marker.symlink_to(tmp_path / "elsewhere")

    enablement.enable()

    assert enablement.is_enabled()
    assert not marker.is_symlink()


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


def test_enable_reports_a_repo_that_refuses_the_write(tmp_path: Path) -> None:
    # A `.punt-labs` that is a regular file cannot hold the subtree. The verb
    # answers with a CommandResult like every other command, not a traceback.
    root = _repo(tmp_path)
    (root / ".punt-labs").write_text("not a directory\n")

    result = RepoEnablement.apply(
        EnablementAction.enable, root, RepoWiring.for_directory
    )

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.enablement_failed
    assert "Failed to enable z-spec" in error.message


def test_disable_reports_a_repo_that_refuses_the_write(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / ".punt-labs").write_text("not a directory\n")

    result = RepoEnablement.apply(
        EnablementAction.disable, root, RepoWiring.for_directory
    )

    assert not result.is_ok
    assert "Failed to disable z-spec" in str(result.to_json())


def test_the_guide_ships_inside_the_package(tmp_path: Path) -> None:
    # §2.5: the guide is static content shipped with the tool, so it must be
    # readable from the installed package, not from a repo-relative path.
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)

    enablement.enable()

    assert enablement.guide_path.read_text(encoding="utf-8") == DepositedGuide.content()


def test_the_guide_names_both_verbs_and_the_marker() -> None:
    guide = DepositedGuide.content()

    assert "z-spec enable" in guide
    assert "z-spec disable" in guide
    assert ".punt-labs/z-spec/enabled" in guide


def test_the_paths_and_line_are_the_canonical_ones(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    enablement = RepoWiring.for_repo(root)

    assert enablement.marker_path == root / ".punt-labs" / "z-spec" / "enabled"
    assert enablement.guide_path == root / ".punt-labs" / "z-spec" / "CLAUDE.md"
    assert enablement.import_line == "@.punt-labs/z-spec/CLAUDE.md"
    assert enablement.root == root
