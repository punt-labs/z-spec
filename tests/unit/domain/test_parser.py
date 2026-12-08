"""Tests for punt_zspec.domain.parser."""

from __future__ import annotations

from pathlib import Path

import pytest

from punt_zspec.adapters.tools.spec_file import SpecFile
from punt_zspec.domain import BlockKind, ZBlock
from punt_zspec.domain.parser import (
    SchemaBox,
    SpecText,
    latex_to_unicode,
    normalize_z_body,
)


def test_latex_to_unicode_basic() -> None:
    assert latex_to_unicode(r"\nat") == "ℕ"
    assert latex_to_unicode(r"\num") == "ℤ"
    assert latex_to_unicode(r"\in") == "∈"
    assert latex_to_unicode(r"\emptyset") == "∅"


def test_latex_to_unicode_no_partial_match() -> None:
    # \natural should NOT match \nat + ural
    result = latex_to_unicode(r"\natural")
    assert result == r"\natural"


def test_latex_to_unicode_combined() -> None:
    result = latex_to_unicode(r"x : \nat \cross \nat")
    assert result == "x : ℕ × ℕ"


def test_latex_to_unicode_prime() -> None:
    assert latex_to_unicode("x'") == "x′"
    assert latex_to_unicode("state'") == "state′"


def test_normalize_z_body_strips_comments() -> None:
    body = "x : \\nat\n% this is a comment\ny : \\num"
    result = normalize_z_body(body)
    assert "comment" not in result
    assert "x : ℕ" in result
    assert "y : ℤ" in result


def test_normalize_z_body_replaces_linebreaks() -> None:
    body = r"x : \nat \\ y : \num"
    result = normalize_z_body(body)
    lines = result.split("\n")
    assert len(lines) == 2


def test_normalize_z_body_replaces_quad() -> None:
    body = r"\quad~x : \nat"
    result = normalize_z_body(body)
    assert result.startswith("  x")


def test_render_schema_box_with_predicates() -> None:
    block = ZBlock(
        kind=BlockKind.schema,
        name="State",
        declarations=r"x : \nat",
        predicates=r"x \leq 10",
        section="State",
        line_number=1,
    )
    box = SchemaBox(block).render()
    assert "┌─ State" in box
    assert "│ x : ℕ" in box
    assert "├" in box
    assert "│ x ≤ 10" in box
    assert "└" in box


def test_render_schema_box_without_predicates() -> None:
    block = ZBlock(
        kind=BlockKind.zed,
        name="",
        declarations=r"Color ::= red | green | blue",
        predicates="",
        section="Types",
        line_number=1,
    )
    box = SchemaBox(block).render()
    assert "┌" in box
    assert "├" not in box  # no predicates → no mid-rule
    assert "│ Color ::= red | green | blue" in box
    assert "└" in box


def test_parse_spec_extracts_blocks(tmp_path: Path) -> None:
    tex = r"""
\documentclass{article}
\usepackage{fuzz}
\begin{document}
\title{Test Spec}

\section{Types}

\begin{zed}
  Color ::= red | green | blue
\end{zed}

\section{State}

\begin{schema}{MyState}
  x : \nat
  \where
  x \leq 10
\end{schema}

\section{Constants}

\begin{axdef}
  maxVal : \nat
  \where
  maxVal = 100
\end{axdef}

\end{document}
"""
    spec_file = tmp_path / "test.tex"
    spec_file.write_text(tex)

    spec = SpecFile.parse(spec_file)
    assert spec.title == "Test Spec"
    assert "Types" in spec.sections
    assert "State" in spec.sections
    assert "Constants" in spec.sections

    assert len(spec.blocks) == 3

    # zed block
    zed = spec.blocks[0]
    assert zed.kind == BlockKind.zed
    assert "Color" in zed.declarations
    assert zed.section == "Types"

    # schema block
    schema = spec.blocks[1]
    assert schema.kind == BlockKind.schema
    assert schema.name == "MyState"
    assert r"\nat" in schema.declarations
    assert r"\leq" in schema.predicates
    assert schema.section == "State"

    # axdef block
    axdef = spec.blocks[2]
    assert axdef.kind == BlockKind.axdef
    assert "maxVal" in axdef.declarations
    assert "100" in axdef.predicates
    assert axdef.section == "Constants"


