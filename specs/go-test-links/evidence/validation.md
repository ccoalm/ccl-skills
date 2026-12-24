# Checks of the links of tests in subfolders

The rule, the design and the runs that end differently are in the [plan](../plan.md).

## Causes

- **Links in the wrong folder:** the helpers have written to a relative path since their first version. No test could show it: the tests of the report script work with made-up mapping files, and none of them started Go, or pytest in a subfolder.
- **Reused results:** the same gap. No test ran Go twice.
- **Example for several languages:** the example was only in the guide, and no test read it.

## The three versions compared

A made-up Go project with one test per unit, real Go 1.26.7, GNU Make 4.3 and `go-junit-report` 2.1.0. The name of the project folder has a space, and `TC_SIDECAR_STRICT=1` is set. "Before" is commit `8afd5145`. The first version is the one with the absolute path in the Makefile. `make report-run` ran twice in a row.

| Situation | Before | First version | Now |
| --- | --- | --- | --- |
| The unit is one Go module | Not linked | Linked | Linked |
| One `go.mod` for several units | Not linked | Linked | Linked |
| The module is in a subfolder of the unit | Not linked | Linked | Linked |
| The default path is also in the environment | Not linked | Linked | Linked |
| An empty path in the environment | Not linked | Linked | Linked |
| Another relative path in the environment | Not linked | Linked, but the command that writes the comment finds no link | Linked, also for the comment |
| `gen_report.py --run-tests` without make | Not linked | Linked | Linked |
| The test changes the folder first | Not linked | Linked | Linked |
| `go test .` by hand in the package folder | The link is in the package folder | Fails: the path must be absolute | Linked |
| An absolute path in the environment | Linked, in that file | Linked, in the default file | Linked, in that file |
| A package outside the folder of the unit | Not linked | Linked | Fails and says why |
| The same, and the folder above is a unit too | Not linked | Linked | Not linked: the link is in the file of the unit above |
| No config file | The link is in the package folder | Fails: the path must be absolute | Fails and says why |

One unit starts the tests of a second one. "Apart" means that each unit has its own links in its own file.

| How the second unit is started | Before | First version | Now |
| --- | --- | --- | --- |
| With make and a Makefile of the same version | Not linked | Apart | Apart |
| With make and the earlier Makefile | Not linked | Both in the file of the first unit | Apart |
| With make and a Makefile that sets no path | Not linked | Both in the file of the first unit | Apart |
| With `gen_report.py --run-tests` | Not linked | Both in the file of the first unit | Apart |

One `go test ./...` runs the tests of two units, and both units have a case `TC-1`. The test of the inner unit fails:

| Version | Report of the outer unit |
| --- | --- |
| Before | Neither test is linked |
| First version | Both tests are linked to its case `TC-1`, so the failure of the other unit counts for it |
| Now | Only its own test is linked. The report lists the test of the inner unit as not linked |

The page on the helpers has a line for the Makefile of a unit whose tests or config are elsewhere, `TC_SIDECAR := $(or $(TC_SIDECAR),$(CURDIR)/test/results/tc-map.jsonl)`:

| Situation | Now, with this line |
| --- | --- |
| A package outside the folder of the unit | Linked |
| A config at another place | Linked |
| An absolute path in the environment | Linked, in that file, also for the comment |
| A relative path in the environment | Fails and says why |
| The unit also starts a second unit, with `env -u TC_SIDECAR $(MAKE) -C inner test` | Apart |
| The same without `env -u TC_SIDECAR` | Both units use the file of the first one, and the second unit deletes the links of the first. The page warns about this |

## Other languages

Each test runner was started in a subfolder of the unit, in seven situations: no path, an empty path, a relative path, an absolute path, no config above, a unit inside another unit, and below a folder that cannot be read. In all of them, the link is in the right file:

| Language | Tools |
| --- | --- |
| TypeScript | Vitest 1.6.1, 2.1.9, 3.2.7, 4.1.12 and 5.1.2; Jest 29.7.0 and 30.5.2; Node 26.7.0 |
| Dart | `test` 1.34.0 with Dart 3.14.5; Flutter 3.50.4 |

The TypeScript project also links a test in its body, after the test changed the folder. The earlier helpers were tried with Vitest 5.1.2, Jest 30.5.2 and Dart. With an absolute path, the links are in the right file. Without a config above, the Dart helper is right too. In all other situations at least one link is in another file, or the run fails.

`tc.ts` passes the two strict type checks in `tc_helpers/AGENTS.md` with TypeScript 5.9.3, and `dart analyze` finds nothing in `tc.dart`.

The Python helper was started in a subfolder with pytest 7.4.4, 8.0.2, 8.1.2, 8.2.2, 8.3.5, 8.4.2 and 9.2.0, and with pytest-xdist for 7.4.4, 8.4.2 and 9.2.0. A marker, a call in the body after a change of the folder, and a skipped test are all linked. The Go helper links with Go 1.18.10, 1.20.14, 1.21.13, 1.23.12, 1.24.13 and 1.26.7.

## Many packages at the same time

60 packages wrote 2,400 links in one `go test` run, three times. Each time all 2,400 lines were whole, and none was missing.

## Real tools

A unit with one Python, one Go and one TypeScript test was set up from the example on the Makefile page, with the real helpers and real tools: pytest 9.2.0, Go 1.26.7, `go-junit-report` 2.1.0 and Vitest 5.1.2. Only `lark-cli` was a stand-in.

- The blocking check of the test matrix passes in a fresh checkout.
- `make report-run`, twice in a row, links all three tests. There is one mapping file.
- If the name of the project folder has a space, the TypeScript test is not linked. The TypeScript helper takes the name of the test file from a stack trace and stops at the space. The plan names this group of defects under "Not in this change".

