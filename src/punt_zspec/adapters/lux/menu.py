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
from typing import TYPE_CHECKING, Literal, Self, final

from punt_lux import HubUnavailableError
from punt_lux.operations import OpError

if TYPE_CHECKING:
    from punt_zspec.adapters.lux.ports import RestSource

__all__ = ["ZSpecMenuRegistrar"]

logger = logging.getLogger(__name__)


@final
class ZSpecMenuRegistrar:
    """Register one menu callback over the REST client, failure-tolerant."""

    _source: RestSource
    __slots__ = ("_source",)

    def __new__(cls, source: RestSource) -> Self:
        """Inject the source that connects the REST client."""
        self = super().__new__(cls)
        self._source = source
        return self

    async def register(
        self, callback_id: str, label: str, frame_id: str
    ) -> Literal["registered", "retry", "refused"]:
        """Attempt one idempotent registration off-thread under the session identity.

        ``frame_id`` is the entry's scene, which luxd raises on click (DES-088).

        The subscription schedules transient retries outside the handshake. An
        invalid request or identity challenge needs a change before trying again.
        """
        try:
            client = await asyncio.to_thread(self._source.rest)
            result = await asyncio.to_thread(
                client.register_callback, callback_id, label, frame_id
            )
        except HubUnavailableError:
            logger.warning("luxd unavailable; retrying %r menu registration", label)
            return "retry"
        except Exception:
            logger.exception("[lux] %r menu registration failed; retrying", label)
            return "retry"
        if not isinstance(result, OpError):
            return "registered"
        if result.code in {"invalid_request", "identification_required"}:
            logger.error("luxd refused %r menu registration: %s", label, result.code)
            return "refused"
        logger.warning("retrying %r menu registration: %s", label, result.code)
        return "retry"
