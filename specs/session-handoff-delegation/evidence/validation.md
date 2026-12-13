# Validation

## External passes

All three ran through `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` on the local host; Claude was skipped as the implementer's family and Codex answered.

| Pass | Candidate | Result file | Outcome |
| --- | --- | --- | --- |
| Review | f767a64 against origin/main | `evidence/review-R1.json` | findings: 2 P1, 2 P2, all applied |
| Challenge | 106dd602 (review fixes) against origin/main | `evidence/challenge-C1.json` | findings: 2 P1, 1 P2, all applied |
| Delta | e9331dd0 against 106dd602 | `evidence/delta-D1.json` | findings: 1 P2, 3 P3, handled below without a further external pass |

Review findings: the trigger is an ownership transfer, not a new session (reviewers in their own session stay leaf workers); an in-progress slice goes through Manual transfer acceptance; merge follows the user's authorization; pins for the trigger and the read-only ban.

Challenge findings: binding limits from developer, repository or platform restrictions carry through, not only the user's words; an unstarted step with an earlier offer still needs acceptance; relocated links rebased to the playbook directory.

Delta findings, each closed by a red-then-green source check (mutation applied to the playbook, suite run, file restored):

| Finding | Fix | Mutation | Result |
| --- | --- | --- | --- |
| P2 undisclosable restriction | slice stays in this session | sentence removed | FAIL: undisclosable limits keep the slice local |
| P3 verbatim not pinned | pin includes "every binding limit verbatim" | replaced with "a summary of each binding limit" | FAIL: handoff carries binding non-user limits |
| P3 unstarted not pinned | pin includes "A step not yet started" | replaced with "A step with no commits" | FAIL: unstarted handoff with an earlier offer still needs acceptance |
| P3 link resolution | suite resolves every relocated link from the playbook directory | links reverted to one parent level | FAIL: relocated product-agent link does not resolve from the playbook |

The restored file passes. The commit after the delta pass has no further external review.

## Local checks on the final commit

- `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh`: ok; the handoff pins fail on the origin/main text (firing phrase absent).
- `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` with the private alias audit: alias_audit_ok, r0_status=private-ok; entrypoint word delta +0.
- `make test-repo-gates`: rc=0 on the final commit; `make test-regressions-fast`: rc=0 on e9331dd0 (the final commit changes only the playbook text and the suite pins it).
- `make test-code-review-1` and `make test-code-review-2`: rc=0 on the final commit.
- `make test-code-review-abort-leak-1` and `make test-code-review-abort-leak-2` (run under `unshare --user --map-current-user --pid --fork --mount-proc`): fail on this host. attempted: `make test-code-review-abort-leak-1` rc=2 and `make test-code-review-abort-leak-2` rc=2 on the candidate, each with "could not build the scenario in 3 attempts". Paired control on an origin/main worktree, run back to back with the same commands at load average 27 to 29 on 32 cores: rc=2 for both legs with the same message. The change touches no file under `skills/code-review/`, so the lane runs the same code on both sides; CI's `code-review-abort-leak-1/2` jobs are the signal for this lane.
