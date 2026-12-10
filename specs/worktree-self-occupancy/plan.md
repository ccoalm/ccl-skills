# Clean up the source worktree in the turn that merges it

## Problem

After a merge, agents on both hosts end the turn without cleaning up the source worktree, and the user's next message is 「清理worktree」. Two shapes:

- The final message blames the session itself: "blocked: remove the local worktree — this session still uses it as its working directory", "Orca manages this workspace, so it is left to Orca", "remove it after this session closes". When the user then asks, the same session removes it.
- The final message does not mention cleanup at all, although `hooks/remind-post-merge-cleanup.sh` injected the cleanup checklist right after the merge command. A reminder that does not gate the stop was not enough.

## Correction RCA

| Previous wrong behavior | Contributing causes | Missed gate | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- | --- |
| Codex ended post-merge turns on "blocked: clean up the worktree — the current session still uses it as its working directory"; in each case a Stop reminder fired (continuation or decision recheck) and the stop was restated | Rule gap: the teardown rule says to check that no process still has its cwd in the worktree and never excludes the session doing the cleanup. Validation gap: `NOT_BLOCKERS`, the text both Stop reminders share, did not list this restatement, so the reminder gave no reason to drop it | Both reminders fired; neither named the case | The cleaning session is not an occupant; it removes from the main checkout as the turn's last step and tells the user | `merge-and-teardown.md` 收尾; `hooks/host-input.py` `NOT_BLOCKERS` | Reminder-content test fails on base; private replay of 7 recorded blocked stops: base 0/7 reminders name the case, candidate 7/7 |
| The merging turn ended with no mention of cleanup | Firing-point gap: the only post-merge mechanism is a PostToolUse reminder after the merge command; nothing checks the stop | No Stop-time gate tied to repository state | A Stop check blocks once when a merge succeeded in this user turn and its source worktree is still registered | `hooks/host-input.py` `post_merge_note` | New tests fail on base for Claude and Codex fixtures; negatives for each exception; private replay below |

The PostToolUse reminder text was checked and is unchanged: it never mentions occupancy, so it is not the source of the self-blocking line, and its stdout is pinned against a baseline commit by `hooks/test_hook_remaining_field_reads.py`.

## Changes

- `skills/worktree-isolation/references/merge-and-teardown.md`, 收尾: the session performing the cleanup is not an occupying process, whether its cwd is in the worktree, Orca or another tool created the worktree for it, or it plans to close later. It runs `git -C <main checkout> worktree remove <path>` (no `--force`) and `git -C <main checkout> branch -d <branch>` (no `-D`) as the turn's last step and tells the user it can no longer run commands there. Another agent's live session still counts.
- `hooks/host-input.py` `NOT_BLOCKERS`: the three restatements join the list that fails the blocker test, with the same instructions and the remaining blockers (another agent's live session, an unfinished migration or deploy).
- `hooks/host-input.py` `post_merge_note`, called from `proposed_next` beside the other reminders:
  - Bounds the current user turn in the last 4 MiB of the transcript (Claude: last genuine user prompt; Codex: last `task_started`); no boundary in the window means no check.
  - Finds merge commands that succeeded in that turn: Claude `Bash` calls with a non-error result, Codex `exec_command`/`shell_command` calls with exit 0, and Codex code-mode `CommandExecution` records with exit 0. Commands are tokenized with `shlex`, so a quoted mention does not count; `cd <dir>` and `git -C <dir>` set the directory.
  - `gh pr merge` / `glab mr merge|accept` count unless queued (`--auto`, `--auto-merge=true`, `--when-pipeline-succeeds`, …; `--auto=false` is an immediate merge) or help; their source is the linked worktree the command ran in. `git merge <branch>` counts when a linked worktree is on that branch and the branch is now an ancestor of the target's `HEAD`, which also rules out `--squash` and unmerged branches.
  - Quiet when the branch is permanent or an integration branch (`main`, `master`, `dev`, `develop`, `development`, `trunk`, `staging`, `production`, the main checkout's branch) or contains `release`, when the worktree is no longer registered, or when a user prompt in the window keeps the worktree ("keep the worktree", 「保留」, 「留给我看」, 「先别清理」).
  - The block names up to three worktrees and branches, carries the teardown steps (integration check, ignored-file scan that must exit 0, removal from the main checkout without `--force`/`-D`, remote branch per the rule), says the session itself is not a blocker, and lists the cases that keep the worktree. It shares the turn's one claim and the `stop_hook_active` guard with the other reminders. All git calls share one 2 s budget inside the host's 5 s timeout for the whole Stop hook, run with `GIT_OPTIONAL_LOCKS=0`, and any failure is silent.
- `hooks/AGENTS.md` records the check.

## Measurement

Private offline replays, not committed:

- The 7 Codex blocked post-merge stops from 5 recorded sessions: base reminders named the self-occupancy case 0/7, candidate 7/7.
- Transcript half of the Stop check over the last 12 days of Claude transcripts and the December Codex rollouts (repository state cannot be replayed: the worktrees were removed since). See `evidence/validation.md` for the counts.
- Added Stop-hook time on the six largest transcripts (40–84 MB): 23–55 ms.

## Out of scope

- The `merge` nudges themselves: merging stays the user's decision.
- Detecting further stop phrasings. The default-continue stop contract is a separate round.

## Validation

See `evidence/validation.md`.
