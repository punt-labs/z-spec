"""Tests for punt_zspec.domain.tutorial."""

from __future__ import annotations

from punt_zspec.domain.tutorial import Collection, Lesson


def _lesson(title: str, order: int) -> Lesson:
    return Lesson(
        title=title,
        spec_path=f"{title}.tex",
        annotation="",
        highlights=[],
        order=order,
    )


def test_collection_keeps_its_base_path_as_text() -> None:
    collection = Collection(title="T", description="d", lessons=[], base_path="/tmp/z")
    assert collection.base_path == "/tmp/z"


def test_lessons_preserve_declared_order() -> None:
    lessons = [_lesson("a", 0), _lesson("b", 1), _lesson("c", 2)]
    collection = Collection(title="T", description="d", lessons=lessons, base_path=".")
    assert [lesson.order for lesson in collection.lessons] == [0, 1, 2]
