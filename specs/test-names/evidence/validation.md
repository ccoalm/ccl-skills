# Checks of the links between tests and test cases

The rule, the design and the runs that end differently are in the [plan](../plan.md).

## Cause

Each helper recorded the name that its author expected in the result file. The tests of the report script used made-up result files with the same expectation. None of them had the output of a real tool, so no test could show that the tools write other names.

## Before and now

One small project for each tool was run with the real tool: once with the helpers, the script and the test command of commit `eee92f05`, and once with those of this change. The ID of each case says which result it must get. The numbers are the cases that got the right result. All others got no result, and before this change nothing said so.

| Tool | Cases | Before | Before, with plain folder names | Now |
| --- | --- | --- | --- | --- |
| pytest 9.2.0 | 10 | 0 | 3 | 10 |
| Go 1.26.7, `go-junit-report` 2.1.0 | 5 | 0 | 0 | 5 |
| Vitest 5.1.2 | 15 | 2 | 11 | 15 |
| Jest 30.5.2, `jest-junit` 17.0.0 | 15 | 2 | 2 | 15 |
| Dart 3.14.5, `junitreport` 2.0.2 | 11 | 0 | 0 | 11 |
| Flutter 3.50.4, `junitreport` 2.0.2 | 12 | 0 | 0 | 12 |
| Playwright 1.66.1 | 4 | 1 | 1 | 4 |

- The projects have the kinds of tests that the plan lists as lost, and the folder of the tests has a dot, a space or a hyphen in its name. The column "with plain folder names" leaves the last part out.
- The Go tests are in a package named `auth_test`. Tests in a package without this ending were already linked ([earlier checks](../../go-test-links/evidence/validation.md)).
- The earlier Dart helper has no `tcGroup`, so its project has plain groups. The guide said that Playwright tests use the TypeScript helper, so "before" does that. "Now" uses annotations.

Each project has tests with the same name in several groups, with different results, and a second file with the same tests but without cases. The test with the recorded results checks that no link counts for one of those.

## More versions, and more ways to start the tools

| Tool | Versions | Runs | Result |
| --- | --- | --- | --- |
| pytest | 7.4.4, 8.4.2, 9.2.0 | 24: all tests, one file, from a subfolder, in parallel, with `-m`, with `-k`, with the older XML format, with `--maxfail=1` | Every test is linked, and no link is lost. The runs with `--maxfail=1` stop after 2 tests, and the other 98 links are reported |
| pytest-xdist | 3.5.0, 3.8.0 | 24: the tests are spread with `load`, `loadgroup`, `loadfile` or `each`. In half of the runs, the command names some or all workers | Every case has the right result |
| Go | 1.18.10, 1.20.14, 1.21.13, 1.23.12, 1.24.13, 1.26.7 | 36: five forms of `go.mod`, and `go.work` | The package in each link is the one that `go test` prints |
| Vitest | 1.6.1, 2.1.9, 3.2.7, 4.1.12, 5.1.2 | 35: threads, processes, one worker, a filter and others | 140 links in each run, 128 with the filter. None is lost, and none is wrong |
| Jest | `jest-circus` 29.5.0, 29.7.0, 30.5.2 | 12: in one process or several, a filter, without global names | The same |
| Dart | 3.14.5 | 9: a filter, single files, a full path, other compilers and others | None is lost, and none is wrong. Only with the filter, 27 of 39 links have no result and are reported |
| Flutter | 3.50.4 | 3: all tests, a filter, `--base` of `junitreport` | The same. With the filter, 39 of 57 links have no result and are reported |
| Playwright | 1.42.0, 1.45.0, 1.66.1 | 6: with and without `testDir` and two projects | All nine cases are right: groups, skipped tests, two cases for one test, a test that passes at the second try, an annotation that is added while the test runs |

