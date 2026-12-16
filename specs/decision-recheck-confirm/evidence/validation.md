# Validation — decision-recheck-confirm

Base: `origin/main` at `c9e5d63a`. Commit ids below name the reviewed candidates.

## Behavioral evidence (RED-baseline)

- `hooks/test_proposed_next.py` from the final candidate, run against the base tree (`git archive origin/main`, test file copied in): `test_complete_hand_back_may_be_confirmed_instead_of_repeated` and `test_reminders_show_a_short_text_and_name_their_rules_sections` fail (the base reason has no confirmation offer); 2 failed, 171 deselected.
- Mutation walk on the final candidate, each mutant restored after its run: removing the final reason-equality check, the section-claim success check, the personal-style check, the single-wait check, the any-sentence runnable-step check (or narrowing it back to `names_step(final)`), the advice exclusion, or the in-lock later-message read turns the new test red. Removing `missing_sections` from `confirmable_hand_back` stays green: a hand-back owing sections has already spent the section claim through its section note, so the offer is withheld there too; the check stays as the stated definition.
- `hooks/test_proposed_next.py` in full: 173 passed. `hooks/test_host_input.py`: 48 passed.

## Review R1 (independent, Codex)

`evidence/review-R1.json`, reviewed commit `acd1299d`, base `c9e5d63a`: 8 findings (5 P2, 3 P3). The first candidate added the offer inside `decision_recheck` and removed it when other notes joined, which missed several joins. Redesigned in `5f9cbfbc`: the offer is added last, only when the delivered reason equals the recheck as written.

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 offer on stops that hand nothing back | fixed: one `blocked:` wait required |
| 2 | P2 personal style file | fixed: no offer with a personal style |
| 3 | P2 contradicted `done —` close | fixed: any joined note changes the reason, which withdraws the offer |
| 4 | P2 outstanding test or access note | fixed: as 3 |
| 5 | P2 Codex re-stop check still blocks the short reply | recorded as a known limit in `hooks/AGENTS.md`: no host signal at the first stop; the re-stop check is capped per turn and also fires on a full rewrite |
| 6 | P3 no line to repeat | fixed: as 1 |
| 7 | P3 offer kept when the section claim fails | fixed: the offer follows a won claim |
| 8 | P3 joined-note tests used two claim identities | fixed: both stops go through `run_hook` |

## Challenge C1 (adversarial, Codex)

`evidence/challenge-C1.json`, reviewed commit `5f9cbfbc`, base `c9e5d63a`: 5 findings (1 P1, 3 P2, 1 P3). Findings 2 and 3 shared one cause: the offer told the agent to keep the same line, against the recheck's request that a free-form `blocked:` line change. The text now asks for one line on what changed and a §Blockers proof-form line (`7de8f623`).

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P1 a concurrent duplicate stop can take the later-message claim | fixed in `d2754786`: for an eligible hand-back the later-message check runs inside the notice lock right after the delivery claim (claim order unchanged) |
| 2 | P2 runnable step beside the wait | fixed: no runnable step in any sentence |
| 3 | P2 invites repeating an invalid reservation | fixed: proof form required in the offer |
| 4 | P2 another hook's block joined by the host | the offer text is conditional on no other reminder asking for more; recorded in `hooks/AGENTS.md` |
| 5 | P3 question fixture never reached the recheck | fixed: edit evidence seeded, block asserted first |

## Delta D1 (Codex)

`evidence/delta-D1.json`, reviewed `7de8f623` against `5f9cbfbc`: 5 findings (2 P2, 3 P3), no P0/P1. Fixed in `d2754786`, covered by the test and mutation walk above.

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 `names_step` reads only the last prose lines | fixed: per-sentence scan |
| 2 | P2 a message answered in an earlier turn withholds the offer for the session | fixed: the in-lock later-message claim scopes it (C1 #1) |
| 3 | P3 advice on the user's choice read as a step | fixed: the `ADVICE` exclusion beside a choice question |
| 4 | P3 tests did not pin the offer's wording | fixed: proof form and other-reminder condition asserted |
| 5 | P3 offer over the 700-character budget | fixed: shorter text; budget asserted with the line-numbered policy pointer |

## Repository checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: `ccl_skill_check_interim_ok`, `r0_status=public-fallback`. R0 pending maintainer audit: `ALIAS_AUDIT_CMD` is unset and no private audit wrapper exists in any host directory on this machine.
- `git diff --check`: clean.
- `make -k test` on `d2754786` (Python 3.11.17, umask 022): `repo_gates_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`, the three `review_gate_abort_leak_ok` legs and every `hooks/` suite passed. Two code-review suites failed: `skills/code-review/scripts/test_review_diff.sh` fails the same way on the base checkout in this environment (its dsh cases read a local reviewer configuration; 51 failures on base), and `skills/code-review/scripts/test_review_gate.sh` failed one case under the parallel run and passed alone on this candidate (rc=0) and on base. This change touches neither.
- The system Python here (3.11.2) lacks `tarfile` extraction filters, which `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` needs; it fails the same way on base, so the run above used Python 3.11.17.
