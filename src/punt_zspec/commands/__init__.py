"""Orchestration commands shared by the CLI and MCP surfaces.

One module per capability (``check``, ``test``, ``animate``, ...), the
capability list in ``registry`` and the result envelope in ``result``. Import
each from its own module; the package re-exports nothing.
"""

from __future__ import annotations

__all__: list[str] = []
