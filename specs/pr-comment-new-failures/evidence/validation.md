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
| `CCL_SKILL_BASE_REF=origin/main make test-affected` on commit `4885449e` | Passed. The slow suites are left to CI |
| `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` with the private list of names, on commit `4885449e` | Passed: `ccl_skill_check_clean_ok` |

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

## Reviews

An independent reviewer (Gemini) read every version of the change.

| Pass | Commit | Compared with | Findings | Result |
| --- | --- | --- | --- | --- |
| Review | `9596d9f9` | `bef4ff48` | 4 | [review.json](review.json) |
| Challenge: an attempt to break the change | `a37e6884` | `26ef6d36` | 3 | [challenge.json](challenge.json) |
| Check of everything changed since the challenge | `4885449e` | `a37e6884` | 0 | [delta.json](delta.json) |

The branch was moved to a newer `main` after the review, so commit `9596d9f9` is not in the history. Commit `04da1f43` makes exactly the same changes to `26ef6d36`.

What became of each finding:

1. **Review, P1: the comment did not mention suites outside the gate that have no results.** Correct. The comment now says how many there are.
2. **Review, P2: the save step of the GitHub template could run without a key.** Correct. It now runs only if the restore step succeeded.
3. **Review, P2: two local runs that write the same results counted as one run.** Correct. The time of writing now counts too. The second part of the finding, a new mapping of tests to cases with old results, was rejected: the test run writes both, so a new mapping comes with new results.
4. **Review, P2: the tests' stand-in for the CI systems used a fixed order of steps and did not check keys, paths and conditions.** Correct. It now takes all of them from the template.
5. **Challenge, P1: a run without any results replaced the snapshot if all its suites are outside the gate.** Correct. Such a run now leaves the snapshot as it was. So does a local run whose tests crashed and left old results without links to the cases, a case that came up while this finding was checked.
6. **Challenge, P2: the time of writing was compared in whole seconds.** Correct. It is now compared exactly. The second part of the finding, reading the run ID on more CI systems, was rejected for the reason given in the plan.
7. **Challenge, P2: a comment that does not see the CI variables removed the ID of its run from the snapshot.** Correct. The snapshot now keeps every name of its run.

Every confirmed defect has a test that fails without its fix; the breaks listed above include all of them.

**Design check.** Findings 3, 6 and 7 are all about how a run is recognized. Before the last fix, the design was therefore compared with its alternatives once more, and it was kept. The plan lists the alternatives and the reasons against them.