- **Other folders:** Vitest was started in nine ways with each version, with `--root`, `--dir`, projects and names. Seven link everything. The two others are under "Known limits" in the plan: all links are lost and reported, and none is wrong. Jest was started in five ways with 29.7.0 and 30.5.2, and all link everything.
- **`tc()` in the body of concurrent tests:** Vitest does not link them, says so, and fails in strict mode. With `jest-circus` 29.5.0, the link of one test counted for another. The function that prevents this came with 29.6.0, and with 29.7.0 and 30.5.2 all links are right. The page and the helper say not to do this.
- **A test that names its case twice:** in Vitest 1.6.1, 3.2.7 and 5.1.2 and in Jest 29.7.0 and 30.5.2, a test named its case in the marker and in the body, or twice in the body, or once in a body that failed at first and ran again. A second test had the same name, no case and another result. In all 15 runs, the helper wrote one link, the report listed it as unclear, and the case got no result. In pytest 9.2.0 with `pytest-rerunfailures`, a test that ran three times and names its case in the marker and in the body has one link.
- **Blanks in names:** each of these projects has eleven names, among them two that differ only in the number of blanks, and names with a tab, a line break, a blank at the start or at the end, and a no-break space. Each test has a case of its own. pytest 7.4.4 and 9.2.0, Dart and Flutter link every test to its case. In Vitest 1.6.1, 3.2.7 and 5.1.2 and in Jest 29.7.0 and 30.5.2, 18 of 22 tests are linked. The other four are a name with a line break and the same name with a blank instead, once outside and once inside of a group. The result file makes the two equal, so the report lists their links as unclear.
- **Names that contain another test:** a test can have a name such as "reads test/a_test.dart::login" or "reads tests/test_a.py::test_login". In Vitest 1.6.1, 3.2.7 and 5.1.2, in Jest 29.7.0 and 30.5.2, in Dart, Flutter and Go, and in pytest 7.4.4 and 9.2.0, one test had the first name and two cases, and another test had the second name and one case. In Vitest, Jest, Dart and Flutter, a third test had the second name too, but no case, and failed. Both cases of the first test always got its result. The report listed the link with the second name as unclear where two tests had this name. In Go and pytest, where only one test had it, its case got the right result.
- **Runs that stop early:** a file has two tests with the same name and the same case. In the same five versions of Vitest and Jest, the run stopped because of `--bail=1`, because a test ended the whole process, or because a test never ended. The result file always had the results of both tests, or no result of this file. Dart and Flutter with `--fail-fast` leave out the tests after the failure. If that is only one of the two, nothing reports it, see "Known limits" in the plan.
- **Two pytest runs in one program:** each run writes its own links.
- **Forms of `go.mod`:** Go 1.18.10 and 1.26.7 accept the path of the module bare or in double quotes, on the line of `module` or in a block, also as `module(`. Both refuse it in backquotes or single quotes, and with a closing bracket on the same line. The helper reads every form that Go accepts.
- **Merged result files:** two folders have a pytest test with the same path and name. `junitparser` 5.0.3 (external) and `junit-merge` 2.0.0 (external) keep the `<testsuite>` of each run when they merge the two files, and the report is the same as with two files. `junit-report-merger` 9.0.4 (external) puts both into one `<testsuite>`. If both tests have a link, the report then lists the links as unclear. If only one has a link, its case gets the results of both, see "Known limits" in the plan.
- **Only listing the tests, as editors do:** `pytest --collect-only` writes no links, with 7.4.4, 8.4.2 and 9.2.0. `vitest list` writes none with 5.1.2, because it only reads the files. With 2.1.9, 3.2.7 and 4.1.12 it writes the links of all tests, see "Known limits" in the plan.
- **Options of a group in Dart and Flutter:** `testOn`, `timeout`, `tags`, `onPlatform`, `skip` and `retry` on `tcGroup` give the same tests and results as on `group`. Flutter's `group` only knows `skip` and `retry`; with another option, the test file does not load, and the run fails.
- **A group that stops with an error:** Vitest and Jest then drop the whole file. Only the older Jest runner `jest-jasmine2` 29.7.0 goes on, and the tests after the group are linked.
- **Many files at once:** 16 Dart files wrote 1,600 links at the same time. All are whole. In an earlier version of the helper, 1,234 of 4,000 lines were whole after eight programs had written 500 lines each.
- **Tests in subfolders:** Vitest, Jest, Dart and Flutter were started in a subfolder of the unit in seven situations, 63 runs. Every link is in the right file.
- **Types:** `tc.ts` passes the two strict type checks in `tc_helpers/AGENTS.md` with TypeScript 5.9.3, and `dart analyze` finds nothing in `tc.dart`.

