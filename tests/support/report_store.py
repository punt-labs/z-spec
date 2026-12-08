"""An in-memory ReportStore for command tests: no files, every call recorded."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self, final

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@final
class MemoryStore[T]:
    """Decode with a given function, record saves, and load a fixed report.

    A step left unconfigured fails the test when called, so a test states
    exactly which of decode, save and load its command may reach.
    """

    # Callable | None (PY-TS-14): None means "this step must not be reached".
    _decode: Callable[[dict[str, Any]], T] | None
    # Path | None (PY-TS-14): None means "save must not be reached".
    _saved_to: Path | None
    # T | None (PY-TS-14): the report load returns; None is "no report saved".
    _loaded: T | None
    _load_allowed: bool
    _saves: list[tuple[Path, T]]
    _loads: list[Path]
    __slots__ = (
        "_decode",
        "_load_allowed",
        "_loaded",
        "_loads",
        "_saved_to",
        "_saves",
    )

    def __new__(
        cls,
        *,
        # Each None default (PY-TS-14) leaves that step unreachable.
        decode: Callable[[dict[str, Any]], T] | None = None,
        saved_to: Path | None = None,
        loads: tuple[T | None] | None = None,
    ) -> Self:
        """Configure the steps a test allows; ``loads`` holds the one load result."""
        self = super().__new__(cls)
        self._decode = decode
        self._saved_to = saved_to
        self._load_allowed = loads is not None
        self._loaded = loads[0] if loads is not None else None
        self._saves = []
        self._loads = []
        return self

    @property
    def saves(self) -> list[tuple[Path, T]]:
        """Return each save so far: the spec and the report."""
        return list(self._saves)

    @property
    def loads(self) -> list[Path]:
        """Return the spec of each load so far."""
        return list(self._loads)

    def decode(self, data: dict[str, Any], /) -> T:
        """Decode with the configured function, or fail the test."""
        if self._decode is None:
            pytest.fail("decode must not be called")
        return self._decode(data)

    def save(self, spec: Path, report: T, /) -> Path:
        """Record the save and return the configured path, or fail the test."""
        if self._saved_to is None:
            pytest.fail("save must not be called")
        self._saves.append((spec, report))
        return self._saved_to

    def load(self, spec: Path, /) -> T | None:
        """Record the load and return the configured report, or fail the test."""
        if not self._load_allowed:
            pytest.fail("load must not be called")
        self._loads.append(spec)
        return self._loaded