## The tests fail without the fix

| Helpers, script and pages | The 31 tests of this change |
| --- | --- |
| Before the change, commit `8afd5145` | 30 fail, 1 passes |
| After the change | All pass |

The one that passes covers behavior that already worked. All 286 tests of the report script pass, with pytest and with the small runner.

Each of these 34 breaks, made one at a time in a copy of the folder, makes at least one test fail. Without a break, the same tests pass.

**In the Go helper:**

- a relative path leads to the package folder, as before
- the folder is read only when the test runs
- the search takes the unit farthest up (tried against two tests)
- an empty path is used as it is
- the path in the environment is ignored
- an absolute path is put below the folder of the unit
- outside of a unit: it writes into the package folder, says nothing, only logs in strict mode, or fails in every mode

**In the Python helper:**

- a relative path leads to the folder in which pytest starts, as before
- the folder is read only when the test runs
- the search takes the unit farthest up
- an empty path is used as it is
- the path in the environment is ignored
- a folder that cannot be read stops the tests
- outside of a unit it records nothing

**In the pages:**

- Makefile template: an empty path stays empty, the path in the environment is ignored, the path is not exported, it has no quotes where the file is deleted, or the links of the last run stay
- Go command: `-count=1` is missing
- page on the helpers: the line for special cases has a relative path, or it ignores the path in the environment; the command that starts another unit keeps the variable
- example for several languages: a file for each language, make stops at the first language that fails, the links of the last run stay, or `make test` leaves out one language

**In the script:** an empty path is used as it is.

**In the test file:** it uses a mark, or a fixture, that the small runner does not know.

## What CI needs

The new tests start Go and pytest. In CI they fail if one of them is missing, so that CI cannot skip them silently. Outside CI they are skipped then.

`run_pytestless.py` runs the same tests on machines without pytest, with a stand-in that has only what these tests use. All tests, run with it outside CI without pytest and Go:

| Stand-in for pytest | Result |
| --- | --- |
| Without `skip`, as before | 261 pass, 25 fail |
| With `skip` | 264 pass. 15 are skipped because they need Go, and 7 because they need pytest |

Three tests cover this. One runs a small sample. One compares the names that the tests use of `pytest`, `monkeypatch` and `capsys` with those that the stand-ins have. One starts every test of the file with an empty body, so a mark or a fixture that the stand-in does not know makes it fail. Five breaks of the runner were made one at a time, and each makes at least one of them fail: a test can catch the skip, a skip counts as a pass, it counts as a failure, its reason is lost, and the stand-in has no `skip`.

## The three corrections in the pages

- **One login per machine:** with a temporary home folder and two made-up apps, the second `lark-cli config init` replaced the first app in the same file.
- **`.gitignore`:** in a made-up repository, `git check-ignore` does not find `web/test/results/x.xml` when the line is in the root folder. It does when the line is in `web/`.
- **Jenkins plugins:** the template uses the steps `junit` and `copyArtifacts` with `lastWithArtifacts()`. The README of the CI templates already asked for Copy Artifact 1.42 or later.

## Reviews

An independent reviewer (Gemini) read both versions of the change.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| First version: review | `2a89ca37` | `8afd5145` | 4 | [first-version-review.json](first-version-review.json) |
| First version: challenge, an attempt to break the change | `125577be` | `8afd5145` | 4 | [first-version-challenge.json](first-version-challenge.json) |
| First version: check of everything changed since the challenge | `200aafc0` | `125577be` | 3 | [first-version-delta.json](first-version-delta.json) |
| This version: review | `b93a551e` | `cd00cb01` | 2 | [review.json](review.json) |
| This version: challenge | `c3234d26` | `cd00cb01` | 1 | [challenge.json](challenge.json) |

The commits of the first version are not in the history, because this version replaced it. In one of its result files, `first-version-challenge.json`, two backticks are written as `\u0060`, so that the check of file references does not read them; the content is the same.

What became of the findings on the first version:

1. **All three passes, P1: another unit that the first one starts gets its absolute path.** Correct. The Makefile no longer sets an absolute path.
2. **All three passes, P1: with a path in the environment, `make report-run` and the command that writes the comment can use different files.** Correct. Both now use the path in the environment, and a relative one starts in the same folder for both.
3. **Review, P2: the script used an empty path as it is.** Correct. It now counts as none.
4. **Review, P2: `-count=1` and the clean-up were missing in the update steps.** Correct. Both are in the steps now.
5. **Challenge, P2: the update steps could lead to a relative path in the Makefile, and a space in the name of the project folder broke the line that deletes the old links.** Correct. The steps no longer put a path into the Makefile, so neither can happen. The template has quotes around the path.
6. **Challenge, P2: the small runner stopped when Go was missing.** Correct. It now skips such a test.
7. **Last check, P2: nothing showed when the tests use something that the small runner does not know.** Correct. Two tests now cover this.

What became of the findings on this version:

1. **Review, P2: the Makefile line for special cases dropped a path that was set in the environment, and the other unit got an empty value instead of none.** Correct, both parts. The page has a new line and a new command. The review read the version before this fix, and the challenge the one after it.
2. **Review, P2: the table that says what an existing Makefile lacks leaves out two lines of earlier versions.** Correct, not changed. It only concerns a Makefile copied from an earlier version, and no project is known to have one. The owner of the repository decided on 2026-12-24 that such copies need no further care.
3. **Challenge, P3: the test that starts another unit also passes if the page gives that unit an empty value instead of none.** Correct, not changed. With the template of this version, both do the same: the second unit deletes the links of its last run and writes to its own file. Only the line of an earlier Makefile, `TC_SIDECAR ?= …`, keeps an empty value, and then the old links stay. The command on the page is right in both cases.
