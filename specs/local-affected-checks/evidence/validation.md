# Verification record

## Review

Codex did all three reviews: a review, a challenge that tries to break the change, and a delta review of the later fixes. The raw results are in this directory. The selector is the script that picks tests from the changed files, `test_select_affected_tests.py` is its own test, and a case below is a case in that test.

| Review | Finding | What was done |
| --- | --- | --- |
| `review.json` | P2: CI does not run the tests of `scripts/verify-sandbox/`, so they cannot be left to CI | Fixed: the rule in `AGENTS.md` and `docs/CONTRIBUTING.md` says to run them locally after a change there |
| | P3: a script with a test beside it was also reported as having no matching test | Fixed, with a case for it |
| | P3: the documented `make test-affected-plan`, which only shows what would run, could compare against another branch than `make test-affected` | Fixed: both are now documented with the same `CCL_SKILL_BASE_REF` |
| `challenge.json` | P1: CI does not run the tests of the public-data recipes, and the selector does not select them | Fixed: a change to the recipes or to that test selects them. All test files were checked, and nothing else is missing |
| | P2: when the test that belongs to a changed script is missing, the selector does not say so | Not adopted: CI runs tests by file name, so it fails at once on a missing file. `bash scripts/run-parallel-suites.sh --label x -- scripts/test_nope.py` returned 1 (that file is missing on purpose) |
| `delta.json` | P2: the public-data suite needs `openpyxl`, which was not among the test dependencies | Fixed: added to `requirements-test.txt` |
| | P3: changing only the `AGENTS.md` in the directory of that suite also selected it | Fixed, with a case for it |

The delta review was the last external review. Only the fixes for its two findings followed, and the cases and the runs below verify them.

## Runs

- `CCL_SKILL_BASE_REF=origin/main make test-affected`: passed, in 43 seconds on a busy machine. On the same day and machine, `make test` had not finished after about 50 minutes.
- `python3 scripts/test_select_affected_tests.py`: passed. The case for a file without a matching test, which must no longer trigger a full run, failed before the script changed.
- In an environment built from the new test dependencies, `bash skills/multi-perspective-research/scripts/test-public-data-acquisition-recipes.sh` passed. Without `openpyxl`, 1 test fails.
