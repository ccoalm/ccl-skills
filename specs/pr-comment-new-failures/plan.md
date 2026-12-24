# The PR comment never lists new failures

## Problem

The three CI templates of `test-artifact-management` run the tests with `make report-run` and then post a comment built by `gen_report.py --pr-summary`. The comment should list the tests that fail now and did not fail in the last run. Instead it says on every run that nothing is new (`相比上次运行，无新增失败或修复`), even when a test has just begun to fail, and even on the first run, when there is nothing to compare with.

## Cause

`last-run.json` holds the results of one run. `make report-run` compares the new results with it and then replaces it with the new results. The comment is built by a second process, which loads the same file as "the last run". By then it holds the current run, so the run is compared with itself.

The snapshot does not say which run it belongs to, so no reader can tell "this run" from "the last run".

## Rule

The comment and the report compare a run with the run before it. The comment says that nothing is new only when that is known.

## Every place on the path of that rule

| Place | Before | Change |
| --- | --- | --- |
| Comment after `make report-run` | Compared with its own run | Compared with the run before |
| `make report` or `make report-orphans` again on the same results | The next report or comment compares the run with itself | Same comparison every time |
| Retried job | Once a failed attempt's snapshot is kept, the retry would be compared with that attempt | Compared with the run before the first attempt |
| Run in which tests have no result: a suite wrote no XML, or stopped halfway | The comment says that nothing is new, even with 0 tests | The comment says that the comparison is incomplete, and what is missing |
| Suite outside the gate (`matrix_gate: false`) without XML | The comment does not mention it | The comment says how many such suites were not compared. This is no warning, because such a suite may be left out on purpose |
| Run without any results to compare: the setup fails in a unit whose suites are all outside the gate, or a local test command crashes and the links to the cases are gone | Replaces the snapshot with an empty one, and the next run is treated as the first one. In CI this did not matter as long as failed jobs did not keep their file | Leaves the snapshot as it was |
| Failing test without a case ID, Bitable mode | Not in the snapshot, but the comment says that nothing is new | The comment says how many such tests were not compared |
| Blocking matrix check (`--matrix-drift-gate fail`) | Replaces the snapshot with results that leave out every suite with `matrix_gate: false`; the next report calls their old failures new | Does not write the snapshot |
| A snapshot that cannot be written | Silent | Warning on stderr; the exit code stays the same |
| GitHub template | `actions/cache` saves only when the job succeeds, so the results of a failed run are lost and a fixed test can never be listed | Restore and save are two steps; saving always runs; the key also contains the attempt |
| GitLab template | The cache is saved only when the job succeeds (default) | `when: always` |
| Jenkins template | Copies the snapshot of the last successful build. The workspace may keep the results of the last build, so a build whose tests do not run reports old results as its own | Copies it from the last build with artifacts; removes old results first |

## Design

The snapshot gets two new fields: `run`, with the names of the run that wrote it, and `previous`, the results that this run was compared with. If the current run wrote the snapshot, a command compares with `previous`; otherwise with `linked`, as before. So a run can write the snapshot any number of times without losing what it is compared with.

- **Names of a run.** A run has two names, and one common name makes two commands parts of the same run.
  - **Its ID** on GitHub, GitLab and Jenkins: the workflow run, pipeline or build. It stays the same when a job is retried on GitHub or GitLab, or by a `retry` step on Jenkins, although the retry writes new results.
  - **A hash of its result files** and of the time when they were written. It works without a CI system, and also when only one of the two commands sees the CI variables, for example because the other one runs in a container. Two runs that write the same content still have different names.
- **The snapshot keeps every name of a run.** If the report sees the ID and the comment does not, the comment must not remove the ID: a retried job is recognized only by it.
- **`schema_version` stays 2.** Both fields are additions. The new script reads an old snapshot as the last run, and an old script ignores the new fields. Copies of both versions can share a cache while teams update.
- **Rejected: a second file for the older snapshot.** Every template and every copy of one would have to store two files, and a retry would still lose the older one.
- **Rejected: let `report-run` write the comment text.** The comment is most needed when the report could not be published, and then there would be none.
- **Rejected: recognize a run by its results alone, or by a snapshot that is newer than the result files.** Two runs can have the same results, and the snapshot and the results can come from machines whose clocks differ.
- **Rejected: read the run ID on other CI systems too.** There is no template for them, and each has its own idea of a retry. The result files still show there that a report and a comment belong together. Only a retried job counts as another run.
- **Rejected: name a run by its commit.** A scheduled run of an unchanged commit is a new run, and Jenkins can build a new merge commit for each build.
- **Rejected: share GitLab's cache between protected and other branches** (`unprotect: true`). It would let the first pipeline of every merge request find the default branch's snapshot. But a cache is an archive: anyone who can push a branch could put files into a job that runs with the secrets of the protected branch. GitLab calls the separation a security feature. The README states the consequence: that first pipeline has nothing to compare with.

