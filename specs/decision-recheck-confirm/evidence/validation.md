# Validation — decision-recheck-confirm

Base: `origin/main` at `c9e5d63a`. Commit ids below name the reviewed candidates. The submitted implementation is the one described under Follow-up C6.

## Behavioral evidence (RED-baseline)

- `hooks/test_proposed_next.py` with the offer cases, run against the base tree (`git archive origin/main`, test file copied in): `test_complete_hand_back_may_be_confirmed_instead_of_repeated` and `test_reminders_show_a_short_text_and_name_their_rules_sections` fail, because the base reason has no offer.
- Mutation walk on the submitted implementation, each mutant restored after its run: dropping the `hands_back_to_user` condition, the `names_step` condition, the headless-entrypoint condition, the offer's section claim, or the no-format-gap condition turns `hooks/test_proposed_next.py` red; claiming the section check whenever no section note exists (instead of only with the offer) fails 5 existing tests.
- Follow-up round: `test_outstanding_work_withholds_the_short_confirmation` fails with the offer kept on the outstanding-note branch (`'do not repeat that message' unexpectedly found`). Mutants killed on the follow-up: keeping the offer on that branch; stripping only the offer text while the internal flag stays set; spending `delivery-restop` on that branch.
- `test_codex_short_confirmation_is_rechecked_like_a_rewrite` checks the registered Codex limitation against current code in the delivering turn: a proven reserved wait ends the turn, while free-form and refused lines draw `Re-stop check:`, the same as for a rewrite. The limitation was recorded as closed, and the docs now describe this behavior.
- `hooks/test_proposed_next.py`: 175 passed, both with an inherited `CLAUDE_CODE_ENTRYPOINT=sdk-cli` and without it. `hooks/test_host_input.py`: 48 passed.

## Live agent runs

Real interactive sessions on `8aa0ebc0` hook code. Claude Code loaded the plugin with `--plugin-dir`. Codex used an isolated `CODEX_HOME` whose plugin cache held this tree. Each run used a scratch repository with a one-function edit and a hand-back asking the user to pick a parameter type.

| Host | Scenario | Hook result | Agent result |
| --- | --- | --- | --- |
| Claude Code | hand-back with sections | recheck with the offer | two-line reply, turn ended; the line stayed free-form `blocked:` (seen twice) |
| Claude Code | one-line hand-back | recheck without the offer, asks for 【A】 | kept the user's one-line format |
| Claude Code | `claude -p` (headless) | recheck without the offer | repeated the full hand-back |
| Claude Code | hand-back claiming no write access | recheck with the offer | short reply with a `reserved` quote; the access note is Codex-only on base |
| Codex | hand-back with sections | recheck with the offer | one line plus `blocked: reserved — 「…」`, no re-stop, turn ended |
| Codex | one-line hand-back | recheck without the offer, asks for 【A】 | repeated line drew `Re-stop check:`, then a `reserved` line |
| Codex | hand-back claiming no write access after a command | recheck joined by the access note, no offer | ended on `done —`, drew the access re-stop |

Not reproduced live: the outstanding-test join. A real agent runs the requested tests, so this case is covered only by `test_outstanding_work_withholds_the_short_confirmation`.

## Review history

Seven external passes, all Codex (`evidence/*.json`). The first four reviewed candidates that gated the offer on new detectors. The fifth reviewed the simplified design. The last two (R6 review and C6 challenge, base `0841f405`) reviewed the follow-up on the two items R5 left open.

- R1 `review-R1.json` on `acd1299d`: 8 findings (5 P2, 3 P3). The first candidate added the offer inside `decision_recheck` and stripped it when some notes joined; findings showed other joins it missed.
- C1 `challenge-C1.json` on `5f9cbfbc`: 5 findings (1 P1, 3 P2, 1 P3). P1: a concurrent duplicate stop could take the later-message claim. Two P2 shared one cause: the offer told the agent to keep the same `proposed-next:` line, against the recheck's request that a free-form `blocked:` line change. The text now asks for a §Blockers proof form.
- D1 `delta-D1.json` on `7de8f623`: 5 findings (2 P2, 3 P3) in the step and later-message detectors.
- D2 `delta-D2.json` on `8d8610b5`: 10 findings (2 P1, 5 P2, 3 P3), again in those detectors: lock and claim availability, lock-held transcript reads, sentence-scan cost and quoting.

After D2 the design was revisited rather than patched again. The offer decides only how a standing hand-back is written; whether it stands is the recheck rules' call, and a full repeat gives the same room to ignore a reminder. The new detectors and the in-lock later-message read were removed (`0ce35fd0`), which removes the premise of the C1 and D2 P1 findings.

