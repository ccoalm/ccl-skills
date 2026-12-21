# Post-merge worktree reminders

The first cleanup reminder could be followed by an unchecked claim that a worker's temporary restriction came from the user. The failure was visible in the reply after the reminder. The new check asks the assistant to verify who set the restriction. It preserves earlier and relayed user instructions. It does not close a terminal, schedule a cleanup or grant permission to remove anything.

## Reproduction

The synthetic tests in `hooks/test_proposed_next.py` replay a merge in a disposable repository, the hook's reminder and a reply that keeps the tree. Before the change, six standalone cases ended without a second check and a combined reminder lacked the source check. The same test now gets a source check once. Replaying the turn and changing the retry flag or the turn key cannot produce a third cleanup prompt once the retry is recorded. A subsequent user message or a tool that checks the checkout ends that check.

The tests cover both a direct instruction and a relayed one. The hook cannot decide who wrote a message from its role. It asks for verification and leaves the tree alone when the answer is uncertain. A different wording can still evade the check or produce an extra reminder.

## Review pass

- Reviewed commit `f408ea09dcee31d503b0c09e2dd354593880d0fe`. Four findings, two P2 and two P3. The private alias audit passed.
- The retry now recognizes a cleanup reminder after a later-message note. It distinguishes retaining the worktree from keeping only a branch after removal, including common negated replies.
- The same retry can carry an outstanding test request. Real tool progress ends the cleanup check independently of that request. The plan now distinguishes a worker assignment in a user message from a hook prompt.

## Challenge pass

- Reviewed commit `9484c3bfb3cb2d6df7425ce3967699191fb3fa7c`. Two findings, one P2 and one P3. The private alias audit passed.
- The reply may say the tree was left in place or that cleanup did not run. Eight cases failed before the fix, including reports that only described exiting the directory or keeping it clean. The test now replays these cases after the reminder through the same Stop handler.

## Delta pass

- Reviewed `9484c3bfb3cb2d6df7425ce3967699191fb3fa7c..36161aebe225547ca7843bcd01983c5d8daf8dc5`. Two P2 findings. The private alias audit passed.
- Both findings concern ambiguous English replies. Three tests reproduced the errors. The final correction in `962608e64807d2646f7fb3351e1a932207169a98` excludes leaving the checkout to work elsewhere, leaving before removal and a report that no worktree remains. All nine cleanup tests passed after the correction. No further external pass was run on those two pattern changes and their tests.

The three result files omit local diagnostic paths and skipped model names. None of the passes reported a P0 or P1.

## Verification

The implementation at `962608e6` passed all of the following checks.

- `python3 hooks/test_proposed_next.py` passed 181 tests. Removing the receipt exception in a temporary copy made the scheduled cleanup counterexample fail.
- `python3 -I skills/worktree-isolation/scripts/test_orca_cleanup.py` passed seven groups using disposable repositories and simulated terminal responses. This check does not establish that a live terminal shuts down.
- `make -k -j4 test` passed 47 repository suites, 48 fast regression suites, both review groups and all three abort probes. The test environment used the repository dependencies, a 022 umask and four simultaneous suites. The abort probes had 1200 seconds to reach the fixture. Their exit assertions were unchanged.
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` passed nine suites. The checklist detection recipe and the rule locator both passed the repository checks.

Earlier runs exposed a missing checklist recipe and a missing owner record. Both are included in the reviewed changes. A fixture that checks a missing reference intermittently rejected output containing the expected text. It passed separately and on the final full run. The cause of that intermittent result is unresolved.