## The pages, followed step by step

The npm package was built from this change. Only with its files and with the code, the commands and the Makefile on the pages, these projects were set up in folders of their own:

- One project each for Vitest, Jest, Playwright and Dart. All cases got the right result, and no link was lost.
- One project with pytest, Go and Vitest together, in a folder with a blank in its name. `make report-run` linked all ten cases. Then a test got a new name, and only its suite was started by hand, so the old link stayed in the file. `make report` listed this link, the comment for the pull request named the number, and with `TC_SIDECAR_STRICT=1` the command failed. The next `make report-run` and a run with `--run-tests` had no lost link. With a further suite that has `matrix_gate: false` and no results, the strict run passed, also with a link of that suite. It failed as soon as a line of the links file could not be read.

## Finding the tests of a case

A project has one test for the same case in each of Python, Go, TypeScript, Playwright and Dart. The call in TypeScript is spread over four lines, as a formatter writes it, and Dart uses single quotes. The search commands were taken from the pages:

| Page | Before | Now |
| --- | --- | --- |
| `docs/auto-test-manual.md` | 2 of 5 tests | All 5 |
| `tc-marker-conventions.md` | 4 of 5, and three files that are not tests of this case | All 5, and nothing else |

## The tests fail without the fix

This change adds 97 tests, or gives them a new name. With the script and the helpers of commit `eee92f05`, 84 of them fail. The other 13 cover behavior that already worked, for example runs that must not fail, and `make test` deleting the old links. Of the older tests, four were adapted to the new format of the links, and two were replaced by the case "several links of one test".

All seven tests with recorded results fail if the results were recorded with the earlier helpers, and for Playwright as the earlier guide said.

| How the 376 tests of the report script were run | Passed | Skipped | Failed |
| --- | --- | --- | --- |
| Python 3.12.13 with pytest and Go | 376 | 0 | 0 |
| The same without Go | 356 | 20, "needs Go" | 0 |
| Python 3.11.2 without pytest, with `run_pytestless.py` | 359 | 17, "needs pytest" | 0 |

Each of the following 83 breaks, made one at a time in a copy of the folder, makes at least one test fail. Without a break, the same tests pass. For the ten breaks in the TypeScript and Dart helpers, the results of the tools were recorded again first.

**In the script:**

- a link counts although several tests have its name and not all of them have a link
- links from two folders count although they name different cases, or although only one of the folders has a result, also if that folder has several
- the tests of two folders, or of two files with the same class name, count as one test
- names that differ only in blanks count as the same, also if one of them only starts with a tab, a tab and a line break stay in a name although the XML reader makes blanks of them, or a Windows line break becomes two blanks
- pytest: two results of one test count as two tests, the same test in two result files counts as one, the class is missing, the brackets of parameters are read as part of the name, or a merged file with the tests of two folders counts as one run
- Dart: hyphens stay, the full path that Flutter writes is not known, the short name counts although the results have the full one, or links with different cases can belong to one test
- other languages: every link counts as a test of its own
- a test counts as one of pytest or of Dart because its name contains one, or the file of a link ends at the last `::` of the name instead of the first
- Jest: the blank in front of a name counts
- the IDs that a tool writes itself are ignored, every property counts as an ID, or one that has only blanks does
- a result file that belongs to two suites is read twice
- a lost link is not returned, is hidden by a lost link of the same test in another folder, is missing in the full report, in the short report or in the comment, or does not fail a strict run
- a suite outside the gate that has no results makes the run fail, or it hides all lost links, only the unclear ones, or a line that cannot be read
- the matrix check reports the links of suites that it leaves out
- the section lists all links, gives the same reason for all, does not say that a line cannot be read, or writes the name or the ID of a test without escaping it
- a line that cannot be read is dropped, a line without IDs is dropped, a line with a blank ID counts as a link, or one whose test name is empty or not text, IDs that are not a list are taken apart letter by letter, a file that cannot be read says nothing, a line that is not UTF-8 stops the script or is taken with other letters, a folder that is not text stops the script, or a line separator in a name cuts the line
- `--run-tests` keeps the old links, or goes on if it cannot delete them

