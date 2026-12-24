# Run only the related checks locally and leave the full tests to CI

## Problem

After any change to a skill, the repository required a full local `make test`, whatever part had changed. The skill extraction process also required a full run before review.

On 2026-12-22, while the descriptions of the skills were being shortened, a one-line change to the `code-review` description still had to wait for every test of the review scripts. The machine was busy, and after about 50 minutes the run had not finished. CI runs the same tests in about 5 minutes (5.1, 6.1 and 5.3 minutes in the last three runs on main).

## Changes

| Place | Before | After |
| --- | --- | --- |
| `AGENTS.md`, `docs/CONTRIBUTING.md`, `README.md` | `make test` before a push | `make test-affected` before a push; all of CI must pass before a merge |
| The review step in the process for changing shared skills (`skill-extraction-workflow`) | A full run before review, and another after changing a check that the whole repository uses | The related checks before review; after a fix, only the checks it affects |
| `make test-affected` on a file without a matching test, including the root `AGENTS.md` | Ran every quick check | Runs only the checks that run for every change, and says that CI covers the rest |
| What `make test-affected` prints | A reminder to run `make test` before the push | A note that CI runs the full set |

The rest of the selection logic, CI and `make test` itself do not change. The `make test` in the release guide is outside this change.

## Risks

- **Problems show up later.** If a suite that was not selected fails, you find out about 5 minutes after the push. CI must be all green before a merge, so the failure cannot reach `main`. On that same day, shortening a description broke a slow suite; under the new rule, CI would have found it, not the local run.
- **Tests that CI does not run.** All test files in the repository were checked. Apart from archived records there are only two such suites. `scripts/verify-sandbox/` needs docker, and the rule says to run it locally after a change there. The tests of the public-data recipes in `multi-perspective-research` were not selected before either; now a change to the recipes (`public-data-acquisition.md`) or to that test selects them.
- **The selector misses something.** CI covers this too. If a test file that the selector points to does not exist, the selector itself is out of date, and it still runs every quick check.

## Quality checks

- Domain model, observability, user experience: not applicable. Only rules for the development process and message text change.
- Performance: the time spent waiting for local checks; see the numbers above.
- Security-sensitive input: none. No check goes away; some now run in CI and not locally.

## Verification

- `test_select_affected_tests.py` checks the new message, and that a file without a matching test no longer triggers a full run. The second case failed before the script changed.
- This change is itself checked by the new rule: `CCL_SKILL_BASE_REF=origin/main make test-affected`.
- An independent review and a challenge (a second review that tries to break the change); results in `evidence/`.
