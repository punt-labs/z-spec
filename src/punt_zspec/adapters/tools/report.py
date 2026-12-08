"""Report I/O: each kind of report is saved and loaded as <stem>.<kind>.json.

Convention:
    <stem>.report.json    — ProB verification report
    <stem>.fuzz.json      — Fuzz type-check result
    <stem>.partition.json — TTF partition report
    <stem>.audit.json     — Test coverage audit report
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol, cast, final

from punt_zspec.domain.audit import (
    AuditConfidence,
    AuditConstraint,
    AuditReport,
    AuditSuggestion,
)
from punt_zspec.domain.fuzz import FuzzError, FuzzResult
from punt_zspec.domain.partition import (
    OperationPartitions,
    Partition,
    PartitionReport,
    PartitionStatus,
)
from punt_zspec.domain.prob import (
    CheckResult,
    CheckStatus,
    OperationCoverage,
    ProbReport,
)
from punt_zspec.domain.reports import SpecReports
from punt_zspec.domain.trace import CounterExample, TraceStep

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

__all__ = [
    "AUDIT_REPORT",
    "FUZZ_RESULT",
    "PARTITION_REPORT",
    "PROB_REPORT",
    "ReportKind",
    "load_all_reports",
]

logger = logging.getLogger(__name__)


class _Saved(Protocol):
    """A report that serialises itself to its JSON wire form."""

    # dict[str, Any] (PY-TS-14): the JSON wire form, decoded back by a ReportKind.
    def to_dict(self) -> dict[str, Any]:
        """Return the report's JSON wire form."""
        ...


@final
@dataclass(frozen=True, slots=True)
class ReportKind[T: _Saved]:
    """One kind of report, saved beside its spec as ``<stem>.<suffix>.json``."""

    suffix: str
    # dict[str, Any] (PY-TS-14): JSON as loaded, before it is narrowed to T.
    decode: Callable[[dict[str, Any]], T]

    def path(self, tex_path: Path) -> Path:
        """Return where this kind of report for ``tex_path`` lives."""
        return tex_path.parent / f"{tex_path.stem}.{self.suffix}.json"

    def save(self, tex_path: Path, report: T) -> Path:
        """Write ``report`` beside ``tex_path`` and return the written path."""
        path = self.path(tex_path)
        path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
        return path

    # T | None (PY-TS-14): None is the documented "no usable report here" —
    # absent, unreadable or corrupt, the last two logged.
    def load(self, tex_path: Path) -> T | None:
        """Return the saved report, or None if missing, unreadable or corrupt."""
        path = self.path(tex_path)
        try:  # PY-EH-5 exception: reading a user-writable file is an I/O boundary
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError) as exc:
            logger.warning(
                "%s file %s could not be read (%s); treating as absent",
                self.suffix,
                path,
                exc,
            )
            return None
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                msg = f"expected a JSON object, found {type(data).__name__}"
                raise ValueError(msg)
            return self.decode(cast("dict[str, Any]", data))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            logger.warning(
                "%s file %s is corrupt (%s); treating as absent", self.suffix, path, exc
            )
            return None

    def is_stale(self, tex_path: Path) -> bool:
        """Return whether the report is missing or older than ``tex_path``."""
        path = self.path(tex_path)
        if not path.exists():
            return True
        return tex_path.stat().st_mtime > path.stat().st_mtime


# ---------------------------------------------------------------------------
# Decoders: each kind's JSON wire form back to its domain type
# ---------------------------------------------------------------------------


def _prob_from_dict(data: dict[str, Any]) -> ProbReport:
    """Reconstruct a ProbReport from a JSON-loaded dict.

    Raises:
        KeyError: The report has no ``checks``, so it records no verdict.
    """
    checks = [
        CheckResult(
            name=c["name"],
            status=CheckStatus(c["status"]),
            detail=c.get("detail", ""),
        )
        for c in data["checks"]
    ]

    # ``covered`` in the JSON is derived output, not input: it is recomputed
    # from the count so a hand-edited report cannot claim coverage it never had.
    operations = [
        OperationCoverage(name=o["name"], times_fired=o["times_fired"])
        for o in data.get("operations", [])
    ]

    counter_example = None
    if data.get("counter_example") is not None:
        ce = data["counter_example"]
        steps = [
            TraceStep(
                step_number=s["step_number"],
                operation=s["operation"],
                state=s.get("state", {}),
            )
            for s in ce.get("steps", [])
        ]
        counter_example = CounterExample(steps=steps, violation=ce.get("violation", ""))

    return ProbReport(
        timestamp=data.get("timestamp", ""),
        probcli_version=data.get("probcli_version", ""),
        setsize=data.get("setsize", 0),
        checks=checks,
        operations=operations,
        counter_example=counter_example,
        states_analysed=data.get("states_analysed", 0),
        transitions_fired=data.get("transitions_fired", 0),
    )


