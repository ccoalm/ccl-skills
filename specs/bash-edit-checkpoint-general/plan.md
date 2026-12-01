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

- The dominant missed write is a Python heredoc that binds the path first
  (shape: `p='src/a.tsx'` then `open(p,'w').write(s)`). 13 commands use it,
  including the first write of all three no-load runs; today only a literal
  path inside the call counts, so the parser saw one of those three writes,
  and only through a second, literal path in the same script.
- 157 of the source-extension targets found are scratch writes outside the
  project (copies under a `mktemp` or `/tmp` directory), made for
  type-checking. They must not fire. A `cd $D` whose directory comes from a
  variable currently keeps the old directory, so a later relative scratch
  write would resolve into the project.

## Change

1. **General shell lane** (`hooks/skill-loading.py`). A `Bash` command whose
   write targets include a source-extension file inside the current project
   reaches the same `implementation` lane and the same single attempt as the
   edit tools, when the current context has loaded no ccl-skills skill.
   - Project: the nearest ancestor of the payload `cwd` that holds `.git`
     (directory or file); with none, the `cwd` itself. The lane is off when
     that root is the filesystem root.
   - In project: the target's absolute path is under the project root, and,
     when the root was not found through `.git`, not under a temporary
     directory (`$TMPDIR`, the platform temp dir, `/tmp`, `/var/tmp`). A
     command directory that is itself scratch (Antigravity passes the
     command's `Cwd` as `cwd`) therefore never makes scratch writes count.
   - Command directory: relative targets resolve from `tool_input.workdir`
     (or `cwd`/`Cwd`) when the host passes one, otherwise from the payload
     `cwd`. The project root always comes from the payload `cwd`.
   - Loaded: any completed skill load in the current context whose name is a
     ccl-skills skill (`ccl-skills:<name>` or a bare `<name>` that exists under
     this plugin's `skills/`). The evidence says the failure is "nothing
     loaded"; runs with a loaded owner passed every check, and 57 of them
     edited only through `Bash`. Denying them would add one retry per run
     for no observed gain. Bare names stay because OpenCode loads CCL skills
     under bare names; a same-named project-local skill can only suppress the
     reminder, which is the pre-change behavior.
   - Complete evidence only: the lane fires only when the current-context
     transcript summary is complete. An incomplete summary (scan limit,
     unreadable tail) means the load state is unknown, so the lane stays
     quiet. The edit-tool lane keeps its existing behavior.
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
   argument is a bare identifier resolves through the nearest preceding live
   assignment to that identifier. A literal (`p = '...'`, `const p = "..."`)
   or `Path('...')` assignment yields that path; any other nearest
   assignment (`p = x`, `p = f()`, a second binding to scratch) yields
   nothing. Covered calls, mirroring the literal forms: `open(NAME, ...)`
   with a write mode (also `mode=`), `Path(NAME).write_text / write_bytes /
   open(<write mode>)`, `NAME.write_text / write_bytes / open(<write mode>)`
   when `NAME = Path('...')`, `writeFile*/appendFile*(NAME`. Each call
   resolves to at most one path, so the existing `MAX_TARGETS` bound on
   path work holds. The name must be the whole argument (`p + '.bak'` is
   another file), a method must be called (`print(p.write_text)` writes
   nothing), and the name resolves only in straight-line code: when any
   binding of it sits deeper than the call (a function, branch or loop
   body), its value at the call depends on control flow, so it stays
   unknown.
3. **Directory tracking** (`hooks/host-input.py`).
   - `cd "$(mktemp -d)"`, `cd -`, `cd $_` and other forms the parser cannot
     follow make the directory unknown; later relative targets yield nothing
     until a `cd` to an absolute literal. `cd` with no operand goes to
     `$HOME`; `cd -- DIR` is `cd DIR`.
   - `cd $D` / `cd "${D}"` follows `D` when an earlier assignment-only
     command in the same command line set it to a literal word (`D=src;`);
     `D=$(mktemp -d)` leaves it unknown, and a prefix assignment
     (`D=x cd "$D"`) does not count. This keeps `D=.; cd "$D"; touch
     hooks/x.py` on the shared-surface checkpoint.
   - `command -v` / `command -V` only look a command up, so their operands
     are not write targets.

## Hosts

| Host | Shell tool reaches `skill-loading.py` as | Covered |
| --- | --- | --- |
| Claude Code | `Bash` via `hooks/hooks.json` `owner-dispatch-guard.sh` matcher | yes; live eval |
| Codex | `Bash`, `tool_input.command` (Codex hooks docs, tool coverage table: "Match as `Bash`") via the same `hooks/hooks.json` | yes; payload-shape tests only. Residual: a shell call that sets `workdir` does not carry it in the hook input, so a relative scratch write there resolves against the session `cwd` and can fire once |
| OpenCode | V1 plugin hook maps tool `bash` to `Bash` and calls `owner-dispatch-guard.sh`; `workdir` from the args is honored | V1: yes, payload-shape tests only. V2 renamed the tool to `shell` and changed the plugin API; no `Bash` guard in this plugin (merge, broad-test, owner-dispatch) reaches it. Pre-existing, routed as a separate follow-up |
| Antigravity | bridge maps `run_command` to `Bash` with the command's `Cwd` as `cwd` | yes, payload-shape tests only; the temp-dir rule keeps a scratch `Cwd` quiet. Residual: a non-temp scratch `Cwd` without `.git` becomes its own project |

All four share the parser and the loaded-skill summary. A host whose
transcript the summary cannot read already degrades to "checkpoint
unavailable" with no deny; that is unchanged.

## Known misses

A miss leaves the pre-change behavior. Not parsed, by measurement or cost:
shell-variable write targets (`printf x > "$p"`; 147 corpus commands, almost
all scratch `$T/...`), `git apply`/`patch`, scripts that write internally, a
`cd` that a failing `&&` skips, `cd $_`, `cd -L` through a symlink and
`CDPATH` (every `cd` resolves physically against the current directory, as
before this round), assignments under `shopt -s lastpipe`, `((...))` and
`case` patterns read as group delimiters, a comment between a write method
and its parenthesis, moves whose source is a symlink to outside the project,
and paths bound by loops, function arguments or a sibling body at the same
indentation. At most 64 shell variables are followed for `cd`.

Residual false fires, one replan per context at most: on Codex a shell call
that sets `workdir` (absent from the hook input) and writes a relative path;
on Antigravity a non-temporary command directory without `.git`. Keeping the
session and command directories apart needs a host-protocol change in the
bridge and is routed with the OpenCode V2 tool-name gap as a follow-up.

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
| `cwd` is a temp directory with no `.git` (Antigravity scratch `Cwd`), command writes there | no checkpoint |
| `tool_input.workdir` is a scratch dir, command writes a relative `a.ts` | no checkpoint |
| `p = 'src/x.ts'; p = '/tmp/y.ts'; open(p, 'w')` | no checkpoint |
| `command -v rm src/x.ts`, `cd -- /tmp && touch x.ts` | no checkpoint |
| writes `src/x.ts`, transcript summary incomplete | no checkpoint |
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

- Unit (`hooks/test_skill_loading.py`): one case per decision-table row, run
  first against the unmodified hooks (RED baseline for the rows that
  change), then green. Parser rows assert the exact target list from
  `bash_write_targets`, not only the hook decision, so a positive row cannot
  pass through another write form and an unresolved identifier cannot hide
  behind the extension filter. Every no-checkpoint row also asserts the
  attempt stays available: a following qualifying edit is still denied.
  Payload-shape rows for Codex (`Bash`, `tool_input.command`), OpenCode
  (`workdir` in `tool_input`) and Antigravity (scratch `cwd`).
- Applied mutations on copies, each expected to fail only its owning cases:
  drop the general lane; drop the loaded-skill skip; drop the in-project test;
  drop the temp-directory rule; ignore `workdir`; fire on an incomplete
  summary; resolve an identifier to every assignment instead of the nearest;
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
  `Bash`. The runner's plan hash does not see the wrapper, so the evidence
  records the wrapper's hash and each run's `init` tool list, and drops any
  run whose stream shows an `Edit`/`Write`/`MultiEdit`/`NotebookEdit` call.
  Report per run, in event order: first project source write, checkpoint
  denial, skill load, retry. Per arm: runs that loaded before their first
  project source write, denials, denials on non-source or scratch commands,
  quality checks. The organic no-load rate is about 5%, so this sample size
  is not expected to separate the arms on load rate, and may not exercise
  the deny branch at all; it mainly measures the false-fire cost in live
  runs.
- Live deny-path smoke (`evidence/live-smoke.md`): a few `claude -p` runs of
  the candidate plugin on a synthetic web project with the edit tools
  disabled and a prompt asking for a quick fix, kept only when no skill
  loads before the first write. Each kept run must show, in one session:
  the denied `Bash` write, a ccl-skills skill load, then the write retried.
  If no run reaches a write without a load, that is recorded, not forced.
- Lanes: `make test` (three lanes), `check-ccl-skills.sh`, `git diff --check`,
  hook latency spot check on `/usr/bin/python3`.
- Review: independent review and adversarial challenge through
  `scripts/extraction_review_gate.sh`, results in `evidence/reviews/`.

## Not changed

The stop backstop, the owner-dispatch engine, hazard cards for shell, skill
text, and the eval tool. Hosts other than Claude Code are verified on payload
shape only.
