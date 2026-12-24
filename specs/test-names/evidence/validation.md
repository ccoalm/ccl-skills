# Checks of the links between tests and test cases

The rule, the design and the runs that end differently are in the [plan](../plan.md).

## Cause

Each helper recorded the name that its author expected in the result file. The tests of the report script used made-up result files with the same expectation. None of them had the output of a real tool, so no test could show that the tools write other names.

## Before and now

One small project for each tool was run with the real tool: once with the helpers, the script and the test command of commit `eee92f05`, and once with those of this change. The ID of each case says which result it must get. The numbers are the cases that got the right result. All others got no result, and before this change nothing said so.

| Tool | Cases | Before | Before, with plain folder names | Now |
| --- | --- | --- | --- | --- |
| pytest 9.2.0 | 7 | 0 | 2 | 7 |
| Go 1.26.7, `go-junit-report` 2.1.0 | 5 | 0 | 0 | 5 |
| Vitest 5.1.2 | 10 | 1 | 8 | 10 |
| Jest 30.5.2, `jest-junit` 17.0.0 | 10 | 1 | 1 | 10 |
| Dart 3.14.5, `junitreport` 2.0.2 | 6 | 0 | 0 | 6 |
| Flutter 3.50.4, `junitreport` 2.0.2 | 9 | 0 | 0 | 9 |
| Playwright 1.66.1 | 4 | 1 | 1 | 4 |

- The projects have the kinds of tests that the plan lists as lost, and the folder of the tests has a dot, a space or a hyphen in its name. The column "with plain folder names" leaves the last part out.
- The Go tests are in a package named `auth_test`. Tests in a package without this ending were already linked ([earlier checks](../../go-test-links/evidence/validation.md)).
- The earlier Dart helper has no `tcGroup`, so its project has plain groups. The guide said that Playwright tests use the TypeScript helper, so "before" does that. "Now" uses annotations.

Each project has tests with the same name in several groups, with different results, and a second file with the same tests but without cases. The test with the recorded results checks that no link counts for one of those.

## More versions, and more ways to start the tools

| Tool | Versions | Runs | Result |
| --- | --- | --- | --- |
| pytest | 7.4.4, 8.4.2, 9.2.0 | 24: all tests, one file, from a subfolder, in parallel, with `-m`, with `-k`, with the older XML format, with `--maxfail=1` | Every test is linked, and no link is lost. The runs with `--maxfail=1` stop after 2 tests, and the other 98 links are reported |
| pytest-xdist | 3.5.0, 3.8.0 | 12: the tests are spread with `load`, `loadgroup`, `loadfile` or `each` | Every case has the right result |
| Go | 1.18.10, 1.20.14, 1.21.13, 1.23.12, 1.24.13, 1.26.7 | 36: five forms of `go.mod`, and `go.work` | The package in each link is the one that `go test` prints |
| Vitest | 1.6.1, 2.1.9, 3.2.7, 4.1.12, 5.1.2 | 35: threads, processes, one worker, a filter and others | 140 links in each run, 128 with the filter. None is lost, and none is wrong |
| Jest | `jest-circus` 29.5.0, 29.7.0, 30.5.2 | 12: in one process or several, a filter, without global names | The same |
| Dart | 3.14.5 | 9: a filter, single files, a full path, other compilers and others | None is lost, and none is wrong. Only with the filter, 27 of 39 links have no result and are reported |
| Flutter | 3.50.4 | 3: all tests, a filter, `--base` of `junitreport` | The same. With the filter, 39 of 57 links have no result and are reported |
| Playwright | 1.42.0, 1.45.0, 1.66.1 | 6: with and without `testDir` and two projects | All nine cases are right: groups, skipped tests, two cases for one test, a test that passes at the second try, an annotation that is added while the test runs |

