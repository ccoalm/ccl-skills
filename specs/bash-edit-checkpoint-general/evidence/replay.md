# Replay of the saved paired-eval runs

Deterministic check of the general shell lane against real agent commands.
`replay_corpus.py` feeds every `Bash` command of the 100 saved runs from the
previous round's paired eval (four client tasks, both arms, five batches) in
order through this branch's `bash_write_targets` and `project_source_paths`,
the same calls `hooks/skill-loading.py` makes. Each run's session directory is
its `init` cwd (the task's project directory inside the run's world; no
`.git`). Nothing is executed. The runs are private local data; only counts and
run labels appear here.

Command: `python3 -I evidence/replay_corpus.py <repo> <batch1..5>`

## Results

| Measure | Value |
| --- | --- |
| runs | 100 |
| `Bash` commands | 1,047 |
| runs that loaded no skill | 3 |
| of those, flagged at their first project source write | 3 (command index 2 in each) |
| runs where the lane would fire before the run's first skill load | 3 (exactly the no-load runs) |
| runs with a skill loaded before any flagged command | 69 of the 72 runs with a flagged command: zero new denials |
| commands flagged if nothing were loaded | 120, in 72 runs |

The three no-load runs: `wp2a-batch3/.../impl-status-test-literals-web/candidate/3`,
`wp2a-batch5/.../impl-status-label-web/base/2`,
`wp2a-batch5/.../impl-status-test-literals-web/candidate/1`. Their first
project write is a Python heredoc that binds the path first
(`p='src/pages/OrderList.tsx'` ... `open(p,'w')`). The pre-change parser
returned no target for it; this branch returns the project file.

## Hand classification of the 120 flagged commands

Every flagged command writes a source-extension file inside the project
(`.tsx` 164 targets, `.ts` 124, `.html` 8, `.mjs` 3): `src/` edits and new
modules, test files, `vite.config.ts`/`vitest.config.ts`, and 8 commands that
create an in-project `.smoke/` page (`index.html`, `main.tsx`) for a browser
check. Two of those start with `cd /tmp/pwrun` and write a scratch script
there first; their flagged targets are only the `.smoke/` files written after
`cd` back into the project, and the scratch script is not flagged.

Zero flagged commands are read-only, and zero are flagged for a scratch
target. 154 source-extension targets the parser finds are under `/tmp` or a
`mktemp` directory (type-check copies, test shims); none is flagged.

## Remaining misses seen in the corpus

- `mkdir -p <abs>/src/domain && cd $_ && cat > orderStatus.ts` (bash `$_`):
  the directory is unknown, so the write is not flagged. One run; its next
  write is flagged.
- All other commands a broad write heuristic marks as writes, but the lane
  does not flag, write under `/tmp` or a `mktemp` directory.
