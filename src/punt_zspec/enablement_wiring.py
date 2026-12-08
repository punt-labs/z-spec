"""Build ``RepoEnablement`` with the real files it writes.

``RepoEnablement`` lives in the application ring, which may not import the
atomic file writer, the ``CLAUDE.md`` editor or the settings editor; this
entry-ring module is where they are put together.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from punt_zspec.adapters.host.atomic_file import AtomicFile
from punt_zspec.adapters.host.claude_md import ClaudeMdImport
from punt_zspec.adapters.host.claude_settings import SettingsRules
from punt_zspec.commands.enablement import (
    IMPORT_LINE,
    SUBTREE,
    DepositedGuide,
    EnabledMarker,
    RepoEnablement,
)

if TYPE_CHECKING:
    from pathlib import Path

__all__ = ["RepoWiring"]


@final
class RepoWiring:
    """Construct a repository's enablement from its real per-repo paths."""

    __slots__ = ()

    @staticmethod
    def for_repo(root: Path) -> RepoEnablement:
        """Wire the real per-repo paths under *root*."""
        subtree = root.joinpath(*SUBTREE)
        return RepoEnablement(
            guide=DepositedGuide(AtomicFile(subtree / "CLAUDE.md")),
            marker=EnabledMarker(subtree / "enabled"),
            claude_md=ClaudeMdImport(root / "CLAUDE.md", IMPORT_LINE),
            settings=SettingsRules(root),
        )

    @staticmethod
    def for_directory(start: Path) -> RepoEnablement:
        """Wire the repository containing *start*.

        Raises:
            ValueError: *start* is not inside a git repository. ``enable`` and
                ``disable`` are repo-scoped verbs (§2.3), so a non-repo
                invocation is a clean boundary failure, never a silent no-op.
        """
        return RepoWiring.for_repo(RepoEnablement.find_root(start))
