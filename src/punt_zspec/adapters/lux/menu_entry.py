"""``MenuEntry`` — what the receive leg reads from one leaf of the Clients menu.

The subscription routes a click to the entry it names and the click runner
renders it; neither needs the concrete entries, which the entry ring builds.
A Protocol (PY-TS-6) so both route and render with fakes in tests.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from punt_lux.protocol import TextElement

    from punt_zspec.adapters.lux.command_ports import ClickOutcome
    from punt_zspec.commands.result import CommandError
    from punt_zspec.commands.show import Display

__all__ = ["MenuEntry"]


class MenuEntry(Protocol):
    """One leaf of the Clients menu: its identity, its click, its error scene."""

    @property
    def callback_id(self) -> str:
        """The id luxd sends back when this leaf is clicked."""
        ...

    @property
    def title(self) -> str:
        """The menu label, which is also the title of the frame a click raises."""
        ...

    @property
    def scene_id(self) -> str:
        """The Hub scene a click raises and the command renders into."""
        ...

    def matches(self, callback_id: str) -> bool:
        """Return whether a click's ``callback_id`` selects this entry."""
        ...

    def run(self, display: Display) -> ClickOutcome:
        """Run this entry's command on ``display``; blocking, call off-thread."""
        ...

    def error_scene(self, error: CommandError) -> TextElement:
        """Return the scene that reports a render this entry could not complete."""
        ...
