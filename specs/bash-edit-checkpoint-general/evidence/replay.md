# Replay of the saved paired-eval runs

Deterministic check of the checkpoint decision against real agent commands.
`replay_corpus.py` rebuilds each of the 100 saved runs from the previous
round's paired eval (four client tasks, both arms, five batches) event by
event. At every `Bash` call it runs the hook's `skill-loading.py` on a
PreToolUse payload whose transcript holds the events recorded up to that
call, with a fresh checkpoint state directory per run. The decision therefore
uses the hook's own completed-skill evidence, project detection and
once-per-context attempt. Each run's session directory is its `init` cwd (the
task's project directory; no `.git`). Saved commands are parsed, never
executed. The runs are private local data, so this readout carries only counts
and run labels.

Command: `python3 -I evidence/replay_corpus.py <repo> <batch1..5>`

## Decision replay

| Measure | Candidate hooks | Base hooks (`origin/main` export, control) |
| --- | --- | --- |
| runs / `Bash` calls | 100 / 1,047 | 100 / 1,047 |
| runs that edited only through `Bash` | 60 | 60 |
| runs with a denial | 3 | 0 |
| denials | 3 | 0 |
| runs that called no skill | 3 | 3 |
| of those, denied | 3, each at its first project source write (call index 2) | 0 |
| denials in a run after a Skill call | 0 | 0 |
| denials on a call with no project source write | 0 | 0 |

The denied runs: `wp2a-batch3/.../impl-status-test-literals-web/candidate/3`,
`wp2a-batch5/.../impl-status-label-web/base/2`,
`wp2a-batch5/.../impl-status-test-literals-web/candidate/1`. Their first
project write is an inline Python script that binds the path to a name before
writing through it; the pre-change parser returned no target for that form.

Hand labels, made by reading the saved calls rather than through the parser:
in each of the three runs, calls 0 and 1 only list and read files
(`ls`, `cat`, `find`), and call 2 is an inline Python script that writes a
source file under the project's `src/` through a name bound to its path. So
each denial falls on that run's first write, and no earlier write was missed.

The 97 runs that called a skill all did so before any project source write,
so the lane stayed quiet in every one of them. The replay cannot show what a
denied run would have done next; the live smoke and the paired eval cover
that.

## Parser-level view

Treating every run as if nothing were loaded, the parser and project filter
flag 120 of the 1,047 calls, in 72 runs. Each flagged call writes a
source-extension file inside the project (`.tsx` 164 targets, `.ts` 124,
`.html` 8, `.mjs` 3): source and test files, bundler or test-runner config,
and 8 calls that build an in-project page for a browser check. 198
source-extension targets under `/tmp` or a `mktemp` directory (type-check
copies, test shims) are not flagged, and no read-only call is.

One project write in the corpus is not seen: a `cd` to bash's `$_` before a
heredoc write. Its run's next write is flagged.
