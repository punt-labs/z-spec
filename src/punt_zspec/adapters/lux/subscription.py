"""``ZSpecSubscription`` — z-spec's receive leg: one hub connection, menu, dispatch.

The subscription holds one live listener at a time. Its ``on_connect`` (fired
after every handshake — first connect and every internal reconnect) re-registers
both menu entries, so a luxd outage that lapses the lease heals the instant the
listener rejoins (register-fresh). A click arrives as ``on_callback`` and is
handed to the click runner, which owns everything the click then does.

Both of those consult the enablement gate first. The repo's ``enabled`` marker is the
menu's authority exactly as it is the tool surface's, and it is re-read at each
of them rather than read once, because the marker outlives neither the process
nor the connection: a ``disable`` (or a branch checkout) between two handshakes
must leave the shared window with no z-spec entries and no live click.

An outage is logged once, not once per retry: its first failure warns, repeats
go to DEBUG, and its end is one INFO summary — recovered at the next handshake,
or terminated when the leg stops first.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Self, final

from punt_lux import HubUnavailableError

from punt_zspec.adapters.lux.outage import ZSpecLegOutage

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from punt_zspec.adapters.lux.click import ZSpecClickRunner
    from punt_zspec.adapters.lux.command_ports import MenuRegistrar
    from punt_zspec.adapters.lux.menu_entry import MenuEntry
    from punt_zspec.adapters.lux.ports import HubListener, ListenerSource
    from punt_zspec.commands.enablement_check import EnablementCheck

__all__ = ["ZSpecSubscription"]

logger = logging.getLogger(__name__)

_RETRY_SECONDS = 5.0


@final
class ZSpecSubscription:
    """Own z-spec's one hub connection, its two menu entries, and click routing."""

    _entries: tuple[MenuEntry, ...]
    _menu: _MenuRegistration
    _listeners: ListenerSource
    _click: ZSpecClickRunner
    _gate: EnablementCheck
    _listener: HubListener | None
    _stopped: bool
    _outage: ZSpecLegOutage
    __slots__ = (
        "_click",
        "_entries",
        "_gate",
        "_listener",
        "_listeners",
        "_menu",
        "_outage",
        "_stopped",
    )

    def __new__(
        cls,
        entries: tuple[MenuEntry, ...],
        menu: MenuRegistrar,
        listeners: ListenerSource,
        click: ZSpecClickRunner,
        gate: EnablementCheck,
    ) -> Self:
        """Assemble the subscription from its collaborators.

        Args:
            entries: The menu entries to register.
            menu: Registers each entry's callback with the Hub.
            listeners: Opens the listener connection that delivers clicks.
            click: Runs the entry a click names.
            gate: Reports whether the repository's ``enabled`` marker is present.
        """
        self = super().__new__(cls)
        self._entries = entries
        self._menu = _MenuRegistration(menu, self._enabled)
        self._listeners = listeners
        self._click = click
        self._gate = gate
        self._listener = None  # None until first connect / after stop
        self._stopped = False
        self._outage = ZSpecLegOutage()
        return self

    async def run(self) -> None:
        """Hold the receive leg open, retrying a down luxd; return on stop.

        Entering re-arms the leg: ``stop()`` leaves ``_stopped`` set and the
        session reuses this subscription across a stop/start cycle, so without
        clearing it here the second run would exit before its first connect and
        the menu would silently never register again.

        A down luxd is retried so the menu appears the moment luxd starts; any
        other fault is logged and retried, so the leg never dies silently. A
        listener that returns normally without a stop request (a
        reconnect-exhausted punt_lux that returns rather than raises) is
        reconnected too, never a silent death. Each outage logs once when it
        opens and once when it ends (see ``ZSpecLegOutage``). Cancellation on
        shutdown propagates cleanly out.
        """
        self._stopped = False
        self._listener = None  # the previous run's listener is closed and stale
        try:
            await self._retry_until_stopped()
        finally:
            self._outage.close("terminated")

    async def _retry_until_stopped(self) -> None:
        """Connect and listen, backing off after each failure, until stopped."""
        while await self._wait_until_enabled():
            try:
                await self._connect_and_listen()
            except HubUnavailableError:
                delay = self._outage.failed("luxd is down", _RETRY_SECONDS)
            except Exception:
                delay = self._outage.failed(
                    "the menu leg failed", _RETRY_SECONDS, fault=True
                )
            else:
                if not self._enabled():
                    continue
                delay = self._outage.failed(
                    "the listener returned unstopped", _RETRY_SECONDS
                )
            await asyncio.sleep(delay)

    async def _wait_until_enabled(self) -> bool:
        """Pause while a checkout hides the marker; only stop ends the run."""
        delay = _RETRY_SECONDS
        while not self._stopped:
            if self._gate.is_open():
                return True
            self._outage.close("paused")
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60.0)
        return False

    async def _connect_and_listen(self) -> None:
        """Build one fresh listener off-thread and listen until stopped.

        Menu registration rides ``on_connect`` (fired on every handshake), not
        this loop, so an internal reconnect re-registers register-fresh.
        """

        def build_listener() -> HubListener:
            return self._listeners.listen(
                on_callback=self.on_callback,
                on_event=self.on_event,
                on_connect=self.on_connect,
            )

        self._listener = await asyncio.to_thread(build_listener)
        if self._enabled():
            try:
                await self._listener.listen()
            finally:
                await self._menu.cancel()

    async def on_connect(self) -> None:
        """Re-register both menu entries after every handshake, where z-spec is on.

        The marker decides per handshake. A repo turned off while the server ran
        must not have its entries put back on the shared window by the next
        reconnect. Pending entries resume when the marker returns, even on the
        same connection.
        A handshake also ends any outage the leg was retrying through.
        """
        self._outage.close("recovered")
        await self._menu.start(self._entries)

    @staticmethod
    async def on_event(topic: str, payload: Mapping[str, object]) -> None:
        """Ignore topic events: z-spec's scenes publish none; clicks are callbacks."""
        logger.debug("ignoring Lux topic event: reason=no_topic_subscriptions")

    async def on_callback(self, callback_id: str) -> None:
        """Route a menu click to its entry and hand it to the click runner.

        The marker is re-read per click rather than trusted from registration
        time. An entry the shared window still shows after a ``disable`` — the
        lux lease outlives the marker — must dispatch nothing at all.
        """
        if (entry := self._entry_for(callback_id)) is None:
            logger.debug("ignoring Lux callback: reason=unknown_menu_entry")
            return
        if not self._enabled():
            logger.info("ignoring Lux callback: reason=z_spec_disabled")
            return
        await self._click.run(entry)

    def _entry_for(self, callback_id: str) -> MenuEntry | None:
        """Return the entry a click selects, or ``None`` if it is not z-spec's.

        ``None`` is the documented "not ours": one hub delivers every app's
        callbacks on the one stream, so an id z-spec never registered is
        routine traffic rather than a fault.
        """
        return next((e for e in self._entries if e.callback_id == callback_id), None)

    def _enabled(self) -> bool:
        """Recheck both the stop request and the repository marker."""
        return not self._stopped and self._gate.is_open()

    def stop(self) -> None:
        """Ask the receive leg to finish after its current connection closes."""
        self._stopped = True
        if (listener := self._listener) is not None:
            listener.stop()


