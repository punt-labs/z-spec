"""The port that reports whether z-spec is enabled where the server runs."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["EnablementCheck"]


@runtime_checkable
class EnablementCheck(Protocol):
    """Report whether z-spec is enabled in the repository the server runs in."""

    def is_open(self) -> bool:
        """Return whether the repository's ``enabled`` marker is present."""
        ...
