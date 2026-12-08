"""The port the ProB commands run probcli through."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.domain.prob import AnimateOptions, ProbOptions, ProbReport


class ProbTool(Protocol):
    """probcli, already located, run one way per command."""

    def animate(self, spec: Path, options: AnimateOptions, /) -> ProbReport:
        """Animate ``spec`` and return the report."""
        ...

    def model_check(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Model-check ``spec`` and return the report."""
        ...

    def full_suite(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Run every probcli check on ``spec`` and return the report."""
        ...
