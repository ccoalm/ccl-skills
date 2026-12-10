# Validation — advice-stop-recheck

Commit ids in the review sections name the reviewed candidates. The branch was squashed into two commits afterwards, so those ids are not on its final history; each review JSON records its own base, head and candidate digest.

## Behavioral evidence (RED-baseline)

- Base: `origin/main` at `8d1e8739`. The two new tests in `hooks/test_proposed_next.py` (`test_recommended_or_open_steps_after_tool_work_recheck_with_status_only_defined`, `test_continuation_reminder_defines_status_only`) were run with `hooks/host-input.py` and `hooks/host_input_prose.py` checked out from the base: 17 subtest failures (16 recommendation/open-step finals across the Claude and Codex fixtures, plus the missing status-only definition). With the candidate files: pass.
- Replay of recorded private sessions (offline, not committed): each Codex stop was rebuilt as a Stop payload from the transcript prefix up to its `task_complete`, and `transcript` plus `delivery_reminder` were called on the hook module. Five stops users corrected with "why did you stop": base 0/5 reminders, candidate 5/5 decision rechecks.
- Sweep of all 320 December Codex stops on this host, base vs candidate: silent 200 → 192, decision recheck 53 → 62, continuation 35 → 35, handoff 25 → 24, errors 4 → 4 (the same four transcripts on both sides). Of the 8 new firings, 5 are the corrected stops and 3 are recommendation endings the user then pushed forward. No new firing on a turn the user accepted as finished. After the review fixes the sweep result is identical.
- The Claude stop ("you only asked for progress") already received the continuation reminder; the RED for it is the reminder-content test above.

## Review R1 (independent, Codex)

`evidence/review-R1.json`, candidate `f239f5b6`: 9 findings (5 P2, 4 P3). Disposition:

| Finding | Decision | Evidence |
| --- | --- | --- |
| Code-mode tool evidence came from the wrapper call | fixed: Codex `exec` wrappers no longer count; executed `CommandExecution`, `McpToolCall` and `Extension` records do, minus SKILL.md reads | new subtest "code-mode wrapper only" stays quiet; fixture now carries the executed record |
| Tool evidence is session-wide, not per turn | not adopted | the corrected "your suggestion?" and "who does it?" turns ran zero tool calls (per-turn counts in the replayed transcript: turn 1 = 50, turns 4 and 5 = 0); per-turn scope would silence them. Session-wide scope matches the existing edit and handoff evidence |
| English "I'll do it" and "only needed if" missed | fixed | two new positive subtests |
| `if you` exclusion vs optional offer under a colon | not adopted | exclusion errs toward the previous quiet behavior; the colon-introduced optional list costs at most one bounded extra pass, and the announced-step classifier has never applied the hand-back list rule |
| A checked precondition was told to "check and run" | fixed: "checked, not handed back, and run only when the check shows it is still needed" in both reminders and the gate | test asserts the new wording |
| Claude SKILL.md `Read` counted as work | fixed | new subtest "skill read only" stays quiet |
| List marker blocked the anchored recommendation | fixed: list marker stripped per line | new subtest `- 建议先跑一次验收。` |
| Quoted and completed "next step" matched | fixed: inline code stripped; "the next step is complete/done/finished" excluded | two new negative subtests |
| This file was missing | fixed | this file |

## Local checks

- `python3 -m unittest -q hooks.test_proposed_next`: 99 tests OK on the candidate after the R1 fixes.
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with `CCL_SKILL_BASE_REF=origin/main` and the private alias audit: `alias_audit_ok`, `r0_status=private-ok`, rc=0 on `f239f5b6`. The final-candidate run is under "Final candidate".

## Challenge C1 (adversarial, Codex)

`evidence/challenge-C1.json`, candidate `085b1b34`: 8 findings (6 P2, 2 P3). Disposition:

