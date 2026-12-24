"""``ZSpecMenuRegistrar`` — register a z-spec menu callback, best-effort.

A thin, guarded transport over the REST client: :meth:`register` builds the
client and calls ``register_callback`` off-thread (both block), swallowing a down
or refusing luxd into a log line — a missing menu entry must never crash the
receive leg. The lux lease keeps the entry alive once registered; ``on_connect``
re-registers it after every handshake (register-fresh).
"""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import TYPE_CHECKING, Literal, Self, final

from punt_lux import HubUnavailableError
from punt_lux.operations import OpError

if TYPE_CHECKING:
    from punt_lux.operations import Ok

    from punt_zspec.adapters.lux.ports import RestSource

__all__ = ["ZSpecMenuRegistrar"]

logger = logging.getLogger(__name__)


_REGISTRATION_TIMEOUT = 5.0


class _RegistrationBusyError(Exception):
    """A cancelled handshake still has a REST write in flight for this id."""


@final
class _RegistrationLog:
    """Track the current failure of each callback across reconnects."""

    _failures: dict[str, str | type[Exception]]
    __slots__ = ("_failures",)

    def __new__(cls) -> Self:
        self = super().__new__(cls)
        self._failures = {}
        return self

    def changed(self, callback_id: str, cause: str | type[Exception]) -> bool:
        """Remember only the last failure category for each shipped entry."""
        if self._failures.get(callback_id) == cause:
            return False
        self._failures[callback_id] = cause
        return True

    def recovered(self, callback_id: str, label: str) -> None:
        """Report recovery only when a prior registration failed."""
        if self._failures.pop(callback_id, None) is not None:
            logger.info("[lux] %r menu registration recovered", label)


@final
class ZSpecMenuRegistrar:
    """Register one menu callback over the REST client, failure-tolerant."""

    _source: RestSource
    _log: _RegistrationLog
    _writers: dict[str, threading.Lock]
    __slots__ = ("_log", "_source", "_writers")

    def __new__(cls, source: RestSource) -> Self:
        """Inject the source that connects the REST client."""
        self = super().__new__(cls)
        self._source = source
        self._log = _RegistrationLog()
        self._writers = {}
        return self

    async def register(
        self, callback_id: str, label: str, frame_id: str
    ) -> Literal["registered", "retry", "refused"]:
        """Attempt one idempotent registration off-thread under the session identity.

        ``frame_id`` is the entry's scene, which luxd raises on click (DES-088).

        The subscription schedules transient retries outside the handshake. An
        invalid request or identity challenge needs a change before trying again.
        """
        writer = self._writers.setdefault(callback_id, threading.Lock())
        cancelled = threading.Event()

        def write() -> Ok | OpError:
            # Only the worker knows when a cancelled await's REST call finishes.
            if not writer.acquire(blocking=False):
                raise _RegistrationBusyError
            try:
                if cancelled.is_set():
                    raise asyncio.CancelledError
                return client.register_callback(callback_id, label, frame_id)
            finally:
                writer.release()

        try:
            async with asyncio.timeout(_REGISTRATION_TIMEOUT):
                client = await asyncio.to_thread(self._source.rest)
                result = await asyncio.to_thread(write)
        except Exception as exc:
            self._transport_failure(callback_id, label, exc)
            return "retry"
        finally:
            cancelled.set()
        if isinstance(result, OpError):
            return self._rejected(callback_id, label, result)
        self._log.recovered(callback_id, label)
        return "registered"

    def _transport_failure(self, callback_id: str, label: str, exc: Exception) -> None:
        """Log a traceback on the first occurrence of each new transport fault."""
        if not self._log.changed(callback_id, type(exc)):
            return
        if isinstance(exc, _RegistrationBusyError):
            logger.warning("prior %r menu registration still running; retrying", label)
        elif isinstance(exc, HubUnavailableError):
            logger.warning("luxd unavailable; retrying %r menu registration", label)
        else:
            logger.error(
                "[lux] %r menu registration failed; retrying", label, exc_info=exc
            )

    def _rejected(
        self, callback_id: str, label: str, result: OpError
    ) -> Literal["retry", "refused"]:
        """Report changes once, keeping recurring refusals distinct from recovery."""
        changed = self._log.changed(callback_id, result.code)
        if result.code in {"invalid_request", "identification_required"}:
            if changed:
                logger.error(
                    "luxd refused %r menu registration: %s", label, result.code
                )
            return "refused"
        if changed:
            logger.warning("retrying %r menu registration: %s", label, result.code)
        return "retry"
