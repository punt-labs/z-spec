"""Read a .tex Z specification from disk and parse it."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from punt_zspec.domain.parser import SpecText

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.domain.spec import SpecModel

__all__ = ["SpecFile"]


@final
class SpecFile:
    """The file-reading side of spec parsing; the parser itself never reads."""

    __slots__ = ()

    @staticmethod
    def parse(path: Path) -> SpecModel:
        """Read the spec at ``path`` as UTF-8 and parse it.

        Raises:
            OSError: The file cannot be read.
        """
        text = path.read_text(encoding="utf-8")
        return SpecText(text, str(path), stem=path.stem).model()
