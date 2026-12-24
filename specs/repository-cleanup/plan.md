# Repository cleanup

## Goal

Someone who opens a file in this repository finds code that is all in use, comments in English, and records that still matter. Nothing that works today changes.

## Pull requests

| Pull request | Content | Status |
| --- | --- | --- |
| 1. Code | Unused code, a test that never ran, Chinese comments | Merged as [#390](https://github.com/ccoalm/ccl-skills/pull/390) |
| 2. Documents, records and evaluation data | Remove what nothing uses, rewrite in plain English what people still read | Done in several pull requests, except for one plan that waits for [#387](https://github.com/ccoalm/ccl-skills/pull/387): [what was removed](old-records.md), [what was rewritten](rewritten-records.md) |

## Rules

- A test is removed only if an identical copy remains.
- Unused code is removed only after checking what it was written for. If a check was meant to use it, the check is added instead.
- Chinese stays where the code has to match it: trigger phrases, field names, status values, patterns and test inputs.
- Large files are not split. That would be a redesign.

## Charter for pull request 1

| Field | Answer |
| --- | --- |
| Purpose | Stop leftovers from misleading the next reader. A repeated test name hides one test, and an unused variable suggests a check that does not exist |
| Scope | `hooks/`, `scripts/`, `skills/`, `packages/` and `eval/`, except `eval/evidence/`, which belongs to pull request 2 |
| Depth | Tooling change with no new rule and no change to a trigger or a route |
| Result | Failure: `ruff` reports 23 real findings on `397de2c1` |
| Analysis | No linter runs in CI, so leftovers from refactoring stay. Adding one is a separate decision |
| Failure to avoid | Removing something that only looks unused, or losing a test |
| Stages affected | Implementation and testing |
| Evidence | Git history of each suspicious leftover, a search for every removed name, and the test suites before and after |
| Done when | The findings are gone, the same tests run, the selected suites pass, and a review and a challenge are closed |

## Test cases for pull request 1

The tests are the existing ones, because no behavior changes.

| Case | Check | Before | Expected after |
| --- | --- | --- | --- |
| Unused or repeated code | `ruff check --isolated --select F,E9 --exclude 'review_gate*.py'` on the folders in scope | 23 findings | 0 |
| No test is lost | Test names collected from the changed test files | Recorded on `397de2c1` | Same names |
| Comments changed, code did not | Syntax tree of `eval/test_skill_effectiveness_bridge.py` without docstrings | Recorded on `397de2c1` | Same tree, apart from one failure message |
| Behavior | `make test-affected` | Passes | Passes |

## Quality checks

Domain model, observability, user experience and performance are not affected: no state, request path, interface or running cost changes. The change handles no identity, money, permission or deletion.
