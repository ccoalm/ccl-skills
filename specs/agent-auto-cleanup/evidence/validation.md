# Verification of automatic terminal cleanup

## Failure and changed behavior

The idle-based worker removed the Git directory without closing the terminal. An idle response between replies also let a continuation lose its working directory. Waiting for the terminal to exit kept the directory safe but left an open shell waiting indefinitely for a person. With the same simulated terminal staying open, neither baseline initiated a close.

The new worker uses a fresh completion line and the latest transcript for the same session. It requires a stable completed turn, verifies exclusive occupancy again, closes just the originating terminal and confirms its exit. A separate check protects workspace removal. An accepted asynchronous request is followed by observation only.

## Local probes

- `python3 -I skills/worktree-isolation/scripts/test_orca_cleanup.py` passed seven groups with disposable Git repositories. The agent cases used Codex, Claude and an unrecognized name with complete records. Failure cases include missing or changed identity, another agent or terminal, follow-up, stale history, interruption, modified or locked checkouts, incomplete inventory and unconfirmed exit. The mutation cases remove individual checks and verify the fixture observes the unsafe action.
- On a disposable local Orca workspace, a second terminal prevented scheduling. A background job in another directory also prevented scheduling. After the job ended, the originating terminal exited, the workspace disappeared, and the branch, directory and Git registration were absent. The final probe took 10 seconds from scheduling to confirmed exit and another 5 seconds to confirmed removal. These are observations on one machine, not a performance budget.
- The probe used a real terminal handle, pane, workspace, inventory, close, exit wait and removal. An adapter supplied the agent identity, completed reply and transcript for a disposable shell. No live coding session was closed. The normal CLI documents that force is needed to discard changes, archive hooks are opt-in, and branch deletion requires proof of integration.

## Review decisions

The design review covered continuation, file and process checks, normal removal, races and accidental completion markers. The implementation review and challenge used the target at `272fde794c45dcf1bc0f66d4aa351a48fc914790`. Review records omit private paths and skipped model names.

- Review, eight findings. A background build now blocks closure. The latest transcript must confirm this invocation's receipt and completed turn. The hook accepts the automatic closure notice in Chinese and English. Tests cover old history, missing context, new output and guard mutations. The process scan catches disappearance throughout the permission check. Unknown agent records and output changes keep the workspace because a redraw cannot be distinguished reliably from new input. The teardown guide describes recovery from the main checkout.
- Challenge, two findings. A synthetic job started outside the tree originally allowed both close and removal. The worker now includes the pane's session and descendants, including jobs using other directories. The previous probe failed before the change and passed afterward. The last host snapshot follows the full file scan. Only the local process recheck intervenes before the request.
- Delta review, five findings. The worker now walks to the local Orca terminal host, including when a tool opens a nested PTY. The nested PTY test first failed with an unrelated occupant and then passed. A separate test host isolates the test runner. Background job probes assert the specific refusal message and remove the session and descendant checks independently. Unrecognized helpers continue to block closure because the worker cannot infer that stopping them is safe. The guide limits the detection claim to visible jobs.

## Remaining limits

Local Linux process visibility and a known terminal host are required. The caller must check integration and unfinished external work. A disowned job outside both the worktree and the pane's process tree can escape detection. There is no atomic operation combining the last inventory with terminal close or workspace removal. Input after that snapshot can race closure. If the host cannot verify a completed turn, or an idle client continuously repaints the terminal, the workspace may stay open.

Reproduce with `make test`, `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` and the focused worker command above. The local probes use isolated test data. Distribution and live client acceptance remain separate from these checks.

## Release check for 0.24.0

A full test run failed once in `test_nested_pty` with an empty cleanup log.
The worker ignored SIGHUP only after the fork. If the calling PTY hung up
first, the worker died after the script had reported a schedule. The pane and
tree stayed with nothing in the log. Nothing was removed.

- Delaying the worker by one second right after the fork makes this
  repeatable. The old order fails and so does installing the handler just
  before `setsid`. Ignoring the signal before the fork passes. All three were
  run under `nohup`, which used to hide the failure.
- The same full run failed `test_huge_commands_are_answered_in_time` in
  `hooks/test_merge_guard_grant.py` at 8.7 of 8 seconds with a load average
  near 50 on 16 cores. Alone it passed 54 tests. It is unrelated to this fix.
- `release-review.json` and `release-challenge.json` cover e3230013,
  `release-delta.json` covers the changes up to 997b06dd. The findings on the
  test and the release notes were fixed.
- Not adopted: stopping the worker when the schedule line cannot be printed.
  Without that line no final reply can carry the cleanup code, so the worker
  can only time out and keep everything.
- The two delta findings changed the wording of the upgrade step. That text
  and this record were not reviewed again.
