"""Humble-object tests for ModelCheckCommand — no probcli, no subprocess."""

from __future__ import annotations

from pathlib import Path

from punt_zspec.commands.model_check import ModelCheckCommand
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.prob import ProbOptions, ProbReport
from tests.support.prob_tool import FakeProb, NoProb, UnreachableProb, sample_report
from tests.support.report_store import MemoryStore


def test_model_check_persists_and_threads_options(spec: Path) -> None:
    report = sample_report()
    prob = FakeProb(report)
    store = MemoryStore[ProbReport](saved_to=spec)
    options = ProbOptions(setsize=4, max_ops=88, timeout_ms=12000)

    result = ModelCheckCommand(prob=prob, store=store).run(spec, options)

    assert result.is_ok
    assert result.unwrap() is report
    assert prob.runs == [("model_check", spec, options)]
    assert store.saves == [(spec, report)]


def test_model_check_binary_missing_returns_wire_failure(spec: Path) -> None:
    cmd = ModelCheckCommand(prob=NoProb(), store=MemoryStore[ProbReport]())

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
    cmd = ModelCheckCommand(prob=UnreachableProb(), store=MemoryStore[ProbReport]())

    result = cmd.run(tmp_path / "nope.tex")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found


def test_model_check_uses_default_options(spec: Path) -> None:
    prob = FakeProb(sample_report())
    store = MemoryStore[ProbReport](saved_to=spec)

    ModelCheckCommand(prob=prob, store=store).run(spec)

    assert prob.runs == [
        ("model_check", spec, ProbOptions(setsize=2, max_ops=1000, timeout_ms=30000))
    ]
