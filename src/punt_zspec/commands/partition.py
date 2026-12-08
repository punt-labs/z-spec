"""Validate and persist an authored TTF partition report."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self, final

from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult

if TYPE_CHECKING:
    from punt_zspec.commands.report_store import ReportStore
    from punt_zspec.domain.partition import PartitionReport


@final
@dataclass(frozen=True, slots=True)
class SavedReport:
    """The written path of a persisted report — shared by partition and audit."""

    path: Path

    def to_dict(self) -> dict[str, Any]:  # PY-TS-14: JSON wire boundary
        """Return the wire form of this result."""
        return {"ok": True, "path": str(self.path)}


@final
class PartitionCommand:
    """Parse an authored partition report and persist it beside the spec."""

    _store: ReportStore[PartitionReport]
    __slots__ = ("_store",)

    def __new__(cls, *, store: ReportStore[PartitionReport]) -> Self:
        """Inject the store that decodes and writes partition reports."""
        self = super().__new__(cls)
        self._store = store
        return self

    def run(self, spec: Path, report_json: str) -> CommandResult[SavedReport]:
        """Return the saved path, or a typed failure."""
        if not spec.is_file():
            return CommandResult[SavedReport].failed(
                CommandError(
                    CommandFailure.spec_not_found, f"Spec file not found: {spec}"
                )
            )
        try:  # PY-EH-5 exception: json + wire-schema decode is an I/O boundary
            report = self._store.decode(json.loads(report_json))
        except (
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as exc:
            return CommandResult[SavedReport].failed(
                CommandError(
                    CommandFailure.invalid_report,
                    f"Invalid partition report: {exc}",
                )
            )
        out = self._store.save(spec, report)
        return CommandResult.ok(SavedReport(out))
