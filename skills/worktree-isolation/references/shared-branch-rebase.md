# Rebasing a shared branch safely

The actions, stop conditions and push command are in `worktree-isolation/SKILL.md`, in the shared-branch item under "To bring a branch up to the latest target". Merging or the platform's update stays the default, and to report the direction, follow "The merge direction must be readable" in the cleanup section of `merge-and-teardown.md`. This page explains why those hard rules cannot be relaxed.

## Why you rely on this single fetch of the branch

Refresh the target first, as the entry page says. Then fetch this branch once and save `FETCH_HEAD` immediately. A single-branch fetch may leave the remote-tracking ref unchanged when the refspec does not match, so that ref cannot stand in for the literal OID you saved. You may fetch other refs afterwards, but keep using the saved `remote_oid`: fetching this branch again and replacing the value would turn a concurrent push made after you looked into your new baseline.

## Why the lease must name the OID

If the remote changes after you looked, a lease with an explicit OID refuses the push. A bare `--force-with-lease` uses the local tracking ref, which a background fetch, an IDE's auto-fetch or any other command in the repository can move. The lease then compares the remote with its current state instead of with the OID you reviewed, and overwrites a commit someone has just pushed.

## Why a rewrite invalidates all the evidence

A rewrite changes commit hashes and the anchors of inline comments. The old review threads, approvals, mergeable state and CI results no longer say anything about the current commits. When a tool rewrites and publishes in one step, you cannot verify anything in between. Check every layer after it returns, and keep the PR unmerged until all of them pass.

## Why the entry page has the test and this page has the reasons

Rebasing a private or unpushed branch is allowed because it keeps the history clean: nobody has built on it, so a rewrite leaves nobody's local copy out of step. That is the reason, not the test. The only test is whether the branch is shared, so the entry page needs nothing more.

The words "commits only the remote has" for the right-hand count of `git rev-list --left-right --count <branch>...$remote_oid` must stay on the entry page. The command does not say which column is which side. A reader who guesses wrong reverses the stop condition: "the remote has commits we lack, so merge and do not rebase" becomes "we have commits the remote lacks, so a rebase is fine". The rewrite then runs exactly when the remote has commits of its own and overwrites someone else's work, which is what the rule exists to prevent.
