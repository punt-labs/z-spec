"""Model-check a Z spec with probcli and persist the report."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Self, final

from punt_zspec.commands.options import ProbOptions
from punt_zspec.commands.result import CommandError, CommandFailure, CommandResult
from punt_zspec.prob import resolve_probcli, run_model_check
from punt_zspec.types import ProbReport

_DEFAULT_OPTIONS = ProbOptions()


class ProbResolver(Protocol):
    """Locate the probcli binary, or return None when it is absent."""

    # Path | None (PY-TS-14): None is a real state — probcli is not installed.
    def __call__(self) -> Path | None:
        """Return the probcli path, or None when probcli is not installed."""
        ...


class ModelCheckRunner(Protocol):
    """Model-check a spec and return the resulting report."""

    def __call__(
        self,
        spec: Path,
        binary: Path,
        /,
        *,
        setsize: int,
        max_ops: int,
        timeout_ms: int,
    ) -> ProbReport:
        """Model-check ``spec`` with ``binary`` and return the report.

        Args:
            spec: The Z specification to model-check.
            binary: The probcli executable.
            setsize: The cardinality probcli gives each deferred given set.
            max_ops: probcli's ``MAX_OPERATIONS`` per state.
            timeout_ms: probcli's ``TIME_OUT`` for one internal computation.
        """
        ...


class ReportPersister(Protocol):
    """Persist a ProB report alongside its spec and return the written path."""

    def __call__(self, spec: Path, report: ProbReport, /) -> Path:
        """Write ``report`` beside ``spec`` and return the written path."""
        ...


@final
class ModelCheckCommand:
    """Resolve probcli, model-check a spec, and persist the report."""

    _resolve: ProbResolver
    _run: ModelCheckRunner
    _persist: ReportPersister
    __slots__ = ("_persist", "_resolve", "_run")

    def __new__(
        cls,
        *,
        persist: ReportPersister,
        resolve: ProbResolver = resolve_probcli,
        run: ModelCheckRunner = run_model_check,
    ) -> Self:
        """Inject the collaborators; the defaults run the real probcli.

        ``persist`` has no default: the report store is an adapter the
        application ring may not import, so the caller supplies it.
        """
        self = super().__new__(cls)
        self._resolve = resolve
        self._run = run
        self._persist = persist
        return self

    def run(
        self, spec: Path, options: ProbOptions = _DEFAULT_OPTIONS
    ) -> CommandResult[ProbReport]:
        """Return the model-check report, persisting it, or a typed failure."""
        if not spec.is_file():
            return CommandResult[ProbReport].failed(
                CommandError(
                    CommandFailure.spec_not_found, f"Spec file not found: {spec}"
                )
            )
        binary = self._resolve()
        if binary is None:
            return CommandResult[ProbReport].failed(
                CommandError(
                    CommandFailure.binary_missing,
                    "probcli not found",
                    hint="Set $PROBCLI or add probcli to PATH.",
                )
            )
        report = self._run(
            spec,
            binary,
            setsize=options.setsize,
            max_ops=options.max_ops,
            timeout_ms=options.timeout_ms,
        )
        self._persist(spec, report)
        return CommandResult.checked(report)
