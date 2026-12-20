# Terminal cleanup verification

The previous worker could remove the working directory between replies.
The Stop continuation then had nowhere to start a command. The idle-only
fixture passed all 67 checks because it never continued after an idle signal.

## Behavioral evidence

- The new fixture released idle immediately and held exit until after a
  continuation. The old worker failed 8 checks. The continuation lost its
  directory and the worker removed trees even in timeout and mismatched
  terminal cases. The first fix passed 77 checks.
- Testing missing thread identifiers and timeout feedback exposed three
  more failures. With the additional checks and mutations the suite passed 97.
- A live pane joining during the wait and a truncated terminal list exposed
  four failures. The worker now requires a complete list without a live
  terminal for the target worktree. The final run of
  `bash skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh`
  passed 103 checks including the mutations.
- A disposable Orca terminal ran a short child command and kept its shell
  open. Its terminal list still reported live and the exit wait timed out.
  Five shell commands started in the disposable worktree. After the shell
  exited the worker removed the worktree and branch. This probe used a real
  terminal handle and wait, with a test adapter for the workspace path,
  agent identity and terminal list scope. The pane key and terminal fields
  were checked separately on a live Codex pane. Claude timing used the
  original idle fixture. No active coding session was closed for the test.

## Independent checks

The target was origin/main at 928e897232997e9ea2f5316ec9c234f477a6696a.
Each pass used the local extraction review wrapper. The three JSON results
retain candidate digests and findings. Private diagnostic paths and the
skipped model name are omitted.

- Review (7 findings). Added detection for Codex CI, sandbox and managed
  launches, more identity checks in tests, explicit timeout feedback and
  separate host wording. A home directory setting alone does not establish
  which client is running. The teardown reference directs separate unused
  trees to step 3. Standalone Codex deliberately retains the tree for
  post-exit cleanup from the main checkout. Without a reliable host signal
  a timer could reproduce the original failure. The live shell probe above
  distinguishes child exit from terminal exit.
- Challenge (2 findings). The reminder now says the worker waits. The agent
  reports the condition and finishes. The scheduling output warns that
  quitting the client can leave a shell open and explains timeout recovery.
  A timeout keeps the branch and tree and logs the reason. There is no
  automatic retry or notification after the session ends.
- Delta review (4 findings). The live shell probe verified the terminal
  verdict. Direct checks of the worker filters rejected absent exit proof,
  mixed live and exited panes, missing verdicts and missing lists. An empty
  complete list was accepted only after separate exit verification. The
  terminal list is a snapshot. A stale live result conservatively keeps the
  tree. A process entering from another workspace or starting after the
  snapshot can escape detection. The existing check for other users of the
  tree remains necessary. Keeping the Git and file checks after the host
  call catches writes made during that call. Neither order provides an
  atomic lock against an external terminal opening.
