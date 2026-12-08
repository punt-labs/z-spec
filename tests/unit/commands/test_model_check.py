"""Humble-object tests for ModelCheckCommand — no probcli, no subprocess."""

from __future__ import annotations

from pathlib import Path

import pytest

from punt_zspec.commands.model_check import ModelCheckCommand
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain import ProbReport
from punt_zspec.domain.prob import ProbOptions


def _report() -> ProbReport:
    return ProbReport(
        timestamp="2020-01-01T00:00:00+00:00",
        probcli_version="1.0.0",
        setsize=2,
        checks=[],
        operations=[],
        counter_example=None,
        states_analysed=0,
        transitions_fired=0,
    )


def _present() -> Path | None:
    return Path("/bin/probcli")


def _unreachable_run(
    _spec: Path, _binary: Path, _options: ProbOptions, /
) -> ProbReport:
    pytest.fail("runner must not be called")


def _unreachable_persist(_spec: Path, _report: ProbReport, /) -> Path:
    pytest.fail("persister must not be called")


def test_model_check_persists_and_threads_options(spec: Path) -> None:
    report = _report()
    seen: list[ProbOptions] = []
    saved: list[tuple[Path, ProbReport]] = []

    def run(_s: Path, _b: Path, options: ProbOptions, /) -> ProbReport:
        seen.append(options)
        return report

    def persist(s: Path, r: ProbReport, /) -> Path:
        saved.append((s, r))
        return s

    cmd = ModelCheckCommand(resolve=_present, run=run, persist=persist)
    options = ProbOptions(setsize=4, max_ops=88, timeout_ms=12000)

    result = cmd.run(spec, options)

    assert result.is_ok
    assert result.unwrap() is report
    assert seen == [options]
    assert saved == [(spec, report)]


def test_model_check_binary_missing_returns_wire_failure(spec: Path) -> None:
    cmd = ModelCheckCommand(
        resolve=lambda: None, run=_unreachable_run, persist=_unreachable_persist
    )

    result = cmd.run(spec)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.binary_missing
    assert result.to_json() == (
        '{"ok": false, "error": "probcli not found", '
        '"hint": "Set $PROBCLI or add probcli to PATH."}'
    )


def test_model_check_spec_not_found_returns_failure(tmp_path: Path) -> None:
    cmd = ModelCheckCommand(
        resolve=lambda: pytest.fail("resolver must not be called"),
        run=_unreachable_run,
        persist=_unreachable_persist,
    )

    result = cmd.run(tmp_path / "nope.tex")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found
