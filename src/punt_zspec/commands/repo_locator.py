"""The port the enablement commands and the gate find a repository through."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.enablement import RepoEnablement


class RepoLocator(Protocol):
    """Find the repository that contains a directory."""

    def for_directory(self, start: Path, /) -> RepoEnablement:
        """Return the enablement of the repository containing ``start``.

        Raises:
            ValueError: ``start`` is not inside a git repository.
        """
        ...
