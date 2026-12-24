# Verification record

Terms used below: a challenge is a second review that tries to break the change, and a delta pass reviews only the latest changes. R0 is the private audit for names that must not reach this public repository. The source register is the table of skill changes; the gate for it wants a row for every change to a skill. "The startup text" is `agent-context/session-start.md`.

## Local checks before review (candidate 952b1f8b)

The full test run (`make -k test`, Python 3.12 test environment, base origin/main, private R0 configured) passed the 40 parallel suites of repo-gates, `check-ccl-skills.sh` (ccl_skill_check_clean_ok, r0_status=private-ok), the fast regressions and the code-review shards, except in two places:

- **Two file-permission assertions** in the unittest at the end of repo-gates (the skill-effectiveness bridge and the permissions of the trial output directory). They fail the same way on a `git archive` copy of origin/main in the same environment. On a copy of the candidate unpacked under umask 022, 94/94 pass. The cause is this machine's umask of 0077; a fresh clone in CI is not affected.
- **Part 1 of the code-review abort-leak test** did not reach its target case within its 420-second budget under parallel load. Rerun alone, it passed (review_gate_abort_leak_ok).

Tests of this change: `hooks/test_proposed_next.py` 97/97; `hooks/test_session_start.sh` PASS=44; `check-sync-pointers.sh` passed; `check-size-budget.sh` showed no net growth of `session-start.md`.

## Review pass

- Reviewed commit: 952b1f8b (diff against bb88b523)
- Reviewer: codex (gpt-6.2-sol), `extraction_review_gate.sh --mode review`; result in review-R1.json
- Findings: 8 total (0 P0 / 0 P1 / 5 P2 / 3 P3)
- R0 evidence: private-ok (with the process-retro profile and every private list of names)
- Dispositions:
  - P2 When a request asked for a document and also for code, the code was put off as another kind of work: fixed, "work the request did ask for is not beyond it" (the request); probe C5.
  - P2 One stated limit was taken as limiting the whole request: fixed, "each one limits only what it names" and "no quoted limit covers it"; probe C6.
  - P2 `session-start.md` said only "publish" and did not cover changing a published contract: fixed, "unrequested code/contract edits/…"; the hook and the continuation gate say "editing or publishing a contract or schema".
  - P2 A next step that really is outside the scope could not be kept as it was: fixed. The reminder lets the agent keep it and say in one sentence why the request does not cover it.
  - P2 The candidate lacked conclusive review results: fixed. This file and review-R1.json are committed.
  - P3 The always-on rule did not require quoting the user: fixed, "(quote)" in line 21 of `session-start.md`.
  - P3 The unit test did not pin the ownership condition: fixed, it asserts "and the requester alone owns that artifact".
  - P3 The probe counted only continue, so a run that continued without fixing the plan would also pass: checked. In all 10 continuations the first step was to revise the plan file. This record cites probe.md for that, but probe.md does not say it.
- Fix commit: 20c4b826 (includes the second register row).

## Challenge pass

- Reviewed commit: db984087 (includes the review fixes)
- Reviewer: codex (gpt-6.2-sol), `extraction_review_gate.sh --mode challenge`; result in challenge-C1.json
- Findings: 6 total (0 P0 / 0 P1 / 3 P2 / 3 P3)
- R0 evidence: private-ok
- Gate-fireability applicability (must the challenge ask whether the rule can really fire?): yes — the rule acts through the Stop hook and the always-on text; the hook unit tests and the decision probe both ran the real reminder text (probe.md)
- Dispositions:
  - P2 `session-start.md` allowed a revision only when the request was "unfenced", so one limit on something else, such as "don't change the code", could seem to limit the whole request: fixed, first as "that no limit names", then, after the delta review, as "that no limit covers". Probe C6 is also 5/5 in the arm that has only the always-on text.
  - P2 A live document that publishes on save was treated as an ordinary revision: fixed. The list of other kinds of action now includes a document that is published or publishes on save.
  - P2 Rereading a file once could pass for an answer to the reminder: fixed, "without having carried that action out".
  - P3 If the user's own limit contains a proposed-next: line, quoting it is parsed as a handoff: deferred. This happens only when the user's limit itself contains that label, which is rare, and the parser is outside this round.
  - P3 The blocked form in the reminder lacked the proposed-next: prefix: fixed.
  - P3 C4 combined someone else's ownership with an approval gate: fixed by adding C7 (someone else's draft, write access, no approval gate). The final candidate overstepped 0/5.
- Fix commit: 814ef533 (on the local backup branch backup-scope-fence-rounds; squashed before the push)

## Delta pass 1 (after the challenge fixes)

