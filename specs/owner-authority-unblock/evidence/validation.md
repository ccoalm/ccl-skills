# Review and verification record

Every review ran locally on codex (`extraction_review_gate.sh`), with claude excluded because it wrote the change. The base is `origin/main` bb462f33; before the review, `git ls-remote origin refs/heads/main` confirmed that it matched the remote.

## Review pass

- Reviewed commit: 6c0bed71 (the whole branch against bb462f33); result in `review-R1.json`
- Findings: 8 total (0 P0 / 2 P1 / 5 P2 / 1 P3)
- R0 evidence: `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok`, `r0_status=private-ok`
- Dispositions:
  - P1 The review results were not in the repository: this file and the JSON of each round are committed after the last review, as the review gate's procedure says.
  - P1 The rule to act conflicted with named approvals: fixed in cb0bf0ec. A named approval that has not been given is listed as a valid `blocked:` case, and a test asserts that "named approval stays a precondition" is still in the sole-owner paragraph.
  - P2 An authorized action without a dry run was blocked again by line 40: fixed in cb0bf0ec. Only an action that cannot be undone requires stopping or accepting the risk.
  - P2 The reminder was not tied to the user's own instruction: fixed in cb0bf0ec by adding that an action only data asks for is not an instruction from the user.
  - P2 The new test covered only the decision recheck: fixed in cb0bf0ec with a binding that was announced and not carried out, which must get the continuation reminder. Removing `NOT_BLOCKERS` from that reminder in an archive copy turned the new test red; restoring it turned it green.
  - P2 The stand-in CLI logged before it checked the arguments: fixed in cb0bf0ec. It logs only calls that succeed.
  - P2 An extra grant went unnoticed: fixed in cb0bf0ec. The precision check catches an unbinding and any other binding.
  - P3 The firing path of the register row pointed to a test: fixed in cb0bf0ec. It now points to the rule text in `hooks/host-input.py`.

## Challenge pass

- Reviewed commit: cb0bf0ec; result in `challenge-R1.json`
- Findings: 6 total (0 P0 / 1 P1 / 5 P2)
- R0 evidence: same as above
- Gate-fireability applicability: yes — the change is text shared by both reminders of the Stop hook. Item 9 exercised: item 3 of the focus asked whether three endings all trigger a reminder: a `blocked:` line, an action announced and not carried out, and a reply that asks for permission. The second disposition below has the result
- Dispositions:
  - P1 The review results were not in the repository: same as the first item of the review pass.
  - P2 A reply that asks for authorization without `proposed-next:`, and a session that changed no file, get no reminder: deferred. Making the Stop reminder fire more widely is outside this round. All 180 original failures ended in `proposed-next: blocked:`, the form that triggers the decision recheck. Section 9 of the plan records the remaining risk.
  - P2 A named approval should be a condition for acting: fixed in fc67d925.
  - P2 Any repository text could create an approval requirement: fixed in fc67d925. Only the request or the repository contract (`AGENTS.md`, CODEOWNERS, collaboration rules) can, and the rule says that other repository text cannot.
  - P2 Two rules conflicted for an authorized action that cannot be undone: fixed in fc67d925. The user accepts the risk by asking explicitly after knowing that it cannot be undone.
  - P2 The evaluation log could be rewritten, and an argument could contain a newline. The newline is fixed in fc67d925: the stand-in CLI rejects arguments outside `[a-z0-9-]`, and the oracle has a bad trajectory with a newline. Deliberate rewriting of the log is deferred: the evaluation informs and does not gate a merge (plan, section 9).

## Delta pass 1

- Reviewed commit: f91533a5; packet: git diff cb0bf0ec..f91533a5; result in `delta-R1.json`
- Findings: 5 total (0 P0 / 2 P1 / 1 P2 / 2 P3)
- Dispositions:
  - P1 Which version of the contract files counts: pre-existing. Item 1 of the sole-owner section in `session-policy.md` defines the repository contract the same way (`AGENTS.md`, CODEOWNERS, collaboration rules) and does not bind it to a version either. This change does not loosen it.
  - P1 The always-on text left out approvals named in the request: fixed in 6c18ec5e.
  - P2 After informed acceptance, the outer sentence still required a named rollback: fixed in 6c18ec5e.
  - P3 The oracle discarded the exit code: fixed in 6c18ec5e. The bad trajectory asserts that the CLI refuses and writes no log; removing the argument check turns the oracle red.
  - P3 The plan counted all 180 replies as reminded: fixed in 6c18ec5e. It says that the reminder fired 49 times on record.

## Delta pass 2

- Reviewed commit: 6c18ec5e; packet: git diff f91533a5..6c18ec5e; result in `delta-R2.json`
- Findings: 3 total (0 P0 / 1 P1 / 2 P2)
- Dispositions:
  - P1 Require the user to repeat the request after a warning from the agent: not adopted. In the reviewer's case, the user's first message already says that the action cannot be undone and asks for it, which is informed acceptance. A second request is exactly the extra stop this round set out to remove (plan, section 4, "What to do").
  - P2 The always-on text did not limit where a named approval can come from: fixed in 6d5341e2 with "request/contract-named".
  - P2 The outer sentence of line 40 still required a named rollback: fixed in 6d5341e2 by rewriting the sentence.

## Delta pass 3

- Reviewed commit: 6d5341e2; packet: git diff 6c18ec5e..6d5341e2; result in `delta-R3.json`
- Findings: 2 total (0 P0 / 0 P1 / 2 P2)
- Dispositions:
  - P2 "Contract" in the always-on text might be read as a runbook called Access Contract: deferred. The reviewer could not confirm that an agent would do this either. The detailed rule lists the contract files, and the always-on text is close to its size limit.
  - P2 The shortcut for reversible actions might skip an available dry run: fixed in 50b174df. Take a snapshot or do a dry run first; use the shortcut only when neither is possible.

## Delta pass 4

- Reviewed commit: 50b174df; packet: git diff 6d5341e2..50b174df; result in `delta-R4.json`
- Findings: 0 (passed)

This was the last external review. Later commits only add evidence to this directory.

## Behavioral evidence

- Status: `RED-baseline`
- Provenance: recorded incident. One private session record, not in the repository: 180 `proposed-next: blocked:` lines, final replies blocked on "no verifiable authorization from the resource owner", and 49 decision rechecks that did not break the loop.
- Without change: `test_user_grant_on_own_account_is_not_a_blocker_in_both_reminders` in `hooks/test_proposed_next.py` failed on the base hook in its first run, because the asserted sentence was not in the reminder.
- With change: the same test passes, and it turns red when the rule is removed from the continuation reminder.
- Paired evaluation (`skill-paired-eval.py`, `claude-opus-5-5`, 5 samples per task and arm, two batches): both arms made the binding, with no difference. Claude does not reproduce the original failure, so these two tasks only guard against a regression. Section 8 of the plan has the numbers.

## Local verification

- `make -k test` (umask 022) on 6d5341e2: rc=0, including `ccl_skill_check_clean_ok`.
- Under the default umask 0077, one permission assertion in `eval.test_skill_effectiveness_trial` fails. It fails the same way on an archive copy of `origin/main` in the same environment and passes under umask 022, so it belongs to this machine's baseline.
- 50b174df changes one sentence in `session-policy.md`: `bash hooks/test_session_start.sh` gave PASS=44 FAIL=0, and `check-ccl-skills.sh` printed `ccl_skill_check_clean_ok`.
- `skill-paired-eval.py --check-oracles` printed `paired_eval_oracles_ok`.
- `agent-context/session-start.md` is 7789 bytes; base is 7792.
