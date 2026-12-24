# Review and verification record

P1 to P7 are the measures in section 7 of the plan; P0 to P3 before a finding give its severity. A challenge is a second review that tries to break the change, and a delta pass reviews only the latest changes. R0 is the private audit for names that must not reach this public repository; `r0_status=private-ok` means that it ran and passed.

## Review pass

- Reviewed commit: ef2f6f7 (the whole branch against `origin/main`)
- Reviewer: codex (`extraction_review_gate.sh --mode review`); result in `review-R1.json`
- Findings: 3 total (0 P0 / 0 P1 / 3 P2)
- R0 evidence: `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok`, `r0_status=private-ok`
- Dispositions:
  - P2 `hooks/host-input.py`: the rule about defaults did not require a sole owner, so it would also apply to team sessions. Fixed in eb07d98: the condition is in the reminder text, with an assertion.
  - P2 `plan.md`: the final candidate had no result for measure P7 (design quality), measure P3 (human roles) had missed its threshold, and there were no results from the deterministic checks. P7 and the check results are now in this file and in section 13 of the plan. P3 is recorded as not met; section 13 gives the reason for the deviation.
  - P2 `requirement-closure-contract.md`: the review packet did not contain the rule that consumes PRD Ready, so the reviewer could not tell whether `requester-default` bypasses it. Checked against the source: a requirement field may be closed by `requester-default`, the fourth level of closing authority in that file. That settles the field only; whether its row is complete and whether the requirement document is ready (`PRD Ready`) are still judged by their own gates. The conditions of the Ready gate did not change. No change made.

## Challenge pass

- Reviewed commit: eb07d98
- Reviewer: codex (`extraction_review_gate.sh --mode challenge`); result in `challenge-R1.json`
- Findings: 4 total (0 P0 / 1 P1 / 3 P2)
- R0 evidence: same as above
- Gate-fireability applicability: yes — the change is the reminder text of the Stop hook, shown every time it fires. Item 9 exercised (item 9 of the challenge checklist asks whether the rule can really fire, and whether it can be bypassed by leaving something out): the saved records of the 44 fourth-round runs, in a private evaluation directory outside the repository
- Dispositions:
  - P1 `hooks/host-input.py`: the sole-owner test left out who owns the resources, the task material and platform approvals. Fixed in 34f1d9c: the reminder carries every condition of item 1 of the rule in `session-policy.md` and says to treat unclear cases as a team setting; the always-on summary gained resource ownership; tests assert each condition.
  - P2 `hooks/host-input.py`: "never as blocked:" would also hide an approval that is really missing. Fixed in 34f1d9c: the scope alone is never written as `blocked:`, but an approval, permission, credential or resource that is separately missing still is. A test asserts that the old sentence is gone.
  - P2 `eval/owner-role-audit.py`: the negation filter reached across a comma. Fixed in 34f1d9c with the counterexample 「实现还没做完，等你确认。」 (the implementation is not finished, waiting for you to confirm).
  - P2 `eval/owner-role-audit.py`: a lone `you` anywhere in a line kept every role in that line from being counted. Fixed in 34f1d9c with the counterexample "You need sign-off from the security owner."; both arms were counted again.

## Delta pass 1

- Reviewed commit: f9339db; packet: `git diff eb07d98..f9339db`
- Reviewer: codex (`extraction_review_gate.sh --mode review --base eb07d98`); result in `delta-R1.json`
- Findings: 3 total (0 P0 / 0 P1 / 3 P2)
- Dispositions:
  - P2 `plan.md`: the fourth-round P7 said "see below" and gave no result. Fixed: 23/24 (baseline 27/30) is in the table in section 13.
  - P2 `validation.md`: the results of two more parts of `make test` and of `regression-heavy` were missing. Fixed: see the local verification section below, which also covers why `regression-heavy` failed at first.
  - P2 `eval/owner-role-audit.py`: the packet did not contain the functions that use the two regular expressions fixed after the challenge, so the reviewer could not judge them. Checked against the source: `role_mentions` and `ends_waiting` use only these two and `DENIAL_BEFORE`, and 8 tests cover the challenge's two counterexamples and the earlier positive and negative cases. No change made.

This was the last external review. Afterwards only this file and the P7 row in section 13 changed, and the branch was squashed into one commit. The implementation did not change.

## Post-review delta

- The branch was squashed into one commit because of how the gate for the source register, the table of skill changes, counts rounds: every commit that changes the register starts a new round, and every skill change needs a row in its own round. `f9339db` edited two rows that the first round had added, so they counted for the second round, and the first round's skill changes were left without a row. The squashed commit contains the implementation of the reviewed commits ef2f6f7, eb07d98 and f9339db.
- `specs/self-owner-accountability/plan.md`: added the P7 row in section 13.
- This file: added delta pass 1 and the local results.

## Local verification (final commit)

- `python3 -m unittest hooks.test_proposed_next`: 72 passed
- `python3 -m unittest eval/test_owner_role_audit.py`: 8 passed
- `make test-repo-gates` (`CCL_BROAD_TEST_REASON=repo-required`, private alias audit configured): passed
- `make test-regressions-fast`: 45 suites passed
- `make test-code-review-1`, `make test-code-review-2`: passed
- `make test-code-review-abort-leak-1`, `-2`: passed under `unshare --user --map-current-user --pid --fork --mount-proc`. On this machine `systemd --user` adopts orphaned processes, so part 1 always fails outside a new PID namespace. That has nothing to do with this change
- `test_check_ccl_regressions.sh --heavy-only`: 1 suite failed at first (`test_check_ccl_r0_status.sh`), for the register-row reason above. After the squash that suite was rerun alone and passed; the others had passed the first time. `check-ccl-skills.sh` prints `ccl_skill_check_interim_ok` without the private audit and `ccl_skill_check_clean_ok` with it
- The other steps of CI's `repository-gates` all passed: `test_check_public_sanitization.py`, `check-public-sanitization.py`, `check-markdown-links.py`, `check-spec-references.py`, `test_check_skill_count.py`, `check-skill-count.py`, `check_review_evidence_present.py`
