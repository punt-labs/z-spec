"""``ZSpecLuxSession`` — the per-process lux menu session the FastMCP lifespan owns.

One session per MCP server process (one per Claude Code session). It owns the
applet identity, the server-owned ``Display`` every render path shares, and the
listener task. :meth:`sync` is the one both callers use — :meth:`lifespan` at
startup and the enablement tool after every run — and it reads the repo's
``enabled`` marker to decide whether the leg runs. A down luxd at startup is
non-fatal — the listener retries and the check/test/animate tools keep working —
because the render path and the listener only ever touch luxd lazily.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import TYPE_CHECKING, Self, final

from punt_zspec.adapters.lux.click import ZSpecClickRunner
from punt_zspec.adapters.lux.clients import ZSpecLuxClients
from punt_zspec.adapters.lux.display import LuxDisplay
from punt_zspec.adapters.lux.menu import ZSpecMenuRegistrar
from punt_zspec.adapters.lux.subscription import ZSpecSubscription

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable

    from punt_zspec.adapters.lux.menu_entry import MenuEntry
    from punt_zspec.commands.show import Display

__all__ = ["ZSpecLuxSession"]

logger = logging.getLogger(__name__)


@final
class ZSpecLuxSession:
    """Own the shared applet-identity display, the receive leg, and its task."""

    _display: LuxDisplay
    _is_enabled: Callable[[], bool]
    _subscription: ZSpecSubscription
    _task: asyncio.Task[None] | None
    __slots__ = ("_display", "_is_enabled", "_subscription", "_task")

    def __new__(
        cls,
        is_enabled: Callable[[], bool],
        entries: tuple[MenuEntry, ...],
        clients: ZSpecLuxClients | None = None,
    ) -> Self:
        # None default (PY-TS-14): the real per-session applet identity; tests
        # inject a fixed one.
        """Assemble the session around the menu entries the entry ring built.

        Args:
            is_enabled: Reports whether the repository's ``enabled`` marker is present.
            entries: The menu entries to register and route clicks to.
            clients: The Hub clients; None builds them for this session's identity.
        """
        lux = clients if clients is not None else ZSpecLuxClients()
        self = super().__new__(cls)
        # Every render path shares this applet-identity display, so pushes and the
        # listen stream resolve to one session — the callback-delivery precondition.
        self._display = LuxDisplay(connect=lux.lux_client)
        self._is_enabled = is_enabled
        self._subscription = ZSpecSubscription(
            entries=entries,
            menu=ZSpecMenuRegistrar(lux.rest),
            listen=lux.listen,
            click=ZSpecClickRunner(self._display),
            is_enabled=is_enabled,
        )
        self._task = None
        return self

    @property
    def display(self) -> Display:
        """Return the server-owned applet-identity display the tools render through."""
        return self._display

    async def sync(self) -> None:
        """Bring the receive leg into line with the repo's ``enabled`` marker.

        The one call the lifespan and the enablement tool share, and what makes
        the menu as immediate as the gated tools already are: ``enable`` in a
        previously unmarked repo brings the listener up — and with it the
        Tutorial and Browse entries — without waiting for a reconnect, and
        ``disable`` drops the connection, so the lease lapses and the entries
        leave the shared window. Idempotent in both directions.

        The marker is the only way the leg comes up: there is no separate start
        a caller could reach around it. A live leg is left alone — a second task
        would orphan the first, which ``stop()`` could no longer cancel. A
        *finished* task is a dead receive leg, not a live one, so it is replaced
        rather than leaving the menu down for the life of the process.
        """
        if not self._is_enabled():
            logger.info("z-spec is not enabled here — the lux menu stays off")
            await self.stop()
            return
        task = self._task
        if task is not None and not task.done():
            logger.warning("z-spec listener already started; ignoring re-start")
            return
        if task is not None:
            self._report_exit(task)
        self._task = asyncio.create_task(self._subscription.run())

    @contextlib.asynccontextmanager
    async def lifespan(self) -> AsyncGenerator[None]:
        """Sync the receive leg to the marker on entry, drain it on exit.

        In a repo with no marker nothing connects, so z-spec contributes no
        entries to the shared lux menu. The plugin loads in every Claude Code
        session against one daemon serving one window; without this, every
        session would register its entries in every repo. The drain runs even
        when the server body raises.
        """
        await self.sync()
        try:
            yield
        finally:
            await self.stop()

    async def stop(self) -> None:
        """Stop the receive leg and drain the task cleanly on shutdown."""
        self._subscription.stop()
        task = self._task
        self._task = None
        if task is None:
            return
        if task.done():
            # Nothing left to cancel, but the exception of a leg that died on
            # its own is still ours to consume: awaiting it here would raise it
            # out of the lifespan's shutdown instead.
            self._report_exit(task)
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    @staticmethod
    def _report_exit(task: asyncio.Task[None]) -> None:
        """Log why a finished listener task ended, consuming its exception.

        ``run()`` guards its own loop, so an exception here escaped that guard
        and would otherwise surface only as asyncio's "exception was never
        retrieved" at garbage-collection time, detached from the restart.
        """
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.warning("the z-spec listener died: %r", exc)
