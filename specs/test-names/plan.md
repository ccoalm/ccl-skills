# Finding the test of a link

## Problem

A test names its test case with a small helper. The helper writes a link: the name of the test and the ID of the case. The report script then looks for a test with this name in the result file of the test tool.

1. **Many links are lost, because the tool writes the name in another way.** The test runs, its case stays "not tested", and the report only counts it among the tests that have no case. Nothing says that there was a link, not even with `TC_SIDECAR_STRICT=1`.

   | Tool | Links that get lost today |
   | --- | --- |
   | pytest | Tests in a class; tests in a folder with a dot in its name; a call in the test body if a parameter has a space |
   | Go | Tests in a package like `auth_test`; tests in a suite; tests in a folder with a dot in its name |
   | Vitest | Tests below a folder with a space in its name; rows of `.each` with `$name` (Vitest 1 to 4) or `%%` (4 and 5) |
   | Jest | Nearly all, with the command from our own page: its result file does not name the test file |
   | Dart | All |
   | Playwright | Tests in a `describe`, and all tests if `testDir` is set. The guide says that they work like the others |

2. **A link can count for a wrong test.** A link without a file counts for every test with that name, in all files. The TypeScript call in a test body writes such links. And if two folders of a project both have `src/App.test.tsx` with a test "renders", each of the two gets the cases of both.

## Rule

- A link counts only for the test that it was written for.
- If the script cannot find that test, or if several could be meant, it does not use the link and says so.

## Design

**The script translates, in one place.** The helper records the test as its tool knows it, and the folder in which this path starts:

```json
{"test": "tests/test_auth.py::TestLogin::test_ok", "root": "/work/shop", "tc_ids": ["TC-SY-001"]}
```

The script knows what each tool makes of it:

| Tool | Recorded | Class name in the result file | Name in the result file |
| --- | --- | --- | --- |
| pytest | `tests/test_auth.py::TestLogin::test_ok[a b]` | `tests.test_auth.TestLogin` | `test_ok[a b]` |
| Go, `go-junit-report` | `example.test/shop/auth::TestLogin/empty` | `example.test/shop/auth` | `TestLogin/empty` |
| Vitest | `src/auth.test.ts::Auth > login` | `src/auth.test.ts` | `Auth > login` |
| Jest, `jest-junit` with `JEST_JUNIT_CLASSNAME="{filepath}"` | `src/auth.test.ts::Auth login` | `src/auth.test.ts` | `Auth login` |
| Dart, `junitreport` | `test/my-app/auth_test.dart::Auth login` | `test.my_app.auth` | `Auth login` |
| Flutter, `junitreport` | the same | `.work.shop.test.my_app.auth` (the full path) | `Auth login` |

The helper joins the names of the groups in the same way as its tool. The script compares the names exactly, because two tests can have names that differ only in blanks. It knows two exceptions: `jest-junit` writes a blank in front of a test outside of all groups, so blanks at the start of a name do not count, and a tab or a line break in a Vitest or Jest name becomes a blank when the XML file is read. If this makes the names of two tests equal, they count as two tests with the same name, see below.

**A link is used only if it is clear.** It is not clear if

- more tests have this name than links with this ID were written: one of the tests has no link, and nobody can say which one
- several linked tests have this name, but not the same IDs: nobody can say which result belongs to which of them
- linked tests of two folders have the same path and name, and only one of the folders has a result

Each run writes `<testsuite>` elements of its own: one, or one for each test file or Go package. So the number of those that contain the name shows how many folders have a result. pytest writes several results for one test if its body and its clean-up both fail, or if a plugin runs it again. But it writes one `<testsuite>` for the whole run. So for pytest, the script compares the links with the number of these elements, not with the number of results.

**Playwright names the case in the result itself.** It writes the annotations of a test into its result file. The script takes the IDs from there, so no name has to match:

```typescript
test('login', { annotation: { type: 'tc', description: 'TC-SY-001' } }, async ({ page }) => { /* … */ })
```

This works since Playwright 1.42, also for skipped tests, for groups, with several browsers and with retries. Every other tool that can write a property `tc` for a test into its JUnit file can use it as well.

**Finding the tests of a case.** Someone who retires a case has to find its tests. The pages called the links file the authority for that, but it has no Playwright tests. Their search in the code also missed calls with single quotes and calls that are spread over several lines: with the command in the manual, 2 of 5 kinds of tests are found. Now the pages search both places, and the code for the ID alone.