**In the helpers:**

- Python: tests that the command leaves out are recorded, a call in the body stops at a blank in the name, a call outside of a test says nothing, a test that names its case again has two links, another worker of `pytest-xdist` links the markers or links them again in the body, the first worker is not known if the command names it, a run that only lists the tests writes links, or a second run in the same program has no links
- Go: the folder of the package is missing, an unknown package says nothing, a test that names its case again has two links, a test that runs twice has only one, or a comment in `go.mod` becomes part of the path
- Python, Go and TypeScript (in Vitest and in Jest): an ID written once as `TC_SY_001` and once as `TC-SY-001` gives two links to one case
- TypeScript: a test that names its case again has two links (in Vitest and in Jest), `$0` is taken from the object in the first place (in Vitest; in Jest the title is then wrong too, so the link still finds its test), or the name of a group stays after the group (in Jest; Vitest calls the groups later)
- Dart: a group does not pass on `onPlatform`, `timeout` or `skip`, or gives no reason for `skip`

## Random projects

`simulate.py` (not committed) makes up small projects with one or two folders. Each folder has a few tests, which often have the same name or names that differ only in blanks, with one case, two or none. Some tests do not run, some run twice (`-count=2` in Go) or have two results (pytest), some name their two cases in two places, and sometimes two suites run the same folder. The program writes the links and the results as each tool does, lets the script match them, and knows which test each result belongs to. Far more tests have the same name than in a real project, so the program shows when something goes wrong, not how often.

It made up 60,000 projects for each of the six tools (all but Playwright, whose results name the case themselves):

- If a test had a result, its link was never lost without a word.
- Some results went to the case of another test, and some links of tests that had not run were not reported. Each time, one of several tests with the same name had not run, or pytest had given the tests of two files the same name. The plan lists these cases under "Known limits".

The script also matched each of these projects a second time, with other names. Each name got the same addition, for example `::`, or the file and the name of a test of pytest or Dart. The result was the same each time.

In 60,000 more projects for each tool, every test had a result. With Go, Vitest, Jest, Dart and Flutter, no result went to a wrong case. With pytest, this happened only with the two files. Without them, it did not happen in 20,000 projects.

## What CI covers

CI runs pytest and Go. It does not have Vitest, Jest, Dart, Flutter or Playwright, so it reads their recorded results. A defect in `tc.ts` or `tc.dart` therefore shows in CI only after someone has recorded the results again. The contract of the helper folder asks for that after each change.

## Reviews

An independent reviewer (Gemini) read the change in six passes. The first two covered all of it. Each later pass covered what had changed since the one before.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Review | `2efdffea` | `eee92f05` | 10 | [review.json](review.json) |
| Challenge: an attempt to break the change | `15642604` | `eee92f05` | 6 | [challenge.json](challenge.json) |
| Later changes, first pass | `5a66c5a6` | `15642604` | 5 | [delta-1.json](delta-1.json) |
| Later changes, second pass | `e1db490d` | `5a66c5a6` | 2 | [delta-2.json](delta-2.json) |
| Later changes, third pass | `60d84b33` | `e1db490d` | 1 | [delta-3.json](delta-3.json) |
| Later changes, fourth pass | `0d6ecb91` | `60d84b33` | 0 | [delta-4.json](delta-4.json) |

