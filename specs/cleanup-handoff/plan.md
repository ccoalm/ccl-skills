# Hand pinned-worktree cleanup to a new session

## Problem

After a merge, a session whose host still runs inside the integrated worktree kept the tree and local branch, as the teardown rule requires. It then ended in one of these ways:

- `blocked: reserved`, asking an unnamed next session to run the ignored-file scan, `git worktree remove` and `git branch -d`. There may be no next session, and the step it called blocked was one it could do itself.
- `proposed-next: clean up after this session ends`, from a session that had just started a new Orca session for its next step but did not include the cleanup in that handoff, and that kept the cleanup record in its own private memory where no receiver can read it.
- `done`, saying the worktree was kept at the user's request. The only keep wording was in a handoff brief another session wrote ("write only your slice, keep the worktree, do not change other sessions"), meant as isolation during the work.

## Correction RCA

| Previous wrong behavior | Contributing causes | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- |
| Cleanup of a host-pinned tree left to "the next session" and reported as blocked | Rule gap: teardown step 3 said to record the pending cleanup and report it, and a handoff only counted once a receiver accepted it, but nothing said who starts that receiver. The post-merge reminder ended with "Tell the user ... when to resume", which reads as handing the step back | The owner hands cleanup now, by the existing Manual transfer protocol, to a session outside the tree; it waits for the recorded occupant's release (for Orca, `orca terminal wait --for exit` on that terminal, then no process with its cwd in the tree) and runs step 4 without a further instruction. Timeout or an unobservable signal keeps the tree. A pending cleanup does not limit new sessions and is not `blocked:` | `skills/worktree-isolation/references/merge-and-teardown.md` step 3; `agent-context/session-policy.md` hard rule 1; `hooks/host-input.py` post-merge reminder | `hooks/test_proposed_next.py` pins fail on the base text |
| Brief's "keep the worktree" treated as the user's post-merge keep | Rule gap: the reminder's exception was "the user's own words keep it", with no note that a brief written by another agent is not the user. `multi-agent-delegation` forbade added limits in a brief but did not name this one | A keep that another agent added to a brief limits deletion during the work only; quoted user words, repository and platform limits and the section's mandatory keeps still apply. Briefs say which trees not to touch instead of "keep the worktree" | step 1 of the same sequence; `skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md` `## Session Handoff`; the reminder's exception | same test file |

## Changes

- Teardown step 3: hand the cleanup now by Manual transfer (one pending receiver marked before launch, none when one is recorded) instead of deferring. The release signal is bound to the recorded occupant, timeout keeps the tree, and a refused launch or missing acceptance leaves the original owner holding it. When this turn already started a session outside the tree for a later step, the cleanup joins that handoff. A session's private memory does not count as the record. Step 4 is unchanged. Step 1: a keep another agent added to a brief is not the user's.
- Post-merge reminders: `hooks/host-input.py`, `hooks/remind-post-merge-cleanup.sh` (fixture in `hooks/test_hook_remaining_field_reads.py`) and `agent-context/stop-recheck.md`.
- `agent-context/session-policy.md` hard rule 1 summary.
- `multi-agent-delegation` playbook `## Session Handoff`: do not write "keep the worktree" into a brief.

## Out of scope

The release check itself, the scan and removal guards, the batch sweep, and the remote-branch rules are unchanged.

## Validation

See `evidence/validation.md`.
