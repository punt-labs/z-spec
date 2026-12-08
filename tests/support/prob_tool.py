"""A recording ProbTool for command tests: no probcli, no subprocess."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, final

import pytest

from punt_zspec.domain.prob import (
    AnimateOptions,
    CheckResult,
    CheckStatus,
    ProbOptions,
    ProbReport,
)

if TYPE_CHECKING:
    from pathlib import Path


def sample_report() -> ProbReport:
    """Return a passing report with one check, the same each call."""
    return ProbReport(
        timestamp="2020-01-01T00:00:00+00:00",
        probcli_version="1.0.0",
        setsize=2,
        checks=[CheckResult(name="init", status=CheckStatus.passed, detail="OK")],
        operations=[],
        counter_example=None,
        states_analysed=0,
        transitions_fired=0,
    )


@final
class FakeProb:
    """Return one report from every run and record each run's name, spec and options."""

    _report: ProbReport
    _runs: list[tuple[str, Path, AnimateOptions | ProbOptions]]
    __slots__ = ("_report", "_runs")

    def __new__(cls, report: ProbReport) -> Self:
        """Answer every run with ``report``."""
        self = super().__new__(cls)
        self._report = report
        self._runs = []
        return self

    @property
    def runs(self) -> list[tuple[str, Path, AnimateOptions | ProbOptions]]:
        """Return each run so far: its name, spec and options."""
        return list(self._runs)

    def animate(self, spec: Path, options: AnimateOptions, /) -> ProbReport:
        """Record an animation run."""
        self._runs.append(("animate", spec, options))
        return self._report

    def model_check(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Record a model-check run."""
        self._runs.append(("model_check", spec, options))
        return self._report

    def full_suite(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Record a full-suite run."""
        self._runs.append(("full_suite", spec, options))
        return self._report


@final
class UnreachableProb:
    """A located probcli the command must never run."""

    __slots__ = ()

    def animate(self, spec: Path, options: AnimateOptions, /) -> ProbReport:
        """Fail the test."""
        pytest.fail(f"probcli must not animate {spec} ({options})")

    def model_check(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Fail the test."""
        pytest.fail(f"probcli must not model-check {spec} ({options})")

    def full_suite(self, spec: Path, options: ProbOptions, /) -> ProbReport:
        """Fail the test."""
        pytest.fail(f"probcli must not run the suite on {spec} ({options})")
