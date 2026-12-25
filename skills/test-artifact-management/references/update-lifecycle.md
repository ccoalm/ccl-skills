# Updating cases without losing anything

The table under "Updating cases" in `SKILL.md` says what to change for each kind of change. This page has what goes beyond the case file: the tests of a retired case, tests without a case, and work on the same cases by several people or agents.

## A retired case and its tests

Do this in the same commit in which you write `retired (<reason>)`. Do not leave it for a later iteration.

1. **Find the tests of the case.** You must run [both searches](tc-marker-conventions.md#discovery-grep-friendly): one in the links of the last run, `test/results/tc-map.jsonl`, and one for the ID in the test code, where it can be in a marker, in a call of the helper, or in the annotation of a Playwright test.
2. **Find out whether the business code is still in use.** Use the import-graph command of the stack's dev skill, under "Deprecation cascade: is the business code still in use?", not grep alone.
   - Deleted, or gone with the feature → delete the test in the same commit.
   - Still in use → leave the test. The case may have been retired early, before the code was cleaned up. Remove the retired ID from it; otherwise the report lists it as a link to a retired case.
3. **If a test has several cases**, such as `tc("TC-SY-001", "TC-SY-002")`, and only some are retired, remove only their IDs. Do not delete the test.
4. **Remove the ID from the matrix.**

### Tests without a case

Most tests of units, boundaries and invariants have no case, so retiring one does not touch them. But if the business code itself is deleted:

1. Search all test files for tests of the deleted code that have no case.
2. Does what they test still exist?
   - No → **ask the user whether to delete them**. Never delete them on your own.
   - Yes → leave them.

## Before you change many cases at once

List the IDs that will change, and let the user confirm the list. Match rows by ID only: two rows with the same module and feature can be different cases. Afterwards, check that the diff contains exactly these rows.

Before you change a status, look at what is there. A result by hand is the only record of that test; do not empty it by accident.

## Implement the version of a case that is valid now

A test that implements an old version of a case passes, and proves the wrong thing.

- **Pin the version.** When you start to write a test, commit your own changes to the case file, and note the commit that you read (`git log -1 --format=%H -- <case file>`), in the task or the pull request.
- **Compare again before you hand over**, against the branch into which you will merge: `git fetch`, then `git diff <commit>...origin/<target> -- <case file>`. The three dots leave out your own changes. If one of your rows changed there, stop and settle the case first; do not finish the old version and repair the case afterwards.
- **If a case contradicts itself or its source**, do not write its test yet. Correct the case first.

## Several people or agents at the same time

- **Give out the cases before the work starts.** One person or one coordinating agent says who implements which IDs, in the place where the team plans its work. A mark in the case file cannot protect anything: each branch has its own copy of the file, so two people can mark the same case and not see each other until the merge. If nobody can give out the cases, one worker does them all.
- **Never take over a case that someone else is working on.** Ask them, or take another one.
- **New IDs can collide**, because `--next-id` sees only your branch. If two branches used the same one, the script stops after the merge and names both lines. Whoever merges later gives their case a new ID, in the case file, in the matrix and in the tests.
- **Solve a merge conflict row by row.** Never take one side of the whole file.

## Damaged results never replace good ones

`gen_report.py` compares each run with the last one, `test/results/last-run.json`. Keep this behavior if you change the script:

- **A suite counts as missing if its JUnit XML is damaged**: when `gen_report.py` meets XML that is truncated, has an illegal or unsupported multi-byte encoding, has an XML namespace on an element or attribute, or has a root node other than `testsuite`/`testsuites`. The existing `last-run.json` must stay then.
- **A suite outside the gate** (`matrix_gate: false`) without results is only listed as such. It must not count as a missing suite of the gate, or stop the other suites from updating `last-run.json`.
