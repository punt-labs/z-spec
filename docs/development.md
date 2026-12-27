# Development

This document covers contributor-facing details: how to run the dev plugin
against the working tree, how a release swaps between dev and prod plugin
names, and how the plugin directory is laid out. Most of this only matters if
you are editing z-spec itself.

For quality-gate commands, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Dev/prod namespace isolation

The working tree is the dev plugin: `plugin/.claude-plugin/plugin.json` has `name: "z-spec-dev"` and
its MCP server runs the working tree via
`uv run --directory ${CLAUDE_PLUGIN_ROOT} z-spec mcp`. The marketplace release
is the prod plugin: `name: "z-spec"` with the MCP server invoking the installed
`z-spec` binary. The two names differ, so both load at once — you get
production commands and working-tree commands side by side.

| Source | Commands | MCP tools | What they run |
|--------|----------|-----------|---------------|
| Marketplace `z-spec` | `/z-spec:check`, `/z-spec:test`, ... | `mcp__plugin_z-spec_zspec__*` | Installed `z-spec` binary |
| Local `z-spec-dev` | `/z-spec-dev:check-dev`, `/z-spec-dev:test-dev`, ... | `mcp__plugin_z-spec-dev_zspec__*` | Working tree (`uv run`) |

The `-dev` command twins are generated, not hand-written. Every prod command
`plugin/commands/<c>.md` has a `plugin/commands/<c>-dev.md` twin identical
except its MCP tool references gain the `-dev` plugin suffix and its
`/z-spec:<cmd>` self-references become `/z-spec-dev:<cmd>-dev`. Regenerate
them after editing any prod command:

```bash
make gen-dev-commands     # rewrite the twins from prod sources
make check-dev-commands   # fail if any twin is missing or stale (part of `make check`)
```

### Local test

From the repo root, with the working tree in dev state:

```bash
uv sync                     # 1. install the working-tree z-spec into the project venv
claude --plugin-dir plugin  # 2. launch Claude Code loading z-spec-dev alongside z-spec
/z-spec-dev:check-dev examples/oracle-protocol.tex   # 3. run a dev command against the working tree
```

`plugin`, not `.`: the plugin root is the `plugin/` directory, so that is the
directory `CLAUDE_PLUGIN_ROOT` must name — the same one a marketplace install
checks out. The dev manifest's `uv run --directory ${CLAUDE_PLUGIN_ROOT}`
still finds this project because uv discovers a project by walking up from the
directory it is given, and `plugin/`'s parent is the repo root.

`/z-spec-dev:*` commands and their `mcp__plugin_z-spec-dev_zspec__*` tools
exercise the code in the working tree; the marketplace `/z-spec:*` commands
stay on the installed release. Nothing is published — the dev plugin is loaded
only for that session.

## Release flow

`release-plugin.sh` performs three swaps in one commit: the plugin name
(`z-spec-dev` → `z-spec`), the MCP server command (`uv run` working tree → the
installed `z-spec` binary, so marketplace users without a uv project can run
it), and it strips the `-dev` command twins. The marketplace hook requires the
`z-spec-hook` entry point from the installed wheel. `restore-dev-plugin.sh` restores
all three by checking out `plugin/.claude-plugin/plugin.json` and `plugin/commands/` from the parent
of the release-prep commit.

```bash
# 1. Prepare release (swaps name + MCP command to prod, removes -dev commands)
bash scripts/release-plugin.sh

# 2. Tag the release — the tag must point at the prod-named commit
git tag v0.1.0
git push origin v0.1.0

# 3. Restore dev state on main
bash scripts/restore-dev-plugin.sh
git push origin main
```

Both scripts abort if the working tree has uncommitted changes.

## Project structure

Everything the Claude Code plugin ships lives under `plugin/`, and nothing
else does. The marketplace installs that one directory with Claude Code's
`git-subdir` source, so an install never fetches `src/`, `tests/`, `docs/`, or
the spec corpus.

