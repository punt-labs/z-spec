"""``GuideFile`` — the file enablement deposits its guide into."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

__all__ = ["GuideFile"]


class GuideFile(Protocol):
    """The file the guide is written to, replaced atomically on every write."""

    @property
    def path(self) -> Path:
        """Return the file's path."""
        ...

    def write(self, text: str) -> None:
        """Replace the file's contents with ``text`` in one step."""
        ...