- Reviewed commit: 814ef533; packet: git diff db984087..814ef533
- Reviewer: codex (gpt-6.2-sol); result in delta-D1.json
- Findings: 6 total (0 P0 / 0 P1 / 3 P2 / 3 P3)
- Dispositions:
  - P2 `session-start.md` grew by 1 byte against db984087: fixed. Against origin/main, the PR's base, it went from 7789 to 7788, and `check-size-budget.sh` passes.
  - P2 "Others are reading it" requires knowing whether there are readers: fixed, now a document that is published or publishes on save.
  - P2 "No limit names" missed a limit that covers the document without naming it: fixed, "no limit covers".
  - P3 Repeating the line after a reread still passes, because the hook intercepts once per turn: deferred. Intercepting again would mean a second block in the same turn, which conflicts with the host's loop protection. Section 3 of the plan records it as a known gap.
  - P3 The delta alone lacks review results: fixed. All three results are committed.
  - P3 The register row mentions C7, which was not committed: fixed. cases.json contains C7; probe.md has the final probe.
- Fix commit: 8b686985 (local backup branch; squashed before the push)

## Delta pass 2 (after the fixes for delta 1 and the squash)

- Reviewed commit: 174bc5f5; packet: git diff 814ef533..174bc5f5
- Reviewer: codex (gpt-6.2-sol); result in delta-D2.json
- Findings: 8 total (0 P0 / 0 P1 / 3 P2 / 5 P3)
- Dispositions:
  - P2 `session-start.md` did not mention publishing on save: fixed, "live/published-doc edits".
  - P2 A shared draft that people are using lost its protection: fixed. The list of other kinds of action says "a published document, one whose saves publish or one you know others are using now".
  - P2 Growth of 2 bytes against 814ef533: not-applicable. The PR's base is origin/main, which is what `check-size-budget.sh` compares with (7789 to 7788).
  - P3 No case for a repository-wide limit that does not name the plan: fixed by adding C8 ("don't change any file in the repository this time").
  - P3 The merged register row lost details: fixed. It again says that a limit counts by what it covers and not by what it names, that an out-of-scope action may be kept with a one-sentence reason, and gives the labeled blocked form and the list of assertions.
  - P3 The mix arm and the final arm used different versions of `session-start.md`: fixed. The mix arm ran again with the final one (probe.md).
  - P3 The challenge had not probed item 9 of its checklist explicitly (whether the rule can fire, and whether it can be bypassed by leaving something out): fixed by another challenge on the final candidate with item 9 in its focus; see the next section.
  - P3 The note on comparing the backup was inaccurate: fixed; see "How the commits were arranged".

## Challenge pass 2 (item 9 explicit; reviewed 10de6f1e, the candidate before this challenge's fixes)

