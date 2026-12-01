# Bash-only source edits at the first source-edit checkpoint

Written before any hook or test edit, after the extraction charter was recorded
in per-host scratch. Builds on `specs/bash-write-checkpoint/plan.md`, which
added the shell lane for the shared-skill surface only.

## Problem and evidence

The first source-edit checkpoint (`hooks/skill-loading.py`, reached through
`owner-dispatch-guard.sh` on `PreToolUse`) denies the first source edit in a
context once, as a replan opportunity to load the owning skill. Edit tools
reach it for any source-extension path. A `Bash` command reaches it only when
it writes into a ccl-skills checkout's `skills/`, `hooks/` or `scripts/`.

The 100 saved runs of the previous round's paired eval (four client tasks,
`claude-opus-5-5`, both arms):

| Observation | Runs |
| --- | --- |
| loaded a skill (95 at the first step) | 97 |
| loaded no skill | 3 |
| edited only through `Bash` | 60 |
| edited only through `Bash` and loaded no skill | 3 |

All three no-load runs failed one quality check; none of the 97 loaded runs
did. All three edited only through `Bash`, so no checkpoint fired.

Two parser facts from replaying every recorded `Bash` command (1,047) through
the current `bash_write_targets`:

- The dominant missed write is a Python heredoc that binds the path first:
  `p='src/pages/OrderList.tsx'` then `open(p,'w').write(s)`. 13 commands use
  it, including the first write of two of the three no-load runs. Today only
  a literal path inside the call counts.
- 157 of the source-extension targets found are scratch writes outside the
  project (`/tmp/tmp.X/tsconfig.json`, a copied component under `/tmp/tc`),
  made for type-checking. They must not fire. A `cd $D` whose directory comes
  from a variable currently keeps the old directory, so a later relative
  scratch write would resolve into the project.

## Change

