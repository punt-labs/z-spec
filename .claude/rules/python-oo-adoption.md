---
paths:
  - "**/*.py"
---

# OO Standards Adoption

**Updated:** 2026-12-25

## PL-OA-1: Ratchet — Every Commit Improves OO Quality

**Statement**: The OO Python rules (PY-CC, PY-EN, PY-TS, PY-IC, PY-OP, PY-DP,
PY-EH, PY-OO, PY-CS) represent the target standard. Existing code does not yet
fully comply. The rule is: every commit must improve compliance, never regress.

When you touch a file:

1. Record the baseline: `make check-oo` scores touched files against the
   committed `.punt-labs/oo-ratchet/oo-baseline.json`;
   `uv run oo-ratchet oo show <file>` runs the same scoring directly
2. Make your change
3. Re-run the scoring — no metric may worsen
4. If you can improve a metric while making your change, do so
5. After the code passes, `make update-oo` rewrites
   `.punt-labs/oo-ratchet/oo-baseline.json` and appends to
   `.punt-labs/oo-ratchet/oo-audit.jsonl`; stage both in the same commit as
   the source they measure

The baseline is never edited by hand and the ratchet is never suppressed. You
are not required to fix an entire file in one pass. You are required to leave
every file better than you found it.

**Criterion**:

- Pass: OO score does not regress on any touched file; at least one metric improves
- Fail: OO score worsens on a touched file; or opportunity to improve was ignored

**Tooling**:

- `make check-oo` — score touched files against the committed baseline
- `make update-oo` — rewrite the baseline after the code passes
- `uv run oo-ratchet oo show <file>` — direct scoring, before and after a change
- `uv run oo-ratchet oo show --per-file <directory>` — per-file breakdown

## PL-OA-2: The punt-oo-ratchet Package Is Required