- **Other folders:** Vitest was started in nine ways with each version, with `--root`, `--dir`, projects and names. Seven link everything. The two others are under "Known limits" in the plan: all links are lost and reported, and none is wrong. Jest was started in five ways with 29.7.0 and 30.5.2, and all link everything.
- **`tc()` in the body of concurrent tests:** Vitest does not link them, says so, and fails in strict mode. With `jest-circus` 29.5.0, the link of one test counted for another. The function that prevents this came with 29.6.0, and with 29.7.0 and 30.5.2 all links are right. The page and the helper say not to do this.
- **Many files at once:** 16 Dart files wrote 1,600 links at the same time. All are whole. In an earlier version of the helper, 1,234 of 4,000 lines were whole after eight programs had written 500 lines each.
- **Tests in subfolders:** Vitest, Jest, Dart and Flutter were started in a subfolder of the unit in seven situations, 63 runs. Every link is in the right file.
- **Types:** `tc.ts` passes the two strict type checks in `tc_helpers/AGENTS.md` with TypeScript 5.9.3, and `dart analyze` finds nothing in `tc.dart`.

## The pages, followed step by step

The npm package was built from this change. Only with its files and with the code, the commands and the Makefile on the pages, these projects were set up in folders of their own:

- One project each for Vitest, Jest, Playwright and Dart. All cases got the right result, and no link was lost.
- One project with pytest, Go and Vitest together, in a folder with a blank in its name. `make report-run` linked all ten cases. Then a test got a new name, and only its suite was started by hand, so the old link stayed in the file. `make report` listed this link, the comment for the pull request named the number, and with `TC_SIDECAR_STRICT=1` the command failed. The next `make report-run` and a run with `--run-tests` had no lost link.

## The tests fail without the fix

This change adds 56 tests, or gives them a new name. With the script and the helpers of commit `eee92f05`, 44 of them fail. The other 12 cover behavior that already worked, for example runs that must not fail, and `make test` deleting the old links. Of the older tests, four were adapted to the new format of the links, and two were replaced by the case "several links of one test".

Of the seven tests with recorded results, six fail if the results were recorded with the earlier helpers. The seventh is Playwright, which has no helper.

| How the 335 tests of the report script were run | Passed | Skipped | Failed |
| --- | --- | --- | --- |
| Python 3.12.13 with pytest and Go | 335 | 0 | 0 |
| The same without Go | 318 | 17, "needs Go" | 0 |
| Python 3.11.2 without pytest, with `run_pytestless.py` | 326 | 9, "needs pytest" | 0 |

Each of these 35 breaks, made one at a time in a copy of the folder, makes at least one test fail. Without a break, the same tests pass.

**In the script:**

- a link counts although several tests have its name and not all of them have a link
- links from two folders count although they name different cases
- pytest: two results of one test count as two tests, the same test in two result files counts as one, the class is missing, or the brackets of parameters are read as part of the name
- Dart: hyphens stay, or the full path that Flutter writes is not known
- Jest: the blank in front of a name counts
- the IDs that a tool writes itself are ignored, or every property counts as an ID
- a result file that belongs to two suites is read twice
- a lost link is not returned, is missing in the full report, in the short report or in the comment, or does not fail a strict run
- a suite outside the gate that has no results makes the run fail, or the matrix check reports the links of suites that it leaves out
- the section lists all links, gives the same reason for all, or does not say that a line cannot be read
- a line that cannot be read is dropped, a line without IDs is dropped, IDs that are not a list are taken apart letter by letter, a file that cannot be read says nothing, a line that is not UTF-8 stops the script, or a line separator in a name cuts the line
- `--run-tests` keeps the old links, or goes on if it cannot delete them

**In the helpers:**

- Python: tests that the command leaves out are recorded, a call in the body stops at a blank in the name, or a call outside of a test says nothing
- Go: the folder of the package is missing, or an unknown package says nothing

## What CI covers

CI runs pytest and Go. It does not have Vitest, Jest, Dart, Flutter or Playwright, so it reads their recorded results. A defect in `tc.ts` or `tc.dart` therefore shows in CI only after someone has recorded the results again. The contract of the helper folder asks for that after each change.
