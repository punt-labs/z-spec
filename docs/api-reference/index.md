# Python API reference

These commands and result types back the `z-spec` CLI and the `zspec` MCP
server. See the [z-spec README](https://github.com/punt-labs/z-spec#readme)
for command-line and plugin usage. Other Python modules house surface and
lux implementation details.

::: punt_zspec
    options:
      members: false

## Commands

Each command validates its inputs, runs the binary or store, and returns a
`CommandResult`. The CLI and MCP surfaces both build them from `CommandSet`;
`CAPABILITIES` names each capability's CLI verb and MCP tool.

::: punt_zspec.commands.registry.CAPABILITIES

::: punt_zspec.commands.registry.Capability

::: punt_zspec.commands.check.CheckCommand

::: punt_zspec.commands.test.TestCommand

::: punt_zspec.commands.animate.AnimateCommand

::: punt_zspec.commands.model_check.ModelCheckCommand

::: punt_zspec.commands.report.ReportCommand

::: punt_zspec.commands.doctor.DoctorCommand

::: punt_zspec.commands.partition.PartitionCommand

::: punt_zspec.commands.audit.AuditCommand

::: punt_zspec.commands.show.ShowCommand

::: punt_zspec.commands.browse.BrowseCommand

::: punt_zspec.commands.picker.PickerCommand

::: punt_zspec.commands.enable.EnableCommand

::: punt_zspec.commands.disable.DisableCommand

## Results

::: punt_zspec.commands.result.CommandResult

::: punt_zspec.commands.result.CommandError

::: punt_zspec.commands.result.CommandFailure

## Domain types

::: punt_zspec.domain
    options:
      members: false

::: punt_zspec.domain.fuzz.FuzzResult

::: punt_zspec.domain.fuzz.FuzzError

::: punt_zspec.domain.prob.ProbReport

::: punt_zspec.domain.prob.CheckResult

::: punt_zspec.domain.prob.CheckStatus

::: punt_zspec.domain.prob.OperationCoverage

::: punt_zspec.domain.trace.CounterExample

::: punt_zspec.domain.trace.TraceStep

::: punt_zspec.domain.partition.PartitionReport

::: punt_zspec.domain.partition.OperationPartitions

::: punt_zspec.domain.partition.Partition

::: punt_zspec.domain.partition.PartitionStatus

::: punt_zspec.domain.audit.AuditReport

::: punt_zspec.domain.audit.AuditConstraint

::: punt_zspec.domain.audit.AuditSuggestion

::: punt_zspec.domain.audit.AuditConfidence

::: punt_zspec.domain.spec.SpecModel

::: punt_zspec.domain.spec.ZBlock

::: punt_zspec.domain.spec.BlockKind

::: punt_zspec.domain.reports.SpecReports

::: punt_zspec.domain.enablement.EnablementReport

::: punt_zspec.domain.enablement.EnablementAction

::: punt_zspec.domain.tutorial.Collection

::: punt_zspec.domain.tutorial.Lesson
