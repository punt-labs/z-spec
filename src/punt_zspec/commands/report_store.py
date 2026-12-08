"""``ReportStore`` — where a command reads and writes one kind of report.

The commands may not import the report files themselves, so each takes the
store it needs. ``adapters.tools.report``'s ``ReportKind`` values are the real
stores; tests pass in-memory ones.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from pathlib import Path

__all__ = ["ReportStore"]


class ReportStore[T](Protocol):
    """One kind of report kept beside its spec: decode it, save it, load it."""

    # dict[str, Any] (PY-TS-14): JSON wire boundary — json.loads yields this.
    def decode(self, data: dict[str, Any], /) -> T:
        """Build the report from its JSON wire form.

        Raises:
            KeyError: A required field is missing.
            ValueError: A field holds an unknown enumeration value.
            AttributeError: ``data`` is not a JSON object.
        """
        ...

    def save(self, spec: Path, report: T, /) -> Path:
        """Write ``report`` beside ``spec`` and return the written path."""
        ...

    # T | None (PY-TS-14): absence is the documented contract — a spec
    # legitimately has no saved report yet, or only a corrupt one.
    def load(self, spec: Path, /) -> T | None:
        """Return the report saved for ``spec``, or None when there is none."""
        ...
