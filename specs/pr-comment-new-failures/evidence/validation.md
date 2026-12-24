# Checks of the fix for the pull request comment

The rule, the design and the acceptance table are in the [plan](../plan.md).

## Cause

All three CI templates run `make report-run` and then build the comment with `gen_report.py --pr-summary`. The first command ends by saving the results as `last-run.json`. The second one reads that file as the results of the last run. So the comment compared each run with itself and always said that nothing was new.

Four more defects lie on the same path:

- The GitHub and GitLab templates kept the file only when the job succeeded, and the Jenkins template copied it from the last successful build. The results of a failed run were lost, so a fixed test could never be listed.
- The comment said that nothing was new whenever it had nothing to list, even if a suite had written no results.
- A run without results to compare, for example because its setup failed, replaced the file with an empty one. The next run then counted as the first one.
- The blocking matrix check replaced the file with results that leave out every suite with `matrix_gate: false`.

No test noticed. Each test called one function, and none went through the steps of a template in their order. The new tests do, so a mistake of this kind fails from now on. By the rule of the `defect-diagnosis` skill this is a complex defect: the script, the templates and the tests each had a part in it.

## The tests fail without the fix

| Script | Templates | Result |
| --- | --- | --- |
| Before the change | After the change | 39 tests fail, 6 pass |
| After the change | Before the change | 15 tests fail, 16 pass |
| After the change | After the change | All 45 pass |

The second row runs only the tests that use a template. Their stand-in for GitHub knows only separate steps for restoring and saving, so it treats the old GitHub template as if it stored nothing. The real one stored the file after a successful job.

Each of these 34 breaks, made one at a time in a copy of the folder, makes at least one test fail. Without a break, the same tests pass.

**In the script:**

- only the result files name a run
- only the ID names a run
- the result files name a run only if there is no ID
- runs without any results share a name
- the time of writing is ignored
- the time of writing is rounded to seconds
- a suite without a results file crashes
- a run does not recognize its own snapshot
- the earlier results are not kept
- a run keeps only the names of its last command
- a run without any results saves a snapshot
- an empty snapshot replaces one with results
- BUILD_TAG is trusted everywhere
- the matrix check saves the snapshot
- missing suites are not mentioned
- suites outside the gate are not mentioned
- tests without a result are not mentioned
- failing tests without a TC are not mentioned
- the mode without a Bitable is treated like the other
- a failed save is silent

**In the GitHub template:**

- saves only after success
- saves although nothing was restored
- uses a key without the attempt
- saves before the tests
- does not look for the entries of the branch
- does not look for the entries of main
- has a restore step without an id

**In the GitLab template:**

- saves only after success
- does not look for the cache of main
- stores another file

**In the Jenkins template:**

- copies the snapshot of the last successful build
- does not remove old results
- removes the results after copying the snapshot
- archives another folder

## Other checks

| Command | Result |
| --- | --- |
| `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py`, as in CI | 238 passed |
| The same with the variables of GitHub, GitLab and Jenkins all set | 238 passed |
| `python3 run_pytestless.py test_gen_report.py` in the folder of the script | 237 passed, 1 failed: `test_default_author_and_version_scrub_poisoned_git_env`, which fails in the same way without this change, because the runner's stand-in for `monkeypatch` has no `chdir` |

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
