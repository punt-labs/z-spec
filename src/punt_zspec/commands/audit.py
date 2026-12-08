"""Validate and persist an authored test-coverage audit report."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Self, final

from punt_zspec.commands.partition import SavedReport
from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.report_store import ReportStore
    from punt_zspec.domain.audit import AuditReport


@final
class AuditCommand:
    """Parse an authored audit report and persist it beside the spec."""

    _store: ReportStore[AuditReport]
    __slots__ = ("_store",)

    def __new__(cls, *, store: ReportStore[AuditReport]) -> Self:
        """Inject the store that decodes and writes audit reports."""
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
                    f"Invalid audit report: {exc}",
                )
            )
        out = self._store.save(spec, report)
        return CommandResult.ok(SavedReport(out))
