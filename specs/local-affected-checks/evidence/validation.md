# Verification record

## Review

Codex did all three reviews. The raw results are in this directory.

| Review | Finding | What was done |
| --- | --- | --- |
| `review.json` | P2: CI does not run the tests of `scripts/verify-sandbox/`, so they cannot be left to CI | Fixed: the rule says to run them locally after a change there |
| | P3: a script with a test beside it was also reported as having no matching test | Fixed, with a case for it |
| | P3: the preview command and the real command could compare against different branches | Fixed: both use the same prefix |
| `challenge.json` | P1: CI does not run the tests of the public-data scripts, and the selector does not select them | Fixed: a change to the related files selects them. All test files were checked, and nothing else is missing |
| | P2: the selector gives no message when a test file is missing | Not adopted: CI runs tests by file name, so a missing file fails at once. `bash scripts/run-parallel-suites.sh --label x -- scripts/test_nope.py` returned 1 (that file is missing on purpose) |
| `delta.json` | P2: the public-data suite needs `openpyxl`, which was not among the test dependencies | Fixed: added to `requirements-test.txt` |
| | P3: changing only a directory's instructions also selected that suite | Fixed, with a case for it |

The delta review was the last external review. Only the fixes for its two findings followed, and the cases and the runs below show that they work.

## Runs

- `CCL_SKILL_BASE_REF=origin/main make test-affected`: passed, in 43 seconds on a busy machine. On the same day and machine, `make test` had not finished after about 50 minutes.
- `python3 scripts/test_select_affected_tests.py`: passed. The case that a file without a matching test no longer triggers a full run failed before the script changed.
- In an environment built from the new test dependencies, `bash skills/multi-perspective-research/scripts/test-public-data-acquisition-recipes.sh` passed. Without `openpyxl`, 1 test fails.