@final
class _MenuRegistration:
    """Own one handshake's pending entries and their cancellable retry task."""

    _menu: MenuRegistrar
    _enabled: Callable[[], bool]
    _task: asyncio.Task[None] | None
    __slots__ = ("_enabled", "_menu", "_task")

    def __new__(cls, menu: MenuRegistrar, enabled: Callable[[], bool]) -> Self:
        self = super().__new__(cls)
        self._menu = menu
        self._enabled = enabled
        self._task = None
        return self

    async def start(self, entries: tuple[MenuEntry, ...]) -> None:
        """Attempt both entries before Lux starts lease renewal and dispatch."""
        await self.cancel()
        pending = await self._register(entries)
        if pending:
            self._task = asyncio.create_task(self._retry(pending))

    async def _register(self, entries: tuple[MenuEntry, ...]) -> tuple[MenuEntry, ...]:
        """Keep transient failures and entries deferred by a missing marker."""
        pending: list[MenuEntry] = []
        for index, entry in enumerate(entries):
            if not self._enabled():
                pending.extend(entries[index:])
                break
            result = await self._menu.register(
                entry.callback_id, entry.title, entry.scene_id
            )
            if result == "retry":
                pending.append(entry)
        return tuple(pending)

    async def _retry(self, pending: tuple[MenuEntry, ...]) -> None:
        """Retry by callback id without repeating clicks or scene writes."""
        delay = 1.5
        # A missing marker pauses writes. Only cancellation by the listener or
        # a replacement handshake discards the pending registrations.
        while pending:
            await asyncio.sleep(delay)
            try:
                if self._enabled():
                    pending = await self._register(pending)
            except Exception:
                logger.exception("[lux] menu retry failed; checking enablement again")
            delay = min(2 * delay, 60.0)

    async def cancel(self) -> None:
        """Drain this handshake's retries before replacing or leaving the listener."""
        if (task := self._task) is not None:
            self._task = None
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
