# Batch 2 verification

The baseline was 055cbaf1. The remote target, local base and merge base
agreed, with no matching remote branch, open pull request or spec directory.
The worktree preflight reported SAFE.

## Baseline and controls

* The design challenge (Claude, packet 4e9ca9ac) found one P1. The plan now
  requires positive evidence linked to both object IDs. Missing, stale,
  indeterminate, failed and unobserved runs require review.
* The live control wrote a new sentinel between patch creation and reviewer
  selection. The reviewer saw the edit and the runner returned
  `candidate_changed` with exit 2. The snapshot test changes both the
  sentinel and the target before launch. It checks the frozen file, exact
  patch, head and base, receipt and reminder on dirty, restored and later
  checkouts. Replacing the full digest with a tree-only digest failed the
  patch-mutation test while the tree-mutation test still passed.
* On diverged history the old packet contained a target-only change.
  The branch and literal SHA now produce distinct expected patches. Relative
  location arguments, an unchanged path selector and a linked protected
  input are separate controls.
* TC-SEC-05b previously had no mechanical decision. The completion test
  produces a challenge receipt, changes tests, invokes the PR reminder
  and runs the completion command. Only a green added assertion qualifies.
  Deletion, skip, lost discovery, fixture changes, looser expectations,
  unknown syntax, dirty trees and red tests require review. The separate
  early-return case passes the test without reaching the added check.
  The detector denies the exemption. The hook remains advisory.
* A synthetic seven-day reading of 0.99 left the legacy guard idle and
  allowed the next sample to replace saved data. Both the sample loop
  and the judge loop now stop. These are offline stream tests.
* Three measurements on the same checkout averaged 61 ms for live binding
  and 871 ms for binding, materialization, one tree digest and cleanup of
  the baseline snapshot. These exclude the model call and patch generation.

## Independent review

[Review](reviews/review.json) on dbb09d87 produced three P2 and five P3
findings. No P0 or P1. Dispositions on 40143c1b in result order follow.

1. Fixed. A private bare repository isolates the patch from checkout and
   local attribute files. The old patch hid text changes in both files.
2. Fixed. The patch test writes the patch and checks that the sentinel
   stayed unchanged. The tree test still modifies only the sentinel.
3. Fixed. Over-budget readings above 1 now stop the next call.
4. Fixed. Only legacy events without a windows field use top-level usage.
5. Fixed. A nested test under a hyphenated directory now qualifies.
6. Fixed. Snapshot instructions retain tests and repository contracts.
7. Kept the conservative reminder. Ignoring global configuration prevents
   configured filters running from the hook. Custom global excludes or a
   required safe-directory exception may produce an extra reminder. It
   never grants an exemption.
8. Kept cleanup failures visible. A remaining private copy in the monitored
   scratch directory would also invalidate its digest. A successful verdict
   would conceal uncertain cleanup. A failed attempt may need a retry.

## Challenge and follow-up

[Challenge](reviews/challenge.json) on 40143c1b produced two P2 and one
P3. The controls failed before the two fixes on f43ad0f2 and passed
afterward. The supporting register row landed in 14e1f73a.

1. The client command now permits a directory without Git metadata only
   for a private snapshot. The test captures the command assembled from
   each real attempt context and requires the read-only sandbox in both.
   Local CLI help confirmed the flag. No model call was made in this test.
2. The test child starts discovery before the parent-only imports. With
   two modules of the same name, an equality that only the installed copy
   satisfies now requires review. The candidate's own value passes.
3. Kept the conservative reminder for the same reason as review item 7.
   A reminder can require checking the checkout manually. Importing global
   configuration into this automatic hook would expand its trust boundary.

The [delta review](reviews/delta.json) of 40143c1b through 14e1f73a
covered the five changed files and passed with exit 0. No implementation
P0 or P1 remains. The later evidence-only commit is outside that diff.

## Security boundary

OE-3.4 carries shared-gate, permission-access and security-review.
The local review traced caller-controlled locations, path selectors,
test files, Git references and receipt identity. A mismatch could credit
the wrong commit. Frozen object IDs, descriptor checks on protected inputs,
regular blobs, independent patch and tree mutation cases and the local
receipt consumer constrain that risk. Tests run only on explicit request
for trusted code. Read-only permissions are not a sandbox.
The security gate remains pending-dedicated-review. Automated review
does not supply specialist approval. The decision on proceeding with
this residual risk remains with the maintainer before integration.

## Local checks

The implementation and register at 14e1f73a (tree
a750432ebd558cb52b6f2c67f4d064e995fa8670) passed the following checks.
The final evidence commit adds only review results and this record.

* `python3 -B skills/code-review/scripts/test_review_reliability.py`
  passed 16 tests. `python3 -B skills/code-review/scripts/test_review_client_compat.py`
  passed 24. `python3 -B skills/skill-extraction-workflow/scripts/test_eval_runtime.py`
  passed 29 on 40143c1b and again in the full run on 14e1f73a.
* `bash hooks/test_remind_review_covers_head.sh` passed 72 checks.
  `python3 hooks/test_hook_remaining_field_reads.py` matched 532 cases
  against the baseline with the intentional reminder wording change.
* `ABORT_LEAK_PROBE_REACH=1200 SUITE_JOBS=5 CCL_BROAD_TEST_REASON=repo-required make -j6 test`
  passed. Repository gates ran 42 suites, fast regressions 48 and
  review shards 12 and 10. All three abort probes passed. The test
  environment used the project dependencies, a temporary standard file
  mode for the unchanged evaluation bridge and a longer scenario setup
  window. Cleanup limits stayed unchanged. The file mode was restored.
  Earlier runs exposed missing impact rows, a failing retired-option
  check and setup delays. The committed rows and full rerun cleared them.
* `taskset -c 16 bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`
  passed nine suites. A concurrent run exited 141 while printing an
  expected historical divergence. The rerun pinned the entire lane to
  one CPU and retained every check.
* `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`
  reported private alias audit and clean check success against origin/main.
  `python3 scripts/check-skill-count.py .` confirmed 33 skills.
  `git diff --check origin/main HEAD` passed.

The external passes used a reviewer family different from the implementer through
`skills/skill-extraction-workflow/scripts/extraction_review_gate.sh`.
The review and challenge returned findings (exit 1). The security
assessment is separate. The tests do not establish live-provider behavior
or a performance guarantee. Package and deployment paths did not change.