**A link without a test is reported:**

- in the report, in a section of its own: the test, its case IDs, and whether no test or several have the name. The section names the usual causes
- in the comment on the pull request, with one line
- by the exit code: with `TC_SIDECAR_STRICT=1`, the run fails, except with `--fail-on=never`. A suite with `matrix_gate: false` that has no results must not make the run fail. So in such a run, links whose test has no result do not count

A line of the links file that cannot be read, or that has a blank ID or name, is a lost link too, and so
is a file that cannot be read. Until now, all of them were skipped without a word, except for a blank
ID: it counted as a case of its own.

**The links must come from the run that wrote the results.** The script counts how often a test has
written its link. If the file still has the links of an earlier run, a test without a link can look as if
it had one, and a renamed test leaves a link without a test. So `gen_report.py --run-tests` now deletes
the file first, as `make test` does.

The blocking check of the test matrix does not report lost links. It leaves out some suites, and it fails anyway if a case has no result.

**What changes in the helpers:**

| Helper | Change |
| --- | --- |
| Python | Records markers when the selection of tests is final, so tests that `-m` leaves out have no link. With pytest-xdist, only the first worker records them, so each test has one link. If pytest only lists the tests, as editors do, nothing is recorded. A call in the body keeps the whole name |
| Go | Takes the package from its folder and `go.mod`, not from the call stack. That is right for suites, for `auth_test`, and for project functions that call `Mark`. `MarkAt` is no longer needed and goes away |
| TypeScript | Asks Vitest or Jest for the test file instead of reading a stack trace, and says so if neither of them runs the test. `.each` fills in the title itself and registers one test for each row. A call in the body records the file too, and says so if it cannot tell which test is running |
| Dart | `tcGroup` records the name of the group. It now takes `testOn`, `timeout`, `tags` and `onPlatform` too, as `group` does. The path of the test file is decoded |

In every helper, a test that names a case in its marker and in its body, or that runs again, writes no
second link to it, also if it writes the ID once as `TC_SY_001` and once as `TC-SY-001`. The script
compares the number of links with the number of results, so an extra link would hide that another test
with the same name has none.

**Three more ways to write a wrong or no status.** The runs with the real tools showed them, and the
helpers now prevent them:

- Jest: `jest-junit` writes a `todo` test as passed. `tcTest.todo` registers a skipped test under Jest.
- Dart: `junitreport` counts a test as skipped only if it has a reason, so `skip: true` came out as
  passed. The helper always gives a reason.
- Dart: test files run at the same time and overwrote each other's lines, because `FileMode.append`
  moves to the end only when it opens the file. With eight writers of 500 lines each, 1,234 of 4,000
  lines were whole. The helper now appends with `>>` of `sh`. That takes about 2.3 ms for each link.

**Why `.each` fills in the title itself:** today the helper guesses how the tool will fill it in. Vitest and Jest do it differently, and Vitest has changed it between versions. If the helper does it, both names are equal in every version.

## Other ways that were rejected

- **The helper records the full path of the test file, and the script compares only its end with the class name.** That would work for every way to start the tools. But `tests/test_a.py` is also the end of `orders/tests/test_a.py`. If the test in `orders` has no result, for example because the run stopped early, its case would get the result of the other test.
- **A link without a file counts if only one test of the run has the name.** The right test can be the one that has no result. Then the case would get the result of a test in another file. So a link without a file is never used, only reported.
- **The Dart helper uses a lock file.** A lock that a stopped run leaves behind needs special cases,
  and two waiting processes can delete each other's lock.
- **Each helper writes the name as the result file has it.** Then the same rules exist four times, in four languages, and CI cannot test them for TypeScript and Dart, because it has no such tools.

## Known limits

These links are reported, not lost silently:

- Vitest does not tell a test in which folder the whole run started. The helper takes the right folder if Vitest starts in the project folder, with a `root` in its config, with `--root`, or with projects. It takes the wrong one if `--root` comes together with projects in folders of their own, or with a `name` in the config. Changing the folder first, instead of using `--root`, avoids this.
- A `tcTest` inside a plain `describe` or `group` has no name for that level. `tcDescribe` and `tcGroup` record it.
- A test that Dart or Flutter leaves out, because of `--name`, `--exclude-tags` or `testOn`, has a link
  but no result.
