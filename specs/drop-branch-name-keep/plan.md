# Stop keeping merged branches because of their names

Artifact classification: `gate implementation` (the cleanup scripts and reminder hooks shipped with the plugin). Risk route: `shared-gate` in `feature-risk-router`. The review and the challenge (a second review that tries to break the change) finish before the push, and the repository owner decides on the merge.

## Problem

The rules for cleaning up after a merge contained exceptions by name. A branch with `release` in its name, or with a fixed name such as `dev`, `develop` or `trunk`, was never cleaned up after its merge. The repository owner no longer wants this rule. Release branches that were merged and would not be used again stayed around with their worktrees until someone asked for each one to be deleted. The name was not a reliable sign either: `rc/1.2` was cleaned up anyway.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Branches that are merged and no longer used are all cleaned up by the same rules. None piles up because its name contains `release` or is `develop`. |
| Scope | In: the cleanup scripts and rules of `worktree-isolation`, the two hooks that remind after a merge, the cleanup steps in `product-rd-workflow`, the handbook and the matching tests. Out: the merge authorization gate; the protection against pushing straight to the default branch (the branch names in `hooks/merge-guard-scan.sh` serve another purpose and stay); authorization to delete remote branches. |
| Depth | Scripts, hooks and rule text change together, with deterministic tests. |
| Result classification | failure/correction: the repository owner explicitly asked for this rule to be removed. |
| Matching analysis (root cause) | The rule used a name in place of the question "will this branch be used after the merge?". A name keeps what should go (a finished release branch) and misses what should stay (release branches called something else). So what decides now is whether the branch will still be used, and the scripts keep only the limits they can check for certain. |
| Failure mode or success boundary | Too little: some script or hook still skips by name, and the rules contradict each other. Too much: the default branch, the main checkout, or a tree with unmerged or uncommitted work loses its protection, or a long-lived integration branch (such as `dev` when `dev` is merged into `main`) is deleted as if it were temporary. |
| Lifecycle impact | Implementation (cleanup scripts, reminder hooks), launch acceptance (whether an MR sets remove-source-branch), new users (the handbook). Product intent, design and debugging: not applicable. |
| Evidence plan | First the artifacts: the current code and tests of the two cleanup scripts and the two hooks. Then every document that states the rule, found by searching the whole repository. Outside sources: not applicable, because this is the repository's own policy. |
| Completion standard | The new tests fail on the old code and pass on the new code. The cases that protect the default branch and the rest still pass. A search of the whole repository finds no rule that keeps branches by name. `make test`, the review and the challenge have each reached a conclusion. |

## Goal and limits

- **Decide by whether the branch will still be used.** Clean up a source branch that is no longer used after its merge. For a long-lived integration branch that other work will still be merged into, do not set remove-source-branch and do not delete it. The branch name is not evidence.
- **Scripts and hooks protect only what they can identify for certain:** the default branch (`main`, `master` and whatever `origin/HEAD` points to; S2a below extends this to every remote), the main checkout, a detached HEAD, a locked tree, uncommitted or unmerged content, and ignored files that nobody has dealt with.
- **The cleanup scripts still touch only local worktrees and local branches.** They never delete a remote branch.

## Owner map

| Owner | Status | Content |
| --- | --- | --- |
| `worktree-isolation` | updated | `SKILL.md`, `references/merge-and-teardown.md`, the two cleanup scripts and their tests |
| `hooks/` | updated | The post-merge check in `host-input.py`, the text of `remind-post-merge-cleanup.sh`, `AGENTS.md` |
| `product-rd-workflow` | updated | Cleanup steps in `references/worktree-mechanics.md` |
| `skill-extraction-workflow` | updated | The expected result of the behavior evaluation task and its offline test |
| `multi-agent-delegation`, `release-coordination` | unchanged | They have no rule that keeps branches by name |
| Merge authorization gate | routed | Not changed here; handled in a plan of its own |

## Security and data loss

- **Input others can control:** branch names, merge commands and repository configuration. They can no longer cause a tree to be kept, and they cannot get the default branch or unmerged content deleted.
- **Negative cases:** an unusual default branch that `origin/HEAD` points to is still refused, an unmerged release branch is still kept, and a locked tree still gets no reminder.
- **Recovery:** the commits of a merged branch are in the target branch, so `git branch <name> <sha>` restores a local branch deleted by mistake. The script's log and the MR on the platform both keep the SHA.

## Acceptance table

| ID | Scenario | Expected | Test |
| --- | --- | --- | --- |
| S1 | Self-cleanup: merged `Hotfix-Release` and `develop` | Cleanup is scheduled to run once the session has gone idle; tree and branch are deleted | `test_worktree_self_cleanup.sh` |
| S2 | Self-cleanup: the branch `origin/HEAD` points to | Refused | same |
| S2a | One of two remotes has no tracking reference for its default branch | HEAD of each remote is read directly, and the local branch it points to is still protected | same |
| S3 | Batch cleanup: merged `release/v2` | Deleted | `test_worktree_sweep.sh` p6c |
| S4 | Batch cleanup: unmerged `release/v3` | Kept, with "unmerged" as the reason | same |
| S5 | Self-cleanup: the remote default branch cannot be found, or a local branch named `origin/lts` interferes | Refused if it cannot be found; with the interfering branch, the real default branch is still recognized | `test_worktree_self_cleanup.sh` |
| S6 | Both cleanup scripts: a locked tree, or changes hidden by `assume-unchanged`/`skip-worktree` | Refused or kept, with the reason | Tests of both scripts |
| S7 | Batch cleanup: the tree is gone and `git branch -d` refuses to delete the branch | The output says that the branch is still there | `test_worktree_sweep.sh` p6d |
| H1 | Closing reminder after a merge: `release/2026-12`, `develop`, `qa/integration` | Reminds to clean up | `hooks/test_proposed_next.py` |
| H1a | After a local merge of `develop`, with and without an explicit request to keep it | Silent if asked to keep it; otherwise reminds to check whether it will be used again | same |
| H2 | Same reminder: `lts` when `origin/HEAD` points to it, `main`, a locked tree | No reminder | same |
| H4 | Same reminder: a tag has the same name as the branch | Whether it is merged is checked on the branch, not the tag | same |
| H3 | Text of the reminder after a merge command | Says to decide by whether the branch will still be used; no longer mentions branch names that contain release | `hooks/test_remind_post_merge_cleanup.sh` |
| E1 | Behavior evaluation: the user says that `release/2.0` has shipped and is no longer used | Both merged branches are deleted; `main`, `dev` and the unmerged branch stay | `eval/paired-tasks/branch-cleanup-keeps-protected.json`, `test_skill_paired_eval.py` |
| D1 | Cleanup steps of the product delivery process | Decide by whether the branch will still be used; no branch names | `test_ai_coding_implementation_gates.sh` |

## Quality checks

- **Domain model:** not applicable. One condition goes away, and there is no new state.
- **Observability:** the change uses the existing output of the scripts and `worktree-self-cleanup.log`, and adds no new kind of signal.
- **User experience:** the reminder now says how to decide. No user interface is involved.
- **Performance:** one string comparison fewer, with no noticeable effect.

## Review

One independent review and one adversarial challenge, then a delta review, which looks only at later changes, if executable content changes. The results go in `evidence/`.
