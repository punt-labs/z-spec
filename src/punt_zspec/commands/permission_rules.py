"""``PermissionRules`` — z-spec's rules in a repository's Claude Code settings."""

from __future__ import annotations

from typing import Protocol

__all__ = ["PermissionRules"]


class PermissionRules(Protocol):
    """The allow and ask rules enablement owns in ``.claude/settings.json``."""

    def register(self) -> tuple[str, ...]:
        """Add each missing rule, creating the file if absent; return those added."""
        ...

    def prune(self) -> tuple[str, ...]:
        """Remove every owned rule and keep every other entry; return those removed."""
        ...
