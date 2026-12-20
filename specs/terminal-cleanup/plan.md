# Finish terminal hooks before removing their working directory

## Scope and design review

This is a shared cleanup gate and runtime change. Worktree isolation owns deletion.
Stop and post-merge reminders report scheduling and leave deletion to the worker.
The failure is reproducible when a terminal reports idle between a first reply and
a Stop continuation. A test that only simulates a single idle transition misses it.
A fixed delay has the same gap for a longer continuation.

The worker must keep the directory available for Codex until its terminal exits.
Use the terminal handle supplied by Orca. Check the terminal's worktree and pane
against the originating session. An unrelated or stale handle could otherwise
release an active tree. Never send terminal input, close a workspace or assume
that a missing terminal proves exit. Recheck the Orca terminal list for a new occupant and Git state after waiting. Other
hosts retain their existing behavior. A Codex session without an exit signal
must keep its directory. No branch policy, remote action or release changes.

| Input | Outcome | Evidence |
| --- | --- | --- |
| Idle before a second response | Wait, hooks can run in the tree | Controlled terminal and hook |
| Wrong terminal, failed check or timeout | Keep tree and branch | Negative probes with matching controls |
| Confirmed exit and unchanged integrated tip | Remove tree and local branch | Positive probe and log |
| File, lock or tip changes while waiting | Keep | Delayed mutation |
| Claude session | Preserve existing idle behavior | Idle control |

## Verification

Use a disposable Git repository and terminal. Mutation checks must distinguish
idle from exit and exercise the refusal boundary. The worker logs its outcome
in the common Git directory. No transcript content goes in the log.
Review the teardown reference, startup and Stop guidance, post-merge reminders
and their tests together. Existing Git checks remain authoritative for branch
safety. The worker has no service, persistent business model or rendering path.
Waiting should block in the host CLI without a busy loop.

Run focused regressions, repository lanes and heavy checks locally. Obtain
independent review and challenge before pushing. Check remote CI on the PR.
No deployment is required. An installed host needs the updated package for the
change to affect its sessions.
