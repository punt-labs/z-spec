# Ethos

How an agent drives ethos — not how to develop ethos itself. Ethos binds a
name, voice, email, GitHub handle, writing style, personality, and talents
into one identity that other tools read.

New in this repo, or `ethos doctor` reports missing state? Setup guide is
deposited alongside this file at `.punt-labs/ethos/ETHOS-SETUP.md` on
`ethos enable --scope project`. Pre-enable, fetch from
<https://github.com/punt-labs/ethos/blob/main/docs/ETHOS-SETUP.md>.
Either way it's a one-time task and is deliberately not `@`-imported here.

## Who am I

- `ethos whoami` — resolve your identity from the session, git config, or OS
  user.
- `ethos session iam <persona>` — declare a persona for the current session.

Session hooks inject your persona into context at start and after
compaction. After a team change, run `ethos enable --agents-only` to regenerate
`.claude/agents/<handle>.md`, then restart Claude Code to load the definitions.

## Use the MCP tools first

The ethos plugin runs an MCP server named `self`. In Claude Code its tools
are named `mcp__plugin_ethos_self__<tool>` (`mcp__plugin_ethos-dev_self__<tool>`
under the development plugin), and Claude Code loads them on demand: search
for `ethos` to load the one you need. Prefer them to the
command line. The command line is the fallback for a harness without the
plugin, and both write the same records.

| Need | MCP tool and method | Command-line fallback |
|------|---------------------|-----------------------|
| Start multi-stage work | `pipeline` list, show, start | `ethos pipeline list\|pick\|show\|start` |
| One delegated task | `mission` dispatch | `ethos mission dispatch` |
| Run a mission | `mission` show, list, result, reflect, advance, close, log | `ethos mission <verb>` |
| See what others hold | `mission` list, then show for write sets | `ethos mission list`, `show` |
| Who is working, in which role | `identity`, `session`, `team`, `role` | `ethos whoami`, `ethos session` |
| Architecture decisions | `adr` | `ethos adr` |
| Health | `doctor`, `status` | `ethos doctor` |

## Issue tracker

The `tracker` line in `.punt-labs/ethos.yaml` is free text saying where this
repo tracks work. Ethos stores it and never interprets it. Read it before you
pick up or record work. When it is absent, work out the tracker from the repo
(its instructions, an issue-tracker MCP server, a `.beads` directory, the git
remote) and record it as one double-quoted line:
`tracker: "<system, project or label>"`. Keep the quotes: without them a
colon breaks the file and a `#` cuts the line short. The file is tracked:
commit the line with your change, so every checkout gets it.
Then use that tracker's own tools.

## Start work from a pipeline

A pipeline is a template of stages. Starting it makes one mission per
stage; every mission carries the run's id in `pipeline` and its
`depends_on` from the stage it takes input from. Pick the template by the
situation you are in, not by the size of the change. This table lists the
built-in templates and those of this repository and its active bundle that
state their situation (their `when` line); a repository template replaces the
built-in one of the same name. Run the `pipeline` tool's list for any others
installed on this machine. In a linked worktree the table is built from the
main checkout's templates. A plain
`ethos enable` keeps the table as it is; `ethos enable --refresh`, with the
scope this checkout was enabled with, rebuilds it.

<!-- pipeline-table:begin -->
| Situation | Pipeline |
|-----------|----------|
| A story split into several tasks, all of them merged | `accept` |
| What to change is known: a ready task, or a bug whose cause is known | `build` |
| A new product or feature idea that nobody has decided to pursue | `conceive` |
| How it should work inside is undecided: architecture, a protocol or a state machine | `design` |
| A bug whose cause is unknown | `diagnose` |
| Documentation of what already exists; no behaviour changes and nothing is being decided | `document` |
| The whole backlog is stale or unranked, at any time | `groom` |
| One iteration is ending and the next must be chosen | `iterate` |
| How it should look or behave is undecided, and a person must see it to rule | `prototype` |
| Merged work is ready to publish as a version | `release` |
| One issue is wanted but lacks acceptance criteria or an estimate, and no open question blocks writing them | `shape` |
| One factual question blocks an estimate or a decision, and evidence can answer it | `spike` |
| A typo or a one-line fix | none: commit it without a pipeline |
<!-- pipeline-table:end -->

If no row fits, or the table holds only the typo row, run the `pipeline`
tool's list and compare the `when` lines. One-step work is a single `mission`
dispatch.

Every worker writes its failing test first; a `test` stage after
`implement` adds coverage beyond that.

To start a run:

1. Start with `dry_run` and read the contracts. The dry run also
   reports write-set overlaps with open missions; a real start creates
   no mission at all if any stage would overlap.