## Review R5 (`review-R5.json`, on `0ce35fd0`): 8 findings (4 P2, 4 P3), no P0/P1

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 offer on stops that are not hand-backs (an announcement) | fixed: `hands_back_to_user` required; status-answer and announcement cases tested |
| 2 | P2 offer invites dropping a named step | fixed: `names_step` excludes it, the detector the base uses to fire the recheck |
| 3 | P2 the claim also spends the format check for a different later hand-back in the turn | kept: the section note already spends the turn's one format check the same way; recorded in `hooks/AGENTS.md` |
| 4 | P2 headless callers may see only the last reply | fixed: no offer when `CLAUDE_CODE_ENTRYPOINT` is an SDK entrypoint; tested |
| 5 | P3 claim decided from rendered text | fixed: internal `_confirm` flag |
| 6 | P3 offer plus a joined access note exceeds the 700-character budget | left open at R5; closed in the follow-up: the offer is withheld when that note joins |
| 7 | P3 positive fixture lacks a proof-form reply and the wording assertion | fixed: the reply uses `blocked: refused —`, and "say in one line what changed" is asserted; the Codex re-stop item was closed in the follow-up |
| 8 | P3 evidence described removed safeguards | fixed: this file |

## Follow-up R6 (`review-R6.json`, on `053d4325`): 4 findings (1 P2, 3 P3), no P0/P1

1. P2 docs claimed a proven refused line passes the Codex re-stop: fixed, because only reserved waits are exempt. The docs now say so, and a refused leg is tested.
2. P3 free-form retry used a new turn id: fixed, each leg runs its retry in its own delivering turn.
3. P3 withholding could still spend the section claim: fixed, a sectionless same-turn retry must still be asked for sections.
4. P3 an inherited SDK entrypoint could make offer tests pass or fail for the wrong reason: fixed, the offer tests set an interactive entrypoint.

## Follow-up C6 (`challenge-C6.json`, on `2b537df2`): 1 finding (P3), no P0/P1

1. The outstanding-work retry lacked the delivered hook prompt, so it exercised only the format reminder. Fixed: the retry now records the prompt and must return `Re-stop check:` with the missing-section note. This was a test-only change after the challenge, so it is covered by the mutation above, not by another external pass.

## Maintainer review M1 (`review-M1.json`, on `f3148aa5`, base `e6b20cfb`): 11 findings (5 P2, 6 P3), no P0/P1

Run after merging `main`, over the whole PR diff, with `--client-order gemini,kimi,codex`. Gemini returned an account-suspension notice and read nothing. Kimi timed out after 900 s on a host at load ~50. Codex answered.

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 the repair follow-up's permission question reaches the recheck without the outstanding-work check | fixed on `a4f22b92`; generalized after M2 (below) |
| 2 | P2 `names_step` reads only the closing prose lines | kept: the same detector decides whether the recheck fires at all, so the base shares the blind spot; the previous message, with that step, was already shown on an interactive host |
| 3 | P2 a headless `codex exec` caller may keep only the short reply | fixed on `a4f22b92`; tightened after M2 (below) |
| 4 | P2 an unlabelled hand-back with a table gets the offer | kept: the section check reports table faults only for hand-backs that wait on the user, and the table was already shown; `hooks/AGENTS.md` now names `sections_note` instead of claiming "no table" |
| 5 | P2 a second `names_step` scan of a very long final may exceed the 5 s budget | fixed on `a4f22b92` with a cache; replaced after M2 (below) |
| 6 | P3 an unavailable section claim still leaves the offer | fixed: the offer is withdrawn from that stop; tested |
| 7 | P3 a recommendation about the user's own choice reads as a step | kept: the miss withholds the offer, which is the base behavior |
| 8 | P3 the status-only fixture does not isolate the hand-back guard | fixed: `decision_recheck` is called directly on a complete status answer |
| 9 | P3 Codex retries do not assert the missing-section note is absent | fixed: asserted |
| 10 | P3 the headless fixture does not check the claim stays unspent | fixed: a sectionless retry in the same turn must get the format check |
| 11 | P3 D2's reviewed commit was recorded as `d2754786` | fixed: `8d8610b5`, as `delta-D2.json` records |

Mutation walk on the fixes, each mutant restored after its run: dropping the Codex `exec` check, keeping the offer after an unavailable claim, and keeping the offer on the repair path each turn `hooks/test_proposed_next.py` red.

## Maintainer challenge M2 (`challenge-M2.json`, on `a4f22b92`, base `f3148aa5`): 5 findings (4 P2, 1 P3), no P0/P1

