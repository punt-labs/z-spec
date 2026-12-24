"""Tests for ZSpecMenuRegistrar — register_callback is best-effort, never fatal."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Self, final

from punt_lux import HubUnavailableError
from punt_lux.operations import Ok, OpError

from punt_zspec.adapters.lux.menu import ZSpecMenuRegistrar

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytest import LogCaptureFixture

    from punt_zspec.adapters.lux.ports import MenuClient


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


def test_register_reports_transient_rejections_then_success() -> None:
    client = _FlakyClient(fail_times=2)
    menu = ZSpecMenuRegistrar(_Rest(lambda: client))
    outcomes = [asyncio.run(menu.register("id", "Label", "scene")) for _ in range(3)]
    assert outcomes == ["retry", "retry", "registered"]

    # Two refusals, then Ok — three calls total, then it stops (idempotent by id).
    assert client.calls == [("id", "Label", "scene")] * 3


def test_register_reports_identity_challenge_without_retry(
    caplog: LogCaptureFixture,
) -> None:
    client = _RecordingClient(OpError.identification_required("identify first"))

    outcome = asyncio.run(
        ZSpecMenuRegistrar(_Rest(lambda: client)).register("id", "Label", "scene")
    )

    assert outcome == "refused"
    assert "identification_required" in caplog.text
    assert client.calls == [("id", "Label", "scene")]


def test_register_swallows_a_down_luxd() -> None:
    def connect() -> MenuClient:
        raise HubUnavailableError("luxd down")

    # Must return cleanly — a missing menu never crashes the daemon.
    menu = ZSpecMenuRegistrar(_Rest(connect))
    assert asyncio.run(menu.register("id", "Label", "scene")) == "retry"


def test_register_swallows_a_raising_client() -> None:
    class _Boom:
        def register_callback(
            self, callback_id: str, label: str, frame_id: str
        ) -> Ok | OpError:
            raise RuntimeError("transport blew up")

    menu = ZSpecMenuRegistrar(_Rest(_Boom))
    assert asyncio.run(menu.register("id", "Label", "scene")) == "retry"


def test_registrar_logs_only_changes_and_recovery_per_callback(
    caplog: LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=ZSpecMenuRegistrar.__module__)
    failures = iter(
        [
            HubUnavailableError(),
            HubUnavailableError(),
            HubUnavailableError(),
            RuntimeError("fault"),
            RuntimeError("fault"),
            ValueError("fault"),
        ]
    )
    client = _FlakyClient(fail_times=2)

    def connect() -> MenuClient:
        if (fault := next(failures, None)) is not None:
            raise fault
        return client

    async def scenario() -> None:
        menu = ZSpecMenuRegistrar(_Rest(connect))
        for key in ["A", "A", "B"] + ["A"] * 7 + ["B"]:
            await menu.register(key, key, "scene")

    asyncio.run(scenario())
    records = [r for r in caplog.records if r.name == ZSpecMenuRegistrar.__module__]
    assert [r.levelname for r in records] == [
        "WARNING",
        "WARNING",
        "ERROR",
        "ERROR",
        "WARNING",
        "INFO",
        "INFO",
    ]
    assert sum(r.exc_info is not None for r in records) == 2
    assert all("recovered" in r.getMessage() for r in records[-2:])
