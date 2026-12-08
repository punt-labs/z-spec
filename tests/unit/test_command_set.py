"""CommandSet: each command is built on the real adapter it is meant to use."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from punt_zspec import __version__
from punt_zspec.adapters.tools.report import (
    AUDIT_REPORT,
    PARTITION_REPORT,
    PROB_REPORT,
)
from punt_zspec.command_set import CommandSet
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.audit import AuditReport
from punt_zspec.domain.partition import PartitionReport
from punt_zspec.domain.prob import CheckResult, CheckStatus, ProbReport


@pytest.fixture
def spec(tmp_path: Path) -> Path:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    return tex


@pytest.fixture
def no_binaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide fuzz and probcli: no override variables, no PATH, no home install."""
    monkeypatch.delenv("FUZZ", raising=False)
    monkeypatch.delenv("PROBCLI", raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


@pytest.mark.usefixtures("no_binaries")
def test_check_reports_fuzz_missing_when_it_is_not_installed(spec: Path) -> None:
    error = CommandSet.check().run(spec).error

    assert error is not None
    assert error.kind is CommandFailure.binary_missing
    assert error.message == "fuzz not found"


@pytest.mark.usefixtures("no_binaries")
def test_test_reports_probcli_missing(spec: Path) -> None:
    error = CommandSet.test().run(spec).error

    assert error is not None
    assert error.kind is CommandFailure.binary_missing
    assert error.message == "probcli not found"


@pytest.mark.usefixtures("no_binaries")
def test_animate_reports_probcli_missing(spec: Path) -> None:
    error = CommandSet.animate().run(spec).error

    assert error is not None
    assert error.message == "probcli not found"


@pytest.mark.usefixtures("no_binaries")
def test_model_check_reports_probcli_missing(spec: Path) -> None:
    error = CommandSet.model_check().run(spec).error

    assert error is not None
    assert error.message == "probcli not found"


def _lookup_denied(*_args: object) -> None:
    raise PermissionError("override inside an unreadable directory")


@pytest.mark.parametrize(
    "verb", ["check", "test", "animate", "model_check"], ids=lambda v: v
)
def test_a_missing_spec_is_reported_before_the_binary_is_looked_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verb: str
) -> None:
    # A lookup that cannot even inspect its override must not hide the
    # missing spec: the spec is checked first, the binary only after.
    monkeypatch.setattr("punt_zspec.adapters.tools.fuzz.resolve_fuzz", _lookup_denied)
    monkeypatch.setattr(
        "punt_zspec.adapters.tools.prob.resolve_probcli", _lookup_denied
    )
    command = getattr(CommandSet, verb)()

    error = command.run(tmp_path / "missing.tex").error

    assert error is not None
    assert error.kind is CommandFailure.spec_not_found


@pytest.mark.usefixtures("no_binaries")
def test_doctor_names_this_package_s_version_and_finds_no_binaries() -> None:
    result = CommandSet.doctor().run()

    report = result.unwrap()
    assert report.version == __version__
    assert report.healthy is False


def test_report_reads_the_saved_prob_report(spec: Path) -> None:
    saved = ProbReport(
        timestamp="2026-01-01T00:00:00Z",
        probcli_version="1.13.1",
        setsize=2,
        checks=[CheckResult("init", CheckStatus.passed, "OK")],
        operations=[],
        counter_example=None,
        states_analysed=1,
        transitions_fired=0,
    )
    PROB_REPORT.save(spec, saved)

    assert CommandSet.report().run(spec).unwrap() == saved


def test_partition_saves_beside_the_spec(spec: Path) -> None:
    authored = PartitionReport(specification="spec.tex", timestamp="", operations=[])

    CommandSet.partition().run(spec, json.dumps(authored.to_dict())).unwrap()

    assert PARTITION_REPORT.load(spec) == authored


def test_audit_saves_beside_the_spec(spec: Path) -> None:
    authored = AuditReport(
        specification="spec.tex",
        test_directory="tests/",
        timestamp="",
        constraints=[],
        uncovered=[],
    )

    CommandSet.audit().run(spec, json.dumps(authored.to_dict())).unwrap()

    assert AUDIT_REPORT.load(spec) == authored
