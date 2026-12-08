"""``ShippedTutorial`` — where the Tutorial menu entry finds its shipped manifest."""

from __future__ import annotations

import os
from pathlib import Path
from typing import final

__all__ = ["ShippedTutorial"]


@final
class ShippedTutorial:
    """Locate the shipped ``tutorials/intro/manifest.toml``."""

    __slots__ = ()

    @staticmethod
    def manifest() -> Path:
        """Return the shipped ``tutorials/intro/manifest.toml``.

        The installed plugin runs the MCP server from site-packages, where the
        source tree holds no tutorials at all. plugin.json injects
        ``ZSPEC_PLUGIN_ROOT`` (= ``CLAUDE_PLUGIN_ROOT``, the plugin checkout that
        ships the tutorials) into the server env; prefer it, and the tutorials sit
        directly under it because the whole shippable surface — manifest, commands,
        hooks, tutorials — lives in one ``plugin/`` directory. Fall back to that
        same directory inside a dev checkout (``parents[4]`` is the repo root) when
        the env var is unset. An absent manifest under either root is tolerated at
        click time — the Tutorial command reports ``spec_not_found`` and renders an
        error scene.
        """
        root = os.environ.get("ZSPEC_PLUGIN_ROOT")
        base = Path(root) if root else Path(__file__).resolve().parents[4] / "plugin"
        return base / "tutorials" / "intro" / "manifest.toml"