```text
plugin/                 # THE SHIPPED SURFACE — a marketplace install gets this
  .claude-plugin/
    plugin.json         # Plugin manifest (name: z-spec-dev in working tree)
  commands/
    check.md            # /z-spec:check (prod)
    check-dev.md        # /z-spec-dev:check-dev (dev)
    b-check.md          # /z-spec:b-check (prod, B-Method)
    b-check-dev.md      # /z-spec-dev:b-check-dev (dev, B-Method)
    ...                 # One prod + one dev variant per command
  hooks/
    hooks.json          # PostToolUse registration
    suppress-output.sh  # Renders each tool result as a panel
  reference/
    z-notation.md       # Z notation cheat sheet
    schema-patterns.md  # Common patterns and ProB tips
    probcli-guide.md    # probcli command reference
    b-notation.md       # B-Method notation reference
    b-machine-patterns.md  # B machine patterns and Z-to-B translation
  templates/
    preamble.tex        # LaTeX preamble for generated specs
  tutorials/intro/      # The lesson collection the Tutorial menu entry opens
scripts/                # Not shipped: release tooling
  release-plugin.sh     # Swap to prod name + MCP command, remove -dev commands
  restore-dev-plugin.sh # Restore dev state after tagging
tools/
  gen_dev_commands.py   # Generate/verify the plugin/commands/*-dev.md twins
```

The commands cite their reference documents as `reference/<name>.md` — paths
relative to the plugin root, which is why the reference library, the
templates, and the tutorials sit inside `plugin/` rather than beside it.
`examples/` does not: it is the spec corpus `make check` type-checks and
model-checks, not plugin content.

Two rules follow from this layout, and both are load-bearing:

- **The plugin surface must not reach outside itself at runtime.** A command
  or hook may name a path under the plugin root or under the *consumer's*
  repo; it may not name a file elsewhere in this repo, because that file is
  absent from an installed plugin. `${CLAUDE_PLUGIN_ROOT}` is `plugin/`.
- **A dev session loads `--plugin-dir plugin`, not `.`**, so `CLAUDE_PLUGIN_ROOT`
  is the same directory a real install checks out (see Local test, above).

## `ZSPEC_PLUGIN_ROOT`

`plugin/.claude-plugin/plugin.json` injects `ZSPEC_PLUGIN_ROOT` into the MCP
server's environment, set to `${CLAUDE_PLUGIN_ROOT}` — the plugin checkout
that ships the tutorials, reference docs, and templates. Two call sites read
it:

- `adapters/lux/tutorial.py`'s `ShippedTutorial.manifest` resolves the shipped
  `tutorials/intro/manifest.toml` through it, falling back to
  `plugin/tutorials/intro/manifest.toml` inside a dev checkout when the env
  var is unset (the installed server runs from site-packages, where the
  source tree holds no tutorials at all).
- `adapters/lux/project.py`'s `ProjectRoot` reads it only to decide whether a warning
  is warranted: its presence means the server's cwd is the pinned plugin
  checkout, so a `CLAUDE_PROJECT_DIR` resolution failure falling back to
  `Path.cwd()` would silently name z-spec's own repo as the user's project
  instead of raising.

This solves the manifest lookup for a Claude Code plugin install. A
**standalone wheel install** (`pip install punt-z-spec` / `uv tool install`
with no Claude Code plugin) has no `plugin.json` to set the env var and falls
back to `__file__`-relative resolution, which is not guaranteed wheel-safe if
package data ever moves — tracked as bead `z-spec-9v6`, needing
`importlib.resources` packaging. This is a minority install path, not the
primary Claude Code plugin journey.

## Module map

Each ring of the layer table in `pyproject.toml` is one folder. The package
root holds only the entry ring; `domain/`, `commands/` and `adapters/` hold the
other three. An import may point inward only: entry → commands → domain, with
adapters reached by entry and implementing the Protocols that commands declare.
Only `adapters/lux/` imports `punt_lux`.