2. Set what the template cannot know: a worker and evaluator per stage
   (`stage_workers`, `stage_evaluators`), the shared `context` (files to read
   first, rules), the `ticket`, and the time box (`budget_minutes`).
3. Spawn a stage's worker when every stage it depends on has passed (closed
   with a pass, or was replaced by a mission that did) and that work is
   merged into the unit's branch. Start
   does not bind a spawn to a mission (`mission` dispatch does), so run
   `ethos mission claim <stage-mission-id>` just before each stage's spawn;
   the next agent spawn is then recorded under that mission.
   `ethos mission release` clears the binding.

The seeded templates are straight chains, so a run's stages go one after
another; parallel work comes from running several units at once. Two runs
whose `document` stages both claim `CHANGELOG.md` overlap, and the second is
refused: give each run's document stage its own files, or run them in turn.

To change one stage's contract before its worker starts, abandon that
stage's mission and dispatch a replacement with the run's `pipeline` id,
the same `depends_on`, and `replaces` set to the abandoned mission. Without
`replaces` the later stages stay blocked. Dispatch a mission outside a
pipeline only for one-step work.

## Delegation (missions)

- `mission` dispatch (MCP), or
  `ethos mission dispatch --worker <h> --evaluator <h> --write-set <paths> --criteria <text>`
  — write one mission contract. Dispatch writes the contract; a separate
  agent spawn does the work.
- `ethos mission show|log|results <id>` — inspect a mission.
- `ethos mission close <id>` — close a passing mission (requires a
  submitted result for the current round).
- `ethos mission abandon <id> --reason <text>` — retire a mission that
  was created but never had a worker spawned against it. Refuses if any
  *blocking* delegation or any result exists — use `close` for those.
  A delegation refused before its worker ran (`verdict: aborted`) never
  blocks, automatically. A delegation proven to be a dispatch-sidecar
  misattribution (DES-076) can be named via repeatable
  `--disclaim <delegation-id>` to unblock just that one. Neither is a
  bypass of `close`'s result gate, which has no override; see
  `docs/mission-abandon.md`.
- `pipeline` (MCP), or `ethos pipeline list`, `pick`, `show <name>`, `start <name>`
  — start multi-stage work from a template; see above.

Commit one logical step at a time. The write set is a contract term: Ethos
blocks `Write` and `Edit` outside it only for verifier spawns (DES-069), and
the evaluator checks the diff against it for workers.

## Audit

- `ethos audit show --delegation <id>` — reconstruct a delegation's trail.
- `ethos audit seal` runs at pre-commit when ethos is enabled with
  `--scope project`, which chains the git hooks; the default personal scope
  chains none. Archives are local by default; chunks are not committed
  automatically.
- A corrupt chunk is salvaged by ethos itself on its next run; no command is
  needed.

## Storage and sharing (DES-079)

