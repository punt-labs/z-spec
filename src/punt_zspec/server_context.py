"""The per-process state an MCP server session bundles: root, gate, and lux."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Self, final

from punt_zspec.adapters.lux import ZSpecLuxSession
from punt_zspec.adapters.lux.project import ProjectRoot
from punt_zspec.commands.gate import EnablementGate
from punt_zspec.commands.tool_guard import ToolGuard
from punt_zspec.enablement_wiring import RepoWiring
from punt_zspec.lux_menu import ZSpecMenuEntries

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["ServerContext"]


@final
class ServerContext:
    """One process's project root, enablement gate, and lux session.

    Keeps the process state together, rather than in module globals reached
    into by free functions. The lux session owns its own lifespan.

    One per MCP server process — ``__new__`` enforces it, rather than
    trusting the docstring, because a duplicate engine instance is the
    failure architecture.md warns against.
    """

    _constructed: ClassVar[bool] = False

    _project_root: Path
    _gate: EnablementGate
    _session: ZSpecLuxSession
    __slots__ = ("_gate", "_project_root", "_session")

    def __new__(cls) -> Self:
        """Resolve the project root and build its gate and lux session.

        Raises:
            RuntimeError: A ServerContext was already constructed in this process.
        """
        if cls._constructed:
            msg = "ServerContext already constructed once in this process"
            raise RuntimeError(msg)
        cls._constructed = True
        try:
            self = super().__new__(cls)
            # Never ``Path.cwd()``: plugin.json's ``uv run --directory`` chdirs
            # before exec, so a plugin user's cwd is the z-spec checkout, not
            # their repo. Fixed for the process, so resolve once.
            self._project_root = ProjectRoot.resolve().path
            # §2.3: the marker is re-read on every call, so no state outlives
            # an ``enable`` run.
            self._gate = EnablementGate(self._project_root, RepoWiring)
            # Lazily-connecting, so a down luxd never blocks import or the
            # check/test/animate surface; reads the same gate the tools do.
            self._session = ZSpecLuxSession(
                self._gate, ZSpecMenuEntries.for_project(self._project_root)
            )
        except Exception:
            # A failed construction must not brick the singleton guard —
            # otherwise every retry raises "already constructed" instead of
            # the real error underneath.
            cls._constructed = False
            raise
        return self

    @property
    def project_dir(self) -> str:
        """Return the project root as a string, the tools' directory default.

        What the directory-taking tools default to. A "." default meant the
        cwd, which is that same checkout: /z-spec:enable deposited the
        guide, wrote the marker, and edited CLAUDE.md inside z-spec's own
        repo and reported success while the user's repo went untouched.
        """
        return str(self._project_root)

    def guard[**P](self, tool: Callable[P, str]) -> Callable[P, str]:
        """Return *tool* wrapped so it declines wherever the marker is absent.

        The wrapper asks this process's gate on every call, so callers reach
        the behaviour they use, not the gate object that decides it.
        """
        return ToolGuard(self._gate).guard(tool)

    @property
    def session(self) -> ZSpecLuxSession:
        """Return the lux session: its display, its menu sync, and its lifespan."""
        return self._session
