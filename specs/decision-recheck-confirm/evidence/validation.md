# Validation — decision-recheck-confirm

Base: `origin/main` at `c9e5d63a`. Commit ids below name the reviewed candidates. The submitted implementation is the last one described under Review R5.

## Behavioral evidence (RED-baseline)

- `hooks/test_proposed_next.py` with the offer cases, run against the base tree (`git archive origin/main`, test file copied in): `test_complete_hand_back_may_be_confirmed_instead_of_repeated` and `test_reminders_show_a_short_text_and_name_their_rules_sections` fail, because the base reason has no offer.
- Mutation walk on the submitted implementation, each mutant restored after its run: dropping the `hands_back_to_user` condition, the `names_step` condition, the headless-entrypoint condition, the offer's section claim, or the no-format-gap condition turns `hooks/test_proposed_next.py` red; claiming the section check whenever no section note exists (instead of only with the offer) fails 5 existing tests.
- `hooks/test_proposed_next.py`: 173 passed. `hooks/test_host_input.py`: 48 passed.

## Review history

Five external passes, all Codex (`evidence/*.json`). The first four reviewed candidates that gated the offer on new detectors; the fifth reviewed the simplified design.

- R1 `review-R1.json` on `acd1299d`: 8 findings (5 P2, 3 P3). The first candidate added the offer inside `decision_recheck` and stripped it when some notes joined; findings showed other joins it missed.
- C1 `challenge-C1.json` on `5f9cbfbc`: 5 findings (1 P1, 3 P2, 1 P3). P1: a concurrent duplicate stop could take the later-message claim. Two P2 shared one cause: the offer told the agent to keep the same `proposed-next:` line, against the recheck's request that a free-form `blocked:` line change. The text now asks for a §Blockers proof form.
- D1 `delta-D1.json` on `7de8f623`: 5 findings (2 P2, 3 P3) in the step and later-message detectors.
- D2 `delta-D2.json` on `d2754786`: 10 findings (2 P1, 5 P2, 3 P3), again in those detectors: lock and claim availability, lock-held transcript reads, sentence-scan cost and quoting.

After D2 the design was revisited rather than patched again. The offer decides only how a standing hand-back is written; whether it stands is the recheck rules' call, and a full repeat gives the same room to ignore a reminder. The new detectors and the in-lock later-message read were removed (`0ce35fd0`), which removes the premise of the C1 and D2 P1 findings.

## Review R5 (`review-R5.json`, on `0ce35fd0`): 8 findings (4 P2, 4 P3), no P0/P1

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 offer on stops that are not hand-backs (an announcement) | fixed: `hands_back_to_user` required; status-answer and announcement cases tested |
| 2 | P2 offer invites dropping a named step | fixed: `names_step` excludes it, the detector the base uses to fire the recheck |
| 3 | P2 the claim also spends the format check for a different later hand-back in the turn | kept: the section note already spends the turn's one format check the same way; recorded in `hooks/AGENTS.md` |
| 4 | P2 headless callers may see only the last reply | fixed: no offer when `CLAUDE_CODE_ENTRYPOINT` is an SDK entrypoint; tested |
| 5 | P3 claim decided from rendered text | fixed: internal `_confirm` flag |
| 6 | P3 offer plus a joined access note exceeds the 700-character budget | kept and recorded in `plan.md`: the budget test pins single notes; the joined case stays a few lines |
| 7 | P3 positive fixture lacks a proof-form reply and the wording assertion | fixed: the reply uses `blocked: refused —`, and "say in one line what changed" is asserted; the Codex re-stop limit is recorded in `hooks/AGENTS.md` |
| 8 | P3 evidence described removed safeguards | fixed: this file |

## Repository checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: `ccl_skill_check_interim_ok`, `r0_status=public-fallback`. R0 pending maintainer audit: `ALIAS_AUDIT_CMD` is unset and no private audit wrapper exists in any host directory on this machine.
- `git diff --check`: clean.
- `make -k test` on `65a6fa68` (Python 3.11.17, umask 022): `repo_gates_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`, `code_review_shard_2_ok: 10 suites` and the three `review_gate_abort_leak_ok` legs. One suite failed: `skills/code-review/scripts/test_review_diff.sh`, which fails the same way on the base checkout in this environment (its dsh cases read a local reviewer configuration; 51 failures on base). This change does not touch it.
- The system Python here (3.11.2) lacks `tarfile` extraction filters, which `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` needs; it fails the same way on base, so the run above used Python 3.11.17. Files checked out under a 077 umask fail a mode assertion in `eval/test_skill_effectiveness_bridge.py`; the run used 022.
