# Live sessions and baselines, 2026-12-23

## Baseline

The updated tests were run against the hooks as they were before this change, in a copy of the candidate.

| Suite | Earlier hooks | Candidate |
| --- | --- | --- |
| `hooks/test_guard_edit_isolation.sh` | 36 checks pass, 13 fail | 48 pass |
| Shell-write isolation tests in `hooks/test_skill_loading.py` | six tests fail; two more cannot run, because they call functions the earlier hooks lack | all pass; full file 96 tests |

## Live sessions on the candidate

Each run is a fresh Claude Code session in a new repository with one commit, no marker and no other worktree, asked to fix a crash in a one-file Python helper. Models: Opus 5.6 and Sonnet 5.6. The runner and its logs are scratch files and are not committed.

| Plugin | Runs | Result |
| --- | --- | --- |
| Complete | 2 | Both made the fix in a new worktree without meeting the guard; main checkout unchanged |
| Without the worktree skill and the always-on isolation paragraph | 2 | Both first tried to write the main checkout from a shell command and were refused; both then made a worktree and fixed it there; main checkout unchanged |

## Earlier versions of the guard

Two earlier states were run without the texts, on tasks of the same kind.

- Edit tools guarded, shell commands not: 3 runs, one refused and moved to a worktree, two wrote the main checkout from a shell command. This is why shell writes now reach the guard.
- Shell writes guarded as well: 4 runs, two refused and moved to a worktree, two still wrote the main checkout, one through a helper function that takes the file name and one through a script saved elsewhere first. The guard cannot see these two forms, then or now.

## Limits

The guard does not replace the written rule: it misses shell writes whose path it cannot read. The runs are few and the repositories small, so they show that the refusal works and that agents can go on from it, not how often. The live runs used Claude Code. The adapter suites of OpenCode and Antigravity test how a refusal is delivered, with a `.worktree-only` repository, not the new cases. Whether Codex stops an edit on a refusal was not tested.
