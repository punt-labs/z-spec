"""The ports the binary-backed commands find fuzz and probcli through.

A command asks its locator only after the spec has been checked, so a missing
spec is reported as such even when the binary lookup itself would fail.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from punt_zspec.commands.check import FuzzTool
    from punt_zspec.commands.prob_tool import ProbTool

__all__ = ["FuzzLocator", "ProbLocator"]


class FuzzLocator(Protocol):
    """Find the installed fuzz type-checker."""

    # FuzzTool | None (PY-TS-14): None is the documented "fuzz is not installed".
    def locate(self) -> FuzzTool | None:
        """Return fuzz, or None when it is not installed."""
        ...


class ProbLocator(Protocol):
    """Find the installed probcli model checker."""

    # ProbTool | None (PY-TS-14): None is the documented "probcli is not installed".
    def locate(self) -> ProbTool | None:
        """Return probcli, or None when it is not installed."""
        ...