def test_parse_spec_blocks_by_section(tmp_path: Path) -> None:
    tex = r"""
\documentclass{article}
\usepackage{fuzz}
\begin{document}
\title{Group Test}

\section{Types}
\begin{zed}
  A ::= a1 | a2
\end{zed}
\begin{zed}
  B ::= b1 | b2
\end{zed}

\section{State}
\begin{schema}{S}
  x : \nat
  \where
  x = 0
\end{schema}

\end{document}
"""
    spec_file = tmp_path / "group.tex"
    spec_file.write_text(tex)

    spec = SpecFile.parse(spec_file)
    by_section = spec.blocks_by_section()
    assert len(by_section["Types"]) == 2
    assert len(by_section["State"]) == 1


def test_parse_real_spec() -> None:
    """Parse the actual claude-code.tex example if available."""
    path = Path("examples/claude-code.tex")
    if not path.exists():
        return  # skip in CI where examples aren't present

    spec = SpecFile.parse(path)
    assert spec.title == "Claude Code: A Z Specification"
    assert len(spec.blocks) > 10
    assert any(b.kind == BlockKind.schema for b in spec.blocks)
    assert any(b.kind == BlockKind.zed for b in spec.blocks)


@pytest.mark.parametrize(
    ("path", "stem"),
    [
        ("a/b/spec.tex", "spec"),
        ("spec.tex", "spec"),
        ("a/x.y.tex", "x.y"),
        ("a/.hidden", ".hidden"),
        ("noext", "noext"),
        ("a\\b\\w.tex", "w"),
    ],
)
def test_spec_text_stem_drops_directory_and_last_suffix(path: str, stem: str) -> None:
    assert SpecText("", path).stem() == stem


def test_spec_text_model_titles_untitled_text_by_stem() -> None:
    model = SpecText("\\begin{zed} x \\end{zed}", "specs/orders.tex").model()

    assert model.title == "orders"
    assert model.source_path == "specs/orders.tex"


def test_spec_text_model_prefers_the_authored_title() -> None:
    model = SpecText("\\title{Orders}", "specs/orders.tex").model()

    assert model.title == "Orders"


def test_spec_text_model_names_a_gendef_by_its_formal_parameters() -> None:
    text = (
        "\\begin{gendef}[X]\n  first : X\n\\where\n  true\n\\end{gendef}\n"
        "\\begin{gendef}\n  id : X\n\\end{gendef}\n"
    )

    blocks = SpecText(text, "g.tex").model().blocks

    assert [(b.kind, b.name, b.declarations, b.predicates) for b in blocks] == [
        (BlockKind.gendef, "X", "first : X", "true"),
        (BlockKind.gendef, "", "id : X", ""),
    ]


def test_spec_text_model_keeps_a_zed_body_whole_across_where() -> None:
    text = "\\begin{zed}\n  A == B\n\\where\n  C\n\\end{zed}\n"

    (block,) = SpecText(text, "z.tex").model().blocks

    assert (block.kind, block.declarations, block.predicates) == (
        BlockKind.zed,
        "A == B\n\\where\n  C",
        "",
    )


def test_spec_file_reads_the_file_and_records_its_path(tmp_path: Path) -> None:
    spec = tmp_path / "ledger.tex"
    spec.write_text("\\section{Types}", encoding="utf-8")

    model = SpecFile.parse(spec)

    assert model.title == "ledger"
    assert model.sections == ["Types"]
    assert model.source_path == str(spec)
