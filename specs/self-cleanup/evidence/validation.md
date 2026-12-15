# Validation: self-cleanup round

## Self-review (before external review)

- Acceptance: a session deletes its own integrated tree via `worktree-self-cleanup.sh` as its last command; the delete waits until the session is idle (Orca `tui-idle`, else a short delay); another session or process using the tree, or an unfinished migration or deploy, keeps it; the handoff machinery is gone from every mirror.
- Changed-file scope: `Makefile`, `agent-context/session-policy.md`, `agent-context/session-start.md`, `agent-context/stop-recheck.md`, `hooks/AGENTS.md`, `hooks/host-input.py`, `hooks/remind-post-merge-cleanup.sh`, `hooks/test_hook_remaining_field_reads.py`, `hooks/test_proposed_next.py`, `packages/ccl-skills-npm/package.json`, `packages/ccl-skills-npm/package-lock.json`, `scripts/select-affected-tests.py`, `skills/skill-extraction-workflow/references/source-register.md`, `skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb`, `skills/worktree-isolation/SKILL.md`, `skills/worktree-isolation/references/merge-and-teardown.md`, `skills/worktree-isolation/scripts/worktree-self-cleanup.sh`, `skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`, `specs/self-cleanup/plan.md`, this file.
- Edge and failure paths checked: main checkout, detached HEAD, default and release branches, untracked or modified files, failed or unreviewed ignored scan, a tip `git branch -d` would refuse, a session that stays busy past the timeout (kept, logged), a late commit or file before idle (kept, logged), `git worktree remove` or `git branch -d` refusing in the background (kept, logged), and a path below the worktree root (refused).
- Residual risks: under hosts without Orca the delay can expire while a Stop hook keeps the session working (stated in the rule); the macOS path without `setsid` falls back to `nohup` and is not exercised here; the log in the main checkout's `.git` grows by a few lines per cleanup.

## Deterministic checks

- `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`: 26 passed, 0 failed.
- Mutation walk over the script (each predicate line deleted in turn, suite rerun): 11 of 11 mutants killed (main checkout, detached, default branch, release branch, dirty, worktree root, unreviewed ignored, `git branch -d` prediction, tip recheck, tree recheck, idle wait).
- RED baseline: the updated `hooks/test_proposed_next.py` selection run against the base tree (`git archive HEAD` plus the new test file) gives 19 failed, 6 passed; on the candidate the same selection gives 8 passed.
- `bash skills/skill-extraction-workflow/scripts/test_teardown_guard_pins.sh`: ok.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: `ccl_skill_check_interim_ok` (public R0 fallback; the private audit is recorded below).
- `python3 hooks/test_hook_remaining_field_reads.py`: the post-merge reminder cases match the rewritten baseline; three `stall/*` cases timed out at 5 s with host load average 120 (recorded for a rerun at lower load).

## Behavior probe (Orca)

A throwaway repo with a Stop hook that blocks once, run with a throwaway Claude session; a loop logged each `orca terminal wait --for tui-idle` return. The Stop hook blocked at t=502.5 and allowed at t=511.8; the first idle return came at t=513.3. A background-task notification woke the session around t=535; a wait issued then returned only at t=540.4, after the second allow at t=539.6. A `setsid nohup` child started by a throwaway session wrote its marker 14 s after that session's terminal was closed.