**Entry (package root)** — process wiring for the CLI, MCP server and hook.

| Module | Responsibility |
|--------|---------------|
| `__main__.py` | Typer CLI — the verb surface |
| `server.py` | FastMCP server (key: `zspec`) — the tool surface; owns the lux session lifespan |
| `server_context.py` | `ServerContext` — the MCP server's one per-process state: project root, enablement gate, lux session |
| `command_set.py` | `CommandSet` — builds each fuzz-, probcli- or report-backed command with its real adapters |
| `enablement_wiring.py` | `RepoWiring` — builds `RepoEnablement` with its real files for a repository |
| `lux_menu.py` | `ZSpecMenuEntry`/`ZSpecMenuEntries` — the Tutorial and Browse menu entries, built for the project root |
| `_hook_entry.py` | `PostToolUseLog` — the `z-spec-hook` entry point; records PostToolUse formatting diagnostics |

**Domain (`domain/`)** — values and pure computation; no IO.

| Module | Responsibility |
|--------|---------------|
| `domain/{spec,fuzz,prob,partition,audit,enablement,reports,trace,tutorial}.py` | Domain types, each imported from the module that defines it; the package re-exports nothing. `prob` also holds the `ProbOptions` and `AnimateOptions` run settings, which render as probcli arguments |
| `domain/parser.py` | LaTeX Z specification parser → `SpecModel`; `SchemaBox` draws a schema's box |
| `domain/coverage.py` | probcli's operation census: which operations fired, and how often |
| `domain/markdown_fence.py` | Classifies a Markdown document's lines as top-level or inside a code fence |

**Application (`commands/`)** — one command per capability, written against Protocols.

| Module | Responsibility |
|--------|---------------|
| `commands/registry.py` | The canonical capability list (`CAPABILITIES`) and each capability's name on each surface |
| `commands/*.py` | One command per capability: `check`, `test`, `animate`, `model_check`, `report`, `doctor`, `partition`, `audit`, `show`, `browse`, `picker`, `enable`, `disable` |
| `commands/enablement.py` | `RepoEnablement` — the one definition of `enable`/`disable` both surfaces route through, per punt-kit `tool-enable-disable.md` §2.14 |
| `commands/guide_file.py`, `commands/import_line.py`, `commands/permission_rules.py` | The Protocols `RepoEnablement` writes through: the guide file, the `CLAUDE.md` import line, the settings rules |
| `commands/report_store.py` | `ReportStore[T]` — the port a command decodes, saves and loads one kind of report through; `adapters/tools/report.py`'s `ReportKind` values implement it |
| `commands/locators.py` | `FuzzLocator`, `ProbLocator` — the ports the check and ProB commands find their binary through, after the spec is checked; the `Fuzz` and `Probcli` classes implement them with their `locate()` classmethods |
| `commands/prob_tool.py` | `ProbTool` — the port the test, animate and model-check commands run probcli through; `adapters/tools/prob.py`'s `Probcli` implements it |
| `commands/enablement_check.py` | `EnablementCheck` — the port the tool guard, the lux session and its subscription ask whether z-spec is on; `EnablementGate` implements it |
| `commands/repo_locator.py` | `RepoLocator` — the port the enable and disable commands and the gate find a repository through; the `RepoWiring` class implements it |
| `commands/gate.py` | `EnablementGate` — decides from the repo's `enabled` marker whether the MCP surface answers |
| `commands/tool_guard.py` | `ToolGuard` — wraps each MCP tool so every call asks the gate and declines, naming the enable command, where it is shut |
| `commands/result.py` | `CommandResult` — the envelope every command returns |

**Adapters (`adapters/`)** — every module that does file, process or lux IO.

