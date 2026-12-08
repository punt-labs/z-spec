"""Load a previously saved ProB report."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, final

from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult
from punt_zspec.domain.prob import ProbReport

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.report_store import ReportStore


@final
class ReportCommand:
    """Return a spec's saved ProB report, or a report-missing failure."""

    _store: ReportStore[ProbReport]
    __slots__ = ("_store",)

    def __new__(cls, *, store: ReportStore[ProbReport]) -> Self:
        """Inject the store that reads the report saved beside a spec."""
        self = super().__new__(cls)
        self._store = store
        return self

    def run(self, spec: Path) -> CommandResult[ProbReport]:
        """Return the saved report, or a report-missing failure."""
        report = self._store.load(spec)
        if report is None:
            return CommandResult[ProbReport].failed(
                CommandError(
                    CommandFailure.report_missing,
                    f"No report found for {spec.name}",
                    hint=(
                        "If a saved report exists but could not be read or saved,"
                        " fix the problem the z-spec log describes first (for"
                        " example, a directory or permission problem at the report"
                        " path). Then run test, animate or model-check to re-run"
                        " ProB and save a new one."
                    ),
                )
            )
        return CommandResult.ok(report)
