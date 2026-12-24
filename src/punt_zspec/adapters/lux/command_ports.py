"""Receive-leg command ports: the guarded menu registrar and the click command.

``MenuRegistrar`` is the failure-tolerant ``register_callback`` the subscription
drives from ``on_connect``. ``ClickCommand`` is the one method a menu click runs —
``BrowseCommand``/``PickerCommand`` satisfy it structurally — returning a
``ClickOutcome`` the subscription inspects to heal a stranded placeholder.
``ClickCommandFactory`` binds one to the server-owned ``Display``. Protocols
(PY-TS-6) so the subscription routes clicks with fakes in tests.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from punt_zspec.commands.result import CommandError
    from punt_zspec.commands.show import Display

__all__ = ["ClickCommand", "ClickCommandFactory", "ClickOutcome", "MenuRegistrar"]


@runtime_checkable
class MenuRegistrar(Protocol):
    """The guarded registration of one menu callback the subscription drives."""

    async def register(
        self, callback_id: str, label: str, frame_id: str
    ) -> Literal["registered", "retry", "refused"]:
        """Attempt one registration and report whether the subscription should retry."""
        ...


@runtime_checkable
class ClickOutcome(Protocol):
    """The result a click render reports — read to heal a stranded scene.

    ``CommandResult`` satisfies this structurally; the subscription reads
    ``error`` to replace a placeholder a failed render would otherwise strand.
    """

    @property
    def error(self) -> CommandError | None:  # PY-TS-14 OK: None documents success
        """The failure that stranded the placeholder, or ``None`` on success."""
        ...


@runtime_checkable
class ClickCommand(Protocol):
    """One render a menu click runs — a second caller of a shipped command."""

    def run(self, target: Path, /, *, frame_id: str, frame_title: str) -> ClickOutcome:
        """Render ``target`` into ``frame_id`` under ``frame_title``.

        The entry supplies both: ``frame_id`` is the Hub scene the click raised,
        and ``frame_title`` is the entry's own label. A command titling its own
        frame on the menu path could disagree with the leaf that was clicked;
        taking the title from the entry is what makes that impossible.
        """
        ...


# A factory binding a ClickCommand to the server-owned Display (PY-TS-8 alias).
type ClickCommandFactory = Callable[[Display], ClickCommand]
