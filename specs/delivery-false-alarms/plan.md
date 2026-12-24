# Fewer false alarms during delivery

A delivery that changed only documents ran into two CI failures and one wrong cleanup reminder, none of them related to the change. Each was reproduced, and each turned out to be a fault in a check, a hook or a test.

| What happened | Cause | Fix |
| --- | --- | --- |
| Only documents had changed, but CI asked for review results | The check compared the tip of the target branch with the branch directly. On a branch that lagged behind, `hooks/` changes that someone else had just merged were charged to it. The documented local command passed the fork point, so it passed locally and failed in CI | `check_review_evidence_present.py` compares from the fork point and leaves out files identical to the target branch. The local command in `AGENTS.md` passes the target branch itself, as CI does |
| A reminder to clean up the worktree, before anything was merged | Only `--help` was skipped, not `gh help pr merge`, which is the form the merge-authorization check tells people to use for help | `host-input.py` no longer takes the `help` subcommand for a merge |
| One OpenCode test failed now and then | A fake script in the test exited without reading its input. The plugin got EPIPE while writing, treated that as an error and dropped the hint | The fake script reads all its input first, like the real hook |
| Same kind of fault: `subagent-start.sh` did not read its input either | With a long task description, OpenCode would refuse to dispatch the subtask | It reads all input before it prints |

## Verification

- For the first two and for `subagent-start.sh`, a test was added first; it failed on the old code and passes after the fix.
- The occasional failure could not be reproduced directly with the original test. With the command lengthened to 200 KB, the old fake script fails every time with the same assertion as in CI, and the version that reads its input first passes.

## Limits

- The check is now looser, but a branch that changes `skills/` or `hooks/` itself still needs review results, also when it lags behind; that case has a test. If the branch and the target have merged each other, there are two fork points, and someone else's review results on the target still do not count for this branch. That has a test too.
- The plugin still treats EPIPE as an error. Counting unread input as success would let a guard pass that had not read the whole command.
- For a 200 KB command, the merge-authorization check takes about 17 seconds and times out. This is not handled: Linux limits a single argument to about 128 KB, so such a command cannot run anyway.
