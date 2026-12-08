"""Build each command with the real adapters it runs against.

The commands live in the application ring, which may not import the report
store or the fuzz and probcli wrappers; this entry-ring module is where they are put
together. Each builder
imports lazily, as the CLI and MCP handlers that call it do, so one verb loads
only the code it runs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from punt_zspec.commands.animate import AnimateCommand
    from punt_zspec.commands.audit import AuditCommand
    from punt_zspec.commands.browse import BrowseCommand, BrowseSceneBuilder
    from punt_zspec.commands.check import CheckCommand
    from punt_zspec.commands.doctor import DoctorCommand
    from punt_zspec.commands.model_check import ModelCheckCommand
    from punt_zspec.commands.partition import PartitionCommand
    from punt_zspec.commands.picker import PickerCommand, PickerSceneBuilder
    from punt_zspec.commands.report import ReportCommand
    from punt_zspec.commands.show import Display, ShowCommand, SpecSceneBuilder
    from punt_zspec.commands.test import TestCommand

__all__ = ["CommandSet"]


@final
class CommandSet:
    """Construct the commands that need the report store, fuzz or probcli."""

    __slots__ = ()

    @staticmethod
    def check() -> CheckCommand:
        """Return the fuzz type-check command, persisting beside the spec."""
        from punt_zspec.adapters.tools.fuzz import resolve_fuzz, run_fuzz
        from punt_zspec.adapters.tools.report import FUZZ_RESULT
        from punt_zspec.commands.check import CheckCommand

        return CheckCommand(
            persist=FUZZ_RESULT.save, resolve=resolve_fuzz, run=run_fuzz
        )

    @staticmethod
    def test() -> TestCommand:
        """Return the full ProB suite command, persisting beside the spec."""
        from punt_zspec.adapters.tools.prob import resolve_probcli, run_full_suite
        from punt_zspec.adapters.tools.report import PROB_REPORT
        from punt_zspec.commands.test import TestCommand

        return TestCommand(
            persist=PROB_REPORT.save, resolve=resolve_probcli, run=run_full_suite
        )

    @staticmethod
    def animate() -> AnimateCommand:
        """Return the ProB animation command, persisting beside the spec."""
        from punt_zspec.adapters.tools.prob import resolve_probcli, run_animate
        from punt_zspec.adapters.tools.report import PROB_REPORT
        from punt_zspec.commands.animate import AnimateCommand

        return AnimateCommand(
            persist=PROB_REPORT.save, resolve=resolve_probcli, run=run_animate
        )

    @staticmethod
    def model_check() -> ModelCheckCommand:
        """Return the ProB model-check command, persisting beside the spec."""
        from punt_zspec.adapters.tools.prob import resolve_probcli, run_model_check
        from punt_zspec.adapters.tools.report import PROB_REPORT
        from punt_zspec.commands.model_check import ModelCheckCommand

        return ModelCheckCommand(
            persist=PROB_REPORT.save, resolve=resolve_probcli, run=run_model_check
        )

    @staticmethod
    def doctor() -> DoctorCommand:
        """Return the toolchain health command, resolving the real probcli."""
        from punt_zspec import __version__
        from punt_zspec.adapters.tools.fuzz import resolve_fuzz
        from punt_zspec.adapters.tools.prob import resolve_probcli
        from punt_zspec.commands.doctor import DoctorCommand

        return DoctorCommand(
            probcli=resolve_probcli, fuzz=resolve_fuzz, version=__version__
        )

    @staticmethod
    def report() -> ReportCommand:
        """Return the command that reads a spec's saved ProB report."""
        from punt_zspec.adapters.tools.report import PROB_REPORT
        from punt_zspec.commands.report import ReportCommand

        return ReportCommand(load=PROB_REPORT.load)

    @staticmethod
    def partition() -> PartitionCommand:
        """Return the command that validates and saves a partition report."""
        from punt_zspec.adapters.tools.report import PARTITION_REPORT
        from punt_zspec.commands.partition import PartitionCommand

        return PartitionCommand(
            parse=PARTITION_REPORT.decode, persist=PARTITION_REPORT.save
        )

    @staticmethod
    def audit() -> AuditCommand:
        """Return the command that validates and saves an audit report."""
        from punt_zspec.adapters.tools.report import AUDIT_REPORT
        from punt_zspec.commands.audit import AuditCommand

        return AuditCommand(parse=AUDIT_REPORT.decode, persist=AUDIT_REPORT.save)

    @staticmethod
    def show(build: SpecSceneBuilder, display: Display) -> ShowCommand:
        """Return the command that renders a spec and its saved reports."""
        from punt_zspec.adapters.tools.report import load_all_reports
        from punt_zspec.adapters.tools.spec_file import SpecFile
        from punt_zspec.commands.show import ShowCommand

        return ShowCommand(
            build=build, display=display, load=load_all_reports, parse=SpecFile.parse
        )

    @staticmethod
    def browse(build: BrowseSceneBuilder, display: Display) -> BrowseCommand:
        """Return the command that renders a manifest's lessons in the browser."""
        from punt_zspec.adapters.tools.manifest import ManifestFile
        from punt_zspec.adapters.tools.spec_file import SpecFile
        from punt_zspec.commands.browse import BrowseCommand

        return BrowseCommand(
            build=build,
            display=display,
            parse_manifest=ManifestFile.parse,
            parse_spec=SpecFile.parse,
        )

    @staticmethod
    def picker(build: PickerSceneBuilder, display: Display) -> PickerCommand:
        """Return the command that lists a directory's specs in the picker."""
        from punt_zspec.adapters.tools.spec_file import SpecFile
        from punt_zspec.commands.picker import PickerCommand

        return PickerCommand(build=build, display=display, parse=SpecFile.parse)
