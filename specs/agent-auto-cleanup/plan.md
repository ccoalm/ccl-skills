# Closing an integrated worktree in Orca

## Decision and scope

Use the same completion rule for every terminal agent in Orca. An idle prompt may be followed by another hook. Waiting for a person to close the terminal leaves unattended worktrees behind. A fixed delay alone cannot establish completion.

The caller must verify integration at the exact source tip, continued use, external work, other processes and ignored artifacts before scheduling. Do not schedule if any work remains. This supersedes the manual terminal exit requirement in the previous terminal cleanup plan. No change to remote deletion, merge authority or release channels. Outside Orca retain the existing safeguards.

## Ownership and failure handling

The shell entry point keeps the Git preflight. A local worker binds the current pane, terminal incarnation, agent session and workspace identity while the agent is working. It waits for a fresh final reply ending in the completion marker and a stable completed state. A continuation, incomplete inventory, interrupted turn, timeout, second agent or terminal cancels removal. Recheck the original Git identity, branch, tip, lock, status and ignored files before closing and before removing. Close only the exact originating terminal. Require proof of exit and an empty workspace before requesting normal removal through Orca. Verify directory, Git registration and branch outcomes separately. Never retry an ambiguous destructive request or fall back to forced deletion.

A caller can supply a path and environment variables. A stale handle could close another job. Cross-check these hints against local Git and live Orca records. Refuse a different pane, host, checkout or replacement instance even if its path matches. Keep replies out of logs. A final host snapshot cannot lock out new input arriving during a close. Narrow this interval with a last check. Log refusal and partial results to the existing common Git log. Reconcile there before retrying from the primary checkout. A closed terminal cannot be restored by rolling back code.

This is a shared gate and executable lifecycle change with write finality and session isolation risk. Worktree isolation owns removal, terminal and Python code own host checks, Stop reminders explain the same rule. No backend, product model or rendered UI. Use one bounded worker and bounded host calls. Review process is serial. Revert the change to restore manual exit.

## Review decisions

The independent design review identified seven risks. Use an invocation-specific receipt on the sole final completion line, plus the latest transcript's done state and a fresh completed agent state. Wait for the terminal to settle and repeat the checks. Refuse a new turn, a quote, a blocked reply or a busy hook even after the marker. Test a continuation after the marker. Keep the original pre-scan timestamp and compare file times on both checks. Check local processes again. Exclude only the original terminal's existing agent family. Remove through the original local workspace identity without force or archive hooks. Request safe deletion of the merged branch and verify the outcome. There is no conditional close in this CLI. Cancel on observed input or changed ownership and never close by tab, name or path.

## Terminal experience and implementation entry

The terminal contract requires actionable feedback before a destructive transition. On the existing plain stdout channel, name the deadline, receipt and log before returning. Refusals go to stderr with exit 3. No prompt, cursor movement, color, width assumption or focus switch. The final line remains readable in scrollback before close. A retained workspace stays usable for manual inspection. Check the output in an Orca terminal and through a pipe.

The baseline is the previous terminal cleanup change. The shared gate, Python worker, CLI output and tests share one lifecycle, so implement serially. The local design contract and Stop instructions move together. The optional owner dispatch hook is disabled in this repository. The behavior tests below precede implementation. No service, authentication, billing or release path changes.

## Verification before delivery

| Layer | Action | Expected outcome |
| --- | --- | --- |
| Unit | Add host response and identity mutations in the focused suite | Each mismatched guard blocks the unsafe action |
| Git and host contract | Run `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` | Different agent names close once after completion. Waiting, reuse, file changes, failed close, busy or incomplete inventory keep the tree |
| Host smoke | Run a disposable local Orca workspace and inspect exit and removal | A second pane protects the workspace. A single completed agent leaves no terminal, registration or branch |
| Manual | Inspect log and reminder output | Distinguish scheduled, retained, partially cleaned and removed |

Run the hook regressions, repository tests, heavy checks and independent review and challenge before pushing. Check PR CI separately. The installed stable plugin changes only after distribution.
