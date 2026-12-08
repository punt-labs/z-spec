"""Tests for SpecFile: reading a .tex spec from disk and parsing it."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from punt_zspec.adapters.tools.spec_file import SpecFile
from punt_zspec.domain.spec import BlockKind

_EXAMPLES: Final[Path] = Path(__file__).resolve().parents[4] / "examples"


def test_spec_file_reads_the_file_and_records_its_path(tmp_path: Path) -> None:
    spec = tmp_path / "ledger.tex"
    spec.write_text("\\section{Types}", encoding="utf-8")

    model = SpecFile.parse(spec)

    assert model.title == "ledger"
    assert model.sections == ["Types"]
    assert model.source_path == str(spec)


def test_an_untitled_spec_is_named_by_the_operating_system_s_own_stem(
    tmp_path: Path,
) -> None:
    # On POSIX a backslash is an ordinary filename character, not a separator.
    spec = tmp_path / "team\\ledger.tex"
    spec.write_text("\\section{Types}", encoding="utf-8")

    assert SpecFile.parse(spec).title == spec.stem


def test_spec_file_parses_the_shipped_claude_code_example() -> None:
    spec = SpecFile.parse(_EXAMPLES / "claude-code.tex")

    assert spec.title == "Claude Code: A Z Specification"
    assert len(spec.blocks) > 10
    assert any(b.kind == BlockKind.schema for b in spec.blocks)
    assert any(b.kind == BlockKind.zed for b in spec.blocks)
