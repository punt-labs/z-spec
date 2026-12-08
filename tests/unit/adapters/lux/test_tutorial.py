"""Tests for ShippedTutorial — where the Tutorial entry finds its manifest."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from punt_zspec.adapters.lux import tutorial as tutorial_mod
from punt_zspec.adapters.lux.tutorial import ShippedTutorial

if TYPE_CHECKING:
    from pytest import MonkeyPatch


def test_default_manifest_prefers_plugin_root(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    manifest = tmp_path / "tutorials" / "intro" / "manifest.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("", encoding="utf-8")
    # plugin.json injects ZSPEC_PLUGIN_ROOT=${CLAUDE_PLUGIN_ROOT} for the installed
    # server; the default manifest must resolve under it, not the source tree.
    monkeypatch.setenv("ZSPEC_PLUGIN_ROOT", str(tmp_path))

    resolved = ShippedTutorial.manifest()

    assert resolved == manifest


def test_default_manifest_falls_back_to_dev_checkout(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("ZSPEC_PLUGIN_ROOT", raising=False)
    # Dev src-layout: with no env var, resolve relative to the package — four
    # parents up from src/punt_zspec/adapters/lux/tutorial.py is the repo root, and the
    # tutorials live inside the shippable plugin/ directory under it.
    repo_root = Path(tutorial_mod.__file__).resolve().parents[4]
    expected = repo_root / "plugin" / "tutorials" / "intro" / "manifest.toml"

    resolved = ShippedTutorial.manifest()

    assert resolved == expected
    # The path is only worth resolving if it names the manifest this repo ships:
    # an assertion that mirrors the implementation would survive a move of the
    # tutorials and leave the Tutorial menu entry silently empty.
    assert resolved.is_file()
