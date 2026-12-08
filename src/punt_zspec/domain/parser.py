"""LaTeX Z specification parser → SpecModel."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Self, final

from punt_zspec.domain.spec import BlockKind, SpecModel, ZBlock

# ---------------------------------------------------------------------------
# LaTeX → Unicode translation table (BMP-safe)
# ---------------------------------------------------------------------------

LATEX_TO_UNICODE: dict[str, str] = {
    r"\nat": "ℕ",
    r"\num": "ℤ",
    r"\real": "ℝ",
    r"\power": "ℙ",
    r"\finset": "F",
    r"\seq": "seq",
    r"\cross": "×",
    r"\fun": "→",
    r"\pfun": "⇸",
    r"\bij": "⤖",
    r"\pinj": "⤔",
    r"\surj": "↠",
    r"\rel": "↔",
    r"\in": "∈",
    r"\notin": "∉",
    r"\subseteq": "⊆",
    r"\subset": "⊂",
    r"\cup": "∪",
    r"\cap": "∩",
    r"\setminus": "∖",
    r"\emptyset": "∅",
    r"\langle": "⟨",
    r"\rangle": "⟩",
    r"\forall": "∀",
    r"\exists": "∃",
    r"\land": "∧",
    r"\lor": "∨",
    r"\lnot": "¬",
    r"\implies": "⇒",
    r"\iff": "⇔",
    r"\Delta": "Δ",
    r"\Xi": "Ξ",
    r"\dom": "dom",
    r"\ran": "ran",
    r"\dres": "◁",
    r"\rres": "▷",
    r"\ndres": "⩤",
    r"\nrres": "⩥",
    r"\oplus": "⊕",
    r"\mapsto": "↦",
    r"\neq": "≠",
    r"\leq": "≤",
    r"\geq": "≥",
    r"\#": "#",
    r"\theta": "θ",
    r"\upto": "‥",
    r"\cat": "⁀",
    r"\semi": "⨟",
    r"\pipe": "≫",
    r"\project": "↾",
}

# Build regex: sort by length (longest first) to avoid partial matches.
# Each command is followed by a word boundary or non-alpha to avoid matching
# prefixes (e.g., \natural should not match \nat + ural).
_SORTED_COMMANDS = sorted(LATEX_TO_UNICODE.keys(), key=len, reverse=True)
_LATEX_PATTERN = re.compile(
    "|".join(re.escape(cmd) + r"(?![a-zA-Z])" for cmd in _SORTED_COMMANDS)
)


def latex_to_unicode(text: str) -> str:
    """Convert LaTeX Z commands to Unicode symbols."""
    result = _LATEX_PATTERN.sub(lambda m: LATEX_TO_UNICODE[m.group(0)], text)
    # Prime suffix: var' -> var-prime (but not inside LaTeX commands)
    result = re.sub(r"([a-zA-Z])'+", lambda m: m.group(0).replace("'", "′"), result)
    return result


def normalize_z_body(text: str) -> str:
    """Normalize layout tokens in Z block body text."""
    # Remove % comment lines
    lines = [line for line in text.split("\n") if not line.strip().startswith("%")]
    text = "\n".join(lines)
    # Replace \\ and \\[<len>] with newlines
    text = re.sub(r"\\\\(\[[^\]]*\])?", "\n", text)
    # Replace \quad~ and \quad with 2-space indent
    text = text.replace(r"\quad~", "  ").replace(r"\quad", "  ")
    # Convert LaTeX commands to Unicode
    text = latex_to_unicode(text)
    # Clean up whitespace: rstrip lines (preserve leading indent), drop blanks
    lines = [line.rstrip() for line in text.split("\n")]
    lines = [line for line in lines if line.strip()]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Schema box rendering
# ---------------------------------------------------------------------------

_BOX_WIDTH = 60


@final
class SchemaBox:
    """A Z block drawn as a Unicode open-right box."""

    _block: ZBlock
    __slots__ = ("_block",)

    def __new__(cls, block: ZBlock) -> Self:
        """Draw ``block``."""
        self = super().__new__(cls)
        self._block = block
        return self

    def render(self) -> str:
        """Return the box: name rule, declarations, predicate rule, predicates."""
        block = self._block
        decl = normalize_z_body(block.declarations)
        pred = normalize_z_body(block.predicates)

        if block.name:
            top = f"┌─ {block.name} " + "─" * _BOX_WIDTH
        else:
            top = "┌" + "─" * (_BOX_WIDTH + 3)

        lines = [top]
        for line in decl.split("\n"):
            if line:
                lines.append(f"│ {line}")

        if pred:
            lines.append("├" + "─" * _BOX_WIDTH)
            for line in pred.split("\n"):
                if line:
                    lines.append(f"│ {line}")

        lines.append("└" + "─" * _BOX_WIDTH)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Spec parser
# ---------------------------------------------------------------------------

_SECTION_RE = re.compile(r"\\section\{([^}]+)\}")
_TITLE_RE = re.compile(r"\\title\{([^}]+)\}")


@final
@dataclass(frozen=True, slots=True)
class _BlockForm:
    """One Z environment's pattern and where its match keeps each block field."""

    kind: BlockKind
    pattern: re.Pattern[str]
    body_group: int
    # None: the environment carries no name (zed, axdef).
    name_group: int | None
    splits_where: bool

    def block(self, match: re.Match[str], section: str, line_number: int) -> ZBlock:
        """Return the block ``match`` found, placed in ``section`` at a line."""
        name = (match.group(self.name_group) or "") if self.name_group else ""
        body = match.group(self.body_group)
        decls, preds = _split_where(body) if self.splits_where else (body.strip(), "")
        return ZBlock(
            kind=self.kind,
            name=name,
            declarations=decls,
            predicates=preds,
            section=section,
            line_number=line_number,
        )


