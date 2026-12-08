"""Type-check a Z spec with fuzz."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, Self, final

from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult
from punt_zspec.domain.fuzz import FuzzResult

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.report_store import ReportStore


class FuzzTool(Protocol):
    """The fuzz type-checker, already located."""

    def check(self, spec: Path, /) -> FuzzResult:
        """Type-check ``spec`` and return the structured result."""
        ...


@final
class CheckCommand:
    """Type-check a spec with fuzz and persist the result."""

    # FuzzTool | None (PY-TS-14): None is the documented "fuzz is not installed".
    _fuzz: FuzzTool | None
    _store: ReportStore[FuzzResult]
    __slots__ = ("_fuzz", "_store")

    def __new__(cls, *, fuzz: FuzzTool | None, store: ReportStore[FuzzResult]) -> Self:
        """Inject fuzz (None when it is not installed) and the result store.

        Both are adapters the application ring may not import, so the caller
        supplies them.
        """
        self = super().__new__(cls)
        self._fuzz = fuzz
        self._store = store
        return self

    def run(self, spec: Path) -> CommandResult[FuzzResult]:
        """Return the fuzz result, persisting it, or a typed failure."""
        if not spec.is_file():
            return CommandResult[FuzzResult].failed(
                CommandError(
                    CommandFailure.spec_not_found, f"Spec file not found: {spec}"
                )
            )
        if self._fuzz is None:
            return CommandResult[FuzzResult].failed(
                CommandError(
                    CommandFailure.binary_missing,
                    "fuzz not found",
                    hint="Set $FUZZ or add fuzz to PATH.",
                )
            )
        result = self._fuzz.check(spec)
        self._store.save(spec, result)
        return CommandResult.checked(result)