def _fuzz_from_dict(data: dict[str, Any]) -> FuzzResult:
    """Build a FuzzResult from its saved JSON form.

    Raises:
        KeyError: A required field is missing.
        TypeError: ``ok`` is not a JSON boolean, so the verdict is unknown.
    """
    ok = data["ok"]
    if not isinstance(ok, bool):
        msg = f"fuzz result ok must be a boolean, found {type(ok).__name__}"
        raise TypeError(msg)
    errors = [
        FuzzError(line=e["line"], column=e["column"], message=e["message"])
        for e in data.get("errors", [])
    ]
    return FuzzResult(ok=ok, errors=errors)


def _partition_from_dict(data: dict[str, Any]) -> PartitionReport:
    """Build a PartitionReport from its saved or authored JSON form.

    Raises:
        KeyError: A required field is missing.
        ValueError: A partition has an unknown status.
    """
    operations: list[OperationPartitions] = []
    for op_data in data.get("operations", []):
        partitions = [
            Partition(
                id=p["id"],
                class_name=p["class"],
                branch=p.get("branch"),
                status=PartitionStatus(p["status"]),
                inputs=p.get("inputs", {}),
                pre_state=p.get("preState", {}),
                post_state=p.get("postState"),
                notes=p.get("notes", ""),
            )
            for p in op_data.get("partitions", [])
        ]
        operations.append(
            OperationPartitions(
                name=op_data["name"],
                kind=op_data.get("kind", "delta"),
                inputs=op_data.get("inputs", []),
                state_vars=op_data.get("stateVars", []),
                branches=op_data.get("branches", []),
                partitions=partitions,
            )
        )
    return PartitionReport(
        specification=data.get("specification", ""),
        timestamp=data.get("timestamp", ""),
        operations=operations,
    )


def _audit_from_dict(data: dict[str, Any]) -> AuditReport:
    """Build an AuditReport from its saved or authored JSON form.

    Raises:
        KeyError: A required field is missing.
        ValueError: A constraint has an unknown confidence.
    """
    constraints = [
        AuditConstraint(
            text=c["text"],
            category=c["category"],
            source=c["source"],
            covered_by=c.get("coveredBy"),
            confidence=(
                AuditConfidence(c["confidence"]) if c.get("confidence") else None
            ),
        )
        for c in data.get("constraints", [])
    ]
    uncovered = [
        AuditSuggestion(
            text=u["text"],
            category=u["category"],
            source=u["source"],
            suggestion=u["suggestion"],
            test_pattern=u.get("testPattern", ""),
        )
        for u in data.get("uncovered", [])
    ]
    return AuditReport(
        specification=data.get("specification", ""),
        test_directory=data.get("testDirectory", ""),
        timestamp=data.get("timestamp", ""),
        constraints=constraints,
        uncovered=uncovered,
    )


# ---------------------------------------------------------------------------
# The four kinds
# ---------------------------------------------------------------------------

PROB_REPORT = ReportKind("report", _prob_from_dict)
FUZZ_RESULT = ReportKind("fuzz", _fuzz_from_dict)
PARTITION_REPORT = ReportKind("partition", _partition_from_dict)
AUDIT_REPORT = ReportKind("audit", _audit_from_dict)


def load_all_reports(tex_path: Path) -> SpecReports:
    """Load every persisted report beside a spec into one bundle.

    Each field is None when that report is missing or corrupt — each kind's
    ``load`` already treats absence and corruption as "not present".
    """
    return SpecReports(
        report=PROB_REPORT.load(tex_path),
        fuzz=FUZZ_RESULT.load(tex_path),
        partition=PARTITION_REPORT.load(tex_path),
        audit=AUDIT_REPORT.load(tex_path),
    )
