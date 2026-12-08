"""Wrap MCP tools so each call declines where z-spec is not enabled."""

from __future__ import annotations

import json
from functools import wraps
from typing import TYPE_CHECKING, Protocol, Self, final

from punt_zspec.commands.result import CommandError, CommandFailure

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["ToolGuard"]


# The refusal every gated tool answers with. It names the enable command,
# because the model reading the result is the one who must offer the fix. The
# message carries only that; the panel channel budgets 80 columns for
# "<tool>: error — <message>", and the remaining detail lives in the hint.
_DECLINED = CommandError(
    kind=CommandFailure.not_enabled,
    message="z-spec is not enabled here. Run `z-spec enable` or /z-spec:enable.",
    hint="Then commit .punt-labs/z-spec/enabled so the repo stays on.",
)


class _Gate(Protocol):
    """Report whether z-spec is enabled where the server runs."""

    def is_open(self) -> bool:
        """Return whether the repository's ``enabled`` marker is present."""
        ...


@final
class ToolGuard:
    """Make each MCP tool answer only where the gate is open.

    The gate is asked on every call, never cached, so ``enable`` takes effect
    on the next tool call rather than on the next server restart.
    """

    _gate: _Gate
    __slots__ = ("_gate",)

    def __new__(cls, gate: _Gate) -> Self:
        """Guard tools on ``gate``."""
        self = super().__new__(cls)
        self._gate = gate
        return self

    @staticmethod
    def decline() -> str:
        """Return the JSON refusal, naming the command that turns z-spec on."""
        return json.dumps(_DECLINED.to_dict())

    def guard[**P](self, tool: Callable[P, str]) -> Callable[P, str]:
        """Return *tool* wrapped so it declines wherever the gate is shut.

        Applied under ``@mcp.tool()`` so FastMCP registers the guarded
        callable; ``wraps`` keeps the name, docstring, and signature FastMCP
        derives the tool schema from.
        """
        gate = self._gate

        @wraps(tool)
        def gated(*args: P.args, **kwargs: P.kwargs) -> str:
            return tool(*args, **kwargs) if gate.is_open() else ToolGuard.decline()

        return gated
