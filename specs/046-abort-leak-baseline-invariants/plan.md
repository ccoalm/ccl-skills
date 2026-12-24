# 046: The abort-leak probe failed at random

The probe `skills/code-review/scripts/test_review_gate_abort_leak.sh` comes from `specs/040-review-suite-process-leak/plan.md`. It interrupts the code-review test suite and checks that no fake reviewer (the *wrapper*) stays behind. Its leg 2 kills everything with SIGKILL, so that no cleanup can run, and expects the wrapper to end through its own time limit.

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`: two CI jobs run the probe and pass or fail with it, `code-review-abort-leak-1` and `-2`. A security review was not needed: the change is to a test probe and does not touch trust boundaries, untrusted input, permissions, credentials or who can see data. Status: done, landed through PR #43.

## The failure

CI run `32778411813`, job `code-review-abort-leak-1`, leg 2 with the fallback stub:

```
21:16:50.0833872 ok   - leg2: the controller was removed and the wrapper reparented to init
21:16:50.1027043 ok   - leg2: the killed suite exits without running any cleanup
21:16:50.1029600 FAIL - leg2: no reaper ran, so the wrapper is still alive right after the kill
21:16:50.1164892 ok   - leg2: an unreaped wrapper still exits on the fixture's own lifetime bound
```

The user reported that leg 2 had failed three times without a real fault, each time at a different assertion. Among the last 200 or so runs of `ci.yml`, only this one could be found; the other two were outside what could be searched there. So the analysis rests on this one.

## The cause

The probe asked "is the wrapper alive?" in several ways, and they gave different answers for a zombie, that is, a process that has exited but has not been reaped yet. This was tried with a real zombie:

| Question | Answer for a zombie |
| --- | --- |
| `kill -0` | alive |
| Does it now belong to init? (`ps -o ppid=`) | yes, passes |
| "Still alive" check, which excludes zombies | **fails** |
| "Gone in time" check, which excludes zombies | gone |

A wrapper that has already exited passes the first assertion, fails the third and passes the fourth. That is exactly what CI showed. Nothing has to change in the few milliseconds between them.

Three other explanations were tested and ruled out:

| Explanation | Evidence against it |
| --- | --- |
| The fixture's 25 s limit ran out during setup | The countdown starts with the wrapper. In three local runs, the wrapper had been running for 0 s when it was found, so the whole 25 s were left |
| The SIGKILL to the suite's group also hit the wrapper | The wrapper always starts in its own session, so its group is different |
| The controller stopped it after its own timeout of 5 to 12 s | With an extra delay of 15 s after the wrapper was found, it was still alive and the controller had not stopped it |

**Not known: why the wrapper had already exited in that CI run.** The fixture did not record how it ended, so this could not be found out afterwards. The next occurrence will leave a record. No formal postmortem was held, because users were not affected.

## What changed

1. **The fixture records how it ends.** When its countdown finishes, it writes `<client>_hang_bound_reached`. If the file is there, the wrapper ended through its own limit; if not, something else ended it.
2. **One function, `wrapper_state()`, now makes every check of whether the wrapper is alive:** `live`, `zombie`, `absent` or `stopped`. The setup requires a wrapper that is really running, so a zombie no longer passes.
3. **Leg 2 checks what the run leaves behind,** instead of what is true at one instant:
   - The suite's work directory still exists after SIGKILL, so the cleanup did not run. This replaces "the suite ended within 30 s", which was meant to show the same thing but did not. The probe still asserts that the suite is gone, because a suite that is still running also has its work directory.
   - Within the limit plus a grace period, no process is left in the wrapper's group or with the probe's private path in its command line.
   - The marker file, which must not exist when the kill is sent, exists afterwards, so the wrapper ended through its own limit. This replaces "still alive right after the kill".
4. **The probe forces the order of events.** It freezes the wrapper's whole process group with SIGSTOP before it interrupts the suite, and checks that the wrapper really is `stopped`; otherwise the setup would report success although the signal had no effect. It sends SIGCONT only after the suite is confirmed to be gone. A frozen process cannot write the marker too early. If the marker already exists once the group is frozen, the limit has fired before the interrupt, and the scenario is set up again. (This record first planned to delete the marker there. The script does not do that, because it would hide exactly this case.) It has to be the group, because in one stub the countdown runs in a child process.
5. **If the scenario cannot be set up, the probe tries again,** at most twice, each time with a full run of the suite. **A failed assertion is never retried.**
6. **On failure it prints** the wrapper's process ID and state, and whether the marker exists. The plan also wanted the contents of the work directory; the script does not print them.

## Acceptance matrix

| # | Wrapper during setup | Work directory after SIGKILL | Left over after limit + grace | Marker after the kill | Verdict |
| --- | --- | --- | --- | --- | --- |
| A | live | present | nothing | present | **pass** |
| B | live | present | something | any | **fail**: a real leak, the bug that 040 fixed |
| C | live | present | nothing | missing | **fail**: something else ended the wrapper, so the limit was not tested |
| D | live | missing | — | — | **fail**: a cleanup ran in spite of SIGKILL |
| E | zombie or absent | — | — | — | **retry**, then **fail** with a message that the scenario could not be set up |
| F | Mutation: the fixture has no limit again | present | something | missing | **fail** |

Tests:

- Both legs, `test_review_gate.sh`, and the repository's own checker, `check-ccl-skills.sh`.
- A mutation for row F in each stub: without the limit in the fallback stub, leg 2 with the fallback stub must fail, and likewise for the Claude stub.
- A mutation for row C: if no marker is written, leg 2 must fail.
- On the pull request, both abort-leak jobs had to turn green.

With the limit reduced to 3 s, which would run out during the interrupt if the wrapper were not frozen, all five assertions of leg 2 still pass. This was run with the fallback stub only.

## A gate for the same mistake elsewhere

The rule already existed. `testing-strategy/references/ci-fixtures-and-flake-control.md` says that a zombie still answers `kill -0` and that a check needs a grace period instead of a single look. The suite followed it; the new probe broke it in two of four places, and nothing noticed.

When a rule exists but does not take effect, the rules for extracting lessons do not allow the missing check to be left to a later round. So this change added one: Anti-pattern 28 in `recurring-anti-patterns-checklist.md`, enforced by `liveness_predicate_scan`, which `check-ccl-skills.sh` runs. Anti-pattern 27 had become a check in the same way, after the same kind of mistake had come back twice.

The check recognizes only one form, the test for an orphan: a line in a test script that compares `ps -o ppid=` with the pid of init. It accepts the line if `stat=` or a `*_state` function is nearby. It does not report a bare `kill -0`.

- **It would rather miss a case than raise a false alarm,** because it blocks merges. It had no false alarm on the repository. Its three known blind spots are described in the script and the checklist.
- **It catches the original bug.** On the old probe it fails with `liveness_predicate_scan_failed` and names line 285; on the fixed one it passes.
- **`test_liveness_predicate_gate.sh`** tests it with 9 cases and runs in the fast lane.

Writing that test turned up two bugs of its own: a message that ran into the next line, and `trap 'rm -f "${var:-/dev/null}"'`, which **deletes the device `/dev/null` in a container that runs as root** when the variable is not set. The trap is now a function that checks first.

Another place in the probe that used a bare `kill -0` was fixed as well. Two loops of the form `while kill -0` were left alone. Both wait for a direct child of the shell and call `wait` right after, so the risk that a zombie misleads them is much lower.

## Reviews

Merging needed the user's explicit permission.

Seven rounds with 9 findings. Eight had the same shape: a check could pass even though the condition it claimed to test did not hold. Two of them were in the fixes for this very problem, and one was in the new gate. When the race around the time limit was raised again in round six, the order of events was forced with SIGSTOP instead of adding another patch.

## Still open

- **The reason for the early exit in CI is unknown,** as described above. A failure in row C or E now has the right name but still needs an explanation.
- **`code-review-abort-leak-1` and `-2` were not yet required checks of `main` when this record was closed,** a step left over from 040. It has been done since: on 2026-12-24, `gh api repos/ccoalm/ccl-skills/branches/main/protection/required_status_checks` listed both.
- **`probe_group_is_ours` is sometimes wrong on macOS.** It answered "no" for a group that the path search found at the same moment. The cause is unknown. Cleanup then stops the processes one by one. That still works only because every member of the group has the private path in its command line, which is also why nobody had noticed the problem. The bug is older than this change. It was reported in a code comment and not fixed here, so as not to widen the change.
- **Retries can make the job longer,** at worst about three runs of the suite. That is far below the 20-minute limit of the job.