1. **General shell lane** (`hooks/skill-loading.py`). A `Bash` command whose
   write targets include a source-extension file inside the current project
   reaches the same `implementation` lane and the same single attempt as the
   edit tools, when the current context has loaded no ccl-skills skill.
   - Project: the nearest ancestor of the payload `cwd` that holds `.git`
     (directory or file); with none, the `cwd` itself. The lane is off when
     that root is the filesystem root.
   - In project: the target's absolute path is under the project root.
     Scratch directories outside it never count, so temp-dir writes cannot
     fire.
   - Loaded: any completed skill load in the current context whose name is a
     ccl-skills skill (`ccl-skills:<name>` or a bare `<name>` that exists under
     this plugin's `skills/`). The evidence says the failure is "nothing
     loaded"; runs with a loaded owner passed every check, and 57 of them
     edited only through `Bash`. Denying them would add one retry per run
     for no observed gain.
   - The reason text is the existing implementation-lane text ("this shell
     command writes a file and did not execute ... load the owning
     implementation skill"), plus the candidate stack owners from the target
     extensions (`hazard_cards.candidate_owners`), as for edit tools. No
     hazard cards for shell (unchanged).
   - The shared-surface branch is unchanged: a shared-surface target still
     fires when `skill-extraction-workflow` is not loaded, whatever else is
     loaded.
2. **Bound-path interpreter writes** (`hooks/host-input.py`). In inline
   interpreter code (`-c`/`-e` or a heredoc body), a write call whose path
   argument is a bare identifier resolves to each literal that identifier is
   assigned in live code (`p = '...'`, `const p = "..."`, `p = Path('...')`).
   Covered calls: `open(NAME, 'w'|'a'|'x'|'+')`, `Path(NAME).write_text /
   write_bytes`, `NAME.write_text / write_bytes` when `NAME = Path('...')`,
   `writeFile*/appendFile*(NAME`. An identifier with no literal assignment
   yields nothing.
3. **Unknown directory after an unresolvable `cd`** (`hooks/host-input.py`).
   `cd $D`, `cd "$(mktemp -d)"`, `cd -` and other non-literal forms make the
   directory unknown; later relative targets yield nothing until a `cd` to an
   absolute literal. `cd` with no operand goes to `$HOME`. This also makes
   the shared-surface lane quieter, never louder.

## Hosts

| Host | Shell tool reaches `skill-loading.py` as | Covered |
| --- | --- | --- |
| Claude Code | `Bash` via `hooks/hooks.json` `owner-dispatch-guard.sh` matcher | yes |
| Codex | `Bash`, `tool_input.command` (Codex hooks docs, tool coverage table: "Match as `Bash`") via the same `hooks/hooks.json` | yes; unit-tested on payload shape, not live |
| OpenCode | plugin maps `bash` to `Bash` and calls `owner-dispatch-guard.sh` | yes; unit-tested on payload shape, not live |
| Antigravity | bridge maps `run_command` to `Bash` and dispatches `owner-dispatch-guard.sh` | yes; unit-tested on payload shape, not live |

All four share the parser and the loaded-skill summary. A host whose
transcript the summary cannot read already degrades to "checkpoint
unavailable" with no deny; that is unchanged.

## Decision table

| Command (no ccl-skills skill loaded unless stated) | Decision |
| --- | --- |
| writes `src/x.tsx` in the project (`sed -i`, `>`, `tee`, `cp`, heredoc `open(p,'w')`) | deny once; reason names candidate owners |
| same, a ccl-skills skill already loaded | no checkpoint; attempt kept |
| same, attempt already spent in this context (edit tool or shell) | no checkpoint |
| reads only (`cat`, `grep`, `sed -n`, `git diff`, `ls`, `npx tsc --noEmit`) | no checkpoint |
| writes `/tmp/x/a.ts`, or `D=$(mktemp -d); cd $D; cat > a.ts` | no checkpoint |
| writes a non-source file in the project (`out.log`, `package.json`, `README.md`) | no checkpoint |
| interpreter reads `src/x.tsx` and writes only `/tmp/y.ts` | no checkpoint |
| session `cwd` is `/` with no `.git` above | no checkpoint |
| shared-surface target, extraction owner not loaded, other ccl skill loaded | deny once (existing behavior) |

## Risk and security

Risk tags: `shared-gate`. The change makes an existing deny-once replan
checkpoint reachable from more `Bash` commands. It never grants anything,
never evaluates the command, adds no subprocess, and reads only the
filesystem to look for `.git` up the `cwd` ancestry (`stat` only). Inputs the
caller controls: the command text and `cwd`; a forged `cwd` can only move the
project root, which changes whether a reminder fires, not any permission.
Negative case: a command crafted to look like a write (quoted `>` in an
echo) must not fire (existing tests keep this).

Cost of a false fire: one denied command and one retry; the attempt is then
spent for the context. Cost of a miss: the pre-change behavior.

## Verification

- Unit (`hooks/test_skill_loading.py`, `hooks/test_host_input.py` where the
  parser is tested): one case per decision-table row, run first against the
  unmodified hooks (RED baseline for the rows that change), then green.
- Applied mutations on copies, each expected to fail only its owning cases:
  drop the general lane; drop the loaded-skill skip; drop the in-project test;
  resolve identifiers without requiring a literal assignment; keep the old
  directory after an unresolvable `cd`.
- Replay (`evidence/replay.md`, script in `evidence/`): every recorded `Bash`
  command of the 100 saved runs through the new hook logic with "nothing
  loaded". Reports: for each of the 3 no-load runs, the index of the first
  denied command versus its first project source write; across all commands,
  every command that would be denied, each classified by hand as a project
  source write or not. Acceptance: all 3 no-load runs denied at or before
  their first project source write; zero denials on read-only, scratch or
  out-of-project commands.
- Live paired eval (`evidence/paired-eval.md`): `origin/main` vs this branch on
  the four client tasks, with `Edit,Write,MultiEdit,NotebookEdit` added to the
  denied tools through a private `--claude` wrapper so every run edits through
  `Bash`. Report raw counts per arm: skill loaded before the first project
  source write, checkpoint denials, denials on non-source or scratch
  commands, quality checks. The organic no-load rate is about 5%, so this
  sample size is not expected to separate the arms on load rate; it proves
  the denial fires and is followed by a load, and measures the false-fire
  cost in live runs.
- Lanes: `make test` (three lanes), `check-ccl-skills.sh`, `git diff --check`,
  hook latency spot check on `/usr/bin/python3`.
- Review: independent review and adversarial challenge through
  `scripts/extraction_review_gate.sh`, results in `evidence/reviews/`.

## Not changed

The stop backstop, the owner-dispatch engine, hazard cards for shell, skill
text, and the eval tool. Hosts other than Claude Code are verified on payload
shape only.
