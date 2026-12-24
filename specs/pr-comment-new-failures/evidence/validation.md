# Checks of the fix for the pull request comment

The rule, the design and the acceptance table are in the [plan](../plan.md).

## Cause

All three CI templates run `make report-run` and then build the comment with `gen_report.py --pr-summary`. The first command ends by saving the results as `last-run.json`. The second one reads that file as the results of the last run. So the comment compared each run with itself and always said that nothing was new.

Three more defects lie on the same path:

- The GitHub and GitLab templates kept the file only when the job succeeded, and the Jenkins template copied it from the last successful build. The results of a failed run were lost, so a fixed test could never be listed.
- The comment said that nothing was new whenever it had nothing to list, even if a suite had written no results.
- The blocking matrix check replaced the file with results that leave out every suite with `matrix_gate: false`.

No test noticed. Each test called one function, and none went through the steps of a template in their order. The new tests do, so a mistake of this kind fails from now on. By the rule of the `defect-diagnosis` skill this is a complex defect: the script, the templates and the tests each had a part in it.

## The tests fail without the fix

| Script | Templates | Result |
| --- | --- | --- |
| Before the change | After the change | 33 tests fail, 5 pass |
| After the change | Before the change | 13 tests fail, 12 pass |
| After the change | After the change | All 38 pass |

The second row runs only the tests that use a template. Their stand-in for GitHub knows only separate steps for restoring and saving, so it treats the old GitHub template as if it stored nothing. The real one stored the file after a successful job.

Each of the following breaks, made one at a time in a copy of the folder, makes at least one test fail:

| Break | Failing tests |
| --- | --- |
| Script: only the result files name a run | 3 |
| Script: only the ID names a run | 5 |
| Script: the result files name a run only if there is no ID | 1 |
| Script: runs without any results share a name | 1 |
| Script: the time of writing is ignored | 6 |
| Script: a suite without a results file crashes | 1 |
| Script: a run does not recognize its own snapshot | 26 |
| Script: the earlier results are not kept | 28 |
| Script: BUILD_TAG is trusted everywhere | 1 |
| Script: the matrix check saves the snapshot | 1 |
| Script: missing suites are not mentioned | 1 |
| Script: suites outside the gate are not mentioned | 1 |
| Script: tests without a result are not mentioned | 3 |
| Script: failing tests without a TC are not mentioned | 1 |
| Script: the mode without a Bitable is treated like the other | 1 |
| Script: a failed save is silent | 1 |
| GitHub: saves only after success | 2 |
| GitHub: saves although nothing was restored | 1 |
| GitHub: key without the attempt | 1 |
| GitHub: saves before the tests | 9 |
| GitHub: does not look for the entries of the branch | 8 |
| GitHub: does not look for the entries of main | 1 |
| GitHub: a restore step without an id | 9 |
| GitLab: saves only after success | 2 |
| GitLab: does not look for the cache of main | 1 |
| GitLab: stores another file | 7 |
| Jenkins: last successful build | 2 |
| Jenkins: old results stay | 1 |
| Jenkins: removes the results after copying the snapshot | 6 |
| Jenkins: archives another folder | 6 |

## Other checks

| Command | Result |
| --- | --- |
| `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py`, as in CI | 231 passed |
| The same with the variables of GitHub, GitLab and Jenkins all set | 231 passed |
| `python3 run_pytestless.py test_gen_report.py` in the folder of the script | 230 passed, 1 failed: `test_default_author_and_version_scrub_poisoned_git_env`, which fails in the same way without this change, because the runner's stand-in for `monkeypatch` has no `chdir` |

The comment was also printed for every row of the plan's table of situations and rendered with GitHub's Markdown service, with made-up names.

## What these checks do not show

The tests use a stand-in for GitHub Actions, GitLab CI and Jenkins. They do not show that the real systems accept the templates and keep the file. The templates rely on these documented properties:

| Property | Source |
| --- | --- |
| `actions/cache` saves only when the job succeeds | [`action.yml` of `actions/cache`](https://github.com/actions/cache/blob/v4/action.yml): `post-if: "success()"` |
| A save step with `always()` keeps the file of a failed job; it gets its key from the restore step | [README of `actions/cache/save`](https://github.com/actions/cache/blob/v4/save/README.md) |
| A saved entry never changes; pull requests and pushes may both save one | [GitHub: dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching) |
| A re-run keeps its run ID and gets a new attempt number | [GitHub: variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) |
| GitLab saves a cache only when the job succeeds, unless `cache:when` says otherwise | [GitLab: CI/CD YAML reference](https://docs.gitlab.com/ci/yaml/) |
| Pipelines of a protected branch, a Maintainer or an Owner use a cache of their own (GitLab 18.4.5 or later) | [GitLab: caching](https://docs.gitlab.com/ci/caching/) |
| `lastWithArtifacts()` takes the last build that has artifacts, whatever its result; the plugin has it since version 1.42 | [Copy Artifact steps](https://www.jenkins.io/doc/pipeline/steps/copyartifact/) and the source of versions 1.41 and 1.42 |
| `BUILD_TAG` names the build, and `JENKINS_HOME` is always set | [Jenkins: variables of a build](https://github.com/jenkinsci/jenkins/blob/master/core/src/main/resources/jenkins/model/CoreEnvironmentContributor/buildEnv.properties) |
