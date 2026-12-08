"""Humble-object tests for ReportCommand — an in-memory store, no I/O."""

from __future__ import annotations

from pathlib import Path

from punt_zspec.commands.report import ReportCommand
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.prob import CheckResult, CheckStatus, ProbReport
from tests.support.report_store import MemoryStore


def _sample_report() -> ProbReport:
    return ProbReport(
        timestamp="2020-01-01T00:00:00+00:00",
        probcli_version="1.0.0",
        setsize=2,
        checks=[CheckResult(name="init", status=CheckStatus.passed, detail="OK")],
        operations=[],
        counter_example=None,
        states_analysed=3,
        transitions_fired=4,
    )


def test_report_returns_loaded_report(spec: Path) -> None:
    report = _sample_report()
    cmd = ReportCommand(store=MemoryStore[ProbReport](loads=(report,)))

    result = cmd.run(spec)

    assert result.is_ok
    assert result.unwrap() is report


def test_report_missing_returns_failure(spec: Path) -> None:
    cmd = ReportCommand(store=MemoryStore[ProbReport](loads=(None,)))

    result = cmd.run(spec)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.report_missing
    assert error.message == f"No report found for {spec.name}"
    # A saved file that could not be read also lands here; the hint says so.
    assert error.hint is not None
    assert "could not be read" in error.hint
    assert "re-run" in error.hint


def test_report_missing_message_uses_spec_name(tmp_path: Path) -> None:
    spec = tmp_path / "nested" / "deep.tex"
    cmd = ReportCommand(store=MemoryStore[ProbReport](loads=(None,)))

    result = cmd.run(spec)

    error = result.error
    assert error is not None
    assert error.message == "No report found for deep.tex"


def test_report_does_not_load_twice(spec: Path) -> None:
    store = MemoryStore[ProbReport](loads=(_sample_report(),))

    ReportCommand(store=store).run(spec)

    assert store.loads == [spec]
