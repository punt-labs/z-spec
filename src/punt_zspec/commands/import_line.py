"""``ImportLine`` — the ``@``-import enablement adds to and prunes from CLAUDE.md."""

from __future__ import annotations

from typing import Protocol

__all__ = ["ImportLine"]


class ImportLine(Protocol):
    """One canonical import line in a repository's ``CLAUDE.md``."""

    @property
    def line(self) -> str:
        """Return the canonical import line."""
        ...

    def check_registrable(self) -> None:
        """Raise if :meth:`register` would refuse the file, before any write."""
        ...

    def register(self) -> bool:
        """Append the line if absent; return whether the file changed."""
        ...

    def prune(self) -> bool:
        """Remove every top-level occurrence; return whether the file changed."""
        ...
