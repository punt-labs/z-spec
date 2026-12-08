"""Run the full probcli suite and persist the report."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, final

from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult
from punt_zspec.domain.prob import ProbOptions, ProbReport

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.prob_tool import ProbTool
    from punt_zspec.commands.report_store import ReportStore

_DEFAULT_OPTIONS = ProbOptions()


@final
class TestCommand:
    """Run the full probcli suite on a spec and persist the report."""

    # The name matches pytest's Test* collection pattern; this is a domain
    # command, not a test case, so opt out of collection.
    __test__ = False

    # ProbTool | None (PY-TS-14): None is the documented "probcli is not installed".
    _prob: ProbTool | None
    _store: ReportStore[ProbReport]
    __slots__ = ("_prob", "_store")

    def __new__(cls, *, prob: ProbTool | None, store: ReportStore[ProbReport]) -> Self:
        """Inject probcli (None when it is not installed) and the report store.

        Both are adapters the application ring may not import, so the caller
        supplies them.
        """
        self = super().__new__(cls)
        self._prob = prob
        self._store = store
        return self

    def run(
        self, spec: Path, options: ProbOptions = _DEFAULT_OPTIONS
    ) -> CommandResult[ProbReport]:
        """Return the suite report, persisting it, or a typed failure."""
        if not spec.is_file():
            return CommandResult[ProbReport].failed(
                CommandError(
                    CommandFailure.spec_not_found, f"Spec file not found: {spec}"
                )
            )
        if self._prob is None:
            return CommandResult[ProbReport].failed(
                CommandError(
                    CommandFailure.binary_missing,
                    "probcli not found",
                    hint="Set $PROBCLI or add probcli to PATH.",
                )
            )
        report = self._prob.full_suite(spec, options)
        self._store.save(spec, report)
        return CommandResult.checked(report)