What became of each finding:

**Review**

1. **P1: a test that names its case twice has two links, which hides a second test with the same name and no link.** Correct. The helpers now write one link for each run of a test.
2. **P1: after a group that stops with an error, the later tests keep its name.** Correct for the older Jest runner `jest-jasmine2`. Vitest and Jest drop the whole file. The helper now drops the name in every case.
3. **P2: pytest gives the tests of two files, such as `tests/a/b/test_x.py` and `tests/a.b/test_x.py`, the same name.** Correct, and it was so before this change. The result file does not tell the two apart, so this is a known limit in the plan.
4. **P2: a folder in the links file that is not text stops the script.** Correct. The script now reads it as text.
5. **P2: bytes that are not valid text are taken as other letters.** Correct. The report now says that the line cannot be read.
6. **P2: an optional suite without results hides all lost links from a strict run.** Correct. Now it hides only links whose test has no result, because they can belong to that suite.
7. **P2: `tcTest.each` no longer passes on the test context of Vitest and the `done` of Jest.** Not correct. Vitest 1.6.1, 3.2.7 and 5.1.2 give a function in `test.each` only the values of its row, also after `test.extend`. Jest 29.7.0 and 30.5.2 give it no `done` if its first parameter has a default value. This was checked without the helper.
8. **P2: `$0` and `$1` in the title of a row are wrong for `null`, lists and objects.** Correct. The helper now fills them in as Vitest does.
9. **P2: some forms of `go.mod` lead to a wrong package.** Correct for comments, which the helper now leaves out. Go itself refuses the other forms, see "Forms of `go.mod`" above.
10. **P3: `tcGroup` does not take `testOn`, `timeout`, `tags` and `onPlatform`.** Correct. Now it does.

**Challenge**

1. **P1: names that differ only in blanks count as the same test.** Correct. The script now compares names exactly, apart from the two changes that the tools make themselves.
2. **P1: `tcTest.each` and the test context of Vitest.** The same as finding 7 of the review.
3. **P1: nobody notices that a test did not run, because more links than results are accepted.** Correct for two folders with the same case. The report now lists these links. Not correct for Vitest and Jest: they write the results of all tests in a file or of none, also if the run stops early. For Dart and Flutter with `--fail-fast` or `--exclude-tags` it is a known limit in the plan.
4. **P2: `TC_SY_001` and `TC-SY-001` in one test give two links to one case.** Correct. Now they give one.
5. **P2: a line with an empty name or an empty ID counts as a link.** Correct. It is now a line that cannot be read.
6. **P3: a closing bracket on the same line, or backquotes, in `go.mod`.** Not correct. Go refuses both.

**Later changes, first pass**

1. **P2: if the links of one test are lost in two folders, the report can list only one of them.** Correct. It now lists both.
2. **P2: all kinds of blanks at the start of a name are ignored.** Correct. Now only plain blanks are, because `jest-junit` writes one in front of a test outside of all groups. The script cannot know whether such a blank belongs to the name. Two names that differ only there are reported as unclear.
3. **P2: if one folder has several results, nobody notices that the other has none.** Correct. The report now lists these links.
4. **P3: a name or an ID that is blank or not text counts as a link.** Correct. It is now a line that cannot be read.
5. **P3: `go.mod`, as in the challenge.** Not correct.

**Later changes, second pass**

1. **P3: a property `tc` in the result file that has only blanks counts as an ID.** Correct. It is now ignored.
2. **P3: `go.mod`, as in the challenge.** Not correct. Twelve forms were tried with Go 1.18.10 and 1.26.7.

**Later changes, third pass**

1. **P3: a test of another tool counts as one of Dart if its name contains `.dart::`.** Correct, and the same was true for pytest. The script now looks only at the file.

The breaks above cover every correction but one: only `jest-jasmine2` shows what happens after a group that stops with an error, and it was checked by hand.
