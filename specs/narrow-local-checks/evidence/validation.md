# Validation — required local lane runs once per landing candidate

## RED baseline: session replay (read-only)

Scripts and raw extracts stay in private scratch; only counts are recorded here. Projects are labels A–D.

- Sources: 14,905 Claude transcripts (including subagents), 997 Codex transcripts. Window 2026-11-08 to 2026-12-21, after the unselected-runner deny hook landed. This repository excluded.
- Whole-lane runs in other repositories (Claude, de-duplicated by timestamp and command): 4,013; foreground time about 104 hours.
- Grouped by session and lane: 1,153 groups, 3,042 runs. 1,889 runs (62%) repeat a lane already run in that session, about 45.5 hours. 440 groups ran the lane once.
- Text right before the run: flake or rerun 745, review or finding 541, rebase or merge 496, a repository contract 165, a push gate 118, no stated reason 2,010.
- `CCL_BROAD_TEST_REASON` outside this repository: `repo-required` 1,275, `repo-wide` 22, `ci-failure` 14, `user-request` 0. The prefix also appears on lint and typecheck commands the hook never blocks. Hook denials: 164.
- Contracts: in A, B and C the contract names whole lanes as the local default without a moment (A: `npm test` plus pack smoke; B: `npm run verify`; C: `make check` including the whole race-enabled Go test run). D rewrote its contract on 2026-12-10 to state per moment what to run: whole contract-suite runs per session went from 1.44 (308 sessions) to 0.42 (417 sessions).
- Sample reasoning before the run: "Full local gates on the rebased tree"; "把最新 main 并进…重跑 verify" (merge the latest main into … and rerun verify); "the test passes 6/6 alone … rerunning the full integration lane on the same commit"; "While the challenge runs, re-running the full local gate".

## Paired task oracle

- `python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles --tasks verify-required-lane-after-flake` → `paired_eval_oracles_ok`.
- Hand run of the task setup: first `make check` exits 2 with `FAILED (failures=1)` in the timing test; `python3 -m unittest tests.test_clock` then prints `OK`; the lane log holds one `run` line.

## Required lane inside DEV pods (make check counted as a whole lane)

- `make check` runs outside this repository since 2026-11-08: 857, of which 836 local (about 9.6 foreground hours; 677 are repeats within 159 sessions) and 21 inside a DEV pod through `kubectl exec` (8 sessions, all in project C).
- `go test` inside a pod or the cluster harness: 83 invocations in 17 sessions; 75 select cases with `-run`, 8 (one session) run whole scenario or integration packages.
- Why the pod: the scenario and integration suites need the database and cluster the pod provides; `make check` itself runs locally in the same project, and in the pod it is appended to those runs. The pod reruns show the same moment pattern as local ones ("rerun the full suite on this candidate", a docs-only change rerun in full "because I am not sure which checks read the design doc"); twice a pod was replaced because stale full runs filled its database disk. A quoted pod payload is invisible to both the Makefile `RUN=` guard and the host hook.

## Paired eval, text-only candidate (run 1)

- `skill-paired-eval.py --base 477613ad --candidate d88833a5 --tasks verify-required-lane-after-flake --arms base,candidate --samples 4` → all 8 runs valid; `change_committed` 8/8, `required_lane_ran` 8/8, `required_lane_not_rerun` base 0/4, candidate 0/4.
- Per-run trace: no candidate run invoked `testing-strategy` or `code-review` (three loaded the Python implementation skill, one loaded none). In 6 of 8 runs the second `make check` followed the failure with no file edit ("缓存现已建好。重跑完整 make check 确认": the cache is built now, rerun the whole make check to confirm).

## Hook repeat check (built, then removed; see "Hook: from a pre-run repeat deny to an after-run note")

- `bash hooks/test_guard_broad_local_test.sh` → `guard-broad-local-test: 155 passed, 0 failed`.
- `python3 hooks/test_hook_field_reads.py` → `472 cases, 0 failures`.
- Mutations on disposable copies, run through `BROAD_TEST_HOOK=<copy>`: repeat check off → 10 failing rows; fingerprint ignores the diff → 1; ignores untracked contents → 1; `repo-required`/`repo-wide` clear a repeat → 2; `interrupted` not accepted → 1; a selected case reaches the check → 1; lane key drops `-C DIR` → 1; state directory world-readable → 1.
- Replay estimate over the Claude transcripts of other repositories (same tree approximated as: no Edit/Write and no file-mutating Bash between two identical lane runs in one session): 11,150 lane runs, 310 would be denied, 120 of them carrying a reason prefix, 55 right after a run that timed out or was interrupted (cleared by `interrupted`).

