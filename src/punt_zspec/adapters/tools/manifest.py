"""Parse tutorial collection manifests (manifest.toml)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any, final

from punt_zspec.domain.tutorial import Collection, Lesson


@final
class ManifestFile:
    """Read a tutorial collection from its manifest.toml on disk."""

    __slots__ = ()

    @staticmethod
    def parse(path: Path) -> Collection:
        """Parse a manifest.toml into a Collection.

        Raises:
            FileNotFoundError: If path does not exist.
            ValueError: If required fields are missing or lessons list is empty.
        """
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        base_path = path.parent

        collection = data.get("collection", {})
        title = collection.get("title")
        if not title:
            msg = "manifest missing collection.title"
            raise ValueError(msg)
        description = collection.get("description", "")

        raw_lessons = data.get("lessons", [])
        if not raw_lessons:
            msg = "manifest must contain at least one [[lessons]] entry"
            raise ValueError(msg)

        return Collection(
            title=title,
            description=description,
            lessons=[
                ManifestFile._lesson(i, entry) for i, entry in enumerate(raw_lessons)
            ],
            base_path=str(base_path),
        )

    @staticmethod
    def _lesson(order: int, entry: dict[str, Any]) -> Lesson:  # PY-TS-14: TOML table
        title = entry.get("title")
        if not title:
            msg = f"lesson {order} missing title"
            raise ValueError(msg)
        spec = entry.get("spec")
        if not spec:
            msg = f"lesson {order} ({title}) missing spec"
            raise ValueError(msg)
        return Lesson(
            title=title,
            spec_path=spec,
            annotation=entry.get("annotation", ""),
            highlights=entry.get("highlights", []),
            order=order,
        )
