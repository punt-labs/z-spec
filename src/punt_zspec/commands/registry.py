"""The canonical list of capabilities and their name on each surface."""

from __future__ import annotations

from dataclasses import dataclass
from typing import final


@final
@dataclass(frozen=True, slots=True)
class Capability:
    """One deterministic capability and its verb/tool spelling per surface.

    The CLI verb and MCP tool names differ in exactly two cases, both recorded
    here and enforced by the parity test: ``model-check``/``model_check`` and
    the ``enable``/``disable`` pair collapsing into one tool, detailed below.

    Two capabilities may name the same MCP tool: ``enable`` and ``disable`` are
    two CLI verbs but one ``enablement`` tool taking an action argument, the
    form punt-kit ``tool-enable-disable.md`` §2.14 requires.
    """

    name: str  # canonical id, e.g. "partition"
    cli_verb: str  # Typer command name, e.g. "partition"
    mcp_tool: str  # FastMCP tool name, e.g. "partition"


CAPABILITIES: tuple[Capability, ...] = (
    Capability("check", "check", "check"),
    Capability("test", "test", "test"),
    Capability("animate", "animate", "animate"),
    Capability("model-check", "model-check", "model_check"),
    Capability("report", "report", "report"),
    Capability("doctor", "doctor", "doctor"),
    Capability("partition", "partition", "partition"),
    Capability("audit", "audit", "audit"),
    Capability("show", "show", "show"),
    Capability("browse", "browse", "browse"),
    Capability("pick", "pick", "pick"),
    Capability("enable", "enable", "enablement"),
    Capability("disable", "disable", "enablement"),
)
