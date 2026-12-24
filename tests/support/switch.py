"""A settable EnablementCheck: tests turn z-spec on and off mid-run."""

from __future__ import annotations

from typing import Self, final


@final
class Switch:
    """Report a setting as the repository's enablement; a test flips it at will."""

    _on: bool
    __slots__ = ("_on",)

    def __new__(cls, *, on: bool = True) -> Self:
        """Start on unless told otherwise."""
        self = super().__new__(cls)
        self._on = on
        return self

    def turn_off(self) -> None:
        """Report z-spec as disabled from now on."""
        self._on = False

    def turn_on(self) -> None:
        """Restore the marker without restarting the subscription."""
        self._on = True

    def is_open(self) -> bool:
        """Return the current setting."""
        return self._on