| Module | Responsibility |
|--------|---------------|
| `adapters/tools/fuzz.py` | `Fuzz` — the `fuzz` type-checker bound to one binary; `Fuzz.locate()` finds it or returns None |
| `adapters/tools/prob.py` | `Probcli` — the `probcli` model checker bound to one binary (init, animate, model check, full suite); `Probcli.locate()` finds it or returns None |
| `adapters/tools/prob_output.py` | probcli output parsing shared across commands |
| `adapters/tools/spec_file.py` | Reads a `.tex` spec from disk and parses it |
| `adapters/tools/report.py` | Report I/O — `<stem>.<type>.json` beside the `.tex` |
| `adapters/tools/manifest.py` | Tutorial collection manifests (`manifest.toml`) |
| `adapters/host/atomic_file.py` | Locked, atomic, byte-preserving writes to a shared host file |
| `adapters/host/claude_md.py` | `ClaudeMdImport` — adds and prunes the `@`-import line in a repository's `CLAUDE.md` |
| `adapters/host/claude_settings.py` | `SettingsRules` — adds and prunes z-spec's permission rules in `.claude/settings.json` |
| `adapters/telemetry/logging_config.py` | `DiagnosticLog.configure` — the one place entry points configure diagnostics, through `punt-observe` |
| `adapters/telemetry/usage.py` | `Usage` — the typed usage-event schemas and the per-call recorder both surfaces share |
| `adapters/lux/display.py` | `LuxDisplay` — the one module that publishes scenes to the lux Hub |
| `adapters/lux/applet.py` | Builds a single spec's tabbed lux scene: Spec, Fuzz, ProB and Counter-Example tabs |
| `adapters/lux/authored_tabs.py` | `AuthoredReportTabs` — the Partition and Audit tabs of that scene |
| `adapters/lux/browser.py` | Builds a tutorial collection's tabbed scene |
| `adapters/lux/picker_scene.py` | The spec-picker scene the Browse menu entry raises |
| `adapters/lux/session.py` | `ZSpecLuxSession` — the per-process menu session the lifespan owns; its private `_ReceiveLeg` owns the listener task from start to drain |
| `adapters/lux/identity.py` | Per-session app identity: the name feeds the connection hash, the menu label comes from the repo |
| `adapters/lux/clients.py` | REST and hub-listener clients built from one identity |
| `adapters/lux/menu_entry.py` | `MenuEntry` — the Protocol the session, subscription and click runner read a menu entry through |
| `adapters/lux/tutorial.py` | `ShippedTutorial` — where the shipped tutorial manifest is, honouring `ZSPEC_PLUGIN_ROOT` |
| `adapters/lux/menu.py`, `adapters/lux/subscription.py`, `adapters/lux/command_ports.py`, `adapters/lux/ports.py` | Menu registration, the receive leg, and its ports: `ListenerSource` and `RestSource` (`ZSpecLuxClients` is both) |
| `adapters/lux/outage.py` | `ZSpecLegOutage` — logs one receive-leg outage once, not on every retry: a warning when it opens, debug while it lasts, one line when it recovers or ends |
| `adapters/lux/click.py` | Click-to-command dispatch shared by both menu entries |
| `adapters/lux/project.py` | `ProjectRoot` — the user's open project for a plugin-launched server |

This table is refreshed by hand; when it drifts from `commands/registry.py`'s
`CAPABILITIES` tuple or the `src/punt_zspec/` tree, the registry and the tree
are authoritative.

## Diagnostics and usage telemetry

The CLI, MCP server and hook adopt the shared `punt-observe` package, pinned to a PyPI
release in `pyproject.toml`. Library modules only declare
`logger = logging.getLogger(__name__)`; nothing under `src/` configures
logging except `adapters/telemetry/logging_config.py`, and
`tests/subprocess/test_observability.py` bans `basicConfig` and stdlib rotating
handlers there.

