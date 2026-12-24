# Checks of the fix for old results and shared comment files

The rule, the decision table and the design are in the [plan](../plan.md).

## Causes

These are three separate defects, each with one cause. No test could show any of them:

- **Old results:** the deletion in `make test` was written only for the file that links tests to test cases. No test let a run crash after a good one in the same folder. The test of a crashed local run even expected the old results to stay.
- **Shared comment file:** the tests' stand-in for a CI system gave every build a `/tmp` of its own.
- **Small runner:** nothing in the repository runs it.

## Reproduction

Each defect was reproduced in a made-up project before the change, and the same script was run again after it.

**Old results.** The first run passes with 3 tests and 82% coverage. In the second one, the test command stops before it writes anything.

| | Before | After |
| --- | --- | --- |
| `make report-run`, exit code | 0 | 2 |
| `make report-run`, comment | 3 of 3 passed, 82% coverage | One suite has no results; 0 of 0 passed |
| `--run-tests`, exit code | 1 | 1 |
| `--run-tests`, comment | 3 of 3 passed, 82% coverage | One suite has no results; 0 of 0 passed |
| `--run-tests`, test cases updated in the Bitable | 3 | 0 |

**Shared comment file.** Two builds on one machine, with the real `jq` and stand-ins for `gh` and `curl`.

| | Before | After |
| --- | --- | --- |
| The second build writes its comment while the first one is about to post | The first one posts the comment of the second | Each posts its own |
| Jenkins, 40 pairs of builds started together (80 comments) | 32 right, 13 from the other build, 35 a mix of both | 80 right |
| GitLab, the same | 33 right, 8 from the other build, 39 a mix of both | 80 right |

On GitLab, the defect needs a runner with the shell executor, or a `/tmp` that is mounted into the containers. With the Docker executor, every job has a container and a `/tmp` of its own.

**Small runner.** Before the change it passed 237 of the 238 tests. `test_default_author_and_version_scrub_poisoned_git_env` failed because of the missing `chdir`. Now it passes all 257.

**Jest command.** With Jest 30.5.2 and jest-junit 17.0.0, the old command ends with exit code 0 and writes `junit.xml` to the current folder; `test/results/` does not even exist. The new one writes `test/results/junit.xml`. The Vitest command was tried too (Vitest 5.1.2) and writes the file that the table names.

## Exit codes

The decision table in the plan was filled in from runs of both versions, one for each cell. The script is a temporary one (not committed). Two of its rows changed from "pass" to "fail" and one from "fail" to "pass", all with `make report-run`.

## The tests fail without the fix

| Script, templates and runner | Result of `test_gen_report.py` |
| --- | --- |
| Before the change, commit `83064e08` | 14 tests fail, 243 pass |
| After the change | All 257 pass |

For the first row, one line was taken out of the tests: they insist on a placeholder for the result files in the Makefile template, and the old template has none.

Each of these 23 breaks, made one at a time in a copy of the folder, makes at least one test fail. Without a break, the same tests pass.

**In the script:**

- `--run-tests` deletes nothing
- it keeps the old results
- it keeps the old coverage
- it deletes the files of each suite just before that suite runs
- it goes on if a file cannot be deleted
- it ends with a traceback if a file cannot be deleted
- it does not look for a suite without a command
- it looks for one only after it has deleted the files
- the blocking matrix check deletes the files too

**In the Makefile template:**

- `clean-results` keeps the results
- it keeps the links between tests and test cases
- only `report-run` deletes the files
- only `make test` deletes the files
- `make test` deletes them in its recipe, not as its first prerequisite

**In the CI templates:**

- GitLab writes the comment to `/tmp`
- Jenkins writes the comment to `/tmp`
- Jenkins leaves the comment of the last build in the folder
- Jenkins leaves the results of the last build in the folder

**In the small runner:**

- `chdir` does not return to the old folder
- after two changes, it returns to the folder in between
- the test's own folder is deleted before the test's changes are undone
- `chdir` does not change the folder
- there is no `chdir`

The break in the blocking matrix check was not noticed at first. `test_matrix_check_does_not_replace_the_last_run` now also checks that the results of the suite outside the gate are still there.

## Other checks

| Check | Result |
| --- | --- |
| `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py`, in ten parts at the same time | 257 passed |
| The same with the variables of GitHub, GitLab and Jenkins all set | 257 passed |
| `python3 run_pytestless.py test_gen_report.py` in the folder of the script | 257 passed |
| The Makefile example for several stacks, with a stack that fails, one that crashes, all that crash, and `make -j4` (GNU Make 4.3) | The other stacks still run, the exit code is right, nothing old is left |
| `make clean-results` with the placeholder still in it | Stops with a syntax error |

## What these checks do not show

The tests use a stand-in for GitHub Actions, GitLab CI and Jenkins, and no project has used the new files yet. The templates rely on these documented properties:

| Property | Source |
| --- | --- |
| GitLab clones into a folder of its own for every job that runs at the same time | [Shell executor](https://docs.gitlab.com/runner/executors/shell/) and [configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/) |
| GitLab cleans the folder with `git clean -ffdx` before each job | [Configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/) |
| Jenkins gives builds that run at the same time different workspaces | [Pipeline: Nodes and Processes](https://www.jenkins.io/doc/pipeline/steps/workflow-durable-task-step/) |

A project can change the first two with the variables `GIT_CLONE_PATH` (external) and `GIT_CLEAN_FLAGS` (external). Then a job can find the files of another job in its folder, and the templates do not protect against that.
