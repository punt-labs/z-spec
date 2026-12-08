"""Tests for punt_zspec.commands.registry."""

from __future__ import annotations

from collections import Counter

from punt_zspec.commands.animate import AnimateCommand
from punt_zspec.commands.audit import AuditCommand
from punt_zspec.commands.browse import BrowseCommand
from punt_zspec.commands.check import CheckCommand
from punt_zspec.commands.disable import DisableCommand
from punt_zspec.commands.doctor import DoctorCommand
from punt_zspec.commands.enable import EnableCommand
from punt_zspec.commands.model_check import ModelCheckCommand
from punt_zspec.commands.partition import PartitionCommand
from punt_zspec.commands.picker import PickerCommand
from punt_zspec.commands.registry import CAPABILITIES
from punt_zspec.commands.report import ReportCommand
from punt_zspec.commands.show import ShowCommand
from punt_zspec.commands.test import TestCommand


def test_capabilities_is_non_empty() -> None:
    assert CAPABILITIES


def test_canonical_names_are_unique() -> None:
    names = [cap.name for cap in CAPABILITIES]
    assert len(names) == len(set(names))


def test_cli_verbs_are_unique() -> None:
    verbs = [cap.cli_verb for cap in CAPABILITIES]
    assert len(verbs) == len(set(verbs))


def test_only_the_enablement_verbs_share_an_mcp_tool() -> None:
    # §2.14: enable and disable are two CLI verbs but one MCP tool taking an
    # action argument. Every other capability owns its tool name outright.
    counts = Counter(cap.mcp_tool for cap in CAPABILITIES)

    assert {tool for tool, n in counts.items() if n > 1} == {"enablement"}
    assert {c.name for c in CAPABILITIES if c.mcp_tool == "enablement"} == {
        "enable",
        "disable",
    }


# The command class behind each capability. The registry itself names only the
# spellings, so this map is where a capability without a command shows up.
_COMMANDS: dict[str, type] = {
    "check": CheckCommand,
    "test": TestCommand,
    "animate": AnimateCommand,
    "model-check": ModelCheckCommand,
    "report": ReportCommand,
    "doctor": DoctorCommand,
    "partition": PartitionCommand,
    "audit": AuditCommand,
    "show": ShowCommand,
    "browse": BrowseCommand,
    "pick": PickerCommand,
    "enable": EnableCommand,
    "disable": DisableCommand,
}


def test_every_capability_has_a_command_class() -> None:
    assert set(_COMMANDS) == {cap.name for cap in CAPABILITIES}


def test_every_command_class_is_final() -> None:
    unsealed = [
        n for n, cls in _COMMANDS.items() if not getattr(cls, "__final__", False)
    ]

    assert not unsealed, f"not @final: {unsealed}"