**Classification:** runtime code and templates that teams copy. The exit gate in the same script (`_compute_exit_code`) is untouched: no check passes or fails differently, so this is not a change to a shared gate.

## What the reader of the comment sees

The reader is a developer or reviewer on a pull request who wants to know which failures this change introduced. The comment is Markdown that GitHub and GitLab render; no program reads it. Two lines are new, the rest keeps its wording. They follow the comment's existing `🚨 基础设施失败` line: what happened, and the number.

| Situation | After the overview line |
| --- | --- |
| New failures or fixed tests | The lists, as before |
| None, and everything was compared | `✅ 相比上次运行，无新增失败或修复。`, as before |
| Something was not compared | `⚠ 与上次运行的对比不完整，没有参与对比的有：…` with the numbers, after the lists if there are any |
| A suite outside the gate has no XML | In addition `另有 N 个不计入门禁的套件未产出 XML，未参与对比。`, without a warning sign |
| No earlier results | Nothing |

## Quality checks

- **Business rule:** the rule above. Its state is the snapshot with `run`, `linked` and `previous`. Repeating a command changes nothing. A run leaves the snapshot as it was if a suite that counts toward the gate has no results, or if the run has nothing to compare.
- **Observability:** a snapshot that cannot be saved now prints a warning to the job log. Nothing else applies; the script has no metrics or traces.
- **User experience:** the table above, checked on the rendered Markdown.
- **Performance:** not affected. The script reads the result files once more and one small JSON file.
- **Security:** no new input decides anything; a forged snapshot could only change the comment's lists, as before. See the rejected GitLab setting.

## Acceptance

The first group goes through all three templates step by step. Commands, order, conditions, cache keys and paths come from the template; a stand-in does what the CI system would do with them.

| Situation | Comment |
| --- | --- |
| A test fails that passed in the last run | Lists it as new |
| A test passes that failed in the last run | Lists it as fixed |
| A test fails as it did in the last run | Says that nothing is new |
| First run, no snapshot | Totals only |
| First run of a new branch, `main` has a snapshot (GitHub and GitLab) | Compared with `main` |
| One suite, or every suite, has no results | Does not say that nothing is new; lists the new failures of the finished suites; the next finished run is compared with the last finished one |
| The job is retried and the test fails again | Still lists it as new |
| The job is retried and the test passes | Does not call it fixed; the next run is compared with this last attempt |
| The job fails before the tests start, before or after the last snapshot was restored, with suites inside or outside the gate | The next run is compared with the last run that had results |
| The report could not be published | Same as without that problem (GitHub template) |

The second group needs no CI system: every command of a local run, two runs with the same results within one second, a crashed run between two others, a report and a comment of which only one sees the CI variables, also when the job is retried, tests that have no result any more, a suite outside the gate without results, failing tests without a case ID in both modes, the matrix check, an old snapshot, a project's own `BUILD_TAG`, a snapshot that cannot be saved.

Each test must fail when the behavior it names is broken. What only a real CI service can show, that it accepts the templates and keeps the file, is not part of this evidence and is said so in the pull request.

**Review:** one independent review and one challenge of the committed change, and another pass over every later change.

## Not in this change

- A Jenkins rebuild gets a new build number, so it is a new run and is compared with the build before it.
- `make test` does not delete old result files. On a machine that keeps its files, a test command that crashes before it writes its results leaves the old ones in place, and the report uses them. The Jenkins template is protected by its new first step; the Makefile template needs a fix of its own.
- The Jenkins and GitLab templates write the comment to a fixed file in `/tmp`. Two builds on one machine can overwrite each other's comment.