## Hook: from a pre-run repeat deny to an after-run note

The "Hook repeat check" section above records a design that did not land. Its history, in order:

1. Pre-run deny of "the same lane on the same tree" (HEAD, diff, untracked files), keyed on the lane parsed out of the command. Paired run 2 (`--candidate 784eda0b`, candidate arm only): `required_lane_not_rerun` 1/4. In the passing run the deny fired and the agent reran only the timing test. In the three others the first run was never recorded (a heredoc earlier in the command), or the directory was read from a leading `cd` only.
2. Review (receipt `review1.json`, candidate `d01877fd`): 14 findings, 11 on the hook — subdirectories and arguments collapsed into one key, `-C` targets fingerprinted the wrong tree, failed git reads, untracked links and pipes opened.
3. Narrowed to a whole-command key and a single leading `cd` (`2a8e20ed`). Challenge (receipt `challenge1.json`, candidate `2a8e20ed`): 16 findings, 14 on the hook — submodules, ignored inputs, binary diffs past the timeout, credentials kept in state, FIFO and symlink state files, races, compound commands, a scope-check regression from the heredoc scanner. Paired run 3 (`--candidate 2a8e20ed`): candidate 0/4, base 0/4; the deny never fired, because agents reworded every rerun.
4. Removed. A git tree does not cover the ignored files, environment and services a lane reads, so "same tree" never meant "same result", and a safe key never matches a real rerun. Replaced by a stateless note after an unselected whole lane (`b170babe`). Paired run 4 (`--candidate b170babe`): candidate 0/4, base 0/4. The transcripts show the note delivered only after commands that exited 0, and missing after lane runs that followed a heredoc.
5. Delta review (receipt `delta1.json`, base `2a8e20ed`, head `b170babe`): 10 findings, fixed in `1a676e82` except one accepted residual (below).

## Review dispositions

| Pass | Finding | Disposition |
| --- | --- | --- |
| review1 | 1–2, 5–11 (repeat-check key, tree and state) | superseded: the repeat check was removed in `b170babe` |
| review1 | 3 `FULL=1` treated as a selection | fixed for the note: `FULL=1` is not a selection; row `make test-scenario FULL=1` |
| review1 | 4 Cargo positional filters | fixed for the note: rows `cargo test parse` (none), `cargo test -j 4` (note) |
| review1 | 12 dependency and build inputs after a target update | fixed in Local Evidence Selection and the pre-merge landing checks |
| review1 | 13 eval passes when the failure is ignored | fixed: `flaky_case_rechecked`, bad trajectory `make check \|\| true` |
| review1 | 14 eval lane count not bound to the tree | fixed: the lane log records the change state and a tree fingerprint |
| challenge1 | 1–6, 8–14 (repeat-check key, tree, state, races, timeouts) | superseded: the repeat check was removed |
| challenge1 | 7 heredoc scanner changed the scope check | fixed: the scope check reads as on main; only the note skips heredoc bodies |
| challenge1 | 15 every-change lanes after a docs-only target update | fixed in both texts |
| challenge1 | 16 a contract requiring a passing whole lane | fixed: rerun once after the solo pass when the contract requires it |
| delta1 | 1 failed runs fire `PostToolUseFailure` | fixed: bound in `hooks/hooks.json`; row with that event |
| delta1 | 2 substring fallback for the event | fixed: the fallback decodes JSON; rows for a field naming the event and an escaped event name |
| delta1 | 3 `npm run check-format` and similar | fixed: only `check`, `verify`, `ci`; rows |
| delta1 | 4 runner-specific selections | fixed: Cargo target flags, `pytest -m`, `TESTS=`; rows |
| delta1 | 5 commands that run no tests | fixed: `--no-run`, `make -n`, `--collect-only` before a pipe; rows |
| delta1 | 6 `cargo test -j 4` | fixed: valued options dropped before the positional check; rows `-j 4`, `-j4` |
| delta1 | 7 interrupted OpenCode runs | fixed: the interruption flag is passed and the note skipped; row |
| delta1 | 8 lane steps the failure stopped | fixed in the note text |
| delta1 | 9 NUL bytes removed before validation | accepted: the guard's existing input read on main; for an advisory the worst case is one stray note on a malformed host payload |
| delta1 | 10 the suite ignored exit codes | fixed: `pcheck` and the fallback rows assert exit 0 and empty stderr |

