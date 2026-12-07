"""Build each command with the real adapters it runs against.

The commands live in the application ring, which may not import the report
store; this entry-ring module is where the two are put together. Each builder
imports lazily, as the CLI and MCP handlers that call it do, so one verb loads
only the code it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from punt_zspec.commands.animate import AnimateCommand
    from punt_zspec.commands.audit import AuditCommand
    from punt_zspec.commands.check import CheckCommand
    from punt_zspec.commands.model_check import ModelCheckCommand
    from punt_zspec.commands.partition import PartitionCommand
    from punt_zspec.commands.report import ReportCommand
    from punt_zspec.commands.show import Display, ShowCommand, SpecSceneBuilder
    from punt_zspec.commands.test import TestCommand

__all__ = ["CommandSet"]


@final
class CommandSet:
    """Construct the commands that read or write a spec's saved reports."""

    __slots__ = ()

    @staticmethod
    def check() -> CheckCommand:
        """Return the fuzz type-check command, persisting beside the spec."""
        from punt_zspec.commands.check import CheckCommand
        from punt_zspec.report import save_fuzz

        return CheckCommand(persist=save_fuzz)

    @staticmethod
    def test() -> TestCommand:
        """Return the full ProB suite command, persisting beside the spec."""
        from punt_zspec.commands.test import TestCommand
        from punt_zspec.report import save_report

        return TestCommand(persist=save_report)

    @staticmethod
    def animate() -> AnimateCommand:
        """Return the ProB animation command, persisting beside the spec."""
        from punt_zspec.commands.animate import AnimateCommand
        from punt_zspec.report import save_report

        return AnimateCommand(persist=save_report)

    @staticmethod
    def model_check() -> ModelCheckCommand:
        """Return the ProB model-check command, persisting beside the spec."""
        from punt_zspec.commands.model_check import ModelCheckCommand
        from punt_zspec.report import save_report

        return ModelCheckCommand(persist=save_report)

    @staticmethod
    def report() -> ReportCommand:
        """Return the command that reads a spec's saved ProB report."""
        from punt_zspec.commands.report import ReportCommand
        from punt_zspec.report import load_report

        return ReportCommand(load=load_report)

    @staticmethod
    def partition() -> PartitionCommand:
        """Return the command that validates and saves a partition report."""
        from punt_zspec.commands.partition import PartitionCommand
        from punt_zspec.report import partition_from_dict, save_partition

        return PartitionCommand(parse=partition_from_dict, persist=save_partition)

    @staticmethod
    def audit() -> AuditCommand:
        """Return the command that validates and saves an audit report."""
        from punt_zspec.commands.audit import AuditCommand
        from punt_zspec.report import audit_from_dict, save_audit

        return AuditCommand(parse=audit_from_dict, persist=save_audit)

    @staticmethod
    def show(build: SpecSceneBuilder, display: Display) -> ShowCommand:
        """Return the command that renders a spec and its saved reports."""
        from punt_zspec.commands.show import ShowCommand
        from punt_zspec.report import load_all_reports

        return ShowCommand(build=build, display=display, load=load_all_reports)
