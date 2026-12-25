# Old results in reports, and other builds' comments

## Problem

`test-artifact-management` gives projects a report script, a Makefile template and CI templates to copy. Three defects are left in them. The first two were written down as open when the comparison with the last run was fixed ([that plan](../pr-comment-new-failures/plan.md)).

1. **A run can report the results of the run before it.** `make test` deletes only the file that links tests to test cases. If the test command crashes before it writes its results, or a build step before it fails, the old result files are still there. `make report-run` then reports them, with the old coverage, as the results of this run. If the last run passed, this one passes too, although no test ran. `gen_report.py --run-tests` deletes nothing at all, and after a crash it writes the old results to the test cases in the Bitable once more.
2. **A pull request can get the comment of another build.** The Jenkins and GitLab templates write the comment to a file in `/tmp` whose name never changes. Two builds on one machine overwrite each other's file.
3. **`run_pytestless.py` fails a test that it exists to run.** It runs `test_gen_report.py` without pytest, and its stand-in for `monkeypatch` has no `chdir`. Nothing in the repository runs it, so nobody noticed.

## Rule

A run reports only results that it has written itself, and a build posts only its own comment.

## Every place on that path

| Place | Before | Change |
| --- | --- | --- |
| `make test`, followed by `make report` | Deletes only the links | The new target `clean-results` deletes the links and every file that the test command writes |
| A step before the tests fails | Deletes nothing, because the deletion is part of the recipe of `test` | `clean-results` is the first prerequisite of `test` |
| `make report-run`, if an old file cannot be deleted | It ignores that `make test` failed, and would report the old file | `clean-results` is a prerequisite of `report-run` too, so make stops before the report |
| `gen_report.py --run-tests` | Deletes nothing | Deletes the result and coverage files of all suites before the first suite runs, and stops if it cannot. If a suite has no command, it stops before it deletes anything |
| Blocking matrix check | Moves the old results away. If a suite writes none, it puts them back and fails | None |
| GitHub template | Starts in a clean folder and writes the comment in the unit's folder | None |
| GitLab template | The runner cleans the folder before each job. The comment is in `/tmp` | The comment is in the unit's folder |
| Jenkins template | Deletes old results in its first step. The comment is in `/tmp` | The comment is in the unit's folder. The first step deletes the comment of the last build too |
| Example for several stacks in `docs/auto-test-manual.md` | Deletes only the links. It stops at the first stack that fails, so the old results of the others stay | Deletes the results of all stacks and runs all of them |
| Jest command in the Makefile page | Writes the results outside `test/results/`, where the report does not look | Writes them to `test/results/junit.xml` |

## When a run passes

**Classification:** runtime code and templates that teams copy. Their exit code decides whether a merge request may be merged, so this is also a change to a shared check. The rule for the exit code (`_compute_exit_code`) stays as it is; what changes is which results it sees. Both versions were run for every row, except the build step with `--run-tests`, which does not go through make.

| Second run | `make report-run` before | after | `--run-tests` before | after |
| --- | --- | --- | --- | --- |
| All tests pass | pass | pass | pass | pass |
| A test fails | fail | fail | fail | fail |
| The tests crash, the last run passed | **pass** | **fail** | fail | fail |
| The tests crash, the last run failed | fail | fail | fail | fail |
| The tests crash, there are no old files | fail | fail | fail | fail |
| A build step before the tests fails, the last run passed | **pass** | **fail** | – | – |
| A suite outside the gate (`matrix_gate: false`) crashes, there are no old files | pass | pass | fail | fail |
| A suite outside the gate crashes, it passed last time | pass | pass | fail | fail |
| A suite outside the gate crashes, it failed last time | **fail** | **pass** | fail | fail |

The last row becomes less strict. With `make report-run`, a suite outside the gate that has no results does not make a run fail; the comment only says that it is missing. The first of the three rows shows that this was already so where no old file was left.

## Design

- **The team lists the files in `clean-results`.** They are the files in the test command right below it.
  - Rejected: `rm -f test/results/*.xml`. It would also delete the results of suites that run separately, such as device tests.
  - Rejected: `rm -rf test/results`. It would also delete `last-run.json`, and there would be nothing to compare with.
  - Rejected: take the list from the config. The config also has the suites that run separately.
  - Rejected: let the report skip files that are older than the run. The report is a command of its own and does not know when the tests started.
- **`--run-tests` deletes all files before the first suite**, not the files of each suite just before it runs. One command may write the files of several suites.
- **The comment stays in the unit's folder**, as in the GitHub template. GitLab and Jenkins give every build that runs at the same time its own folder. Jenkins can also use a folder again for a later build, so its template deletes the old comment first: the tests of that build should not find a file that is not part of the project.
  - Rejected: `mktemp`. It needs more lines in every copy.
  - Rejected: `test/results/`. Jenkins stores this folder with the build. A build that stops in its first step would then have stored something, and the next build would look there for the last snapshot and find none.

## Quality checks

- **Business rule:** the rule above. Deleting is safe to repeat. Nothing is restored after a crash, because the snapshot of the last run is a file of its own and stays.
- **Observability:** the report and the comment now name the suite without results. Before, the only sign of the crash was in the job log.
- **User experience:** the comment for a run without results already exists. It is only shown where it was missing before.
- **Performance:** not affected; a run deletes a few files.
- **Security:** no new input. The files that are deleted come from the project's own config and Makefile, which already name the commands to run.

## Acceptance

- Every row of the table above, and the comment that goes with it, with both ways to run.
- `make test` followed by `make report`, after a crash and after a failed build step.
- An old file that cannot be deleted: the run fails and publishes nothing.
- A suite without a command: `--run-tests` says so and stops, and the old results are still there.
- Results that one suite's command has just written for another suite stay.
- The blocking matrix check leaves the results of suites that it does not run.
- A test case ID that was removed from a test is not linked any more after `make test`.
- Two builds on one machine, for each of the three templates: the second one writes its comment while the first one is about to post. Each posts its own.
- A later Jenkins build in the same folder finds neither the results nor the comment of the last one.
- The small runner runs all tests of `test_gen_report.py`. After each test it goes back to the folder that it came from, before it deletes the test's own folder.

Each test must fail when the behavior it names is broken.

**Review:** one independent review and one challenge of the committed change, and another pass over every later change.

## What projects have to do

They have copies of these files, so the fix reaches them only when they update the copies. The list, together with the steps of the earlier fix, is in the [README of the CI templates](https://github.com/ccoalm/ccl-skills/blob/d60a0633b30e86a5bdaa81386d9e6919f715b397/skills/test-artifact-management/references/ci_templates/README.md#updating-a-project-that-copied-these-files-earlier).

## Not in this change

`--run-tests` still does not delete the file that links tests to test cases, because a unit with several stacks builds that file in `make test`. A test case ID that was removed from a test therefore stays linked until the next `make test`. The config page now says so.
