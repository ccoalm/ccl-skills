# Validation

## Red-then-green

The new assertions in `hooks/test_proposed_next.py` (`test_cleanup_requires_release_even_with_a_different_command_directory`) fail on origin/main a402ec48, where the post-merge reminder lacks "Do not leave it to a later session", and pass on the final commit.

## External passes

All three ran through `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` on the local host. Claude was skipped as the implementer's family and Codex answered. The candidates were later squashed into the final commit.

| Pass | Candidate | Result file | Outcome |
| --- | --- | --- | --- |
| Review | first candidate, against origin/main | `evidence/review-R1.json` | 4 P1, 5 P2 |
| Challenge | after the review fixes, against origin/main | `evidence/challenge-C1.json` | 5 P1, 1 P2 |
| Delta | the challenge fixes only | `evidence/delta-D1.json` | 4 P1, 6 P2; last external pass |

An earlier review attempt returned `candidate_changed` because the commit was amended during the run; it is not counted.

### Review findings

| Finding | Handling |
| --- | --- |
| P1 delegation entrypoint over its word budget | The brief rule is in the playbook's `## Session Handoff`; the entrypoint is unchanged |
| P1 register evidence cell lacks the delegation owner path | The row names `multi-agent-delegation/SKILL.md` (unchanged) and the playbook firing path |
| P1 the reminder is suppressed when an agent-authored brief with keep words is the receiving session's first prompt | Not adopted in the hook. To the hook, that first prompt is the user's prompt; nothing in the transcript tells a brief from a user message, so a provenance filter would also drop real user keeps. The wording is stopped at its source instead: the playbook tells briefs not to write it, and step 1 tells the receiver it does not exempt cleanup |
| P1 "keep only on the user's own words" drops mandatory keeps and binding restrictions | Step 1 limits the exclusion to keep wording another agent added; quoted user words, repository and platform limits and the section's mandatory keeps still apply |
| P2 takeover needs a recorded acceptance | Step 3 uses Manual transfer, whose receiver records acceptance and reads it back before acting |
| P2 failed handoff has no closeout path | A refused launch (quoting the refusal) or no acceptance leaves the original owner holding the tree and reporting it |
| P2 the wait targets the merging session, not the actual occupant | The release signal is bound to the recorded occupant, in the reference and the reminders |
| P2 pins check only substrings | Step 3 phrases are pinned in order on step 3's own line, its failure paths are pinned, and step 1's keeps are pinned on step 1's line. No agent-brief vs user hook cases, for the reason in the suppression row |
| P2 missing validation and review evidence | This file and the result files under `evidence/` |

### Challenge findings

| Finding | Handling |
| --- | --- |
| P1 the reminder is suppressed for an agent-authored brief with keep words | Same as the review finding; not adopted in the hook |
| P1 a path recreated for another task on the same branch and tip passes step 4 | Residual, as on the base: step 4's registration, branch, tip and identity checks and the entrypoint's path-reuse rule apply. An inode check was tried and removed (see below) |
| P1 a user keep sent to the original session after the handoff does not reach the receiver | Covered by Manual transfer: the sender stays responsible until acceptance, and later requests go to the owner of record. The protocol claims no lock |
| P1 the sender may start a second receiver | Step 3 and all three reminders: one pending receiver is marked in the record before launch, and none is started when the record already names one |
| P1 occupancy can change during the artifact scan | Residual, as on the base; step 4 is unchanged |
| P2 `agent-context/stop-recheck.md` and `hooks/remind-post-merge-cleanup.sh` still said to resume on release | Both say to hand cleanup to a session outside the tree now; the fixture in `hooks/test_hook_remaining_field_reads.py` matches |

### Delta findings and the approach reset

The challenge fixes first added an inode identity check, a revocation clause and a final recheck to steps 3 and 4. The delta's ten findings were the same class: races and gaps in that home-grown ownership protocol, each fix drawing a new one. Step 3 now reuses the repository's Manual transfer protocol (`skills/product-rd-workflow/references/pre-final-continuation-gate.md`) instead, those additions are removed, and step 4 keeps its base text.

| Finding | Handling |
| --- | --- |
| P1 inode is reused and not unique; P2 `stat -c` is GNU-only; P2 reminder omits the inode | Inode check removed |
| P1 identity checks after artifact rescue | Step 4 keeps its base order: identity and registration are checked before the ignored-artifact scan |
| P1 keep request before acceptance; P1 revocation not serialized with removal | Revocation clause removed; Manual transfer's pending state applies |
| P2 fallback reminders lack the existing-receiver exception; P2 reserve the receiver before launch | Step 3 and all three reminders carry both |
| P2 a receiver that stops waiting blocks redispatch | Manual transfer's stale-owner handling; step 3 keeps the tree when no receiver accepts |
| P2 existing-receiver exception not tested in delivered reminders | The dedicated reminder's emitted text, `stop-recheck.md` and `hooks/remind-post-merge-cleanup.sh` are each asserted to carry it; the dedicated reminder assertion fails on base |

