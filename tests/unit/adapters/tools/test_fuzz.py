"""Tests for punt_zspec.adapters.tools.fuzz."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import patch

from punt_zspec.adapters.tools.fuzz import Fuzz, resolve_fuzz

if TYPE_CHECKING:
    import pytest


def test_resolve_fuzz_from_env(tmp_path: Path) -> None:
    binary = tmp_path / "fuzz"
    binary.write_text("#!/bin/sh\n")
    with patch.dict("os.environ", {"FUZZ": str(binary)}):
        result = resolve_fuzz()
    assert result == binary


def test_resolve_fuzz_from_path() -> None:
    with patch("shutil.which", return_value="/usr/local/bin/fuzz"):
        result = resolve_fuzz()
    assert result == Path("/usr/local/bin/fuzz")


def test_resolve_fuzz_not_found() -> None:
    with (
        patch.dict("os.environ", {}, clear=True),
        patch("shutil.which", return_value=None),
    ):
        result = resolve_fuzz()
    assert result is None


def test_locate_returns_none_when_fuzz_is_absent() -> None:
    with (
        patch.dict("os.environ", {}, clear=True),
        patch("shutil.which", return_value=None),
    ):
        assert Fuzz.locate() is None


def test_locate_binds_the_binary_resolve_fuzz_finds(tmp_path: Path) -> None:
    binary = tmp_path / "fuzz"
    binary.write_text("#!/bin/sh\n")
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    clean = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

    with (
        patch.dict("os.environ", {"FUZZ": str(binary)}),
        patch("subprocess.run", return_value=clean) as run,
    ):
        fuzz = Fuzz.locate()
        assert fuzz is not None
        fuzz.check(tex)

    assert run.call_args.args[0] == [str(binary), "-t", str(tex)]


def test_fuzz_check_success(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    binary = Path("/usr/local/bin/fuzz")

    mock_result = subprocess.CompletedProcess(
        args=[], returncode=0, stdout="0 type errors\n", stderr=""
    )
    with patch("subprocess.run", return_value=mock_result):
        result = Fuzz(binary).check(tex)

    assert result.ok is True
    assert len(result.errors) == 0


def test_fuzz_check_type_error(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    binary = Path("/usr/local/bin/fuzz")

    mock_result = subprocess.CompletedProcess(
        args=[],
        returncode=1,
        stdout="",
        stderr='"spec.tex", line 42, col 5: Type mismatch: expected NAT, got INT\n',
    )
    with patch("subprocess.run", return_value=mock_result):
        result = Fuzz(binary).check(tex)

    assert result.ok is False
    assert len(result.errors) == 1
    assert result.errors[0].line == 42
    assert result.errors[0].column == 5
    assert "Type mismatch" in result.errors[0].message


def test_fuzz_check_multiple_errors(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    binary = Path("/usr/local/bin/fuzz")

    mock_result = subprocess.CompletedProcess(
        args=[],
        returncode=1,
        stdout="",
        stderr=(
            '"spec.tex", line 10, col 3: Undeclared variable x\n'
            '"spec.tex", line 20, col 7: Type mismatch\n'
        ),
    )
    with patch("subprocess.run", return_value=mock_result):
        result = Fuzz(binary).check(tex)

    assert result.ok is False
    assert len(result.errors) == 2


def test_fuzz_check_unstructured_error(tmp_path: Path) -> None:
    tex = tmp_path / "spec.tex"
    tex.write_text("dummy")
    binary = Path("/usr/local/bin/fuzz")

    mock_result = subprocess.CompletedProcess(
        args=[], returncode=1, stdout="", stderr="Segmentation fault\n"
    )
    with patch("subprocess.run", return_value=mock_result):
        result = Fuzz(binary).check(tex)

    assert result.ok is False
    assert len(result.errors) == 1
    assert "Segmentation fault" in result.errors[0].message


def test_an_override_naming_no_file_is_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # A wrong $FUZZ must not silently hand the run to whatever fuzz is on PATH.
    missing = tmp_path / "no-such-fuzz"
    with (
        patch.dict("os.environ", {"FUZZ": str(missing)}),
        patch("shutil.which", return_value="/usr/local/bin/fuzz"),
        caplog.at_level(logging.WARNING),
    ):
        result = resolve_fuzz()

    assert result == Path("/usr/local/bin/fuzz")
    assert any(
        "FUZZ" in r.getMessage() and str(missing) in r.getMessage()
        for r in caplog.records
    )
