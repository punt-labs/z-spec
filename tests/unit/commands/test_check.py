"""Humble-object tests for CheckCommand — no fuzz, no subprocess."""

from __future__ import annotations

from pathlib import Path
from typing import Self, final

import pytest

from punt_zspec.commands.check import CheckCommand
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.fuzz import FuzzError, FuzzResult
from tests.support.report_store import MemoryStore


@final
class _Fuzz:
    """A located fuzz that returns a fixed result and records each spec."""

    _result: FuzzResult
    _checked: list[Path]
    __slots__ = ("_checked", "_result")

    def __new__(cls, result: FuzzResult) -> Self:
        self = super().__new__(cls)
        self._result = result
        self._checked = []
        return self

    @property
    def checked(self) -> list[Path]:
        return list(self._checked)

    def locate(self) -> Self:
        return self

    def check(self, spec: Path, /) -> FuzzResult:
        self._checked.append(spec)
        return self._result


@final
class _NoFuzz:
    """A locator that finds no fuzz installed."""

    __slots__ = ()

    def locate(self) -> None:
        return None


@final
class _UnreachableFuzz:
    """A fuzz locator the command must never consult."""

    __slots__ = ()

    def locate(self) -> None:
        pytest.fail("fuzz must not be looked up")


def test_check_persists_and_returns_ok(spec: Path) -> None:
    fuzz = _Fuzz(FuzzResult(ok=True))
    store = MemoryStore[FuzzResult](saved_to=spec)
    cmd = CheckCommand(fuzz=fuzz, store=store)

    result = cmd.run(spec)

    assert result.is_ok
    assert result.unwrap().ok
    assert fuzz.checked == [spec]
    assert store.saves == [(spec, FuzzResult(ok=True))]


def test_check_persists_even_when_fuzz_reports_errors(spec: Path) -> None:
    found = FuzzResult(ok=False, errors=[FuzzError(line=10, column=3, message="bad")])
    store = MemoryStore[FuzzResult](saved_to=spec)
    cmd = CheckCommand(fuzz=_Fuzz(found), store=store)

    result = cmd.run(spec)

    assert result.is_ok
    assert not result.unwrap().ok
    assert store.saves == [(spec, found)]


def test_check_binary_missing_returns_mcp_wire_failure(spec: Path) -> None:
    cmd = CheckCommand(fuzz=_NoFuzz(), store=MemoryStore[FuzzResult]())

    result = cmd.run(spec)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.binary_missing
    assert result.to_json() == (
        '{"ok": false, "error": "fuzz not found", '
        '"hint": "Set $FUZZ or add fuzz to PATH."}'
    )


def test_check_spec_not_found_returns_failure(tmp_path: Path) -> None:
    missing = tmp_path / "nope.tex"
    cmd = CheckCommand(fuzz=_UnreachableFuzz(), store=MemoryStore[FuzzResult]())

    result = cmd.run(missing)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found
    expected = f'{{"ok": false, "error": "Spec file not found: {missing}"}}'
    assert result.to_json() == expected


def test_a_missing_spec_is_reported_before_a_missing_fuzz(tmp_path: Path) -> None:
    missing = tmp_path / "nope.tex"

    result = CheckCommand(fuzz=_NoFuzz(), store=MemoryStore[FuzzResult]()).run(missing)

    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found
