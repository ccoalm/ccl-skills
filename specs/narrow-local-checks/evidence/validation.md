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

## Static checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` → `ccl_skill_check_ok`, `ccl_skill_check_interim_ok` (private R0 audit not part of that run).
- `git diff --check` → clean.
