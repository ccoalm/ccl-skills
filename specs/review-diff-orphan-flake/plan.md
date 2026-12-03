# Wait for the orphan reviewer child without a fixed sleep

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop case 8i (`orphan-cleanup`) in `test_review_diff.sh` failing under heavy host load while the runner behaves correctly, so `make test-code-review-1` does not go red for no defect; keep it red when the runner leaves a reviewer descendant running. |
| Scope | `skills/code-review/scripts/test_review_diff.sh` case 8i only. Out of scope: `review_diff.py` and `review_diff_clients.py` (the probe below rejects a runner defect), other cases, skill text and routing. |
| Depth | Targeted check: one test assertion, one timing assumption. |
| Result classification | failure/correction: one failure in `make test-code-review-1` on main 978d36c4 (2026-12-03, load about 50), output `FAIL orphan-cleanup: reviewer child still running`; three solo reruns passed. Reproduced deterministically below. |
| Matching analysis | See RCA below. |
| Failure mode or success boundary | A weak fix would lengthen the sleep (still a race, and slower) or accept any process state (the case would stop catching a runner that never signals the group). |
| Lifecycle impact | testing (local lane and CI `code-review-regressions-1`). No shipped script changes. |
| Evidence plan | The case body and the fake's `orphan` branch; `run_child` and `reap` in `review_diff_clients.py`; the orphan's `/proc` state and pending signals at the moment `run_child` returns; a delayed-reaper reproduction. Produced artifacts: the probe and reaper scripts below (not committed). |
| Completion standard | RED before the fix under the delayed reaper, GREEN after it under the same reaper, a control leg with the group kill removed still RED, the suite green, `make test` with `CCL_SKILL_BASE_REF=origin/main`, independent review and challenge. |

## RCA

- Case: the fake codex starts `sleep 60 >/dev/null 2>&1 &`, records its pid and exits 130. After `run_runner` returns, the case slept 0.5 s and failed if `kill -0 <pid>` succeeded.
- Runner: `run_child` starts the reviewer with `start_new_session=True`; after `communicate` returns, `reap` sends SIGKILL to the reviewer's process group and returns. The orphan was reparented when the fake exited, so the runner cannot wait for it.
- Hypotheses:
  - H1, test timing: the group is signalled before the runner returns, but the orphan's exit and its reap by the adopting subreaper (here `systemd --user`) are asynchronous; `kill -0` also succeeds on an unreaped zombie.
  - H2, runner defect: the runner returns without signalling the orphan (kill skipped or failed, or the orphan outside the group).
- Falsifying probe for H2 (probe script, not committed): call `run_child` with the same shell command 300 times and read the orphan's `/proc/<pid>/status` immediately on return. Every orphan still present was `R` or `Z` with SIGKILL pending (`R` 124, `Z` 63, gone 112, `X` 1); none was sleeping without SIGKILL. Under 96 extra busy loops (load about 98): `R` 215, `Z` 11, gone 74, all with SIGKILL pending; time to vanish max 0.057 s. H2 rejected; the runner keeps its contract.
- H1 needs a reap slower than 0.5 s, which CPU load alone did not produce here; a busy subreaper does. Reproduction (`slow_reaper.py`, not committed): run the suite under a child subreaper (`PR_SET_CHILD_SUBREAPER`) that reaps adopted orphans 2 s after they become zombies.
- Cause: the case asserted "no longer exists after 0.5 s" for a property the runner only guarantees as "SIGKILL sent before return". Death and reap happen later, in a process the runner does not own.

## Fix

The case polls, up to 100 probes 0.1 s apart, until the orphan is gone or a zombie, and fails only if it is still running after that. The fake's orphan now sleeps 300 s instead of 60, so an unsignalled child cannot pass by exiting on its own within the run's 60 s cap plus the wait. A zombie has already exited. A child the runner never signalled keeps sleeping and still fails.

- `ps -o stat=` decides when it prints a state; when it prints nothing, the pid counts as stopped only if `kill -0` also fails, so a broken `ps` cannot pass a live child.
- The loop keeps its own verdict and the pid is not probed again after it, and the last act of the loop is a probe.
- A missing pid file fails the case: without it the case proves nothing.

Review (codex, `evidence/review.json`) on 823c44eb found five issues, all fixed:

- P2, a failing `ps` read as gone: the `kill -0` fallback.
- P3, a second probe after the loop: the kept verdict.
- P3, a `seq` dependency: a counted `for` loop.
- P3, a bound by sleep count rather than wall time, so a slow loop could outlast the fixture's 60 s sleep: the 300 s sleep. A wall-clock bound was tried first and replaced after the challenge below.
- P2, no review result for the evidence gate: this directory. The reviewer wrote that directory as a backticked path template, which `scripts/check-spec-references.py` reads as a dead citation; `evidence/review.json` carries the same text without those two backticks.

Challenge (codex, `evidence/challenge.json`) on 9228c46c, the review fixes with a `SECONDS` bound, found three:

- P3, an unsignalled fixture whose 60 s sleep ends during a stalled probe passes: fixed by the 300 s sleep.
- P3, `SECONDS` follows the wall clock and can step: fixed by bounding on probe count.
- P2, a reaped orphan's pid reused within the wait would be judged and signalled: not changed. Linux allocates pids sequentially up to `pid_max` (4194304 on the failing host) and macOS also allocates sequentially, so reuse within about 10 s needs the whole pid space to wrap; the failure path only signals a pid the same loop just saw running, no weaker than before.

Delta pass (codex, `evidence/delta.json`, base 823c44eb) found two:

- P2, the loop slept after its last probe, so a kill landing in that final sleep was never seen: fixed by sleeping between probes, so the last act is a probe. Proven by the loop-order trace below.
- P3, with `ps` unavailable, a killed orphan left unreaped through the whole wait reads as running: not changed. When nothing can tell a zombie from a live child the case fails closed, the choice `test_eval_runtime.py` documents for the same probe; a false pass would hide the defect the case exists for.

## Verification

| Candidate | Command | Result |
| --- | --- | --- |
| Before the fix | `python3 slow_reaper.py bash skills/code-review/scripts/test_review_diff.sh` (2 s reap delay) | rc=1, only `FAIL orphan-cleanup: reviewer child still running` |
| After the fix | same | rc=0, no FAIL |
| Control: fix, with `os.killpg` in `reap` replaced by `pass` | `bash skills/code-review/scripts/test_review_diff.sh` | rc=1, `FAIL orphan-cleanup: reviewer child still running` (plus the holdpipe and deadline cases that also rely on the group kill); the edit was reverted with `git checkout` |
| After the review fixes | the delayed-reaper run and the control leg again | rc=0 with no FAIL; control rc=1 with the same four FAIL lines |
| After the challenge fixes | the delayed-reaper run and the control leg again | rc=0 with no FAIL; control rc=1 with the same four FAIL lines, no `sleep 300` left running |
| After the delta fix | the delayed-reaper run and the control leg again | rc=0 with no FAIL; control rc=1 with the same four FAIL lines |
| Loop order | the loop body run with `orphan_stopped` and `sleep` stubbed to record a trace | before the delta fix the last act was a sleep; after it, a probe (100 probes both times) |
| Lanes, 997d5174 | `make test-regressions-fast`, `test-code-review-1`, `test-code-review-2`; `test-code-review-abort-leak-1` and `-2` under `unshare --user --map-current-user --pid --fork --mount-proc` (an orphan here is adopted by `systemd --user`, not pid 1); all with `CCL_SKILL_BASE_REF=origin/main` | rc=0 each |
| Lanes, 13ee30b0 | `make test-repo-gates` with `CCL_SKILL_BASE_REF=origin/main`; the commits after 997d5174 change only this record, its review result and the source register | rc=0 (first run, before the register row, `impact_chain_gate_missing`; second, `spec_reference_check_failed` on the review text noted above) |
| R0 | `check-ccl-skills.sh` with the private alias audit | `ccl_skill_check_clean_ok` |
| Not run | `regression-heavy` | no shared skill text or validator changed |
| Helper alone | `orphan_stopped` on a live pid, on a live pid with a `ps` stub that exits 127, and on a vanished pid | running, running, stopped |

## Target-output map

| owner | direction | status | changed file or reason |
| --- | --- | --- | --- |
| code-review (test harness) | self | updated | `skills/code-review/scripts/test_review_diff.sh` case 8i |
| code-review runner | self | unchanged | probe above: SIGKILL is pending on every surviving orphan at return |
| sibling process-state probes | sibling | unchanged | `test_eval_runtime.py` and `test_review_gate_abort_leak.sh` already treat a zombie as stopped; `test_skill_paired_eval.py` `child_gone` polls up to 5 s for the pid to vanish (bounded, not a fixed sleep) |
| testing-strategy | upstream | unchanged | no rule change; this is an instance of an existing rule (poll a bounded condition instead of sleeping a fixed time) |
| skill-extraction-workflow | self | unchanged | test-only repair; no reusable rule text changes |
