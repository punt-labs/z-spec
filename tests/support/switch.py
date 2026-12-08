"""A settable EnablementCheck: tests turn z-spec on and off mid-run."""

from __future__ import annotations

from typing import Self, final


@final
class Switch:
    """Report ``on`` as the repository's enablement; a test flips it at will."""

    on: bool
    __slots__ = ("on",)

    def __new__(cls, *, on: bool = True) -> Self:
        """Start on unless told otherwise."""
        self = super().__new__(cls)
        self.on = on
        return self

    def is_open(self) -> bool:
        """Return the current setting."""
        return self.on
