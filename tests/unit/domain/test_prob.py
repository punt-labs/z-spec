"""Tests for punt_zspec.domain.prob."""

from __future__ import annotations

import pytest

from punt_zspec.domain.prob import (
    AnimateOptions,
    CheckResult,
    CheckStatus,
    OperationCoverage,
    ProbOptions,
    ProbReport,
)
from punt_zspec.domain.trace import CounterExample, TraceStep


def test_prob_options_defaults() -> None:
    opts = ProbOptions()

    assert opts.setsize == 2
    assert opts.max_ops == 1000
    assert opts.timeout_ms == 30000


def test_animate_options_defaults() -> None:
    opts = AnimateOptions()

    assert opts.steps == 20
    assert opts.setsize == 2


def test_prob_options_render_as_probcli_preferences() -> None:
    opts = ProbOptions(setsize=3, max_ops=50, timeout_ms=7000)

    assert opts.preferences() == [
        *("-p", "DEFAULT_SETSIZE", "3"),
        *("-p", "MAX_OPERATIONS", "50"),
        *("-p", "TIME_OUT", "7000"),
    ]


def test_animate_options_render_as_probcli_animate_arguments() -> None:
    opts = AnimateOptions(steps=9, setsize=4)

    assert opts.animate_args() == ["-animate", "9", "-p", "DEFAULT_SETSIZE", "4"]


def test_prob_options_is_frozen() -> None:
    opts = ProbOptions()

    with pytest.raises(AttributeError):
        opts.setsize = 5  # type: ignore[misc]


def _report(
    checks: list[CheckResult],
    counter_example: CounterExample | None = None,
) -> ProbReport:
    return ProbReport(
        timestamp="2026-01-01T00:00:00Z",
        probcli_version="1.13.1",
        setsize=1,
        checks=checks,
        operations=[OperationCoverage("Op", 3)],
        counter_example=counter_example,
        states_analysed=42,
        transitions_fired=150,
    )


def test_coverage_is_derived_from_the_fire_count() -> None:
    assert OperationCoverage("Op", 3).covered is True
    assert OperationCoverage("Op", 0).covered is False


def test_to_dict_carries_the_derived_coverage() -> None:
    assert OperationCoverage("Op", 0).to_dict() == {
        "name": "Op",
        "times_fired": 0,
        "covered": False,
    }


def test_ok_is_false_when_any_check_failed() -> None:
    report = _report([CheckResult("deadlock", CheckStatus.failed)])
    assert report.ok is False


def test_ok_is_true_for_skipped_and_passed() -> None:
    report = _report(
        [
            CheckResult("a", CheckStatus.passed),
            CheckResult("c", CheckStatus.skipped),
        ]
    )
    assert report.ok is True


def test_ok_is_false_when_no_check_ran() -> None:
    """No check reached a verdict, so nothing was established to pass."""
    assert _report([]).ok is False


def test_ok_is_false_when_every_check_was_skipped() -> None:
    """Skipped checks establish nothing, so a run of only skips is not a pass."""
    report = _report(
        [CheckResult("a", CheckStatus.skipped), CheckResult("b", CheckStatus.skipped)]
    )
    assert report.ok is False


def test_ok_is_false_when_a_check_only_warned() -> None:
    """A warning is an unestablished claim, and unestablished is not passing."""
    report = _report(
        [
            CheckResult("a", CheckStatus.passed),
            CheckResult("b", CheckStatus.warning, "not certified complete"),
        ]
    )
    assert report.ok is False


def test_to_dict_omits_counter_example_when_absent() -> None:
    report = _report([CheckResult("a", CheckStatus.passed)])
    assert "counter_example" not in report.to_dict()


def test_to_dict_nests_counter_example_when_present() -> None:
    example = CounterExample(
        steps=[TraceStep(1, "Op", {"x": "0"})], violation="inv broken"
    )
    report = _report([CheckResult("a", CheckStatus.failed)], example)
    assert report.to_dict()["counter_example"] == {
        "steps": [{"step_number": 1, "operation": "Op", "state": {"x": "0"}}],
        "violation": "inv broken",
    }
