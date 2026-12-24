# 040: The code-review test suite left processes running

Status: implemented and reviewed; landed through PR #32. `specs/046-abort-leak-baseline-invariants/plan.md` later changed how leg 2 of the probe reaches its verdict.

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`. The change is in the test harness `skills/code-review/scripts/test_review_gate.sh`, on the critical path of CI. Because this is a shared gate, an independent review was mandatory; a green local run could not replace it.

## The problem

A process called `claude_review.sh --timeout 5` was found alive after **39 hours**. Its parent was gone (ppid 1), and it ignored SIGTERM; only SIGKILL ended it. It was not a real reviewer but the fake one that the test suite uses.

A complete run of the suite leaves nothing behind. The process leaks only when the *controller* (`review_gate.py`) dies before its own timeout handling runs. This was reproduced on `f2bb7b9` by finding the fake reviewer of the case `process-group-timeout`, killing its real parent, and then killing the suite. Interrupting the suite with SIGINT or SIGTERM, or killing the wrong controller, did not reproduce it.

## Why it happened

1. The controller starts each reviewer wrapper in its own session (`start_new_session=True`), so that it can stop the whole group. That is right, but a signal sent to the suite or the terminal then never reaches the wrapper.
2. In the `hang` case, the wrapper and its child shell ignore SIGTERM on purpose.
3. So only the controller could stop them. If it dies first, because CI cancels the job, an outer timeout fires or the host goes to sleep, nothing else will.
4. The suite's own cleanup covered one other process and ran only on EXIT, not on INT, TERM or HUP.
5. The `hang` loop had no end. A similar helper in the same file, `escaped_hang`, stops after 300 s; this one did not, and so it could live for 39 hours.

## The fix

| # | Change | What it covers |
| --- | --- | --- |
| F1 | The `hang` loop ends after 300 s in both stubs, the fake Claude reviewer and the fake fallback reviewer. `REVIEW_GATE_TEST_HANG_SECONDS` overrides that | Everything, including SIGKILL, when no cleanup can run |
| F2 | The suite finds and stops its own processes on EXIT, INT, TERM and HUP: first the group, then single processes | Ctrl-C, a TERM from the harness, a canceled CI job |
| F3 | On exit, the suite waits up to 10 s for its processes to end, because the wrappers of the last cases may still be exiting, and fails if any is still alive after that. Zombies do not count. It names each process | A leak now turns the suite red |

F1 and F2 are both needed: F2 cleans up at once where it can run, and F1 limits the damage where it cannot. The controller itself was correct and was not changed.

### How the suite recognizes its own processes

A process counts as the suite's own if either of two signs matches: it belongs to a process group recorded when a stub started, or its command line contains the suite's private work directory. Each alone misses some: the group misses a process that has left it, and the path misses a bare `sleep 999`. An earlier version kept a list of wrapper pids instead of groups and missed each wrapper's child shell.

Pids and group ids are reused by the operating system, so a stored id is never trusted on its own:

- **A group is stopped only if its leader is alive, has the recorded start time, and has the suite's work directory in its command line.** The start time alone is not enough, because `ps` gives it in whole seconds.
- **If the leader is gone, the group is reported but not stopped.** A false report costs one red run; killing an unrelated process group is far worse.
- **If the start time does not match, the record is dropped.**
- **Before each case, `reset_case` drops the record of every group that has no living member,** so an outdated record lasts for one case at most.
- **Ownership is checked again right before each signal.**

**Accepted limits.** A process that leaves its group with `setsid` and has no private path in its command line cannot be recognized with portable tools. On Linux that would need cgroups or a PID namespace; macOS has no equivalent, and either would go far beyond the job of a test harness. The `escaped_hang` helper leaves its group in this way on purpose. Its pid and start time are recorded separately and are part of F3. Also, the shell cannot check a process and signal it in one step, so a very small gap remains between the two.

### Considered and dropped

The first idea was to add an assertion that the wrapper itself is dead, next to `hang_child_gone`. The control run disproved it. In a normal run the wrapper always dies, and the existing assertion is the stronger one, because the controller does not know the child's pid and can reach it only through the group. The `escaped_hang` case does check the wrapper and not its child, but it is no model to copy: its child must still be alive, to prove that the controller did not wait for the pipe. So the suite got one check for all cases instead, F3.

## Expected behavior

| Situation | Result |
| --- | --- |
| The suite runs to the end | Green, F3 passes, no process left |
| SIGINT or SIGTERM halfway through | The suite ends, running wrappers and their groups are killed, and no process is left after the exit |
| The whole tree gets SIGKILL | Orphans exist, but end by themselves within the limit; none may survive for hours |
| The controller handles a normal timeout | The existing assertions stay green and are not relaxed |
| Any process the suite started is still alive, including one whose command line contains no path of this run | Red, naming each pid with its `ps` line |

## The probe

`skills/code-review/scripts/test_review_gate_abort_leak.sh` interrupts a real run of the suite. Both legs wait until the target wrapper is running and kill its controller. Then they confirm that the controller is gone and that the wrapper has been handed over to PID 1. If that does not happen within 10 s, the leg fails as a setup error. This has to be confirmed, because `kill` returning does not mean that the process is dead. Leg 2 kills the suite's group next and might take the controller with it; every assertion would then pass although the required order never happened.

- **Leg 1, an interrupt that can be trapped:** SIGTERM to the suite. The leg passes only if the wrapper's group has no living member (zombies do not count) and no process with the probe's private path is left. One run is enough, because both stubs share the same cleanup code.
- **Leg 2, an interrupt that cannot be trapped:** SIGKILL to the whole tree, so that no cleanup can run. The leg first asserts that the wrapper is still alive and is not a zombie, which proves that nothing else stopped it, and then that it ends through its own limit. This leg runs once per stub, because each stub has its own limit.

The probe, too, sends a signal only to a process that it has proved to be its own:

- **The controller.** Its pid must be a number above 1, it must still be the parent of the wrapper, and its command line must contain the probe's private directory. Otherwise the probe sends no signal, because in a root container it might hit PID 1.
- **The suite.** Every signal goes through `signal_suite`, which first proves that the pid still runs this suite's script, still leads the recorded group and has the recorded start time. The private directory cannot prove this, because the only group member that carries it, the controller, has just been killed.
- **Processes left over at the end.** The probe's cleanup finds them by the private directory in their command line and checks that again right before each signal. It signals a whole group only while a living process in that group still has the directory in its command line; every other process is signaled on its own.

## Results

| Check | Result |
| --- | --- |
| Complete run of the fixed suite | green, nothing left, 2m34s (2m31s before) |
| Leg 1 on the old suite | fails: the wrapper is still alive after 30 s with ppid 1 |
| Only the INT, TERM and HUP traps removed | only leg 1 fails |
| Only the 300 s limit removed | only leg 2 fails. With just the fallback stub's limit removed, only the fallback run fails |
| Controller changed so that it stops no process | F3 fails and names three wrappers; the cleanup on EXIT still removes all of them |
| The same, plus a bare `sleep 999` | F3 names the `sleep 999`, found through its group |
| Both cleanups of the escaped helper removed | F3 names that helper |
| A group member without a path in its command line, and a cleanup that does not kill the group | both legs fail and name the survivor; the old check, of the wrapper's pid alone, would have passed |
| `make test-code-review`, `make test-repo-gates` | pass |

### What the probe costs in CI

| CI run | Setup | Probe | Longest other job |
| --- | --- | --- | --- |
| 32672861414 | One job, limit 45 s | **213 s**, the slowest job | 188 s |
| 32673779089 | One job, limit 25 s | 214 s | 190 s |
| 32674745023 | Two parallel jobs | 80 s and 111 s | not recorded |
| Final version: job 1 runs leg 1 with the Claude stub and leg 2 with the fallback stub; job 2 runs leg 2 with the Claude stub | Two parallel jobs | 177 s and 114 s | 188 s |

Lowering the limit changed nothing, because the cost is a full run of `test_review_gate.sh` in each leg, not the wait. Two parallel jobs, `code-review-abort-leak-1` and `-2`, took the probe off the critical path. The 25 s limit stays: it is still about twice the longest timeout the controller gives a wrapper in these cases (under 12 s). `make test` runs both legs locally.

If a future `hang` case needs longer than 300 s, raise that limit too. The longest total timeout of such a case was 50 s.

## Mistakes that looked green at first

1. **Recording wrapper pids** covered only half of the group.
2. **The process search found itself,** because `awk -v a=<path>` puts the path into its own command line. It now gets the path through the environment.
3. **The probe chose its target by how long it had been running** and picked wrappers that would have ended anyway, so it passed on the broken suite. A choice by command line also failed under `make`, for a reason that was never found. It now reads the suite's own state file and follows the parent process.
4. **`2>/dev/null >&2` discards everything.** The right order is `>&2 2>/dev/null`.

## Left open at the time, done since

The jobs `code-review-abort-leak-1` and `code-review-abort-leak-2` had to be added to the required checks of `main`, because a job that is not required does not block a merge. Reviews raised this eight times; it is a repository setting and could not be part of the change. It has been done since: on 2026-12-24, `gh api repos/ccoalm/ccl-skills/branches/main/protection/required_status_checks` listed both.

## Reviews

Twelve rounds by `codex`, with 43 findings. All the accepted ones came down to two questions: does the check test the real condition or only a sign of it, and do the suite and the probe prove that a process is their own before they send it a signal? The rules above are the outcome.

Rejected, with the reason:

- **Recognize a `setsid` process without a private path** (four times): not possible with portable tools, as above.
- **"The diff deletes files"** (three findings in round 1): `dev` had moved during the review, so another change looked like a deletion. The branch was rebased.
- **"`find` on macOS has no `-maxdepth`":** tested with `/usr/bin/find`, and it does.

The last round added two real fixes. A zombie answers `kill -0`, so a dead wrapper could count as alive. And on hosts where the temporary directory is a symlink, the probe must recognize a path in either form, through the symlink or resolved, everywhere it compares one; otherwise it misses processes that it started itself.

The work also changed `testing-strategy`. Its advice to give a helper a lifetime "far past any plausible run" allowed an endless loop. The rule in `references/ci-fixtures-and-flake-control.md` now says that the lifetime must still be far past any plausible run but must have a limit, and that the suite itself must stop the helper and may not leave that to the component under test.

Six other skills were checked and needed no change. The rules of `defect-diagnosis`, `product-rd-workflow` and `worktree-isolation` had worked as written. `terminal-cli-dev` does not cover a test harness that cleans up after itself. `platform-release-engineering` and `test-artifact-management` were not affected.