| Process | Entry point | Role | Diagnostic sink | Usage capture |
|---------|-------------|------|-----------------|---------------|
| `z-spec <verb>` | `__main__.main` callback | `cli` | `~/.punt-labs/z-spec/logs/z-spec.log`; WARNING+ also to stderr | `z-spec.cli.<capability>` events, flushed when the verb exits |
| `z-spec mcp` | `__main__.main` callback, then `server.lifespan` | `mcp` | same file; WARNING+ to stderr, never stdout | `z-spec.mcp.<capability>` events for the server's lifetime |
| PostToolUse | `plugin/hooks/suppress-output.sh` delegates diagnostics to `z-spec-hook` | `hook` | same file; never stdout | None |

The hook records its own formatting outcome (`formatted`, `fallback` or
`failed`), never the tool response or a second copy of its verdict. If the
diagnostic process cannot run or write the log, the formatter warns on stderr
and still returns the formatted response.
z-spec spawns no daemon or detached worker; `fuzz` and `probcli` are child
processes whose output z-spec parses.

Each usage event carries only closed enums and a duration: `outcome`
(`ok`/`failed`/`error`), `failure` (a `CommandFailure` value) and
`duration_ms`. A new attribute or capability changes the schema in
`adapters/telemetry/usage.py`; a changed meaning bumps `SCHEMA_VERSION`. The store, retention and
exporter belong to `punt-observe`; switching to OTLP export is
`TelemetryConfig` configuration, not new instrumentation.

## The OO ratchet: a good deed, not a rebaseline

`../punt-kit/standards/python.md` states the OO/coupling/suppression ratchet's
staging discipline: `make check-oo` passes only if no metric regressed on a
touched file and, when a touched file misses a target, at least one metric
improved, and `.punt-labs/oo-ratchet/oo-baseline.json` is never hand-edited; a structural refactor uses `oo-ratchet oo rebaseline --file FILE --reason TEXT`. This
section adds the operational nuance the standard states tersely and this repo
has needed spelled out in practice.

**"No metric improved" means do a good deed, not a rebaseline.** `check-oo`
asks for an improvement only when a touched file misses one of the eight
targets; a change whose touched files all meet them passes without one. When
it does report that nothing improved, the correct response is a **genuine
improvement**: move a decision out of a branch-heavy function, give a long
signature a value object, or delete code nothing uses, in a touched file or
in nearby debt. `oo-ratchet goal show src/punt_zspec/` lists the nearest
candidates, largest first. **Never** reach for a blanket `oo rebaseline` to
escape the gate — a scoped `oo rebaseline --file` for a structural refactor is
not a substitute for the paydown; even a large feature commit must leave at
least one metric genuinely better when a touched file misses a target.

**Scoped rebaseline, not blanket rebaseline.** When a rebaseline is
genuinely warranted (a structural refactor that must grow some metric to
carry real feature substance), scope it to the files that must grow:
`oo-ratchet oo rebaseline --file FILE --reason TEXT`, once for each file, with
a reason that says why the growth is unavoidable. The reason goes into the
audit file; the baseline is never edited by hand. A rebaseline without
`--file` that records the growth of a code change and retires no debt is a
blanket rebaseline, and it is the exact negotiation this section forbids.
When in doubt, ask before rebaselining.

**An upgrade of the ratchet is the one full reset.** A new `punt-oo-ratchet`
release can score the same source differently: a metric added, removed or
counted another way. The baselines then no longer describe the code, and the
gate reports unchanged files as regressed. The upgrade commit pins the new
version and runs `oo-ratchet oo rebaseline --reason TEXT` and
`oo-ratchet coupling rebaseline --reason TEXT` over the whole package, with
the version in the reason. That commit changes no source file under `src/`,
so there is no code change for the reset to excuse. A reset in a commit that
also changes source is a blanket rebaseline.

**Never game the metric.** Do not "improve" a size or complexity score by
stripping comments, docstrings, or blank lines — that satisfies the number
while making the code harder to read, which is the opposite of what the
ratchet exists to protect.
