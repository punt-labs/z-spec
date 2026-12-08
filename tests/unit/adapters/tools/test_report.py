"""Tests for punt_zspec.adapters.tools.report."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import pytest

from punt_zspec.adapters.tools.report import (
    AUDIT_REPORT,
    FUZZ_RESULT,
    PARTITION_REPORT,
    PROB_REPORT,
    ReportKind,
    load_all_reports,
)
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
from punt_zspec.domain.trace import CounterExample, TraceStep


def _make_report() -> ProbReport:
    return ProbReport(
        timestamp="2026-03-12T00:00:00Z",
        probcli_version="1.13.1",
        setsize=2,
        checks=[
            CheckResult(name="init", status=CheckStatus.passed, detail="OK"),
            CheckResult(
                name="model_check", status=CheckStatus.passed, detail="10 states"
            ),
        ],
        operations=[
            OperationCoverage(name="AddItem", times_fired=5),
            OperationCoverage(name="RemoveItem", times_fired=0),
        ],
        counter_example=None,
        states_analysed=10,
        transitions_fired=25,
    )


def test_report_path() -> None:
    p = PROB_REPORT.path(Path("examples/claude-code.tex"))
    assert p == Path("examples/claude-code.report.json")


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    report = _make_report()

    saved = PROB_REPORT.save(tex, report)
    assert saved.exists()

    loaded = PROB_REPORT.load(tex)
    assert loaded is not None
    assert loaded.ok
    assert loaded.timestamp == "2026-03-12T00:00:00Z"
    assert loaded.probcli_version == "1.13.1"
    assert loaded.setsize == 2
    assert loaded.states_analysed == 10
    assert loaded.transitions_fired == 25
    assert len(loaded.checks) == 2
    assert len(loaded.operations) == 2
    assert loaded.operations[0].name == "AddItem"
    assert loaded.operations[1].covered is False
    assert loaded.counter_example is None


def test_load_report_missing(tmp_path: Path) -> None:
    tex = tmp_path / "missing.tex"
    assert PROB_REPORT.load(tex) is None


def test_load_report_corrupt_logs_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.path(tex).write_text("{ this is not valid json", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = PROB_REPORT.load(tex)

    assert loaded is None
    assert any("corrupt" in record.message for record in caplog.records)


def test_load_fuzz_corrupt_logs_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    FUZZ_RESULT.path(tex).write_text("{ not valid json", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = FUZZ_RESULT.load(tex)

    assert loaded is None
    assert any("corrupt" in record.message for record in caplog.records)


def test_a_report_with_no_checks_key_loads_as_corrupt(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.path(tex).write_text("{}", encoding="utf-8")

    assert PROB_REPORT.load(tex) is None


def test_a_report_with_an_empty_check_list_is_not_a_pass(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.path(tex).write_text('{"checks": []}', encoding="utf-8")

    loaded = PROB_REPORT.load(tex)

    assert loaded is not None
    assert loaded.ok is False


@pytest.mark.parametrize("payload", ["[]", '"x"', "3", "null"])
@pytest.mark.parametrize(
    "kind", [PROB_REPORT, FUZZ_RESULT, PARTITION_REPORT, AUDIT_REPORT]
)
def test_a_report_file_that_is_not_an_object_loads_as_corrupt(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    kind: ReportKind[Any],
    payload: str,
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    kind.path(tex).write_text(payload, encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = kind.load(tex)

    assert loaded is None
    assert any("corrupt" in record.message for record in caplog.records)


@pytest.mark.parametrize("ok", ['"false"', "1", "null"])
def test_a_fuzz_result_whose_ok_is_not_a_boolean_loads_as_corrupt(
    tmp_path: Path, ok: str
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    FUZZ_RESULT.path(tex).write_text(f'{{"ok": {ok}, "errors": []}}', encoding="utf-8")

    assert FUZZ_RESULT.load(tex) is None


def test_a_large_non_boolean_ok_is_named_by_type_not_copied_into_the_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    big = "x" * 10_000
    FUZZ_RESULT.path(tex).write_text(
        f'{{"ok": "{big}", "errors": []}}', encoding="utf-8"
    )

    with caplog.at_level(logging.WARNING):
        FUZZ_RESULT.load(tex)

    logged = " ".join(record.getMessage() for record in caplog.records)
    assert "found str" in logged
    assert big not in logged


def test_a_report_path_that_cannot_be_read_loads_as_absent_and_is_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.path(tex).mkdir()

    with caplog.at_level(logging.WARNING):
        loaded = PROB_REPORT.load(tex)

    assert loaded is None
    assert any("could not be read" in record.message for record in caplog.records)


def test_a_report_whose_existence_cannot_be_checked_loads_as_absent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Python 3.13's Path.exists raises PermissionError for a path inside a
    # directory the process cannot search; 3.14 returns False instead.
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    report_path = PROB_REPORT.path(tex)

    def unsearchable(path: Path, *, follow_symlinks: bool = True) -> bool:
        if path == report_path:
            raise PermissionError(13, "Permission denied", str(path))
        return True

    def unreadable(path: Path, encoding: str | None = None) -> str:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(Path, "exists", unsearchable)
    monkeypatch.setattr(Path, "read_text", unreadable)

    with caplog.at_level(logging.WARNING):
        loaded = PROB_REPORT.load(tex)

    assert loaded is None
    assert any("could not be read" in record.message for record in caplog.records)


def test_load_partition_corrupt_logs_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PARTITION_REPORT.path(tex).write_text("{ not valid json", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = PARTITION_REPORT.load(tex)

    assert loaded is None
    assert any("corrupt" in record.message for record in caplog.records)


def test_load_audit_corrupt_logs_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    AUDIT_REPORT.path(tex).write_text("{ not valid json", encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        loaded = AUDIT_REPORT.load(tex)

    assert loaded is None
    assert any("corrupt" in record.message for record in caplog.records)


def test_is_stale_when_no_report(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    assert PROB_REPORT.is_stale(tex) is True


def test_is_stale_when_tex_newer(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.save(tex, _make_report())
    # Set tex mtime 10 seconds ahead of report to guarantee staleness
    rpt_path = tmp_path / "spec.report.json"
    rpt_mtime = rpt_path.stat().st_mtime
    os.utime(tex, (rpt_mtime + 10, rpt_mtime + 10))
    assert PROB_REPORT.is_stale(tex) is True


def test_is_stale_when_report_newer(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.save(tex, _make_report())
    # Set tex mtime 10 seconds before report to guarantee freshness
    rpt_path = tmp_path / "spec.report.json"
    rpt_mtime = rpt_path.stat().st_mtime
    os.utime(tex, (rpt_mtime - 10, rpt_mtime - 10))
    assert PROB_REPORT.is_stale(tex) is False


def test_counter_example_roundtrip(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    report = ProbReport(
        timestamp="2026-03-12T00:00:00Z",
        probcli_version="1.13.1",
        setsize=2,
        checks=[
            CheckResult(
                name="model_check", status=CheckStatus.failed, detail="violation"
            ),
        ],
        operations=[],
        counter_example=CounterExample(
            steps=[
                TraceStep(step_number=0, operation="INITIALISATION", state={"x": "0"}),
                TraceStep(step_number=1, operation="Increment", state={"x": "11"}),
            ],
            violation="x ≤ 10",
        ),
        states_analysed=5,
        transitions_fired=8,
    )

    PROB_REPORT.save(tex, report)
    loaded = PROB_REPORT.load(tex)
    assert loaded is not None
    assert not loaded.ok
    assert loaded.counter_example is not None
    assert len(loaded.counter_example.steps) == 2
    assert loaded.counter_example.steps[1].operation == "Increment"
    assert loaded.counter_example.violation == "x ≤ 10"


# ---------------------------------------------------------------------------
# Fuzz report
# ---------------------------------------------------------------------------


def test_fuzz_path() -> None:
    p = FUZZ_RESULT.path(Path("examples/claude-code.tex"))
    assert p == Path("examples/claude-code.fuzz.json")


def test_fuzz_roundtrip(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    result = FuzzResult(
        ok=False,
        errors=[FuzzError(line=10, column=5, message="undeclared identifier")],
    )
    FUZZ_RESULT.save(tex, result)
    loaded = FUZZ_RESULT.load(tex)
    assert loaded is not None
    assert not loaded.ok
    assert len(loaded.errors) == 1
    assert loaded.errors[0].message == "undeclared identifier"


def test_load_fuzz_missing(tmp_path: Path) -> None:
    assert FUZZ_RESULT.load(tmp_path / "missing.tex") is None


# ---------------------------------------------------------------------------
# Partition report
# ---------------------------------------------------------------------------


def test_partition_path() -> None:
    p = PARTITION_REPORT.path(Path("examples/claude-code.tex"))
    assert p == Path("examples/claude-code.partition.json")


def test_partition_roundtrip(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    report = PartitionReport(
        specification="spec.tex",
        timestamp="2026-03-12T00:00:00Z",
        operations=[
            OperationPartitions(
                name="Increment",
                kind="delta",
                inputs=[{"name": "n", "type": "nat"}],
                state_vars=["x"],
                branches=[{"id": 1, "description": "Normal", "condition": "x < 10"}],
                partitions=[
                    Partition(
                        id=1,
                        class_name="happy-path",
                        branch=1,
                        status=PartitionStatus.accepted,
                        inputs={"n": 1},
                        pre_state={"x": 5},
                        post_state={"x": 6},
                    ),
                    Partition(
                        id=2,
                        class_name="rejected",
                        branch=None,
                        status=PartitionStatus.rejected,
                        inputs={"n": 1},
                        pre_state={"x": 10},
                        post_state=None,
                        notes="Precondition fails",
                    ),
                ],
            )
        ],
    )
    PARTITION_REPORT.save(tex, report)
    loaded = PARTITION_REPORT.load(tex)
    assert loaded is not None
    assert loaded.specification == "spec.tex"
    assert len(loaded.operations) == 1
    op = loaded.operations[0]
    assert op.name == "Increment"
    assert len(op.partitions) == 2
    assert op.partitions[0].class_name == "happy-path"
    assert op.partitions[0].post_state == {"x": 6}
    assert op.partitions[1].status == PartitionStatus.rejected
    assert op.partitions[1].post_state is None
    assert op.summary == {"total": 2, "accepted": 1, "rejected": 1, "pruned": 0}


def test_load_partition_missing(tmp_path: Path) -> None:
    assert PARTITION_REPORT.load(tmp_path / "missing.tex") is None


# ---------------------------------------------------------------------------
# Audit report
# ---------------------------------------------------------------------------


def test_audit_path() -> None:
    p = AUDIT_REPORT.path(Path("examples/claude-code.tex"))
    assert p == Path("examples/claude-code.audit.json")


def test_audit_roundtrip(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    report = AuditReport(
        specification="spec.tex",
        test_directory="tests/",
        timestamp="2026-03-12T00:00:00Z",
        constraints=[
            AuditConstraint(
                text="x <= 10",
                category="invariant",
                source="State",
                covered_by="test_state.py:15",
                confidence=AuditConfidence.high,
            ),
        ],
        uncovered=[
            AuditSuggestion(
                text="x >= 0",
                category="invariant",
                source="State",
                suggestion="Test lower bound",
                test_pattern="assert x >= 0",
            ),
        ],
    )
    AUDIT_REPORT.save(tex, report)
    loaded = AUDIT_REPORT.load(tex)
    assert loaded is not None
    assert loaded.specification == "spec.tex"
    assert loaded.test_directory == "tests/"
    assert len(loaded.constraints) == 1
    assert loaded.constraints[0].covered_by == "test_state.py:15"
    assert loaded.constraints[0].confidence == AuditConfidence.high
    assert len(loaded.uncovered) == 1
    assert loaded.uncovered[0].suggestion == "Test lower bound"
    assert loaded.percentage == 50  # 1 covered out of 2 total


def test_load_audit_missing(tmp_path: Path) -> None:
    assert AUDIT_REPORT.load(tmp_path / "missing.tex") is None


# ---------------------------------------------------------------------------
# load_all_reports
# ---------------------------------------------------------------------------


def test_load_all_reports_all_absent(tmp_path: Path) -> None:
    bundle = load_all_reports(tmp_path / "spec.tex")
    assert bundle.report is None
    assert bundle.fuzz is None
    assert bundle.partition is None
    assert bundle.audit is None


def test_load_all_reports_loads_each_present(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    PROB_REPORT.save(tex, _make_report())
    FUZZ_RESULT.save(tex, FuzzResult(ok=True))

    bundle = load_all_reports(tex)

    assert bundle.report is not None
    assert bundle.report.states_analysed == 10
    assert bundle.fuzz is not None
    assert bundle.fuzz.ok is True
    # partition/audit were never written, so they stay absent.
    assert bundle.partition is None
    assert bundle.audit is None