**Statement**: Every Python project depends on the dev package
[`punt-oo-ratchet`](https://pypi.org/project/punt-oo-ratchet/), the canonical
implementation of the OO, coupling/cohesion, and suppression-count gates.
It requires Python 3.13+ and has no runtime dependencies. Do not copy its
implementation into the consumer's `tools/` directory. Existing baseline
and audit filenames are compatible with the extracted package.

A repository that already pins the package keeps its pin; an upgrade is a
reviewed change of its own. To adopt the package, add the newest PyPI release
(source: [`python-oo-ratchet`](https://github.com/punt-labs/python-oo-ratchet))
with an exact pin:

```bash
uv add --dev --bounds exact punt-oo-ratchet
```

Commit `pyproject.toml` and `uv.lock`; CI installs with `uv sync --frozen`.

### Makefile wiring

Replace `src/pkg/` with the project's source directory:

```make
SRC := src/pkg/
OO_BASE ?=
COUPLING_BASE ?=
SUPPRESSION_BASE ?=

.PHONY: check check-oo update-oo report check-coupling update-coupling check-suppressions update-suppressions
check: lint type test check-oo check-coupling check-suppressions

check-oo:
	uv run oo-ratchet oo check $(SRC) $(OO_BASE)
update-oo:
	uv run oo-ratchet oo update $(SRC) $(OO_BASE)
report:
	uv run oo-ratchet oo show --per-file $(SRC)
check-coupling:
	uv run oo-ratchet coupling check $(SRC) $(COUPLING_BASE)
update-coupling:
	uv run oo-ratchet coupling update $(SRC) $(COUPLING_BASE)
check-suppressions:
	uv run oo-ratchet suppressions check $(SRC) $(SUPPRESSION_BASE)
update-suppressions:
	uv run oo-ratchet suppressions update $(SRC)
```

### Initial baselines

Only for a repo without baselines, seed from its current source:

```bash
uv run oo-ratchet oo rebaseline src/pkg/ --reason "initial baseline"
uv run oo-ratchet coupling rebaseline src/pkg/ --reason "initial baseline"
uv run oo-ratchet suppressions update src/pkg/
```

Commit the six state files in `.punt-labs/oo-ratchet/` together:
`oo-baseline.json`, `oo-audit.jsonl`, `coupling-baseline.json`,
`coupling-audit.jsonl`, `suppression-baseline.json`, and
`suppression-audit.jsonl`. From 0.9.0 the gates read and write them only
there. A repository that still has the legacy root files (`.oo-baseline.json`,
`.oo-audit.jsonl`, `.oo-coupling-baseline.json`, `.oo-coupling-audit.jsonl`,
`.suppression-baseline.json`, `.suppression-audit.jsonl`) needs no manual
step: the first 0.9.0 run moves each one into `.punt-labs/oo-ratchet/`,
unchanged, and warns; commit the move.
OO and coupling baselines map repo-relative paths to metric dictionaries;
suppression baselines contain total, category, and per-file counts. Audits
are JSON Lines. Normal changes use the update targets, not `rebaseline`.
Never hand-edit a baseline to bypass a regression. Suppression checks rescan
source at the comparison base; the count snapshot supports updates and audit.

### CI wiring

Run on `pull_request` and `push` to `main`. Checkout must use
`fetch-depth: 0`; install Python 3.13+ and run `uv sync --frozen` first.
Use the package's merge-base comparison and post-merge tripwire steps:

```yaml
- name: Ratchets (PR, merge-base compare)
  if: github.event_name == 'pull_request'
  env:
    HEAD_REF: ${{ github.head_ref }}
    BASE_REF: ${{ github.base_ref }}
  run: |
    git fetch --no-tags origin "${BASE_REF}"
    BASE="$(git merge-base "origin/${BASE_REF}" HEAD)"
    OO_ARGS="--base-ref ${BASE} --require-base"
    case "${HEAD_REF}" in
      release/*|post-release/*) OO_ARGS="${OO_ARGS} --allow-no-improvement" ;;
    esac
    make check-oo OO_BASE="${OO_ARGS}"
    make check-coupling COUPLING_BASE="--base-ref ${BASE} --require-base"
    make check-suppressions SUPPRESSION_BASE="--base-ref ${BASE} --require-base"
- name: Ratchets (main, post-merge tripwire)
  if: github.event_name == 'push'
  run: |
    make check-oo OO_BASE="--base-ref HEAD~1 --require-base --allow-no-improvement --tripwire"
    make check-coupling COUPLING_BASE="--base-ref HEAD~1 --require-base --tripwire"
    make check-suppressions SUPPRESSION_BASE="--base-ref HEAD~1 --require-base --tripwire"
```

The OO/coupling gates bootstrap when both the merge base and `origin/main`
lack their baseline, even with `--require-base`; an unresolvable base fails.
Once main has baselines, a pre-adoption branch must rebase instead of
bootstrapping. `--tripwire` handles the one-time adoption merge on main.
Suppression comparisons already work on pre-adoption source via a live rescan.
See punt-kit's [workflow](https://github.com/punt-labs/punt-kit/blob/main/.github/workflows/ratchet.yml) for a complete
consumer configuration and the package README for gate-specific flags.

**Metrics and thresholds**:

| Metric | Target | What it catches |
|--------|--------|----------------|
| encapsulation_ratio | == 1.0 | Public attributes (missing _ prefix) |
| max_params | <= 5 | Parameter bloat: the longest signature, `self`/`cls` left out (should be an object) |
| max_complexity | <= 10 | God functions (worst single function) |
| complexity_excess | <= 5 | Sustained complexity (the sum, over a module's functions, of complexity above 5, for each 100 code lines; a module of 100 lines or fewer counts as 100) |
| module_size | <= 400 | God modules (code lines) |
| init_violations | == 0 | **init** used instead of **new** |
| public_attr_violations | == 0 | self.name without underscore |
| future_annotations | == 1 | Missing from **future** import annotations |

`oo show --json` also reports `method_ratio`, `class_to_func_ratio` and
`classes_per_module`. They describe a module's shape and have no target: a
target on them pays for wrapping functions in classes (PY-OO-7).

`max_params`, `max_complexity`, `complexity_excess` and `module_size` are
ceilings: a value at or under its target is neither a regression nor an
improvement. Never split a cohesive module to make a file smaller.

**Criterion**:

- Pass: the pinned package installs and all three ratchets run in `make check`
  and CI
- Fail: package missing, embedded tooling used instead, or a gate bypassed

## PL-OA-3: Apply the Refactoring Protocol for Legacy Code

**Statement**: When working on a file that violates OO standards, follow
the refactoring protocol in `python-refactoring-protocol.md`. Key principle:
one transformation per step, tests pass at each step, score improves at
each step. Never big-bang rewrite.

The refactoring protocol applies when:

- You are asked to improve OO quality of existing code
- You touch a file with low OO scores and have scope to improve it
- A code review flags OO violations in code you changed

The refactoring protocol does NOT apply when:

- You are writing new code (write it correctly from the start)
- The change is a one-line bug fix with no reasonable OO improvement nearby