The [storage contract](https://github.com/punt-labs/ethos/blob/main/docs/storage-layout.md)
supersedes older tracked-by-default and checkout-local audit guidance.

Four classes: source/configuration and blame records are intended for Git;
trace is retained locally with explicit sharing; runtime state is never
published. Regenerated agents are expected source changes when inputs or the
binary change. Edit their sources, not generated output. Redaction is only a
backstop: contracts and commands must not contain credentials.

- Resolve canonical store root **S** through Git's common directory,
  separately from invoking checkout **C**. Shared source/blame records live
  in `S/.punt-labs/ethos/`; all new repository live logs, retained archives,
  overlays, locks, receipts, scratch and temporaries belong under
  `S/.punt-labs/local/ethos/`. No record-tree ignore workaround.
- C owns generated agents, guide/marker/import deposits and publication into
  its actual index. Removing a linked C distinct from S must retain even
  unsealed tails without SessionEnd; deleting S or its local data is not covered.
- `record: blame` is the default; sealing neither queries nor changes the
  index. `record: full` retains the same local trace and adds eligible copies,
  including sealed session audits. Consent is per immutable entry. Mode
  switches do not promote old private history or remove published history;
  pending eligible copies remain retryable. Invalid config fails visibly,
  validated once per request, including each MCP call.
- Full Reflection submission remains mandatory. Bounded inline v1
  `round_decisions` in the shared contract govern advancement; full prose
  stays local. Durable local intent and required event precede decision
  installation. A prepared event alone grants no permission. Reads must
  distinguish submitted/detail unavailable here from never submitted, a
  mission with incomplete round history, or unreadable authority. Ordinary required-event rollback remains.
  Local detail uses per-round envelopes at
  `S/.punt-labs/local/ethos/trace/missions/<id>/reflection-<round>.yaml`;
  pending receipts use `missions/<id>/reflection-intents/<round>.yaml` under
  the same local root. Each has `version`, `kind`, `mission`, `decision`,
  `reflection`, `event`, `event_session` and `publish`. Join the complete
  decision against shared authority; a receipt alone does not mean accepted.
  Published/exported `reflections.yaml` is an aggregate, not this local format.
- Repository overlays move to
  `S/.punt-labs/local/ethos/identities/<handle>.ext/<namespace>.local.yaml`;
  ordinary writes remain base-only. Overlays are not a vault and may reach
  model context. Global overlay layout is unchanged.
  An old repository sibling is moved into the local destination by ethos
  itself, keeping every key. When both exist, keys only the old copy holds
  are copied into the new one, the new value wins every shared key, and the
  old copy is deleted. If the two together exceed the namespace key limit,
  both stay and the namespace cannot be read until keys are removed from one.
  Never serialize the merged identity into the base or print credentials.
- Worker files, including `MISSION_ARTIFACTS_DIR`, target local scratch, not
  the tracked delegation directory. Ethos does not automatically move, export
  or redact agent-owned files.
- `mission publish <id>...` snapshots complete selected blame records
  into C and its actual index. `provenance message <ref>` supplies the
  generated body for the head-pinned GitHub squash route; fetch and
  `provenance verify <mergeSHA>` afterward. Local hooks do not run remotely.
  See the [merge procedure](https://github.com/punt-labs/ethos/blob/main/docs/example/07-pr-and-merge.md).
- Plain `mission export` remains contract + final result, without staging.
  `mission export <id> --full` explicitly shares that mission's
  retained prompts, reflections and event chunks, including a locally sealed
  unsealed tail, regardless of original mode. Missing expected history is
  incomplete. It excludes session audits, scratch, overlays, artifacts and
  transcripts. Use ordinary `git add`, never force-add.
- Readers union local and published evidence in either mode, collapse equal
  copies and report conflicting payloads before watermark filtering. Direct
  filesystem consumers need this contract too; Quarry and Desk are not updated
  automatically.
- All repository staging stays local; `EXDEV` refuses
  with the old target intact, never an adjacent-temp/copy-over fallback.

### Automatic storage upgrade

Ethos upgrades its own storage. Storage operations first check a stamp
(`S/.punt-labs/local/ethos/layout.yaml` and
`~/.punt-labs/ethos/layout.yaml`); when a stamp is missing, ethos converts
older layouts into the shared local zone and appends what it did to
`~/.punt-labs/ethos/logs/ethos.log`. The only output is one line, and only
when something changed:

`ethos: upgraded storage (N items; see ~/.punt-labs/ethos/logs/ethos.log)`

Hooks and ordinary MCP requests skip this work when the checkout is off.

No command is needed; `ethos doctor` finishes a large conversion in one run.
A busy lock defers the upgrade to the
next run. Losses are logged, never fatal.

Shared identities, contracts, results, corrections, provenance and ADRs,
private credentials, configuration, global data and agent-owned files are never
moved or deleted. Ethos makes no commit. It stages one thing: it removes
tracked machine-local files (the local zone, obsolete trace) from the index and
leaves them on disk. Review tracked
changes and commit normally. Reconnect long-lived MCP servers after installing
a new binary so they run it.

## Session

- `ethos session` — the current roster. Stale sessions are cleared
  automatically.

## Review agents

`ethos seed` deploys three review-checklist agents to `.claude/agents/`:
`code-reviewer` (general code-quality and CLAUDE.md-compliance),
`silent-failure-hunter` (error handling, swallowed exceptions, fallback
logic), and `invariant-completeness-reviewer` (verifies a claimed invariant,
exhaustiveness property, or regression-guarding test actually holds, rather
than trusting the prose that asserts it). These are checklist agents, not
mission-dispatchable specialists: invoke them directly as local review
passes, never via `ethos mission dispatch --worker <handle>`.

Local review sequence, after `make check` passes:

1. Run `code-reviewer` on the diff.
2. Run `silent-failure-hunter` on the diff.
3. Run `invariant-completeness-reviewer` on the diff.
4. Fix all valid findings; re-run until all three return zero findings.

## Gotchas

- Reinstalling ethos does not restart a running MCP server. An `ethos
  serve` started before the install keeps answering from the old binary
  — reconnect the ethos server afterwards, or the new code stays inert.
  Installing mid-session is itself safe: every supported install path
  unlinks or renames over the old file rather than writing into it, so a
  running process keeps its own image and never hits `ETXTBSY`.
- Agent types are discovered at SessionStart; restart after adding one.
- `ethos doctor` checks seal and trailer hook presence only when ethos
  is enabled here, but its hook currency checks run unconditionally, on
  dormant repos too.
