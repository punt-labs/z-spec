"""ProB run settings, and the verification report with the results it carries."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, final

from punt_zspec.domain.trace import CounterExample


@final
@dataclass(frozen=True, slots=True)
class ProbOptions:
    """Tuning knobs shared by the model-check and full-suite runs."""

    setsize: int = 2
    max_ops: int = 1000
    timeout_ms: int = 30000

    def preferences(self) -> list[str]:
        """Return these knobs as probcli ``-p NAME VALUE`` preference arguments."""
        return [
            *("-p", "DEFAULT_SETSIZE", str(self.setsize)),
            *("-p", "MAX_OPERATIONS", str(self.max_ops)),
            *("-p", "TIME_OUT", str(self.timeout_ms)),
        ]


@final
@dataclass(frozen=True, slots=True)
class AnimateOptions:
    """Tuning knobs for an animation run."""

    steps: int = 20
    setsize: int = 2

    def animate_args(self) -> list[str]:
        """Return the probcli arguments that animate this many random steps."""
        return ["-animate", str(self.steps), "-p", "DEFAULT_SETSIZE", str(self.setsize)]


class CheckStatus(StrEnum):
    """Status of a single probcli check."""

    passed = "passed"
    failed = "failed"
    warning = "warning"
    skipped = "skipped"


@dataclass(frozen=True)
class CheckResult:
    """Result of a single probcli check."""

    name: str
    status: CheckStatus
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Return the wire form of this check."""
        return {
            "name": self.name,
            "status": self.status.value,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class OperationCoverage:
    """One Z operation as probcli's coverage census counted it.

    Coverage is derived, never stored: an operation is covered because the
    census counted it firing. "Covered but never fired" is not a state this
    type can be put into.
    """

    name: str
    times_fired: int

    @property
    def covered(self) -> bool:
        """Return whether probcli fired this operation at least once."""
        return self.times_fired > 0

    def to_dict(self) -> dict[str, Any]:
        """Return the wire form of this operation's coverage."""
        return {
            "name": self.name,
            "times_fired": self.times_fired,
            "covered": self.covered,
        }


@dataclass(frozen=True)
class ProbReport:
    """Complete ProB verification report."""

    timestamp: str  # ISO 8601
    probcli_version: str
    setsize: int
    checks: list[CheckResult]
    operations: list[OperationCoverage]
    counter_example: CounterExample | None
    states_analysed: int
    transitions_fired: int

    @property
    def ok(self) -> bool:
        """Return whether every check reached a verdict that can be relied on.

        ``warning`` does not count. It marks a run that finished without
        finding anything and without certifying it looked everywhere, and an
        unestablished claim is not a passing one — the gate would otherwise
        report success on the strength of a partial exploration. A skipped
        check establishes nothing either, so at least one check must have
        passed: a report with no checks, or only skipped ones, is not ok.
        """
        return any(c.status is CheckStatus.passed for c in self.checks) and all(
            c.status in (CheckStatus.passed, CheckStatus.skipped) for c in self.checks
        )

    def to_dict(self) -> dict[str, Any]:
        """Return the wire form of this report."""
        result: dict[str, Any] = {
            "timestamp": self.timestamp,
            "probcli_version": self.probcli_version,
            "setsize": self.setsize,
            "ok": self.ok,
            "states_analysed": self.states_analysed,
            "transitions_fired": self.transitions_fired,
            "checks": [c.to_dict() for c in self.checks],
            "operations": [o.to_dict() for o in self.operations],
        }
        if self.counter_example is not None:
            result["counter_example"] = self.counter_example.to_dict()
        return result
