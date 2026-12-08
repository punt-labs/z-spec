"""Humble-object tests for PartitionCommand — an in-memory store, no I/O."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from punt_zspec.adapters.tools.report import PARTITION_REPORT
from punt_zspec.commands.partition import PartitionCommand, SavedReport
from punt_zspec.commands.result import CommandFailure
from punt_zspec.domain.partition import PartitionReport
from tests.support.report_store import MemoryStore

_EMPTY_REPORT = PartitionReport(specification="s", timestamp="", operations=[])


def test_partition_persists_and_returns_ok(spec: Path) -> None:
    out = spec.parent / "s.partition.json"
    store = MemoryStore[PartitionReport](decode=lambda _d: _EMPTY_REPORT, saved_to=out)
    cmd = PartitionCommand(store=store)

    result = cmd.run(spec, json.dumps({"operations": []}))

    assert result.is_ok
    assert result.unwrap() == SavedReport(out)
    assert store.saves == [(spec, _EMPTY_REPORT)]


def test_partition_ok_wire_format(spec: Path) -> None:
    out = spec.parent / "s.partition.json"
    store = MemoryStore[PartitionReport](decode=lambda _d: _EMPTY_REPORT, saved_to=out)

    result = PartitionCommand(store=store).run(spec, "{}")

    assert result.to_json() == f'{{"ok": true, "path": "{out}"}}'


def test_partition_spec_not_found(tmp_path: Path) -> None:
    missing = tmp_path / "nope.tex"
    cmd = PartitionCommand(store=MemoryStore[PartitionReport]())

    result = cmd.run(missing, "{}")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.spec_not_found
    expected = f'{{"ok": false, "error": "Spec file not found: {missing}"}}'
    assert result.to_json() == expected


def test_partition_invalid_json(spec: Path) -> None:
    cmd = PartitionCommand(store=MemoryStore[PartitionReport]())

    result = cmd.run(spec, "not json")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report
    assert "Invalid partition report" in error.message


def test_partition_invalid_schema(spec: Path) -> None:
    def decode(_data: dict[str, Any]) -> PartitionReport:
        raise KeyError("operations")

    cmd = PartitionCommand(store=MemoryStore[PartitionReport](decode=decode))

    result = cmd.run(spec, "{}")

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report


@pytest.mark.parametrize("payload", ["[]", "null", '"x"', "3"])
def test_partition_non_dict_json_is_invalid(spec: Path, payload: str) -> None:
    # The real decoder calls .get() on the parsed value; a non-dict raises
    # AttributeError, which the command must classify as invalid_report.
    store = MemoryStore[PartitionReport](decode=PARTITION_REPORT.decode)

    result = PartitionCommand(store=store).run(spec, payload)

    assert not result.is_ok
    error = result.error
    assert error is not None
    assert error.kind is CommandFailure.invalid_report
    assert "Invalid partition report" in error.message
