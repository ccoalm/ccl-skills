# Validation

## Cause

Read-only checks on local cleanup logs, session transcripts and live Orca output, 2026-12-21:

- Kept with `latest transcript does not confirm this completion`: 12 cleanups. All 12 final replies were longer than 1200 characters.
- Removed: 48 cleanups. The final reply could be matched for 14, and all were at or under 1200 characters. The other 34 could not be matched, so they neither support nor contradict the cause.
- Three live finished sessions with replies of 1215, 1417 and 3431 characters: `orca agent read` returned the first 1200 characters and `… (truncated)`, an exact prefix of the reply in `worktree ps`. The old comparison rejects all three and the new one accepts them. Four sessions with shorter replies are accepted by both.

What printed in the 8 `new output or follow-up` cases was not logged, so its source is unknown.

## Tests

Cases are in `skills/worktree-isolation/scripts/test_orca_cleanup.py` and `hooks/test_proposed_next.py`; the plan's decision table maps them.

RED on base 179d4655, with the new tests and the fields the old worker reads added to the fake Orca:

- `long`: kept, `latest transcript does not confirm this completion`.
- `followup`, `stale`, `quote`, `multiple`: the worker gave up at once instead of waiting.
- `background`: scheduling was refused because of the running job.
- `test_post_merge_reminder_is_quiet_once_this_turn_scheduled_the_cleanup`: the reminder still fired.
- `working` and `interrupted` also failed there, but for reasons that do not show the new behavior, so they are not counted.
- `test_agents`, the ordinary finish, passed there as the control.

Mutations: `test_mutations` breaks each occupancy and session condition in the worker. In a separate walk, five more changes each failed `Wait`: no owner check at the end, occupants judged before the last look, a 60-second wait, a turn compared without its start time, and no retry.

## Real run

In a disposable Orca workspace with a Claude session, on the final worker. The version reviewed at 12a56892 gave the same result:

- Scheduled with work left. The session stood idle for 60 seconds and the tree stayed.
- The session finished with the receipt. A message 100 seconds later started a new turn, and the tree stayed.
- The session finished again. 192 seconds later the worker had finished: the pane was closed, and the tree, branch and registration were gone.

## Independent checks

Each pass ran `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` with `--snapshot`. Claude was excluded as the implementer's family, and Codex reviewed. An earlier design, which added cases to the transcript check, had its own passes. It was replaced, so those results are not kept here.

Review, `review2.json`, on 12a56892:

- P1, an old finished turn reported after a newer working one: fixed, `test_a_finished_turn_is_told_from_the_ones_before_it`.
- P1, terminal state not checked: fixed, same case.
- P1, occupants and processes not checked on the last look: fixed, `test_occupants_are_judged_on_the_last_look`.
- P2, final check not retried, failures counted in polls, and missing fields waited for forever: fixed by one rule, any failure is repeated for three minutes. `test_a_failed_check_is_repeated_before_giving_up`, `no-message`, `no-interrupted`.
- P2, older workers keep running after a new schedule: fixed, `test_a_later_run_takes_over`.
- P2, a second merge in the turn loses its reminder: fixed in `hooks/host-input.py` and its test.
- P2, a Codex command that finishes through polling is not recognized: not adopted. It costs one extra reminder, and the second run prints a valid receipt.
- P2, turn changes and forks in the tests: fixed. P3, this record was outdated: rewritten.

Challenge, `challenge2.json`, on 41faf074:

- P1, occupants and completion came from different looks: fixed, `test_occupants_are_judged_on_the_last_look`.
- P1, a resumed turn was forgotten when the terminal query failed: fixed, `test_a_finished_turn_is_told_from_the_ones_before_it`.
- P2, a refused second run took the receipt over: fixed, the receipt is written after the session check.
- P2, slow Git or file scans, and a slow exit after closing: fixed by the same retry rule, `slow-exit`.
- P2, Codex polling: as above.

Delta review, `delta2.json`, on b5553cd9 against 41faf074, the last external pass:

- P1, a replaced worker could still close the pane or remove the tree: fixed, `test_only_the_latest_run_may_act`.
- P2, the occupancy test did not change the last look: fixed, the test now names the look that must be judged.
- P2, two overlapping schedule commands, or a failed fork after the receipt is written: not adopted. Either one can only keep the tree, with the reason in the log.
