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
- `hooks/host-input.py` `post_merge_note`, the first check in `proposed_next`, so its git budget sits early in the hook's time and a transcript too large for the delivery scan keeps it. It reminds and deletes nothing, so the command match is best effort and the reminder is conditional:
  - Bounds the current user turn in the last 1 MiB of the transcript, the window the turn claim reads (Claude: last genuine user prompt; Codex: last `task_started`). No boundary in the window means no check.
  - Reads tool calls that succeeded in that turn: Claude `Bash` calls with a non-error result, Codex `exec_command`/`shell_command` calls with exit 0, and Codex code-mode `CommandExecution` records with exit 0. Commands are tokenized with `shlex`, so a quoted mention does not count.
  - Any merge invocation counts except one followed by `||` or `&`, or one after any `cd` other than a `cd <dir>` joined to it by `&&`, which sets its directory (otherwise the call's). Here-document bodies are data. The check runs only read-only git commands (`rev-parse`, `worktree list`, `symbolic-ref`, `merge-base`).
  - `gh pr merge` / `glab mr merge|accept` count unless queued or help (`--auto`, `--auto-merge=true`, `--disable-auto`, `--when-pipeline-succeeds`, …; `--auto=false` is an immediate merge) or the output says the merge was queued. They point to the linked worktree the command ran in; which PR merged needs the platform, so the reminder has the agent confirm the source repository and branch. Repository selectors are not parsed. `git merge <branch>` (also `refs/heads/<branch>`) counts when a linked worktree is on that branch, the target is another branch that is not the default, and the branch is now an ancestor of the target's `HEAD`; that also rules out `--squash` and unmerged branches.
  - Quiet when the branch is the main checkout's, `origin/HEAD`'s, one of `main`, `master`, `dev`, `develop`, `development`, `trunk`, `staging`, `production`, or contains release, integration, stable or hotfix; when the worktree is locked or no longer registered; or when this turn's prompt or a mid-turn message keeps the worktree ("keep the worktree", "leave <path> checked out", "do not remove", "no cleanup", "merge only", 「worktree 先保留」, 「留给我看」, 「只合并」, 「先别清理」) or names its path or branch with a keep word. Keep words from an earlier turn are left to the agent, which the reminder's exception list names.
  - The block names up to three worktrees and counts the rest. If that merge integrated the worktree's branch, it asks the agent to confirm so (for a PR/MR, the platform shows it merged from this worktree's origin repository and branch at that head SHA, which the default branch also needs; ancestry for a local merge into a development branch), to check that no other process uses the path, to run the ignored-file scan that must exit 0 (rescue costly or uncertain artifacts and list what was kept or dropped), and to remove from the main checkout without `--force`/`-D` as the turn's last step, handling the remote branch per the rule. It says the session itself is not a blocker and lists the cases that keep the worktree.
  - It shares the turn's one claim and the `stop_hook_active` guard with the other reminders; when it cannot block on an oversized transcript, the overflow still surfaces. All git calls share one 1.5 s budget inside the host's 5 s timeout for the whole Stop hook and run with `GIT_OPTIONAL_LOCKS=0`; a spent budget or any failure is silent.
- `hooks/AGENTS.md` records the check.

## Measurement

Private offline replays, not committed:

- The 7 Codex blocked post-merge stops from 5 recorded sessions: base reminders named the self-occupancy case 0/7, candidate 7/7.
- Transcript half of the Stop check over the last 12 days of Claude transcripts and the December Codex rollouts (repository state cannot be replayed: the worktrees were removed since): it fires on 98 of 141 Claude and 8 of 11 Codex stops the user followed with 「清理worktree」; in the rest the agent had already run a removal. Details in `evidence/validation.md`.
- Added Stop-hook time on the six largest transcripts (40–84 MB): 23–55 ms.

## Out of scope

- The `merge` nudges themselves: merging stays the user's decision.
- Detecting further stop phrasings. The default-continue stop contract is a separate round.

## Validation

See `evidence/validation.md`.