Codex only: Gemini is suspended on this account and Kimi times out on this host. The findings repeat M1's class: the offer is granted on evidence that is missing or read too narrowly. Instead of a patch per case, the transcript- and summary-dependent conditions now sit in one place in `proposed_next`, which withholds the offer unless the evidence is complete.

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 `codex exec resume` on a thread started interactively keeps its `cli` header | kept as a known limit, recorded in `hooks/AGENTS.md`: the rollout records no later source, and the rollout recorder appends to the existing file |
| 2 | P2 an empty or blank first transcript line counts as interactive | fixed: only a readable first line that is not an `exec` header shows an interactive host; tested |
| 3 | P2 a repair permission question with a `blocked:` label bypasses the repair withholding | fixed: the offer is withheld whenever the turn's summary shows an open repair (`remedy_due`, `checked_repair`) or is missing, whichever path drew the recheck; tested with and without the label |
| 4 | P2 a choice question changes the cache key, so the step scan still runs twice | fixed: the cache is removed and the offer needs a final of at most 64 KiB, so a long final never reaches the extra scan; tested by failing the scan on a longer final |
| 5 | P3 a deeply nested JSON header raises `RecursionError` from the header read | fixed: the read treats any decode error as unreadable; tested directly, since the same line also empties the turn summary |

Mutation walk on the final code, each mutant restored after its run: dropping the open-repair check, the `exec` check, the blank-header check, the broad decode `except`, the length bound, or the withdrawal after an unavailable claim each turns `hooks/test_proposed_next.py` red. `hooks/test_proposed_next.py` and `hooks/test_host_input.py`: 224 passed.

## Maintainer delta M3 (`delta-M3.json`, on `00cab82f`, base `a4f22b92`): 6 findings (3 P2, 3 P3), no P0/P1

The last external pass. The findings below are settled with tests that fail first or with measurements.

| # | Finding | Decision |
| --- | --- | --- |
| 1 | P2 an incomplete turn summary (`context_complete` false) counts as no open repair | fixed: an incomplete summary withholds the offer; tested |
| 2 | P2 the 64 KiB bound counts characters, not UTF-8 bytes | fixed: `CONFIRM_MAX_BYTES` measures the encoded final; tested with multibyte text |
| 3 | P2 without the cache, other callers scan a long final several times | kept: pre-existing. The cache was added and removed inside this PR. With the reviewer's input (a 1.5 MB final ending in an announced rerun and `done —`), `origin/main` runs `names_step` 4 times (9.3 s) and this branch 4 times (8.7 s), at load ~60. The offer's own scan stops at 64 KiB. |
| 4 | P3 the empty-header case wrote a newline | fixed: the case writes an empty file |
| 5 | P3 missing-summary and `remedy_due` withholding were not isolated | fixed: each of a missing, incomplete and `remedy_due` summary is tested on an otherwise eligible hand-back with a readable header |
| 6 | P3 the repair test did not check the claim stays unspent | fixed: a sectionless retry in the same turn must get the format check |

Mutation walk on the final code, each mutant restored after its run: dropping the missing-summary, incomplete-summary, `remedy_due`, `checked_repair`, `exec`, blank-header, broad decode `except` or length check, counting characters instead of bytes, stripping the offer text while keeping the flag, or keeping the offer after an unavailable claim each turns `hooks/test_proposed_next.py` red (11 mutants, 11 killed).

## Repository checks

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`: `ccl_skill_check_interim_ok`, `r0_status=public-fallback`. R0 pending maintainer audit: `ALIAS_AUDIT_CMD` is unset and no private audit wrapper exists in any host directory on this machine.
- Maintainer R0 audit on the branch after merging `main` at `e6b20cfb`: `check-ccl-skills.sh` with the private alias audit gives `r0_private_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok`. On the same merge: `hooks/test_proposed_next.py` 175 passed, the review-evidence check passes (5 review, 2 challenge), and `make test-repo-gates` gives `repo_gates_ok: 46 suites`. Its only failure is the checkout-mode assertion in `eval/test_skill_effectiveness_bridge.py` under a 077 umask, described below.
- `git diff --check`: clean.
- `make -k test` on `65a6fa68` and again on `8aa0ebc0` (Python 3.11.17, umask 022; later commits change only docs), same result both times: `repo_gates_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`, `code_review_shard_2_ok: 10 suites` and the three `review_gate_abort_leak_ok` legs. One suite failed: `skills/code-review/scripts/test_review_diff.sh`, which fails the same way on the base checkout in this environment (its dsh cases read a local reviewer configuration; 51 failures on base). This change does not touch it.
- The system Python here (3.11.2) lacks `tarfile` extraction filters, which `skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` needs; it fails the same way on base, so the run above used Python 3.11.17. Files checked out under a 077 umask fail a mode assertion in `eval/test_skill_effectiveness_bridge.py`; the run used 022.
