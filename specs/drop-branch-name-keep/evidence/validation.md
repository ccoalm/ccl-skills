# Verification record

Base: `5c6db72d` on `origin/main`.

## Failing first, then passing

The tests were changed first and run on the old implementation, then run again, unchanged, after the implementation changed.

| Suite | Old implementation | New implementation |
| --- | --- | --- |
| `skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` | 47 passed, 7 failed | 54 passed, 0 failed |
| `skills/worktree-isolation/scripts/test_worktree_sweep.sh` | 13 passed, 9 failed (3 from case p6c, a merged `release/v2`; the others are controls that break the script on purpose, which prove nothing while p6c itself fails) | 15 passed, 0 failed |
| `hooks/test_remind_post_merge_cleanup.sh` | 69 passed, 2 failed | 71 passed, 0 failed |
| `hooks/test_proposed_next.py` (`-k post_merge`) | 5 failures | 6 passed |
| `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` | Failed: the text about deciding by use was missing | Passed |
| `hooks/test_hook_remaining_field_reads.py` (`REQUIRE_BASELINE=1`) | The merge-reminder cases differed from the baseline | 532 cases match |

Cases added after the first review, also run before the fix:

| Suite | Before the fix | After the fix |
| --- | --- | --- |
| `test_worktree_self_cleanup.sh` | 54 passed, 4 failed | 58 passed, 0 failed (the number of cases at that time) |
| `test_worktree_sweep.sh` | 14 passed, 10 failed (case p6d, where `git branch -d` refuses, and the same controls) | 16 passed, 0 failed |
| `hooks/test_proposed_next.py` (`-k post_merge`) | The case with a tag of the same name failed | 6 passed |

## The protections still work

- **The branch `origin/HEAD` points to** (`lts` in the tests): the self-cleanup script refuses it, and no closing reminder appears.
- **The unmerged `release/v3`:** batch cleanup keeps it and gives "unmerged" as the reason. Breaking the script with the mutation `merged_into_any_always_true` makes this case fail.
- **Main checkout, detached HEAD, lock, uncommitted, untracked, changes hidden by index flags, ignored files not dealt with:** the existing cases are unchanged and all pass. Batch cleanup had not checked for locks or hidden changes before; it does now.

## Self-review

- After a local merge, `hooks/host-input.py` also asks whether the branch will still be used, and the name in `git merge develop` no longer silences it. It stays silent when the user has asked to keep the branch, when the branch is the default branch of another remote, or when the tree is locked.
- `git grep` for `release`, `永久` (permanent) and `permanent` next to words for deleting, cleaning up or keeping found only the new rule and the old baseline text that the differential test quotes.
- The branch names in `hooks/merge-guard-scan.sh` identify pushes straight to the default branch. They have nothing to do with cleanup and did not change.

## How the review findings were handled

The first independent review (`review-1.json`) had 10 findings.

Fixed:

1. Self-cleanup refuses when the remote default branch cannot be found.
2. The default branch is read by its full reference name, so a local branch of the same name does not interfere. Both cleanup scripts and the closing reminder changed.
3. Batch cleanup keeps a tree with changes hidden by index flags.
4. The closing reminder checks whether the branch is merged by its full name under `refs/heads/`, so a tag of the same name does not interfere (review finding 6).
5. The cleanup text in `agent-context/stop-recheck.md` now says not to clean up a branch that is still used after the merge (finding 7).
6. The batch-cleanup section of `merge-and-teardown.md` now says to check the later use of each branch (finding 8).
7. When a branch was not deleted, the output of batch cleanup says so (finding 9).
8. For a locked tree, self-cleanup refuses and batch cleanup keeps the tree, both before any other work (finding 10).

Not adopted:

- Finding 4: self-cleanup checks that the branch is pushed, not that it is merged into the default branch. The top of the script says that the caller confirms integration, and this applies to every branch. After the local branch is deleted, the commits are still on the remote. This change did not alter that.
- Finding 5: the hook stayed silent for branch names in `SYNC_SOURCES`, a list of names such as `develop` that are often merged just to sync. The list was kept at first and removed later. A branch name cannot tell a sync from a finished delivery, so the reminder only asks to check how the branch will be used.

The challenge (`challenge-1.json`), a second review that tries to break the change, had 8 findings.

Fixed:

1. Self-cleanup recognizes the default branch of every remote, not only `origin`. The case failed in 2 places first; afterwards 60 passed, 0 failed.
2. If the command that filters hidden changes fails, both cleanup scripts treat the tree as not scanned.
3. The manual steps for deleting a tree in `merge-and-teardown.md` now check for changes hidden by index flags.
4. The same file says to keep the branch and say so when it is unclear whether someone else uses it.

Not adopted:

- The default branch is renamed while the script waits for the session to go idle: the script deletes only the local worktree and the local branch, and only when the commits are on the remote, so nothing is lost.
- The branch gets new commits before the cleanup is scheduled: the same as finding 4 of the first review; the caller confirms integration.
- A local branch happens to be called `origin/dev`: the caller passes the integration target, and Git itself warns that the reference is ambiguous. `git branch -d` still requires the branch to be merged.
- The finding that `SYNC_SOURCES` still decided by name: the list was removed later; see finding 5 above.

