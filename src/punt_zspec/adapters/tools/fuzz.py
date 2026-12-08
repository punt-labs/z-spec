"""Wrapper for the fuzz type-checker."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Self, final

from punt_zspec.domain.fuzz import FuzzError, FuzzResult

__all__ = ["Fuzz", "resolve_fuzz"]


logger = logging.getLogger(__name__)

# Error pattern: "file", line N, col N: message
_ERROR_RE = re.compile(r'"[^"]*",\s*line\s+(\d+),\s*col\s+(\d+):\s*(.*)')


def resolve_fuzz() -> Path | None:
    """Find the fuzz binary. Check $FUZZ, then PATH."""
    env = os.environ.get("FUZZ")
    if env:
        p = Path(env)
        if p.is_file():
            return p
        logger.warning("$FUZZ=%r names no file; looking for fuzz elsewhere", env)
    found = shutil.which("fuzz")
    if found:
        return Path(found)
    return None


@final
class Fuzz:
    """The fuzz type-checker installed at one binary path."""

    _binary: Path
    __slots__ = ("_binary",)

    def __new__(cls, binary: Path) -> Self:
        """Bind the fuzz executable at ``binary``."""
        self = super().__new__(cls)
        self._binary = binary
        return self

    # Self | None (PY-TS-14): None is the documented "fuzz is not installed".
    @classmethod
    def locate(cls) -> Self | None:
        """Return fuzz where ``resolve_fuzz`` finds it, or None when it is absent."""
        binary = resolve_fuzz()
        return cls(binary) if binary is not None else None

    def check(self, tex_path: Path) -> FuzzResult:
        """Run ``fuzz -t`` on a Z specification and return the structured result."""
        result = subprocess.run(
            [str(self._binary), "-t", str(tex_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        raw = result.stdout + result.stderr

        if result.returncode == 0:
            return FuzzResult(ok=True, raw_output=raw)

        errors: list[FuzzError] = []
        for m in _ERROR_RE.finditer(raw):
            errors.append(
                FuzzError(
                    line=int(m.group(1)),
                    column=int(m.group(2)),
                    message=m.group(3).strip(),
                )
            )

        # If no structured errors found, create one from raw output
        if not errors and raw.strip():
            errors.append(FuzzError(line=0, column=0, message=raw.strip()[:200]))

        return FuzzResult(ok=False, errors=errors, raw_output=raw)
