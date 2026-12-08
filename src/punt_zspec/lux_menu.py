"""z-spec's menu entries: one entry's identity and behavior, and the two it ships.

``ZSpecMenuEntry`` is one leaf of the lux Clients menu — a callback id, a title,
the Hub scene it raises, the shipped command a click runs. ``ZSpecMenuEntries``
is the pair z-spec registers, and the one place all of that is decided.

One ``title`` field does two jobs: the label luxd shows in the menu and the title
of the frame a click raises — two fields would be two names for one thing, free
to drift. It names the tool because the submenu names the repository, not us.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from punt_lux.protocol import TextElement

from punt_zspec.adapters.lux.browser import build_browser_scene
from punt_zspec.adapters.lux.picker_scene import build_spec_picker
from punt_zspec.adapters.lux.tutorial import ShippedTutorial
from punt_zspec.command_set import CommandSet
from punt_zspec.commands.picker import PickerCommand

if TYPE_CHECKING:
    from pathlib import Path

    from punt_zspec.adapters.lux.command_ports import (
        ClickCommand,
        ClickCommandFactory,
        ClickOutcome,
    )
    from punt_zspec.commands.result import CommandError
    from punt_zspec.commands.show import Display

__all__ = ["ZSpecMenuEntries", "ZSpecMenuEntry"]


@final
@dataclass(frozen=True, slots=True)
class ZSpecMenuEntry:
    """One menu entry: its callback id, title, scene, and the command it runs.

    ``scene_id`` is both the id the click raises and the ``frame_id`` its command
    renders into — one Hub scene, so a raise brings up the very frame the render
    then refreshes. ``target`` is the command's argument (manifest or directory).
    """

    callback_id: str
    title: str
    scene_id: str
    factory: ClickCommandFactory
    target: Path

    def matches(self, callback_id: str) -> bool:
        """Return whether a click's ``callback_id`` selects this entry."""
        return self.callback_id == callback_id

    def run(self, display: Display) -> ClickOutcome:
        """Run this entry's command on ``display``, titled with its own label.

        Blocking — call off-thread. The command captures a down display as a
        typed failure rather than raising; the caller reads the returned outcome
        to report a render the user would otherwise wait on forever.
        """
        return self.factory(display).run(
            self.target, frame_id=self.scene_id, frame_title=self.title
        )

    def error_scene(self, error: CommandError) -> TextElement:
        """Return the scene that reports a render this entry could not complete."""
        return TextElement(
            id=f"{self.scene_id}-error",
            content=f"{self.title} failed: {error.message}",
        )


@final
class ZSpecMenuEntries:
    """The two entries z-spec registers, and everything that names them."""

    __slots__ = ()

    @classmethod
    def of(
        cls, *, tutorial_manifest: Path, browse_root: Path
    ) -> tuple[ZSpecMenuEntry, ...]:
        """Return the Tutorial and Browse entries in the order they register.

        A click carries the entry's own title to the frame, so nothing else gets
        a say: the shipped manifest keeps its authored collection title, which
        the ``browse`` tool and verb still show.
        """
        return (
            ZSpecMenuEntry(
                callback_id="z-spec-tutorial",
                title="Z-Spec Tutorial",
                scene_id="z-spec-tutorial",
                factory=cls._tutorial,
                target=tutorial_manifest,
            ),
            ZSpecMenuEntry(
                callback_id="z-spec-browse",
                title=PickerCommand.FRAME_TITLE,
                scene_id="z-spec-picker",
                factory=cls._picker,
                target=browse_root,
            ),
        )

    @classmethod
    def for_project(cls, root: Path) -> tuple[ZSpecMenuEntry, ...]:
        """Return the entries over the shipped tutorial and the user's project.

        Browse lists ``root``, the user's project root, never ``Path.cwd()``: the
        plugin-launched server's cwd is the plugin checkout (pinned by
        ``--directory``), so cwd would browse z-spec's own specs.
        """
        return cls.of(tutorial_manifest=ShippedTutorial.manifest(), browse_root=root)

    @staticmethod
    def _tutorial(display: Display) -> ClickCommand:
        """Build the Tutorial command: the browser over the shipped manifest."""
        return CommandSet.browse(build_browser_scene, display)

    @staticmethod
    def _picker(display: Display) -> ClickCommand:
        """Build the Browse command: the picker over the user's project."""
        return CommandSet.picker(build_spec_picker, display)
