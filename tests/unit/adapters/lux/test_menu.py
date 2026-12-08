"""Tests for ZSpecMenuRegistrar — register_callback is best-effort, never fatal."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Self, final

from punt_lux import HubUnavailableError
from punt_lux.operations import Ok, OpError

import punt_zspec.adapters.lux.menu as menu
from punt_zspec.adapters.lux.menu import ZSpecMenuRegistrar

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytest import MonkeyPatch

    from punt_zspec.adapters.lux.ports import MenuClient

_TEST_CAP = 3


@final
class _Rest:
    """A RestSource handing back one client, or the result of one factory."""

    _connect: Callable[[], MenuClient]
    __slots__ = ("_connect",)

    def __new__(cls, connect: Callable[[], MenuClient]) -> Self:
        self = super().__new__(cls)
        self._connect = connect
        return self

    def rest(self) -> MenuClient:
        return self._connect()


class _RecordingClient:
    """A MenuClient recording each register_callback and returning a set result."""

    def __init__(self, result: Ok | OpError) -> None:
        self._result = result
        self.calls: list[tuple[str, str, str]] = []

    def register_callback(
        self, callback_id: str, label: str, frame_id: str
    ) -> Ok | OpError:
        self.calls.append((callback_id, label, frame_id))
        return self._result


class _FlakyClient:
    """A MenuClient that returns OpError for the first ``fail_times`` calls, then Ok."""

    def __init__(self, fail_times: int) -> None:
        self._fail_times = fail_times
        self.calls: list[tuple[str, str, str]] = []

    def register_callback(
        self, callback_id: str, label: str, frame_id: str
    ) -> Ok | OpError:
        self.calls.append((callback_id, label, frame_id))
        if len(self.calls) <= self._fail_times:
            return OpError(code="rejected", reason="no listen leg")
        return Ok()


def test_register_calls_register_callback_with_the_id_label_and_frame_id() -> None:
    client = _RecordingClient(Ok())

    asyncio.run(
        ZSpecMenuRegistrar(_Rest(lambda: client)).register(
            "z-spec-tutorial", "Label", "z-spec-tutorial"
        )
    )

    # The happy path succeeds on the FIRST attempt — the retry never fires. The
    # entry's scene rides along as frame_id for luxd to raise on click (DES-088).
    assert client.calls == [("z-spec-tutorial", "Label", "z-spec-tutorial")]


def test_register_retries_a_transient_rejection_then_succeeds(
    monkeypatch: MonkeyPatch,
) -> None:
    # Collapse the backoff so the retry runs instantly (setattr by string name keeps
    # the module constant private to production code).
    monkeypatch.setattr(menu, "_RETRY_BACKOFF_SECONDS", 0.0)
    client = _FlakyClient(fail_times=2)

    asyncio.run(
        ZSpecMenuRegistrar(_Rest(lambda: client)).register("id", "Label", "scene")
    )

    # Two refusals, then Ok — three calls total, then it stops (idempotent by id).
    assert client.calls == [("id", "Label", "scene")] * 3


def test_register_gives_up_after_the_cap_without_raising(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setattr(menu, "_RETRY_BACKOFF_SECONDS", 0.0)
    monkeypatch.setattr(menu, "_MAX_ATTEMPTS", _TEST_CAP)
    client = _RecordingClient(OpError(code="rejected", reason="no listen leg"))

    # Every attempt is refused: it retries to the cap, logs, and returns — never
    # raising, so the receive leg survives a persistent rejection.
    asyncio.run(
        ZSpecMenuRegistrar(_Rest(lambda: client)).register("id", "Label", "scene")
    )

    assert client.calls == [("id", "Label", "scene")] * _TEST_CAP


def test_register_swallows_a_down_luxd() -> None:
    def connect() -> MenuClient:
        raise HubUnavailableError("luxd down")

    # Must return cleanly — a missing menu never crashes the daemon.
    asyncio.run(ZSpecMenuRegistrar(_Rest(connect)).register("id", "Label", "scene"))


def test_register_swallows_a_raising_client() -> None:
    class _Boom:
        def register_callback(
            self, callback_id: str, label: str, frame_id: str
        ) -> Ok | OpError:
            raise RuntimeError("transport blew up")

    asyncio.run(ZSpecMenuRegistrar(_Rest(_Boom)).register("id", "Label", "scene"))