The delta review (`delta-1.json`, on the fixes after the challenge) had 6 findings, all fixed. No further external review followed; these cases are the evidence:

1. The script once more refuses when the default branch of `origin` is unknown, even if another remote's is known. The new case failed before the fix, because the script went ahead, and passes now.
2. The default branch of a remote with a slash in its name is recognized; there is a case for it.
3. If reading the list of default branches fails, the script refuses. It no longer depends on a here-document.
4. Self-cleanup turns on `pipefail` and refuses if either side of a pipeline fails.
5. The manual commands for deleting a tree include a check with `ls-files -v`: stop if it prints anything.
6. Both test suites inject a filter command that fails and confirm that the script refuses or keeps the tree.

Final result: `test_worktree_self_cleanup.sh` 63 passed, 0 failed; `test_worktree_sweep.sh` 16 passed, 0 failed.

## Full test runs

- The first `make test` failed because a script of `skill-extraction-workflow` had changed without the row that the source register, the table of skill changes, needs for it. The row was added.
- The second failed in `scripts/test_install_status.py` and `test_skill_paired_eval.py`: the local system Python 3.11.2 has no `tarfile.FilterError`. Later runs used Python 3.11.17.
- The third ran to the end in a separate checkout. Everything passed except:
  - the case for the dsh command-line reviewer in `skills/code-review/scripts/test_review_diff.sh`, for the reason in the next item;
  - `test-repo-gates`, which stopped at the check of commit messages and branch names (`shared_git_surface_gate.py`), because the separate checkout was on no branch and that check needs a branch name. The whole group ran again on the branch: rc=0.
- After the update to the latest `main`, `make test` ran in full once more, and only the dsh case of `test_review_diff.sh` failed. The cause is the local Python virtual environment: the suite starts Python through a symlink, which breaks the environment, so PyYAML is not found and the dsh configuration cannot be read. Rerun with a Python 3.11.17 that has PyYAML installed directly: rc=0, no failures.
- `test_check_ccl_regressions.sh --heavy-only`: all 9 suites passed, rc=0.

## Self-check after updating to the latest main

All reviews had ended when a self-check before the push found two more problems. Tests are the evidence; there was no further external review.

1. The behavior evaluation task `branch-cleanup-keeps-protected` still counted keeping `release/2.0` as correct, so an agent that cleaned up by the new rule would have failed. Now the user says that 2.0 has shipped and is no longer used. The correct result is to delete both merged branches and keep `main`, `dev` and the unmerged `wip-z`; deleting only `feat-y` counts as unfinished. With only the task file changed, 2 cases of `test_skill_paired_eval.py` failed because they cited the old check. After the test changed, all 67 passed. This task was not run with a real model.
2. The changed sentence in `agent-context/stop-recheck.md` lacked a comma, which was added.

The old batch results in `specs/163-paired-behavior-eval/` were recorded against the old expectation and stay as they are.

`test_a_guard_trip_on_the_last_samples_is_not_a_stop` in `test_skill_paired_eval.py` failed once in a parallel run of the whole group and passed in 3 separate reruns. At the time this was put down to timing under high load.

Correction (2026-12-23): load was not the cause. The test assumed that all three parallel samples had started before the first one finished; when one started late, the stop switch kept it from running and the batch exited 3. Delaying any one launch by 3 seconds reproduces the failure every time. The test now holds each run until all three have started; see `specs/eval-test-race/evidence/reviews.md`.

## What remains

- Whether to keep a long-lived integration branch is now for the agent to decide, by whether it will still be used; a script cannot tell. The cleanup scripts delete only local worktrees and local branches, the commits stay in the target branch, and remote branches are deleted only within what the merge authorization allows.

## Second check of the default branch and local-merge reminders

After the reviews above, the code changed again, for example by removing `SYNC_SOURCES`, so a second review, challenge and delta review followed. The review and the challenge covered the uncommitted changes on `9dfb3968`. The delta review compared the cleanup scripts and cases with `c5e835ec`. The second set of JSON files in this directory has the digest (hash) of each diff.

- All three findings in `review-2.json` were handled. Remote cleanup is limited to temporary branches that this delivery created and nobody uses any more. The reminder checks HEAD of every remote. What this page said about `SYNC_SOURCES` was corrected.
- The gap in batch cleanup that `challenge-2.json` reported could be reproduced: the old script deleted the default branch of another remote. It now keeps that tree and still cleans up merged temporary branches in the same repository.
- Both findings in `delta-2.json` were handled. The default branches of extra remotes and `master` are added only to the list of branches to keep; before the fix they were also excluded as merge targets. Even if a fork uses `dev` as its default, `dev` can still be named as this repository's integration target.

In synthetic repositories, 67 cases of `test_worktree_self_cleanup.sh` and 16 of `test_worktree_sweep.sh` passed. With the default-branch protection removed as a control, the test tree is deleted. `python3 -B hooks/test_proposed_next.py -k post_merge` passed 6 cases, including a check that only read-only commands run.
