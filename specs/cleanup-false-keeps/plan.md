# Clean up a merged worktree three minutes after the session is done

## Problem

After a merge, a session schedules `worktree-self-cleanup.sh`. Under Orca a background worker then has to confirm that the session finished before it closes the pane and removes the tree. Since that check was introduced it often keeps the tree of a session that finished normally.

Local cleanup logs, all repositories on one machine:

| Period | Cleanups scheduled | Removed | Kept |
| --- | --- | --- | --- |
| Before the Orca completion check | 270 | 270 | 0 |
| After it | 83 | 48 | 35 |

## Causes

| Logged reason | Count | Cause |
| --- | --- | --- |
| `latest transcript does not confirm this completion` | 12 | `orca agent read` cuts an entry at 1200 characters. The receipt is the last line, so a longer reply loses it. |
| `KeyError` | 13 | Fixed in 0.26.0. Later ones come from sessions that still run the older script. |
| `new output or follow-up` | 8 | Any new terminal output within 5 seconds of the reply kept the tree. |
| `another turn started`, `turn still active or unknown` | 2 | A Stop hook sent the turn back, and the session then finished again with the receipt. |

A second problem comes from the rules. They ask for the script only when no work remains, so a session that still has to check a deployment puts the cleanup off and has to remember it. 12 recent sessions gave an unfinished deployment or acceptance run as the reason. 8 ran the script 9 to 72 minutes later, and 4 trees were still there when checked.

The common cause is that the worker inferred the end of a session from terminal output and transcript text in a five-second window. An earlier version of this change added cases to that inference. This version removes it.

## Behavior

1. The session schedules the cleanup right after the merge, whatever work remains.
2. The worker waits, without a time limit, while the session still has work: it is working, was interrupted, or its last reply does not end with the receipt.
3. The session does the remaining work or hands it to another session, then ends its reply with `proposed-next: done` and the receipt.
4. When that finished turn has stood for three minutes, the worker checks the tree, closes the pane and removes the tree and branch.
5. The user can stop it in those three minutes with any message. The next reply that ends with the receipt starts a new three minutes.

Any failed look or check is repeated. The worker gives up after three minutes of nothing but failures and logs the last one: the session is gone or replaced, Orca does not answer or leaves out a field, a later run of the script took over, or the final check still finds another terminal, agent or process, a changed file, branch or tip, or a lock.

Known limits:

- Orca reports no typed input. A draft that stays unsent for the three minutes is lost.
- Files written to the tree after scheduling keep it. The script says so, and the session runs it again.

## Charter

| Field | Answer |
| --- | --- |
| Purpose | A merged tree goes away on its own once the session is done. |
| Scope | `orca_cleanup.py` and its test, the wrapper's messages, the rule and its mirrors, and the Stop reminder after a merge. The non-Orca path keeps its behavior. Not an iterative program. |
| Depth | Tooling change to a deterministic script, with matching rule text. |
| Result classification | Failure, observed in cleanup logs and session transcripts. |
| Matching analysis | Immediate and common causes are above. Enabling cause: the fake Orca in the tests never cut an entry or printed late, and each review finding added a condition instead of questioning the window. Prevention: one stable period instead of evidence matching. |
| Failure mode / success boundary | Too loose would delete a tree in use. Too strict keeps a finished one. |
| Target owners | `worktree-isolation` updated. `hooks/`, `agent-context/` mirrors updated. `testing-strategy`, `product-rd-workflow`, `code-review` unchanged: no rule of theirs changes. |
| Lifecycle impact | Implementation, landing and post-merge verification. |
| Evidence plan | Cleanup logs, session transcripts, live Orca output, a run in a disposable Orca workspace. |
| Completion standard | New cases RED on the base and GREEN after, mutation walk, required local lanes, one real run, independent review and challenge. |

## Classification

- Artifact: `gate implementation`. Risk tags: `shared-gate`, `write-finality`.
- Owners: `python-service-dev` for the script, `testing-strategy` for the cases, `defect-diagnosis` for the cause. Delegation: local, one linear change. Visible surface: no.
- Release: behavior changes on every host, so the next version that carries this is a minor one. No version change here.

## Decision table

Cases are in `skills/worktree-isolation/scripts/test_orca_cleanup.py`. `Wait` drives the timing with a fake clock.

| Input | Case | Verdict |
| --- | --- | --- |
| Finished turn stands for the whole wait, also with a very long reply | `done`, `long`, `test_three_minutes_after_the_final_reply` | removed |
| No receipt, a quoted or second marker, or a working or interrupted turn, for longer than the wait | `followup`, `stale`, `quote`, `multiple`, `working`, `interrupted` | still waiting |
| New turn during the wait or during the final check, then finished again | `test_a_new_turn_starts_the_wait_over` | removed after a full new wait |
| Old finished turn reported again after a newer working one | `test_a_finished_turn_is_told_from_the_ones_before_it` | not counted |
| Orca fails for less than three minutes, or for three | `test_orca_errors` | removed, or kept |
| Final check fails for a moment, or for three minutes | `test_a_failed_check_is_repeated_before_giving_up` | removed, or kept |
| Background job of the pane ends before the session is done | `background` | removed |
| Background job still running at the final check | `outside`, `detached`, `external` | kept |
| Second terminal or agent, changed file, tip, lock, replaced session or workspace | `second`, `chat`, `newfile`, `ignored`, `late`, `commit`, `lock`, `replacement`, `reuse` | kept |
| Cleanup already scheduled in the turn of the merge | `test_post_merge_reminder_is_quiet_once_this_turn_scheduled_the_cleanup` | no Stop reminder |
