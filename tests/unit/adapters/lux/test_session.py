"""Tests for ZSpecLuxSession — the lifespan starts/stops cleanly, down luxd or not."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from punt_lux import HubUnavailableError

from punt_zspec.adapters.lux import session as session_mod
from punt_zspec.adapters.lux.clients import ZSpecLuxClients
from punt_zspec.adapters.lux.identity import ZSpecLuxIdentity
from punt_zspec.adapters.lux.session import ZSpecLuxSession
from punt_zspec.adapters.lux.subscription import ZSpecSubscription
from punt_zspec.lux_menu import ZSpecMenuEntries, ZSpecMenuEntry
from tests.support.switch import Switch

if TYPE_CHECKING:
    from pytest import LogCaptureFixture, MonkeyPatch

_FOR_IDENTITY = "punt_zspec.adapters.lux.clients.LuxClient.for_identity"


def _luxd_down(*_a: object, **_k: object) -> object:
    """Stand in for the REST client factory when luxd is not running."""
    raise HubUnavailableError("luxd not running")


def _task_of(session: ZSpecLuxSession) -> asyncio.Task[None] | None:
    """Return the session's listener task — the only handle on the receive leg."""
    return session._leg._task  # pyright: ignore[reportPrivateUsage]


def _entries(tmp_path: Path) -> tuple[ZSpecMenuEntry, ...]:
    return ZSpecMenuEntries.of(
        tutorial_manifest=tmp_path / "manifest.toml", browse_root=tmp_path
    )


def _session(tmp_path: Path, *, enabled: bool = True) -> ZSpecLuxSession:
    return ZSpecLuxSession(
        Switch(on=enabled),
        _entries(tmp_path),
        clients=ZSpecLuxClients(identity=ZSpecLuxIdentity(Path("/work/repo"))),
    )


def test_sync_then_stop_is_clean_when_luxd_is_down(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> object:
        session = _session(tmp_path)
        # A down luxd at startup must be non-fatal: the listener retries and the
        # tool surface keeps working, so sync() never raises.
        await session.sync()
        await asyncio.sleep(0.05)  # let the listener attempt, fail, and back off
        await session.stop()  # cancel + drain must be clean
        return session.display

    display = asyncio.run(scenario())

    assert type(display).__name__ == "LuxDisplay"


def test_lifespan_starts_the_leg_on_entry_and_drains_it_on_exit(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> tuple[bool, object]:
        session = _session(tmp_path, enabled=True)
        async with session.lifespan():
            live = _task_of(session) is not None
        return live, _task_of(session)

    live, after = asyncio.run(scenario())

    assert live is True
    assert after is None


def test_lifespan_drains_the_leg_when_the_server_body_raises(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)
    session = _session(tmp_path, enabled=True)

    async def scenario() -> None:
        async with session.lifespan():
            raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        asyncio.run(scenario())

    assert _task_of(session) is None


def test_lifespan_connects_nothing_where_the_marker_is_absent(tmp_path: Path) -> None:
    async def scenario() -> object:
        session = _session(tmp_path, enabled=False)
        async with session.lifespan():
            return _task_of(session)

    assert asyncio.run(scenario()) is None


def test_stop_before_sync_is_safe(tmp_path: Path) -> None:
    async def scenario() -> None:
        session = _session(tmp_path)
        await session.stop()  # no task spawned yet — must not raise

    asyncio.run(scenario())


def test_second_sync_does_not_spawn_a_second_task(
    tmp_path: Path, monkeypatch: MonkeyPatch, caplog: LogCaptureFixture
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> bool:
        session = _session(tmp_path)
        # A second sync() while the leg is live (a repeated enable) must be
        # idempotent — a second create_task would orphan the first, which stop()
        # can no longer cancel. The guard short-circuits and warns instead.
        await session.sync()
        first = _task_of(session)
        with caplog.at_level(logging.WARNING, logger=session_mod.__name__):
            await session.sync()
        kept = _task_of(session) is first
        await session.stop()
        return kept

    assert asyncio.run(scenario()) is True
    assert "already started" in caplog.text


def test_sync_starts_the_leg_where_the_marker_is_present(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> bool:
        session = _session(tmp_path, enabled=True)
        await session.sync()
        live = _task_of(session) is not None
        await session.stop()
        return live

    assert asyncio.run(scenario()) is True


def test_listening_follows_the_leg_from_sync_to_stop(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> tuple[bool, bool, bool]:
        session = _session(tmp_path, enabled=True)
        before = session.listening
        await session.sync()
        during = session.listening
        await session.stop()
        return before, during, session.listening

    assert asyncio.run(scenario()) == (False, True, False)


def test_sync_stops_the_leg_where_the_marker_is_absent(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    monkeypatch.setattr(_FOR_IDENTITY, _luxd_down)

    async def scenario() -> object:
        switch = Switch()
        session = ZSpecLuxSession(
            switch,
            _entries(tmp_path),
            clients=ZSpecLuxClients(identity=ZSpecLuxIdentity(Path("/work/repo"))),
        )
        await session.sync()
        # `/z-spec:disable` removes the marker while the server runs. The next
        # sync must take the connection down, not leave the entries live on the
        # shared window with the tool surface already shut.
        switch.turn_off()
        await session.sync()
        return _task_of(session)

    assert asyncio.run(scenario()) is None


def test_sync_replaces_a_listener_task_that_has_died(
    tmp_path: Path, monkeypatch: MonkeyPatch, caplog: LogCaptureFixture
) -> None:
    async def die(_self: ZSpecSubscription) -> None:
        raise RuntimeError("the receive leg blew up")

    monkeypatch.setattr(ZSpecSubscription, "run", die)

    async def scenario() -> tuple[bool, bool]:
        session = _session(tmp_path)
        await session.sync()
        await asyncio.sleep(0.01)  # let the task run and raise
        first = _task_of(session)
        assert first is not None
        # A task that ended still sits in _task. Guarding only on "is not None"
        # would refuse every later sync(), leaving the menu down for the life
        # of the process — a finished task must be replaced, not honoured.
        with caplog.at_level(logging.WARNING, logger=session_mod.__name__):
            await session.sync()
        second = _task_of(session)
        await session.stop()
        return first.done(), first is not second

    died, replaced = asyncio.run(scenario())

    assert (died, replaced) == (True, True)
    assert "listener died" in caplog.text
    assert "already started" not in caplog.text


def test_stop_drains_a_listener_that_died_on_its_own(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    async def die(_self: ZSpecSubscription) -> None:
        raise RuntimeError("the receive leg blew up")

    monkeypatch.setattr(ZSpecSubscription, "run", die)

    async def scenario() -> None:
        session = _session(tmp_path)
        await session.sync()
        await asyncio.sleep(0.01)
        # Awaiting an already-failed task re-raises its exception; shutdown must
        # consume it, not carry a dead listener's fault out of the lifespan.
        await session.stop()

    asyncio.run(scenario())
