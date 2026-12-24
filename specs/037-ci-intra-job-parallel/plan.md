# 037: Run the suites inside one CI job in parallel

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`, as for 035 and 036. Security posture is unchanged. Status: done, landed through PR #28 with parallel execution switched on.

This record answers two questions that the scripts refer to: why running the suites of a lane at the same time is safe (see "Why it is safe"), and why some tests match text in pure Bash instead of piping into `grep -q` (see "Two problems that the first CI runs exposed").

## The problem

After `specs/036-ci-parallel-shards/plan.md` the slowest job still took about 6.2 minutes. Run 32598844164 showed where the time went:

| Job | Total | Longest suites |
| --- | --- | --- |
| Shard 1 | 341 s | `init_policy_matrix` 239 s |
| Shard 2 | 362 s | `review_gate` 167 s, `cli_review_wrappers` 155 s |
| Fast lane | 279 s | `route_drift` 101 s, `skill_catalog` 83 s |

Most of this is waiting: process timeouts, sleeps in stubs, and independent subprocesses. `opencode_review_retry` took 85 s, and the sleeps in its script add up to 86 s, so nearly all of it is waiting. 035 and 036 had split the work into parallel jobs, but inside each job the suites still ran one after another.

**This corrects an earlier claim.** 035 and 036 recorded a floor of about five minutes, because the 251 s of `init_policy_matrix` supposedly could not be reduced. Nobody had checked that. The suite is one control run plus 16 mutants, each a separate process with its own copy of the file. In parallel it took 46 s locally.

## What changed

- **A shared runner, `scripts/run-parallel-suites.sh`,** runs the suites of a lane with a limit on how many run at once. It prints each suite's complete output in the order in which the suites were given, exits with an error if any suite fails, and lists the failed suites at the end. `SUITE_JOBS=1` runs them one by one, for debugging.
- **Both code-review shards and both regression lanes use it.**
- **`test_init_policy_matrix.sh` runs its 16 mutants in parallel.** The function that holds the assertions was not touched.
- **Two new guards run in `test-repo-gates`:** `scripts/test_run_parallel_suites.sh` tests the runner, and `scripts/test_lane_isolation.py` looks for suites that share state.

Job names stayed the same, so the required checks did not change.

**Not done:**

- Shortening timeouts or sleeps, which would change what the suites test.
- Running `test-repo-gates` in parallel. At 146 s it was not on the critical path. Some of its commands also take arguments while the runner accepts only paths, and the runner was not to get an interface for shell strings just for that.
- More shards, which gain nothing once a lane runs in parallel.

## Why it is safe

Suites in one lane may run at the same time only if none of them changes something that another one uses: fixed temporary paths, ports, `$HOME`, the global Git configuration, shared caches or files in the repository checkout. **Adding a suite that breaks this rule is a bug that the runner cannot detect.**

### The audit

The manual audit searched every member of three parallel lanes. The record does not name them, although four lanes run in parallel; the automatic check below covers all four. The audit looked for fixed `/tmp` paths, writes to `$HOME` or the global Git configuration, ports, and writes into the repository. Nothing shared was found:

| Hit | Why it is harmless |
| --- | --- |
| `/tmp/opencode-review.lock` in `test_opencode_review_concurrency.sh` | The real path is `$WORK/tmp/opencode-review.lock`, in the suite's own temporary directory |
| `/tmp/plan.json` and `/tmp/diff.patch` in `test_review_gate.sh` | Text in an expected command line; no file is written |
| `/tmp/forbidden*` in `test_cli_review_wrappers.sh` | Bait that is created only if isolation fails. The suite runs once per lane |
| `> "$REPO_ROOT/..."` in several fast suites | Each first creates its own temporary directory and clones the repository into it |
| Ports, `$HOME`, `git config --global` | No hits |

Nine members do not create a workspace of their own. All nine were checked and are read-only. (An earlier count of four was wrong.)

### The automatic check, and what it cannot do

`scripts/test_lane_isolation.py` repeats the search in CI. It reads the real list of lane members, follows the local helpers they load or run, though only two levels deep, and fails on any hit that nobody has reviewed. At the end of this work it covered 43 members in 44 files, with 21 individually reviewed lines as exceptions and none unreviewed. It tests itself on 24 planted examples. An exception that no longer matches anything also fails.

**It is a tripwire for known patterns, not proof of isolation.** A suite can build a path at run time or call any tool, and no text search can rule that out. What protects the lanes in the long run is an audit of each new member, plus CI itself, where a real conflict shows up as a flaky test.

The scanner is strict on purpose, because reviewers broke every convenient shortcut:

- **Each hit is judged on its own.** Skipping a whole line because it also contained something safe hid real problems.
- **Setting `HOME` to the workspace excuses only the lines after it,** only as a separate assignment, and only until it is set to something else. A prefix such as `HOME=... cmd` excuses nothing, not even its own line. The new value must lie under `$WORK`, `$TMP` or a `mktemp` directory. A value under a variable with a similar name, such as `$TMPDIR`, does not count, nor does a path that leaves the workspace with `..`. The scanner cannot tell whether the assignment is ever executed, for example inside a condition or a function that nobody calls. That is a known limit: such a case is listed as a reviewed exception, and the rule is not loosened for it.
- **`XDG_*_HOME` variables follow the same line-by-line rule, each for itself.** Three attempts to excuse a whole file could all be bypassed. Instead, 12 lines were listed one by one, and a new write fails the check. (Today no such line is left in the list.)
- **The only `/tmp` path that passes without a reviewed exception is a `mktemp` template with the `XXXXXX` placeholder,** because `mktemp -d /tmp/shared` and `${TMPDIR:-/tmp}/shared` are fixed paths that every suite would share.

## Two problems that the first CI runs exposed

- **`printf ... | grep -q` can fail even though the text is there.** `grep -q` exits at the first match, the writer receives SIGPIPE, and with `set -o pipefail` a successful check is reported as a failure. The bug was there before; parallel runs changed the timing and made it visible. Affected tests now match the text in Bash itself: a plain comparison, or `=~` where the pattern is a regular expression.
- **Merging `dev` into the branch hid this change's own declaration from the impact-chain gate.** The gate wants a row in the source register for every change to a skill on its list. `code-review` is on it, and a change to a skill's scripts counts as a change to the skill, so this change needed a row. The gate reported that the row was missing, and it was added. The gate also splits a branch into rounds and looks for the row within each one. A merge commit creates an extra round, and the gate then did not see the row. The branch was rebased instead of merged.

## Results

| # | Check | Result |
| --- | --- | --- |
| 1 | Suite files that `make -n test` reaches, before and after | nothing lost: 41 before, 43 after; the two new ones are the runner and its test. `test_lane_isolation.py` came later, out of the first review |
| 2 | The test of the runner | passes. It covers: every suite runs; output keeps the input order; suites really run in parallel (two suites of 2 s each must finish in under 4 s); `SUITE_JOBS=1` runs them one by one; a failing suite fails the run and is named; a missing file stops the run before any suite starts; paths never pass through a shell; an invalid job count is refused |
| 3 | Three faults planted in the runner | each fails its own assertion: "concurrency is not happening", "did not make the runner exit nonzero", "replayed in completion order, not input order" |
| 4 | `init_policy_matrix` in parallel | all 16 mutants are caught; **239 s → 45.9 s** |
| 5 | One mutant changed so that it alters nothing | fails with "flipped NOTHING" |
| 6 | The tests for lanes and registration from 036 | still pass |
| 7 | The four lanes locally, with 8 jobs | shard 1 **97 s**, shard 2 **152 s**, fast lane **169 s**, heavy lane **170 s**. One by one in CI they took 341, 362, 279 and 231 s. CI has 4 processors, so it gains slightly less |
| 8 | CI run 32619750500 on `7f764fd` | all six jobs passed: shard 2 **2m59s** (the slowest), `regression-heavy` 2m41s, `repository-gates` 2m28s, `regression-fast` 2m27s, shard 1 2m22s, `npm-packages` 53s |

The slowest job went from 6m13s to 2m59s; the target was about 3.5 minutes. Together with 035 and 036, this cut a CI run from about 19–21 minutes to about 3. The final candidate `c242212` also passed all six jobs (run 32625985915).

The test for real parallelism proved its worth while the runner was being written. The runner counted running jobs with `jobs -r | wc -l`, which counts lines of text, so one job with a long command looked like eight and everything ran one by one. `jobs -rp` counts processes.

## Reviews

Eleven chains by `codex`, `spec037-parallel-r1` to `spec037-parallel-r11`. Each chain covers one fixed version of the change (the candidate) with a review and usually a challenge, a second review that tries to break the change. Every finding about the code was accepted.

| Chain | Candidate | Main findings |
| --- | --- | --- |
| r1 | not recorded | Isolation was only described in text → the scanner. An interrupted run left child processes behind → the runner now stops whole process groups. A mutant whose process died counted as passed → each must now report a result. Missing values for `--jobs` and `--label` caused an infinite loop. A suite name beginning with a dash was read as an option |
| r2 | `0890f48c…` | Some process groups were missed when stopping. The scanner skipped whole lines. The test of the option check put the option after a suite path, where the runner no longer reads options, so it tested nothing |
| r3 | `26913616…` | More patterns the scanner missed. As this was the third round of the same kind, the claim was narrowed to "tripwire", and the named patterns were added. `timeout` is missing on macOS, and paths with spaces were miscounted |
| r4 to r7 | `42c4dbe2…`, `f5c8a6a0…`, `c3d53ee9…`, `677810ba…` | The scanner's self-test wrote into the source tree → it now uses a temporary directory. The other findings are the shortcuts listed above |
| r8 | `2b778f95…` | **A real bug in this change:** calling the assertion function in an `if` condition switches off `set -e` inside it, so a mutant that failed halfway could count as passed. It is now called as a plain command, and an EXIT trap records the result. Also: the last general rule for `XDG_*` was removed |
| r9 | not recorded | The text of the suites was not in the package sent to the reviewer, so isolation could not be checked from it. The package was extended |
| r10 | not recorded | The `mktemp` rule above, and the wrong count of members without a workspace |
| r11 | commit `c242212` | No fault in the code. The review and the challenge both wanted the lanes to stay serial until the text of all 43 suites had been reviewed independently |

### The remaining objection

This plan's completion standard had five parts: the eight checks above pass; every CI job passes, and the slowest takes about 3.5 minutes; the last chain leaves no P0 or P1 open on the exact version to be merged; the required checks do not change; and the merge waits for the user's explicit instruction.

The reviewer's last request, to review the text of all 43 suites first, could not be met in one package: the limit is 200,000 bytes and the 43 suites are far larger. What was left was a question of risk, so it went to the user with three options:

- (a) merge as it is;
- (b) merge with `SUITE_JOBS=1` and decide about parallel runs later, which gives up the whole gain;
- (c) first review all 43 suites in several packages, at a high cost.

The change was merged as in (a), with parallel runs switched on. The record does not quote the user's answer. The arguments for that were an audit anyone can rerun, a permanent check in CI, and five candidates in a row with all six jobs green. The argument against it still holds: a text search does not prove isolation.