No external pass ran after the delta, per the one-delta rule; these changes are closed by the source pins.

Two step 3 clauses were added after the delta for a further observed case (a session that started a next-step session but kept cleanup in its private memory): the cleanup joins a next-step handoff already started outside the tree, and private memory is not the record. Both are pinned on step 3's line in `hooks/test_proposed_next.py`; the assertion fails without them.

### Review and challenge of the post-delta increment

That increment (the Manual transfer reset and the two clauses) is new behavior, so it got its own review and challenge against origin/main. Codex, Gemini, Grok and Kimi failed to run for the review; OpenCode answered.

| Pass | Result file | Outcome |
| --- | --- | --- |
| Review | `evidence/review-R2.json` | 2 P2, 3 P3 |

| Finding | Handling |
| --- | --- |
| P2 the brief-keep exception is unreachable when keep words suppress the reminder | Not adopted, as in the first review |
| P2 the join clause is only on the canonical page | All three reminders carry it, each pinned |
| P3 pin the join clause in the delivered reminders | Pinned in the dedicated reminder's emitted text, `stop-recheck.md` and `hooks/remind-post-merge-cleanup.sh` |
| P3 do not hand cleanup to a leaf worker | Step 3: the joined session must take the handoff in full, not be a worker that reports back |
| P3 "not `blocked:`" vs Manual transfer's pending report | Settled in the challenge below |

| Pass | Result file | Outcome |
| --- | --- | --- |
| Challenge | `evidence/challenge-C2.json` | 2 P1, 6 P2, 1 P3; last external pass |

| Finding | Handling |
| --- | --- |
| P1 the brief-keep exception is unreachable when keep words suppress the reminder | Not adopted, as in the earlier passes |
| P1 the `worktree-isolation` entrypoint row still said to recheck after release | The row now says to hand the cleanup now by Manual transfer to a session outside the tree; pinned |
| P2 "not `blocked:`" conflicts with Manual transfer's pending report | Step 3: starting the session and handing off are not `blocked:`; a receiver that has not accepted is reported per Manual transfer's pending rule |
| P2 joining a worker session | Step 3: a worker that only reports back cannot take the cleanup; a separate cleanup session is started |
| P2 "takes it instead" reads as automatic | Step 3 and all three reminders: send the record and the wait condition to that session, which accepts under the same protocol |
| P2 "uncertain next session" in `session-policy.md` permits deferring to a known one | Now "not left to the next session" |
| P3 duplicate receiver while the tree stays registered | The reminder says to read the record before marking a receiver; no atomic reservation, as Manual transfer states |
| P2 a later keep request before automatic deletion; P2 recreated checkout identity | Residuals, as on the base; adding inode and revocation rules was tried in the first challenge round and removed after the delta showed the same class recurring |

| Pass | Result file | Outcome |
| --- | --- | --- |
| Delta | `evidence/delta-D2.json` (the challenge fixes only) | 1 P1, 2 P2, 3 P3; last external pass for this increment |

| Finding | Handling |
| --- | --- |
| P1 "not `blocked:`" still clashes with Manual transfer's pending report | Step 3 and `stop-recheck.md`: the handoff itself is not `blocked:`; an unaccepted receiver is reported in the protocol's own form |
| P2 the worker restriction is missing from the reminders | All three reminders and `session-policy.md` name it |
| P2 the join clause has no existing-receiver guard | Step 3 and the reminders: either branch applies only when the record names no receiver yet |
| P3 `session-policy.md` lacks Manual transfer and the join | Hard rule 1 names both |
| P3 register row says the entrypoint is unchanged | The row names the entrypoint's new teardown row |
| P3 worker restriction not pinned in the reminders | Pinned in each; removing it from any of the three reminders, the step 3 report form or the policy summary turns `hooks/test_proposed_next.py` red |

No external pass ran after this delta; the changes are closed by the pins and mutations above.

## Local checks on the final commit

- `hooks/test_proposed_next.py` focused test and `hooks/test_hook_remaining_field_reads.py`: OK.
- `skills/skill-extraction-workflow/scripts/test_teardown_guard_pins.sh`: ok. An earlier run inside `make test-affected` read the working tree while files were being edited and failed; a clean rerun then exposed a real break (new delegation wording split a pinned phrase), which is fixed.
- `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh`: ok.
- `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` with the private alias audit: r0_status=private-ok, ccl_skill_check_clean_ok.
- `make -k test` with the test virtual environment first on `PATH`: every lane passed except `test-code-review-abort-leak-1` and `test-code-review-abort-leak-2` ("could not build the scenario in 3 attempts", load average 40 to 50 on 32 cores). A first run had also failed a file-mode assertion in `eval/test_skill_effectiveness_bridge.py` because this worktree was checked out under umask 0077; after restoring group and other read bits on the checkout, it passed.
- Abort-leak lanes rerun on their own: on the final commit both legs passed (rc=0). Paired control on an origin/main worktree: leg 1 rc=2 with the same "could not build the scenario" message, leg 2 rc=0. The change touches no file under `skills/code-review/`.
