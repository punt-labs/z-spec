"""Humble-object tests for AuditCommand — an in-memory store, no I/O."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from punt_zspec.adapters.tools.report import AUDIT_REPORT
from punt_zspec.commands.audit import AuditCommand
from punt_zspec.commands.partition import SavedReport
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.audit import AuditReport
from tests.support.report_store import MemoryStore

_EMPTY_REPORT = AuditReport(
    specification="s",
    test_directory="",
    timestamp="",
    constraints=[],
    uncovered=[],
)


def test_audit_persists_and_returns_ok(spec: Path) -> None:
    out = spec.parent / "s.audit.json"
    store = MemoryStore[AuditReport](decode=lambda _d: _EMPTY_REPORT, saved_to=out)
    cmd = AuditCommand(store=store)

    result = cmd.run(spec, json.dumps({"constraints": []}))

    assert result.is_ok
    assert result.unwrap() == SavedReport(out)
    assert store.saves == [(spec, _EMPTY_REPORT)]


def test_audit_spec_not_found(tmp_path: Path) -> None:
    missing = tmp_path / "nope.tex"
    cmd = AuditCommand(store=MemoryStore[AuditReport]())

    result = cmd.run(missing, "{}")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found


def test_audit_invalid_json(spec: Path) -> None:
    cmd = AuditCommand(store=MemoryStore[AuditReport]())

    result = cmd.run(spec, "{bad}")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report
    assert "Invalid audit report" in error.message


def test_audit_invalid_schema(spec: Path) -> None:
    def decode(_data: dict[str, Any]) -> AuditReport:
        raise KeyError("constraints")

    cmd = AuditCommand(store=MemoryStore[AuditReport](decode=decode))

    result = cmd.run(spec, "{}")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report


@pytest.mark.parametrize("payload", ["[]", "null", '"x"', "3"])
def test_audit_non_dict_json_is_invalid(spec: Path, payload: str) -> None:
    # The real decoder calls .get() on the parsed value; a non-dict raises
    # AttributeError, which the command must classify as invalid_report.
    store = MemoryStore[AuditReport](decode=AUDIT_REPORT.decode)

    result = AuditCommand(store=store).run(spec, payload)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report
    assert "Invalid audit report" in error.message