- `tc()` in the body of `test.concurrent`: Vitest does not say which test is running, so the helper
  reports it.
- `tcTest.each` takes arrays, not template strings. For those it throws an error.
- The Dart helper needs `sh`, which most Windows machines do not have.
- Two tests in one file with the same full name, if they do not have the same cases. In Vitest and Jest
  also if both call `tc()` in the body, because the helper knows a running test only by its name.

There is no helper for tools like Cypress and Espresso; a project can write the lines itself. Nobody has tried the helpers on Windows.

The blocking check of the test matrix keeps the links of the last run, because it leaves out some suites.
If someone then only creates the report, two tests with the same file and name can look as if each had a
link. The same happens after tests that were run by hand, or that an editor listed with Vitest 2 to 4:
there the helper cannot tell that no test will run. The last complete run has reported such a pair.

Four more cases are not reported:

- In Jest before 29.6, `tc()` in the body of `test.concurrent` gets the name of another test. The page
  and the helper forbid this use.
- Two folders of a project have a test file with the same path and a test with the same name, only one
  of the two is linked, and exactly this one has no result. Then the link counts for the other test. The
  result file does not say in which folder its tool was started. If both have the same case, one without
  a result is noticed, unless two suites run the other one. With pytest, the link counts for both tests
  if a tool such as `junit-report-merger` has put the results of both folders into one `<testsuite>`:
  that looks like one test that ran twice.
- pytest gives the tests of `tests/a/b/test_x.py` and of `tests/a.b/test_x.py` the same name, if it can
  run both files at all. If only one of the two tests has a case, this case gets the worse result of
  the two.
- Several Dart or Flutter tests in one file have the same full name, and some of them do not run, because
  of `--exclude-tags`, or because `--fail-fast` stops the run in between. The script notices this only if
  the links name different cases, or if there are fewer links than results. Otherwise the case of a test
  that did not run gets the result of those that ran. More links than results are no proof: they also
  come from a check of the test matrix, for example. Vitest and Jest write the results of all tests of a
  file, or of none.

## Runs that end differently

| Run | Before | Now |
| --- | --- | --- |
| `TC_SIDECAR_STRICT=1`, and a link finds no test, or not a clear one | Passes if the tests pass | Fails, and the report lists the link |
| The same without `TC_SIDECAR_STRICT` | Passes, and says nothing | Passes, and the report lists the link |
| `TC_SIDECAR_STRICT=1`, and the links file or a line in it cannot be read | Passes if the tests pass | Fails, and the report names the line |
| `gen_report.py --run-tests` a second time, after a case ID was removed from a test | The case still gets the result of this test | It does not |
| Tests whose links were lost | Their cases keep the old status | Their cases get the result |
| The blocking check of the test matrix, for a case that only such tests cover | Fails: the case has no result | Passes if the tests pass |

## Quality checks

- **Business rule:** a wrong link writes a wrong status into a test case, which is worse than no link. So the script uses only clear ones.
- **Observability:** a lost link is visible in the report, in the comment and in the exit code.
- **User experience:** the report names the test, the case and the usual causes.
- **Performance:** one look-up for each link.
- **Security:** the new field is a folder on the machine that ran the tests. The links file is not published, and the report does not show the folder.

## Acceptance

- For each tool in the table above, a project with the kinds of tests listed under "Problem" is run with the real tool. Every link finds its own test. Each project also has tests with the same names but without a case, and with another result, so that a wrong link shows.
- The result files and links of these runs are kept as test data, with the versions of the tools. CI tests the script with them. pytest and Go also run for real in CI.
- For each of the unclear cases above, no case gets a result, and the report, the comment and the exit code say so.
- Each test fails when the behavior it names is broken.

**Review:** one independent review and one challenge, and another pass over every later change.

## What projects have to do

Replace the helper and `gen_report.py` together. With Jest, set `JEST_JUNIT_CLASSNAME="{filepath}"` in the test command. Calls of `tc.MarkAt(t, n, …)` become `tc.Mark(t, …)`. No project is known to have a copy yet.

## Not in this change

- The set-up for pytest on the page about the helpers only starts with pytest 8.4 or newer. That has another cause and gets a fix of its own.
- `junitreport` writes a Dart or Flutter test that passes only at a second try as failed, so its case fails too.
