"""The enablement gate: whether the MCP tool surface answers here.

``ToolGuard`` (``commands/tool_guard.py``) wraps each MCP tool so it asks this
gate on every call.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, final

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.commands.repo_locator import RepoLocator

__all__ = ["EnablementGate"]


@final
class EnablementGate:
    """Decide from the repo's ``enabled`` marker whether the MCP surface answers (§2.3).

    This is the only gate. The lux menu registration lives in the server's
    FastMCP lifespan and the sole entry in ``plugin/hooks/hooks.json`` matches
    ``mcp__…zspec__.*``, so both are downstream of the server: gating it gates
    them. The CLI is deliberately *not* gated — a shell invocation is explicit
    by definition, and the standard governs plugin presence.

    The marker is read on every :meth:`is_open`, never cached, so ``enable``
    takes effect on the next tool call rather than on the next server restart.
    """

    _directory: Path
    _repos: RepoLocator
    __slots__ = ("_directory", "_repos")

    def __new__(cls, directory: Path, repos: RepoLocator) -> Self:
        """Gate on the ``enabled`` marker of the repository at ``directory``.

        *repos* finds that repository; it raises ``ValueError`` outside a git
        repository.
        """
        self = super().__new__(cls)
        self._directory = directory
        self._repos = repos
        return self

    def is_open(self) -> bool:
        """Return whether z-spec is enabled where the server is running.

        Outside a git repository there is no marker to read and no repo policy
        to honour, so the surface stays shut — the §2.3 graceful no-op, never
        a trigger to self-enable.
        """
        try:
            return self._repos.for_directory(self._directory).is_enabled()
        except ValueError:
            return False
