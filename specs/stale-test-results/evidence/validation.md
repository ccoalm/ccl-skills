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

## Runs on a real Jenkins and a real GitLab

The tests use a stand-in for the CI systems. It would not notice a mistake that only the real system sees, such as a plugin option that does not exist. So the Jenkins and GitLab templates also ran on the real systems:

- Jenkins 2.580.3 with version 805 of the Copy Artifact plugin
- GitLab 19.7.0 with a runner that uses the shell executor

Both ran in containers without a connection to the internet. The project was made up; its script, Makefile and CI file came from the templates. The stand-ins were `npm`, `lark-cli`, on Jenkins also `gh`, and on GitLab also `apt-get`. On GitLab, the comments went to real merge requests and were read back from there. The scripts for these runs are temporary ones (not committed).

| Run | What the comment says on both systems |
| --- | --- |
| One test fails | Lists the test as a new failure |
| The test command crashes | One suite has no results, and the comparison is incomplete. No results of an earlier run |
| All tests pass | Lists the test as fixed |
| `npm i` fails before the tests | One suite has no results |
| One test fails | Lists the test as a new failure |
| Two builds at the same time: one passes, in the other one a test fails | Each build posts its own comment |
| The same two builds with the files from before the change, commit `83064e08` | **The build that passed posts the comment of the other one** |

Builds that ran at the same time had a folder each. In no run did the tests find a result file or a comment of an earlier run; they only found the snapshot that the template restores.

## What these checks do not show

No project has used the new files yet. This change does not touch the GitHub template, and that one has only run with the stand-in. The templates rely on these documented properties, and the runs above showed all three:

| Property | Source |
| --- | --- |
| GitLab clones into a folder of its own for every job that runs at the same time | [Shell executor](https://docs.gitlab.com/runner/executors/shell/) and [configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/) |
| GitLab cleans the folder with `git clean -ffdx` before each job | [Configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/) |
| Jenkins gives builds that run at the same time different workspaces | [Pipeline: Nodes and Processes](https://www.jenkins.io/doc/pipeline/steps/workflow-durable-task-step/) |

A project can change the first two with the variables `GIT_CLONE_PATH` (external) and `GIT_CLEAN_FLAGS` (external). Then a job can find the files of another job in its folder, and the templates do not protect against that.

## Reviews

An independent reviewer (Gemini) read both versions of the change.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Review | `33d804ff` | `83064e08` | 5 | [review.json](review.json) |
| Challenge: an attempt to break the change | `2dab804c` | `83064e08` | 0 | [challenge.json](challenge.json) |

What became of each finding:

1. **Review, P2: the update steps did not say in which folder Jenkins deletes the old results.** Partly correct. All older versions of the template already run this stage in the unit's folder, so a project with a copy would have got it right. The step now names the folder anyway.
2. **Review, P2: the update steps for the Makefile left out two states of older Makefiles.** Correct. The step now points to the table that lists all of them.
3. **Review, P2: on Jenkins, the comment file stays in the project's folder.** Correct. The first step of the next build now deletes it.
4. **Review, P2: the small runner went back through every folder that a test had changed to, and failed if one was gone.** Correct. It now returns straight to the first one, and deletes the test's own folder last.
5. **Review, P3: `--run-tests` deleted the old results before it noticed that a suite has no command.** Correct. It now stops before it deletes anything.

Findings 3, 4 and 5 each have a test that fails without the fix; the breaks above include them. Findings 1 and 2 are about text and have no test.
