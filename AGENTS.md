# z-spec

Formal Z specification toolkit: a `fuzz`/`probcli` wrapper, an MCP server
(`zspec`), a CLI (`z-spec`), and a Claude Code plugin whose skill prompts
guide spec creation, type-checking, and animation. Deterministic work —
parsing, binary wrappers, report I/O, lux rendering — lives in the Python
package; skills call its MCP tools instead of raw bash.

Part of [Punt Labs](https://github.com/punt-labs). Must be checked out
inside the `punt-labs/` workspace meta-repo so org-wide configuration
(git identity, API keys) loads from `../CLAUDE.md` and `../.envrc`.

- **Package**: `punt-z-spec` (PyPI)
- **CLI**: `z-spec`
- **MCP server**: `zspec` (stdio; `z-spec mcp`)
- **Python**: 3.13+, managed with `uv`

## Architecture

One engine, two thin client surfaces (CLI + MCP). Both build their commands
from `command_set.py`'s `CommandSet`. `commands/registry.py` names each
capability's CLI verb and MCP tool, and `tests/unit/commands/test_parity.py`
asserts every capability is registered on both surfaces, with no orphan on
either; it compares names, not the command each name runs. A command validates inputs, invokes the binary or
store, and returns a `CommandResult`; it never prints and never knows which
surface called it. `display.py` is the only module that publishes scenes to
the lux Hub.

## Build and test commands

```bash
make check      # full quality gate: lint, type, test, check-oo,
                 #   check-coupling, check-suppressions, check-dev-commands,
                 #   design-gate
make lint       # markdownlint + ruff check + ruff format --check + shellcheck
make type       # mypy + pyright + fuzz on every examples/*.tex spec
make test       # pytest + probcli model-check on every examples/*.tex spec
make uat        # build wheel, install CLI, then run the acceptance flight
                 #   by hand — RECONNECT the MCP server after; a reinstall
                 #   does not restart a running stdio server
make check-oo   # OO ratchet: must improve over baseline, never regress
```

`make check` passing means the code compiles, types hold, unit tests pass,
and every spec type-checks and model-checks. It is necessary, never
sufficient — it says nothing about what a person sees running the CLI,
calling the MCP tool, or clicking the lux menu entry. The verification of
record for every user-facing surface is the feature running in the
installed artifact, exercised by hand against a written-in-advance
expectation, before the PR opens.

PR review follows punt-kit/standards/pr-review.md: local review (Qodo's `start-pre-pr-review` on the Qodo MCP server, never the `qodo` CLI, + silent-failure-hunter + code-reviewer) before the PR, then Qodo and Bugbot once at open, at most two rounds, Copilot only on request.

## Where to look for more

- [`docs/WORKFLOW.md`](docs/WORKFLOW.md) — the three-loop development
  process (backlog → PR → mission), with pseudocode and entry/exit Z
  schema at each level. Read before any code change. PR sizing/boundary
  rules are stated there as `EnterPR`/`ExitPR` (rollback coherence,
  throughput band); see also
  [`../punt-kit/standards/pr-review.md`](../punt-kit/standards/pr-review.md)
  § PR Boundaries for the org-wide statement of the same rule (split by
  rollback granularity, not size or "separate concern").
- [`TESTING.md`](TESTING.md) — the five-tier testing pyramid; tier 5
  (acceptance/UAT) gates the PR and cannot be automated.
- [`docs/testing/manual-tests.md`](docs/testing/manual-tests.md) — the
  acceptance flight run by `make uat`.
- [`docs/development.md`](docs/development.md) — dev/prod plugin
  namespace isolation, release flow, the `plugin/` project structure and
  its two load-bearing boundary rules (`${CLAUDE_PLUGIN_ROOT}` scoping),
  the `ZSPEC_PLUGIN_ROOT` env var and its standalone-wheel-install
  caveat (bead `z-spec-9v6`), and the module-by-module responsibility map
  for `src/punt_zspec/`.
- [`../punt-kit/standards/architecture.md`](../punt-kit/standards/architecture.md)
  — the org's canonical engine-and-clients projection model.
- [`../punt-kit/standards/oo.md`](../punt-kit/standards/oo.md) — the
  language-agnostic object-oriented stance.
- [`../punt-kit/standards/python.md`](../punt-kit/standards/python.md) —
  the Python standard, including the OO/coupling/suppression ratchet
  suite this repo runs. [`docs/development.md`](docs/development.md)
  § "The OO ratchet: a good deed, not a rebaseline" adds the operational
  nuance the standard states tersely — the good-deed-not-rebaseline rule,
  and the scoped-vs-blanket-rebaseline distinction with per-entry
  justification comments.
- [`../punt-kit/standards/workflow.md`](../punt-kit/standards/workflow.md)
  § "Documentation in the diff" — CHANGELOG entries land in the PR diff,
  under `## [Unreleased]`, Keep a Changelog format.
- [`../punt-kit/standards/readme.md`](../punt-kit/standards/readme.md) —
  when and how to update `README.md`; this repo's own README is cited
  there as a reference implementation.
- `prfaq.tex` — update when a change shifts product direction or
  validates/invalidates a risk assumption. Not covered by any punt-kit
  standard; the org-wide statement of this rule lives one directory up,
  in the workspace meta-repo's own `CLAUDE.md` § Documentation Discipline
  → PR/FAQ, loaded via Claude Code's ancestor-directory walk when this
  repo is checked out inside `punt-labs/` (see
  `../punt-kit/standards/context-mgmt.md` § 7 on global config, and the
  checkout requirement stated above).
- `README.md` — user-facing surface. `CHANGELOG.md` — release history.
  `examples/*.tex` — the spec corpus gated by `make check`.
- Z notation conventions (ProB-compatible) — in
  `.claude/rules/z-conventions.md`, a hand-authored `paths:`-scoped rule Claude
  Code loads only when you touch a `.tex` spec or anything under `examples/`.

## Code quality

Three ratchets — OO, coupling, suppression — run from the pinned PyPI dev
package `punt-oo-ratchet==0.11.1`. `make check-oo` passes only if no metric regressed
on touched files and at least one improved. Never edit `.punt-labs/oo-ratchet/oo-baseline.json` by
hand; a structural refactor uses `oo-ratchet oo rebaseline --file FILE --reason TEXT`; never suppress the
ratchet. Org standards (see `../punt-kit/standards/python.md` above) override
review-tool suggestions (Qodo, Bugbot, Copilot) when the two disagree.

`make design-gate` compares against `origin/main` (`DESIGN_BASE` overrides it)
and is part of `make check`. A missing or unresolvable base ref fails closed;
when HEAD is the base in a clean tree (as on main itself), the comparison is
neutral and passes. PR CI publishes its JSON report or input error and fails on
would-fail verdicts or tool/input errors. Neutral, good-deed, and good-deed
trades pass.

No migration, backwards-compat, or shim code — ever; when a feature
supersedes an old behavior, delete the old path in the same change.

## Issue tracking

Read `.punt-labs/punt/CLAUDE.md` before planning or writing to the issue tracker. Linear is the tracker of record.
Escalate to punt-kit's tracker if an issue spans repos or needs a standards
change.

@.punt-labs/punt/CLAUDE.md

# Python standards

z-spec follows Punt Labs' org-wide Python standard in full. The canonical
rules live in `punt-kit/lang-rules/python/` and are deployed into this repo's
own `.claude/rules/python-*.md` — 24 scoped files, one per concern (style,
typing, OO ratchet, coupling, suppression policy, and more), each loading
automatically when Claude Code touches a `.py` file via its own `paths:`
frontmatter. They are repo-local, so a standalone clone carries them; do not
re-derive Python style from memory or another project's conventions.

# Z conventions (ProB-compatible) — do not "modernize"

- `\quad~` for continuation lines inside `\begin{zed}`; fuzz has no `\t1`.
- `ZBOOL ::= ztrue | zfalse`, not a native Bool.
- Two-letter lowercase free-type prefixes to avoid B keyword conflicts.
- Flat schemas; bounded integers so ProB can animate.

These Z conventions are in `.claude/rules/z-conventions.md`, scoped by its
`paths:` frontmatter to `.tex` specs and `examples/**`.
