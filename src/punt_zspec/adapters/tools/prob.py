"""Wrapper for the probcli model checker."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Self, final

from punt_zspec.adapters.tools.prob_output import ProbOutput
from punt_zspec.domain.prob import AnimateOptions, CheckResult, ProbOptions, ProbReport

__all__ = ["Probcli", "resolve_probcli"]

logger = logging.getLogger(__name__)

_PROB_DEFAULTS = ProbOptions()
_ANIMATE_DEFAULTS = AnimateOptions()

# probcli reports which operations fired only when asked. Every run whose
# report carries coverage passes this flag; a run without it has no census,
# and no census is a failed coverage check rather than a silent pass.
_COVERAGE = "-coverage"

# The wall-clock cap on one probcli process. Deliberately NOT derived from
# probcli's TIME_OUT, which bounds a single internal computation: a large
# specification needs a generous TIME_OUT to get its operations solved rather
# than abandoned, and tying the two would mean every raise of the solve budget
# also lengthens how long a genuinely hung process is waited on. The slowest
# spec in this repo completes in 2m16s.
#
# Because it is fixed, it can drift out of step with the Makefile's TIMEOUT as
# the corpus grows: a spec still inside its configured solve budget would be
# stopped here. The failure is reported, not silent, but if any spec ever
# approaches this cap, re-measure the corpus and raise both together rather
# than raising TIMEOUT alone.
_PROCESS_TIMEOUT_S = 600


def resolve_probcli() -> Path | None:
    """Find the probcli binary. Check $PROBCLI, then PATH, then ~/Applications."""
    env = os.environ.get("PROBCLI")
    if env:
        p = Path(env)
        if p.is_file():
            return p
        logger.warning("$PROBCLI=%s names no file; looking for probcli elsewhere", env)
    found = shutil.which("probcli")
    if found:
        return Path(found)
    return _home_install()


# Path | None (PY-TS-14): None is the documented "not installed there".
def _home_install() -> Path | None:
    """Return probcli at its conventional ~/Applications location, or None.

    With no HOME and no password entry, ``Path.home()`` raises: there is
    then no such location, so the lookup misses rather than failing.
    """
    try:  # PY-EH-5 exception: resolving the user's home is an OS boundary
        home = Path.home()
    except RuntimeError:
        logger.debug("no home directory; skipping the ~/Applications probcli lookup")
        return None
    candidate = home / "Applications" / "ProB" / "probcli"
    return candidate if candidate.is_file() else None


def _init_args(setsize: int) -> list[str]:
    """Return the probcli arguments that initialise a spec at ``setsize``."""
    return ["-init", "-p", "DEFAULT_SETSIZE", str(setsize)]


def _model_check_args(options: ProbOptions) -> list[str]:
    """Return the probcli arguments for a coverage-reporting model check."""
    return ["-model_check", *options.preferences(), _COVERAGE]


@final
class _SpecRun:
    """probcli runs against one specification."""

    _binary: Path
    _tex_path: Path
    __slots__ = ("_binary", "_tex_path")

    def __new__(cls, binary: Path, tex_path: Path) -> Self:
        """Bind the probcli executable and the spec every run reads."""
        self = super().__new__(cls)
        self._binary = binary
        self._tex_path = tex_path
        return self

    def output(
        self, args: list[str], timeout_s: int = _PROCESS_TIMEOUT_S
    ) -> ProbOutput:
        """Run probcli on the spec with ``args`` and return its output.

        A run that outlives its timeout is reported, not raised: an over-running
        model check is normal operating input for a large specification, and the
        caller needs a failed check it can print, not a traceback.
        """
        cmd = [str(self._binary), str(self._tex_path), *args]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return ProbOutput(f"probcli exceeded {timeout_s}s and was stopped\n", 1)
        return ProbOutput.of(completed)


@final
class Probcli:
    """The probcli model checker installed at one binary path."""

    _binary: Path
    __slots__ = ("_binary",)

    def __new__(cls, binary: Path) -> Self:
        """Bind the probcli executable at ``binary``."""
        self = super().__new__(cls)
        self._binary = binary
        return self

    # Self | None (PY-TS-14): None is the documented "probcli is not installed".
    @classmethod
    def locate(cls) -> Self | None:
        """Return probcli where ``resolve_probcli`` finds it, or None when absent."""
        binary = resolve_probcli()
        return cls(binary) if binary is not None else None

    def init(self, tex_path: Path, setsize: int = 2) -> ProbOutput:
        """Run probcli -init and return its output."""
        return _SpecRun(self._binary, tex_path).output(_init_args(setsize))

    def animate(
        self, tex_path: Path, options: AnimateOptions = _ANIMATE_DEFAULTS, /
    ) -> ProbReport:
        """Run probcli -animate and return a partial report."""
        setsize = options.setsize
        run = _SpecRun(self._binary, tex_path)
        init = run.output(_init_args(setsize))
        animate = run.output([*options.animate_args(), _COVERAGE])
        coverage = animate.coverage()

        return ProbReport(
            timestamp=datetime.now(UTC).isoformat(),
            probcli_version=init.version,
            setsize=setsize,
            checks=[init.check("init"), animate.check("animate"), coverage.check()],
            operations=list(coverage.operations),
            counter_example=None,
            states_analysed=animate.states_analysed,
            transitions_fired=animate.transitions_fired,
        )

    def model_check(
        self, tex_path: Path, options: ProbOptions = _PROB_DEFAULTS, /
    ) -> ProbReport:
        """Run probcli -model_check and return a partial report."""
        setsize = options.setsize
        run = _SpecRun(self._binary, tex_path)
        init = run.output(_init_args(setsize))
        checked = run.output(_model_check_args(options))
        coverage = checked.coverage()

        return ProbReport(
            timestamp=datetime.now(UTC).isoformat(),
            probcli_version=init.version,
            setsize=setsize,
            checks=[
                init.check("init"),
                checked.check("model_check"),
                coverage.check(),
            ],
            operations=list(coverage.operations),
            counter_example=checked.counter_example(),
            states_analysed=checked.states_analysed,
            transitions_fired=checked.transitions_fired,
        )

    def full_suite(
        self, tex_path: Path, options: ProbOptions = _PROB_DEFAULTS, /
    ) -> ProbReport:
        """Run all five probcli checks and return a complete report."""
        setsize = options.setsize
        run = _SpecRun(self._binary, tex_path)
        init = run.output(_init_args(setsize))
        animate = run.output(["-animate", "20", "-p", "DEFAULT_SETSIZE", str(setsize)])
        cbc_assert = run.output(["-cbc_assertions"])
        cbc_dead = run.output(["-cbc_deadlock"])
        checked = run.output(_model_check_args(options))

        # The exhaustive model check is the run that decides coverage: it explores
        # the whole reachable state space, so an operation it never fired is one no
        # reachable state enables.
        coverage = checked.coverage()
        checks: list[CheckResult] = [
            init.check("init"),
            animate.check("animate"),
            cbc_assert.check("cbc_assertions"),
            cbc_dead.check("cbc_deadlock"),
            checked.check("model_check"),
            coverage.check(),
        ]

        return ProbReport(
            timestamp=datetime.now(UTC).isoformat(),
            probcli_version=init.version,
            setsize=setsize,
            checks=checks,
            operations=list(coverage.operations),
            counter_example=checked.counter_example(),
            states_analysed=checked.states_analysed,
            transitions_fired=checked.transitions_fired,
        )