_BLOCK_FORMS: tuple[_BlockForm, ...] = (
    _BlockForm(
        kind=BlockKind.schema,
        pattern=re.compile(
            r"\\begin\{schema\}\{([^}]+)\}(.*?)\\end\{schema\}", re.DOTALL
        ),
        body_group=2,
        name_group=1,
        splits_where=True,
    ),
    _BlockForm(
        kind=BlockKind.zed,
        pattern=re.compile(r"\\begin\{zed\}(.*?)\\end\{zed\}", re.DOTALL),
        body_group=1,
        name_group=None,
        splits_where=False,
    ),
    _BlockForm(
        kind=BlockKind.axdef,
        pattern=re.compile(r"\\begin\{axdef\}(.*?)\\end\{axdef\}", re.DOTALL),
        body_group=1,
        name_group=None,
        splits_where=True,
    ),
    # A gendef's formal parameters, in optional [], are its name.
    _BlockForm(
        kind=BlockKind.gendef,
        pattern=re.compile(
            r"\\begin\{gendef\}(?:\[([^\]]*)\])?(.*?)\\end\{gendef\}", re.DOTALL
        ),
        body_group=2,
        name_group=1,
        splits_where=True,
    ),
)


def _line_number_at(text: str, pos: int) -> int:
    """Return 1-based line number for a character position."""
    return text[:pos].count("\n") + 1


def _split_where(body: str) -> tuple[str, str]:
    r"""Split a Z block body at \where into (declarations, predicates)."""
    # Find \where not inside a comment
    parts = re.split(r"\\where\b", body, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return body.strip(), ""


def _current_section(pos: int, section_positions: list[tuple[int, str]]) -> str:
    """Find which section a position falls in."""
    current = ""
    for sec_pos, sec_name in section_positions:
        if sec_pos <= pos:
            current = sec_name
        else:
            break
    return current


_SEPARATOR = re.compile(r"[\\/]")


@final
class SpecText:
    """A Z specification's LaTeX text and the path it was read from."""

    _text: str
    _path: str
    __slots__ = ("_path", "_text")

    def __new__(cls, text: str, path: str) -> Self:
        """Hold ``text`` and the ``path`` it came from."""
        self = super().__new__(cls)
        self._text = text
        self._path = path
        return self

    def stem(self) -> str:
        """Return the file name of the path without its last suffix."""
        name = _SEPARATOR.split(self._path)[-1]
        head, dot, _ = name.rpartition(".")
        return head if dot and head else name

    def model(self) -> SpecModel:
        """Parse the text into a SpecModel.

        The path is recorded on the model, and its file stem is the title when
        the text sets none.
        """
        text = self._text
        # Extract title
        title_match = _TITLE_RE.search(text)
        title = title_match.group(1) if title_match else self.stem()

        # Extract sections with positions
        section_positions: list[tuple[int, str]] = []
        sections: list[str] = []
        for m in _SECTION_RE.finditer(text):
            name = m.group(1)
            section_positions.append((m.start(), name))
            sections.append(name)

        blocks = sorted(
            (
                form.block(
                    m,
                    _current_section(m.start(), section_positions),
                    _line_number_at(text, m.start()),
                )
                for form in _BLOCK_FORMS
                for m in form.pattern.finditer(text)
            ),
            key=lambda b: b.line_number,
        )

        return SpecModel(
            title=title,
            sections=sections,
            blocks=blocks,
            source_path=self._path,
        )