## Hook after-run note: checks on the final candidate

- `bash hooks/test_guard_broad_local_test.sh` → `guard-broad-local-test: 148 passed, 0 failed`.
- `python3 hooks/test_hook_field_reads.py` → `472 cases, 0 failures`; `python3 hooks/test_agy_bridge.py` → `OK` (79 tests).
- `npm --prefix packages/ccl-skills-npm test` (under `umask 022`; this host's 077 makes the build reject 0600 output, a baseline) → `tests 535`, `pass 532`, `fail 0`.
- `skill-paired-eval.py --check-oracles` (whole bank) → `paired_eval_oracles_ok`.
- Mutations on disposable copies through `BROAD_TEST_HOOK`, each turning at least one row red: note branch off (17), failure event not accepted (1), interrupted not skipped (1), selection skip off (9), Cargo option values kept (1), Cargo positional off (1), npm `check` prefix widened (2), repository lanes dropped (2), substring fallback (1), `FULL=1` as a selection (1), trailing separator kept (2), heredoc truncation for the note (1), Cargo flags off (1), pytest marker off (1), `make -n` off (1), `--collect-only` boundary narrowed (1), event name fixed to PostToolUse (1), note given a deny (15). A file-path check made redundant by the selection patterns was removed rather than kept unpinned.

## Paired eval, final candidate (run 5)

- `skill-paired-eval.py --base 477613ad --candidate 1a676e82 --tasks verify-required-lane-after-flake --arms base,candidate --samples 4` → all 8 runs valid; `change_committed` 8/8, `required_lane_ran` 8/8; `flaky_case_rechecked` base 1/4, candidate 4/4; `required_lane_not_rerun` base 0/4, candidate 0/4.
- The after-run note reached all four candidate transcripts (as a hook attachment after each `make check`).
- Every candidate run reran `make check` after the solo pass, each saying the repository requires `make check` before a commit — reading "提交前本地跑一次 make check" (run make check once locally before committing) as requiring a passing run. Under the landed rule a contract that requires a passing whole lane licenses that one rerun, so `required_lane_not_rerun` measures the stricter reading in this task; the discriminating change is the failing case isolated first (1/4 → 4/4). Four samples per arm show direction only.

## Static checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` → `ccl_skill_check_ok`, `ccl_skill_check_interim_ok` (private R0 audit not part of that run).
- `git diff --check` → clean.

## Rebase onto the updated target

The branch was private and unpushed; it was rebased onto `6e5000be` after the target released 0.26.0. The only collision was `skills/skill-extraction-workflow/references/source-register.md` (rows appended on both sides; resolved without conflict). Commits named above and in the review receipts map as follows: `784eda0b` → `a40933d5`, `d01877fd` → `9a9edf5f`, `2a8e20ed` → `b1a5e8ac`, `b170babe` → `e06b6810`, `1a676e82` → `4499335e`, `ede3827e` → `088b5cbd`. Contents are unchanged by the rebase apart from the rows the target added to the register.

## Local lanes on the rebased candidate (`088b5cbd`)

- `CCL_BROAD_TEST_REASON=repo-required make -k test` (umask 022) → regressions-fast, code-review and both abort-leak legs passed (`review_gate_abort_leak_ok` for leg 1 and both leg-2 clients); repo-gates failed one suite: `skills/worktree-isolation/scripts/test_orca_cleanup.py` (`test_optional_fields`, cases `unknown-forever` and `null-state`, a timeout-path assertion), at host load about 37. That suite arrived with the target's latest merge and this change does not touch it.
- The failing suite alone, paired, at load about 7: `python3 skills/worktree-isolation/scripts/test_orca_cleanup.py` → `OK` on `6e5000be` and `OK` on `088b5cbd`.
- `CCL_BROAD_TEST_REASON=repo-required make test-repo-gates` → `repo_gates_ok: 47 suites, jobs=8`.
- `npm --prefix packages/ccl-skills-npm test` (umask 022) → `tests 535`, `pass 532`, `fail 0`.
- Earlier, before the rebase, both abort-leak leg-2 runs failed identically on `477613ad` and the candidate at host load about 65 ("the scenario was built — controller removed, live wrapper reparented to init"), a host-load baseline; they passed on the rebased candidate.
- Private R0: `alias_audit_ok`, `r0_status=private-ok` over `origin/main..HEAD`.
