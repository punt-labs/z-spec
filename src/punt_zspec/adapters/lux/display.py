"""LuxDisplay — the one module that publishes opaque scenes to the lux Hub."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Protocol, Self, cast, final

from punt_lux import HubUnavailableError, LuxClient
from punt_lux.operations import OpError, RenderRequest
from punt_lux.operations.models.render import FrameSpec

from punt_zspec.commands.show import DisplayError

if TYPE_CHECKING:
    from punt_lux.protocol import Element

logger = logging.getLogger(__name__)


class HubConnector(Protocol):
    """Locate luxd and hand back a client, raising when luxd is unreachable."""

    def lux_client(self) -> LuxClient:
        """Return a client connected to luxd.

        Raises:
            HubUnavailableError: luxd cannot be located.
            OSError: luxd cannot be reached.
        """
        ...


@final
class _RunningLuxd:
    """Connect to whichever luxd is running, under no applet identity."""

    __slots__ = ()

    def lux_client(self) -> LuxClient:
        """Connect to luxd, raising HubUnavailableError if it is down."""
        return LuxClient.connect()


@final
class LuxDisplay:
    """Publish a scene to the lux Hub over its REST surface."""

    _hub: HubConnector
    __slots__ = ("_hub",)

    def __new__(cls, hub: HubConnector | None = None) -> Self:
        # None (PY-TS-14): connect to the running luxd — a concrete default.
        """Inject the Hub connector; the default connects to the running luxd."""
        self = super().__new__(cls)
        self._hub = hub if hub is not None else _RunningLuxd()
        return self

    def show(self, scene: object, *, frame_id: str, frame_title: str) -> None:
        """Publish ``scene`` to the Hub; raise DisplayError if it cannot land."""
        # cast (PY-TS-12): the injected builder always returns a punt_lux Element;
        # the Display protocol keeps it opaque so callers stay punt_lux-free.
        element = cast("Element", scene)
        request = RenderRequest(
            scene_id=frame_id,
            elements=[element.to_dict()],
            title=frame_title,
            frame=FrameSpec(frame_id=frame_id, frame_title=frame_title),
        )
        try:  # PY-EH-5 exception: locating and reaching luxd is an I/O boundary
            client = self._hub.lux_client()
            result = client.sync.render(request, scope=client.scope)
        except (HubUnavailableError, OSError) as exc:
            logger.warning("Lux Hub unreachable: %s", exc)
            raise DisplayError(str(exc)) from exc
        if isinstance(result, OpError):
            logger.warning("Lux Hub rejected scene %s: %s", frame_id, result.reason)
            raise DisplayError(result.reason)