| Finding | Decision | Evidence |
| --- | --- | --- |
| List-marker stripping searched the whole line (a 40,000-digit field took over 20 s) | fixed: the marker is matched at the line start only | timing subtest under 4 s |
| A bare "ok" after an answer offering alternatives could be read as choosing one | fixed: both reminders and the gate say a bare "ok" picks none of the alternatives; the gate routes it to the assent-recovery step | reminder test asserts the sentence |
| A command that reads a SKILL.md and also does other work was discarded | fixed: only a plain read command (`cat`/`sed`/`head`/… of a SKILL.md, no pipe or chain) counts as loading instructions, for Claude Bash, Codex `function_call` and code-mode records | new subtest with a chained command fires |
| English "is recommended", "if …, we can close", curly apostrophe | fixed | three new positive subtests |
| `if you` veto vs operational condition | not adopted | same as R1; recorded there |
| Compaction fallback loses pre-compaction tool evidence on oversized transcripts | not adopted | pre-existing behavior for every evidence kind in `context_transcript`; it emits the unverified-history notice rather than going silent |
| Quoted and negated steps matched | fixed: quoted spans (bounded to 400 characters, so an unclosed opener cannot rescan the line) are removed; "no longer/not needs to be run" excluded | two new negative subtests; unclosed-quote timing subtest |
| Sidechain-only Claude tool calls counted | fixed | new subtest "sidechain only" stays quiet |

Self-found while fixing C1: the first quote pattern was quadratic on an unclosed `“` (30,000 openers: 2.8 s); bounded spans bring it to 0.04 s.

After the C1 fixes: `python3 -m unittest -q hooks.test_proposed_next hooks.test_host_input` ran 143 tests, OK (machine load average about 130, so wall time is not a performance signal). The 320-stop sweep is unchanged: the same 9 turns differ from base.

## Delta D1 (last external pass, Codex) and agent disposition

`evidence/delta-D1.json`, base `085b1b34` (the challenged candidate) to `6d7344ef`: 9 findings (3 P2, 6 P3). Three of them, plus one P3, were about the shell skill-read classifier added for C1 (regex cost on an 81 KB command, newline and multi-operand over-exclusion, missed command forms, Codex paths untested). After three rounds of findings on the same mechanism, the classifier was removed instead of patched: only the native `Skill` tool and a Claude `Read` of a SKILL.md count as loading instructions, and every executed shell command counts as work. The cost is one bounded extra recheck when a session that only read skills announces a step.

| Finding | Decision | Evidence |
| --- | --- | --- |
| Shell-read regex cost, over-exclusion, command forms, Codex coverage (4 findings) | fixed by removal, as above | `test_shell_commands_count_as_work_and_long_lines_stay_fast` covers Claude Bash, Codex `function_call` and the code-mode record |
| Quote removal merged sentences, so an `if you` inside a quote vetoed the next one | fixed: a removed quotation leaves a clause boundary | new positive subtest; on `6d7344ef` `announces_steps` returns False for it, on the candidate True |
| "No further smoke testing is recommended" fired | fixed: a clause opening with "no"/"nothing" is excluded | new negative subtest; on `6d7344ef` True, on the candidate False |
| Bare "ok" sentence ignored alternatives that had closed | fixed: "alternatives that are still open", matching the gate's assent-recovery step | reminder test asserts the sentence |
| A sidechain `Edit` still counts through `edit_paths` | not adopted | pre-existing edit-evidence path, unchanged by this round |
| An apostrophe inside a single curly quote ends the quote early | not adopted | rare shape; the outcome is one bounded extra recheck |

After the D1 fixes: `python3 -m unittest -q hooks.test_proposed_next hooks.test_host_input` ran 143 tests, OK. The sweep over the same 320 stops is unchanged (the same 9 turns differ from base); one turn added later by a live session is silent and is a legitimate wait for merge confirmation.

## Final candidate

Code commit `1908d0cf` (records added on top). Runs on this host:

- `make -k test` (default umask 0077, load average 150–550): `test-regressions-fast` passed (`regression_fast_lane_ok: 48 suites`), `test-code-review-1` passed (`code_review_shard_1_ok: 11 suites`), rc=2 from two other lanes:
  - `test-repo-gates`: `scripts/test_run_parallel_suites.sh` reported "jobs=4 took 4s for two 2s suites"; it needs two 2-second jobs to finish under 4 s, and passed twice when rerun alone.
  - `test-code-review-2`: two deadline cases in `skills/code-review/scripts/test_review_gate.sh`.
  - Neither suite reads a file this branch changes.
- `eval.test_skill_effectiveness_trial` `test_trial_artifact_is_hash_bound_atomic_and_resumable` fails under umask 0077 and passes under 022 on the same tree (a permission assertion; CI checks out with the default umask).
- Rerun with umask 022, load average about 9: `make -k test-repo-gates test-code-review-2` rc=0 (`repo_gates_ok: 40 suites`, `code_review_shard_2_ok: 10 suites`).
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: rc=0 (`regression_heavy_lane_ok: 9 suites`).
