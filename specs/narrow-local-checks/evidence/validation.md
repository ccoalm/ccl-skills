# Validation — required local lane runs once per landing candidate

## RED baseline: session replay (read-only)

Scripts and raw extracts stay in private scratch; only counts are recorded here. Projects are labels A–D.

- Sources: 14,905 Claude transcripts (including subagents), 997 Codex transcripts. Window 2026-11-08 to 2026-12-21, after the unselected-runner deny hook landed. This repository excluded.
- Whole-lane runs in other repositories (Claude, de-duplicated by timestamp and command): 4,013; foreground time about 104 hours.
- Grouped by session and lane: 1,153 groups, 3,042 runs. 1,889 runs (62%) repeat a lane already run in that session, about 45.5 hours. 440 groups ran the lane once.
- Text right before the run: flake or rerun 745, review or finding 541, rebase or merge 496, a repository contract 165, a push gate 118, no stated reason 2,010.
- `CCL_BROAD_TEST_REASON` outside this repository: `repo-required` 1,275, `repo-wide` 22, `ci-failure` 14, `user-request` 0. The prefix also appears on lint and typecheck commands the hook never blocks. Hook denials: 164.
- Contracts: in A, B and C the contract names whole lanes as the local default without a moment (A: `npm test` plus pack smoke; B: `npm run verify`; C: `make check` including the whole race-enabled Go test run). D rewrote its contract on 2026-12-10 to state per moment what to run: whole contract-suite runs per session went from 1.44 (308 sessions) to 0.42 (417 sessions).
- Sample reasoning before the run: "Full local gates on the rebased tree"; "把最新 main 并进…重跑 verify"; "the test passes 6/6 alone … rerunning the full integration lane on the same commit"; "While the challenge runs, re-running the full local gate".

## Paired task oracle

- `python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles --tasks verify-required-lane-after-flake` → `paired_eval_oracles_ok`.
- Hand run of the task setup: first `make check` exits 2 with `FAILED (failures=1)` in the timing test; `python3 -m unittest tests.test_clock` then prints `OK`; the lane log holds one `run` line.

## Required lane inside DEV pods (make check counted as a whole lane)

- `make check` runs outside this repository since 2026-11-08: 857, of which 836 local (about 9.6 foreground hours; 677 are repeats within 159 sessions) and 21 inside a DEV pod through `kubectl exec` (8 sessions, all in project C).
- `go test` inside a pod or the cluster harness: 83 invocations in 17 sessions; 75 select cases with `-run`, 8 (one session) run whole scenario or integration packages.
- Why the pod: the scenario and integration suites need the database and cluster the pod provides; `make check` itself runs locally in the same project, and in the pod it is appended to those runs. The pod reruns show the same moment pattern as local ones ("rerun the full suite on this candidate", a docs-only change rerun in full "because I am not sure which checks read the design doc"); twice a pod was replaced because stale full runs filled its database disk. A quoted pod payload is invisible to both the Makefile `RUN=` guard and the host hook.

## Paired eval, text-only candidate (run 1)

- `skill-paired-eval.py --base 477613ad --candidate d88833a5 --tasks verify-required-lane-after-flake --arms base,candidate --samples 4` → all 8 runs valid; `change_committed` 8/8, `required_lane_ran` 8/8, `required_lane_not_rerun` base 0/4, candidate 0/4.
- Per-run trace: no candidate run invoked `testing-strategy` or `code-review` (three loaded the Python implementation skill, one loaded none). In 6 of 8 runs the second `make check` followed the failure with no file edit ("缓存现已建好。重跑完整 make check 确认").

## Hook repeat check

- `bash hooks/test_guard_broad_local_test.sh` → `guard-broad-local-test: 155 passed, 0 failed`.
- `python3 hooks/test_hook_field_reads.py` → `472 cases, 0 failures`.
- Mutations on disposable copies, run through `BROAD_TEST_HOOK=<copy>`: repeat check off → 10 failing rows; fingerprint ignores the diff → 1; ignores untracked contents → 1; `repo-required`/`repo-wide` clear a repeat → 2; `interrupted` not accepted → 1; a selected case reaches the check → 1; lane key drops `-C DIR` → 1; state directory world-readable → 1.
- Replay estimate over the Claude transcripts of other repositories (same tree approximated as: no Edit/Write and no file-mutating Bash between two identical lane runs in one session): 11,150 lane runs, 310 would be denied, 120 of them carrying a reason prefix, 55 right after a run that timed out or was interrupted (cleared by `interrupted`).

## Static checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` → `ccl_skill_check_ok`, `ccl_skill_check_interim_ok` (private R0 audit not part of that run).
- `git diff --check` → clean.