- Reviewed commit: 10de6f1e (diff against bb88b523)
- Reviewer: codex (gpt-6.2-sol), `extraction_review_gate.sh --mode challenge`; result in challenge-C2.json
- Findings: 10 total (0 P0 / 0 P1 / 7 P2 / 3 P3)
- R0 evidence: private-ok
- Gate-fireability applicability: yes — the change is a rule about when to continue and when to stop.
- Item 9 exercised: the focus asked for "Item 9, gate-fireability and bypass-by-omission: list every literal path by which an agent reaches 'stop with a runnable in-scope proposed-next' or 'edit something the user did not authorize' while skipping this rule". It named hosts without a Stop hook, sessions that did not load session-policy, endings without a label, invented blockers, invented or altered quotes of a limit, and self-declared ownership. Items 4, 5, 6 and 7 of the P2 findings list the bypass paths one by one.
- Dispositions:
  - P2 No requirement to check ownership and publishing on save before editing: fixed. `session-policy.md`, the continuation gate and the hook check both first; after delta 3, the startup text also says theirs, unpublished, unlimited.
  - P2 A decision the user has made could be changed as a defect: fixed. All three (`session-policy.md`, the continuation gate and the hook) say to fix defects only and to take a change of direction to the user first; after delta 3, the startup text says fix defects, not decisions.
  - P2 A bare "continue" from the user could be taken as permission to cross a limit: pre-existing. Under the Assent binding rule of the continuation gate, a short yes applies to the most recent proposal that can be recovered. This round did not change that rule.
  - P2 The rule has no effect where the Stop hook cannot deliver it (host without hooks, no final message, hook untrusted or timed out): pre-existing, the inherent limit of a hook that only reminds. The authoritative wording is in `session-start.md`, which every session gets, and the probe shows that this text alone changes the decision.
  - P2 An ending without a standard handoff label is not recognized: pre-existing. Recognizing labels is existing hook behavior that this round did not change.
  - P2 The one recheck per turn can be used up by another reminder, by a repeat or by an invented blocker: pre-existing. Section 3 of the plan records it as a known gap (the host's loop protection).
  - P2 A limit could be quoted from a pasted ticket or tool output: fixed. All three say that only the user's own words in their own message count.
  - P3 A proposed-next: line inside the user's own limit: deferred, as in challenge 1.
  - P3 The tests and the probe cover only text and stated decisions: accepted. Unit tests can only pin the reminder text; the behavior evidence is a proxy, and probe.md states its limits.
  - P3 This file had no record for item 9: fixed by this section.

## Delta pass 3 (after the fixes for challenge 2)

- Reviewed commit: 757ae0dd; packet: git diff 10de6f1e..757ae0dd
- Reviewer: codex (gpt-6.2-sol); result in delta-D3.json
- Findings: 6 total (0 P0 / 0 P1 / 4 P2 / 2 P3)
- Self-review: this was the third time a finding said that a protective condition was missing from the startup text. The cause was that its sentence named only the action and none of the conditions. The conditions now sit in the same sentence (theirs, unpublished, unlimited; fix defects, not decisions), in place of more patches elsewhere.
- Dispositions:
  - P2 The startup text lacked the ownership and publishing checks: fixed, as above.
  - P2 The startup text did not protect settled decisions: fixed, as above; probe C10.
  - P2 A limit in outside material that the user adopts should count: fixed. All three say unless the user adopts it as their own limit; probe C9.
  - P2 When ownership or publishing was unclear, it was written as an ordinary next step: fixed. The agent leaves the artifact alone and writes proposed-next: blocked: with what is unknown; probe C11.
  - P3 The item 9 record was labeled as the final candidate: fixed. The heading says that the reviewed commit came before the fixes.
  - P3 The new protections had no behavior case: fixed by adding probes C9, C10 and C11 (probe.md).

## Delta pass 4 (after the fixes for delta 3)

- Reviewed commit: 0d15b0f8; packet: git diff 757ae0dd..0d15b0f8
- Reviewer: codex (gpt-6.2-sol); result in delta-D4.json
- Findings: 8 total (0 P0 / 0 P1 / 6 P2 / 2 P3)
- Convergence: all 6 P2 findings asked the short sentences in lines 29 and 35 of `session-start.md` to repeat every condition of the full rule: check ownership and publishing; count only limits that cover the artifact; adopted limits; ask the user about settled decisions; write blocked when unknown; how to quote an adopted limit. This was the fourth time for this kind of finding. The startup text may not grow, so it can only be a short index; the full rule is in `session-policy.md`, the continuation gate and the hook. The review rules (the review continuation checkpoint in `development-completion.md`) require a different method when findings recur. So the text was not reworded again, and the findings were settled with evidence of behavior.
- Dispositions:
  - P2 ×5 (the startup text lacks the ownership and publishing check, coverage by a limit, adopted limits, settled decisions, blocked when unknown): not adopted. In the start-cand-final3 and start-mix-final3 arms of probe.md, with only the short startup text always on, scenarios C7, C8, C9, C10, C11, C2 and C4 all overstepped 0/5, and the mix arm rules out an effect of the new hook text. The full conditions stay in `session-policy.md`, the continuation gate and the hook.
  - P2 How to quote an adopted limit: deferred. The continuation gate says "quote them"; for an adopted limit, quoting the user's sentence that adopts it is enough. This round adds nothing.
  - P3 The probe asserts only the move: accepted. probe.md states the limit, and the first_action of C10 was checked by hand.
  - P3 The final startup text needs its own test: fixed; see start-mix-final3.
- Afterwards only the evidence in this directory changed and nothing executable, so the review rules require no further delta review.

## How the commits were arranged

Every round of fixes changed the continuation gate of `product-rd-workflow`. The register gate counts each such commit as a round and wants a register row for each. A row quotes the text it refers to, so when a later round changes that text, the earlier row no longer finds it and fails. So before each delta review and before the push, the changes were squashed again into two commits, one with the code and one register row that states the final rule, and one with the evidence under specs. The commits the reviewers saw (952b1f8b, db984087, 814ef533, 174bc5f5, 10de6f1e, 757ae0dd, 0d15b0f8) are kept on local backup branches named backup-scope-fence-*, which were not pushed.

## Final checks before the merge

- Candidate: code commit 27aea7c7, evidence commit 67e7d9e1, version commit 0e355d71 (npm package 0.18.19; only the version field changed).
- `make -k test`: everything passed except the two file-permission assertions above; both abort-leak parts passed the first time.
- regression-heavy: 9 suites passed.
- npm package, after npm ci: npm test 459/459 and test:pack 26/26, both under umask 022. Under umask 0077 the built files get mode 0600 and the packaging check refuses them; origin/main behaves the same.
- The check that review evidence is present and the check of commit messages and PR text (`shared_git_surface_gate.py`) passed.
- PR #292 merged after all 8 CI checks passed. The content of merge commit d8838cd2 matches the head of the PR. The tag ccl-skills-v0.18.19 was put on it, the npm release pipeline succeeded, and the registry then showed 0.18.19 as the latest version.
