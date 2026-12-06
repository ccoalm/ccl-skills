# Slice 7 validation

Slice 7 of `../../plan.md`, planned in `../../slice-7.md`: Codex packet
input through its adapter, and `codex_review.sh` deleted.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `366e0daa` against
`0bf4315a`, Codex (`gpt-6.2-sol`), 18 findings (7 P1, 11 P2). Each was
checked against the baseline code before its disposition; all 18 hold and
are adopted into `slice-7.md`.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the adapter drops a selected Codex profile and may send the packet to the top-level provider | adopted: the snapshot resolves the profile as the wrapper did, for both runners (A11) |
| 1 | the adapter's line filter misreads quoted keys and a `[model_providers]` table | adopted: the snapshot reads the config as TOML (A11) |
| 2 | a finding in an earlier `agent_message` before a failure is lost | adopted: every `agent_message` text feeds the concern evidence (A8) |
| 3 | `_events()` skips malformed lines, so a damaged stream with a clean completion would pass | adopted: a packet stream must be all JSON objects (A7) |
| 4 | dropped events must stop fallback, not just fail | adopted: `transport_unverifiable`, not cascade, checked through the controller (A7) |
| 5 | probes, verifier and teardown sit outside the total deadline | adopted: one deadline for every step (A13) |
| 6 | `exec --disable hooks --help` is an independent check | adopted: both probes stay (A3) |
| 7 | a failed or malformed `mcp list` must refuse | adopted (A4) |
| 8 | byte-exact delivery of a large packet | adopted: the prompt is bytes end to end (A17) |
| 9 | `--challenge-classes` must not override the profile's focus | adopted: not passed, as in the wrapper with a profile |
| 10 | the attempt's effective exit code and `wrapper_exit_code` | adopted: 0 only for `passed`/`findings` (A8) |
| 11 | streams of timed-out and interrupted runs, and exit 129 | adopted (A10) |
| 12 | quota stated only in `turn.failed.error.message` | adopted (A10) |
| 13 | a signal between the child's start and its wait, and during the reap | adopted: `run_child` defers interrupts around the start and shields the reap (A14) |
| 14 | setup failures raise instead of returning a result | adopted (A14b) |
| 15 | an owner the profile names but the handoff omits | adopted: the verifier runs on every attempt (A12) |
| 16 | host retry through the controller, and EPERM after an event stays terminal | adopted (A10b) |
| 17 | harnesses must copy the adapter's transitive dependency | adopted, with controls (A19) |

## RED on the baseline

The register's tests were written before any code and run against the
baseline code (`bb3cc417`, `main` at `0bf4315a` plus the plan):

| Suite | Result on the baseline code |
| --- | --- |
| `test_codex_packet.py` | 31 tests, 4 failures and 68 errors (with subtests). The errors are the missing packet input (`Packet`, `run_failure`, `codex_packet_attempt`); the failures are behavior: a quoted `"model"` key and a `[model_providers]` table read as no model, a selected profile ignored, an unresolvable profile accepted, and `codex_review.sh` still present |
| `test_review_client_order.sh` | 9 failures, each a slice 7 case or a case whose Codex attempt now runs through the adapter |
| `test_review_gate.sh` | 25 failures, the same: every case that reaches Codex finds no Codex wrapper in the harness |

These were run in a disposable worktree of `bb3cc417` with the new test
files copied in.

## Killing mutations

Each named promise was broken in a disposable copy of the scripts and the
named test run (probe script, not committed). All 24 turn their test red:

| # | Mutation | Test |
| --- | --- | --- |
| M1 | `--disable shell_tool` dropped from `exec` | `test_a2_exec_flags_and_private_home` |
| M2 | the turn runs in the caller's directory | `test_a1_runs_in_an_empty_private_directory_with_the_packet_on_stdin` |
| M3 | `command_execution` accepted as a message item | `test_a6_any_tool_or_unknown_event_is_a_boundary_violation` |
| M4 | a boundary stop made cascade-eligible | `test_a6_a_boundary_violation_is_terminal` |
| M5 | the MCP inventory not checked | `test_a4_any_server_or_unreadable_inventory_refuses` |
| M6 | the binding verifier skipped | `test_a12_owner_skills` |
| M7 | earlier messages dropped from the concern evidence | `test_a8_malformed_answers_carry_concern_evidence` |
| M8 | a damaged event line skipped | `test_a7_an_unverifiable_turn_is_not_complete` |
| M9 | probes not cut to the deadline | `test_a3_a13_a_hanging_probe_is_cut_to_the_deadline` |
| M10 | the child started without deferring interrupts | `test_a14_an_interrupt_between_start_and_wait_still_reaps_the_child` |
| M11 | the credential link not checked | `test_a10_a_replaced_credential_link_is_reported` |
| M12 | `turn.failed.error.message` not read for quota | `test_a10_quota_and_auth_come_from_transport_errors` |
| M13 | the selected profile not resolved | `test_a11_a_selected_profile_decides_the_model` |
| M14 | the controller's signal handlers not installed | `test_a14_sigterm_to_the_controller_stops_codex` |
| M15 | a partial stdin read credited | `test_r1_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited` |
| M16 | a tool item judged only on exit 0 | `test_r2_a_tool_item_wins_over_a_cascading_failure` |
| M16b | a timed-out stream not audited | `test_r2_a_tool_item_wins_over_a_cascading_failure` |
| M17 | a finding said before a quota does not hold the lane | `test_r3_a_finding_said_before_a_quota_stops_the_lane` |
| M18 | `concern_results` optional again | `test_r4_a_clean_answer_without_conclusions_keeps_an_earlier_finding` |
| M19 | an empty event or item type names no violation | `test_r0_an_empty_event_or_item_type_is_never_a_completed_turn` |
| M20 | relative `PATH` entries searched | `test_r5_a_codex_found_through_a_relative_path_entry_is_not_used` |
| M21 | EPERM after output still a host-path failure | `test_r11_eperm_after_any_output_is_not_a_host_path_failure` |
| M22 | a damaged stream cascades | `test_r8_a_damaged_event_stream_is_terminal` |
| M23 | the features probe run without `--disable` | `test_a2_exec_flags_and_private_home` |

The walk was rerun on the settled code after the delta fixes: all 41 (M1–M40
and M16b) are red. M7, M8, M16b, M18, M22, M25, M28 and M29 were rewritten to
match the final code; M18 now removes both places that require
`concern_results`, since either one alone still refuses the answer, and M22
is caught by `test_c2_lost_audit_evidence_wins_over_a_cascading_failure`.

Two mutations first survived and exposed weak tests, both fixed before the
walk above: M7 (the fake's "clean" last answer still carried
`concern_results`, which counts as concern evidence by itself) and M10 (the
leaked child crashed on its removed working directory and exited by itself;
the test now requires death by the adapter's `SIGKILL`).

## Review

`review.json`: `review_diff.py --mode review` on `3368e0ea` against
`bb3cc417`, Codex (`gpt-6.2-sol`), 18 findings (8 P1, 9 P2, 1 P3), 315 s.
Each adopted row has a case in `test_codex_packet.py` (class
`ReviewFindings`) that failed on `3368e0ea` and passes on the fix; the RED
run was 48 tests, 16 failures and 8 errors. Dispositions follow the plan's
threat model (daily development on the developer's own machine).

| # | Finding | Disposition | Test |
| --- | --- | --- | --- |
| 0 | an empty event or item type ends the scan before the completion check | adopted: an unnamed event or item is a violation, and completion is checked however the scan ends | `test_r0_an_empty_event_or_item_type_is_never_a_completed_turn` |
| 1 | nothing shows Codex read the whole packet | adopted: the prompt is a file Codex reads as stdin, and its offset afterwards must reach the end; otherwise `transport_unverifiable`, not cascade | `test_r1_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited` |
| 2 | a tool item loses to a later quota, a timeout, or an earlier item error | adopted: the boundary is audited over the whole stream on every outcome and decides first | `test_r2_a_tool_item_wins_over_a_cascading_failure` |
| 3 | a finding said before a quota is dropped | adopted: a cascade-eligible failure with concern evidence in the messages stops the lane | `test_r3_a_finding_said_before_a_quota_stops_the_lane` |
| 4 | a clean answer without `concern_results` hides an earlier finding | adopted: the schema Codex is given requires them, so the answer is malformed and carries the messages' evidence | `test_r4_a_clean_answer_without_conclusions_keeps_an_earlier_finding` |
| 5 | a relative `PATH` entry resolves the caller's `codex` | adopted: relative entries are skipped, as the wrapper refused them | `test_r5_a_codex_found_through_a_relative_path_entry_is_not_used` |
| 6 | `XDG_CACHE_HOME` inside the checkout puts the working directory under it | recorded: the cache directory is the developer's own setting (plan threat model); `project_doc_max_bytes=0` keeps project documents out | — |
| 7 | setup, copy and teardown are not bounded by the deadline | recorded: probes and the turn are bounded; the reap's 5 s and teardown sit inside the controller's 10 s headroom; an installed skill tree is small | — |
| 8 | a damaged event stream can cascade | adopted: `transport_unverifiable`, not cascade | `test_r8_a_damaged_event_stream_is_terminal` |
| 9 | without `tomllib` a selected profile is lost | adopted: a `profile` key without `tomllib` is an unreadable config | `test_r9_without_tomllib_a_selected_profile_is_unreadable` |
| 10 | the link check is skipped when the source credential is gone | adopted: whether the link existed is taken when the home is built | `test_r10_a_replaced_link_counts_even_when_the_source_credential_is_gone` |
| 11 | EPERM after a blank line still reads as host path | adopted: only an empty stream | `test_r11_eperm_after_any_output_is_not_a_host_path_failure` |
| 12 | array values crash the contract check; invalid UTF-8 answers pass | adopted: types checked first, `file` must be a non-empty string, the answer is decoded strictly | `test_r12_malformed_verdict_values_are_invalid_model_output` |
| 13 | a diagnostics directory that cannot be made raises | adopted: the result is still emitted, without `transport_run_dir` | `test_r13_unwritable_diagnostics_storage_still_gives_a_result` |
| 14 | payload values differ from the wrapper | adopted in part: a signal exit and a timeout record 137 as the wrapper did; model and provider attribution on failures is kept (the controller reads them only on success; `slice-7.md` lists the provider change) | `test_r14_signal_and_timeout_exits_read_as_the_wrapper_recorded_them` |
| 15 | a missing verifier reads as a binding mismatch | adopted: `skill_verifier_missing`, `local_tool_failure` | `test_r15_a_missing_verifier_is_a_local_tool_failure` |
| 16 | the fake CLI answers the probes whatever their arguments | adopted: the fake reports a feature off only when `--disable` names it, and lists the home's MCP servers | M23 above |
| 17 | the installed skill content is not checked | adopted: the copied `SKILL.md` must equal the installed one, a newer installed release is accepted, a linked entry point is refused | `test_r17_the_installed_skill_is_what_reaches_the_home` |

## Live runs

The packet controller drove the real Codex CLI (0.173.0, `gpt-6.2-sol`)
through the adapter, on this slice's own controller and adapter code:
`review_gate.sh --mode review --base bb3cc417 --paths` with the four
implementation files (`review_diff_clients.py`, `review_gate_clients.py`,
`review_gate.py`, `review_diff.py`; the whole slice is 278 KB, over the
200,000-byte packet cap), `CODE_REVIEW_CLIENT_ORDER=codex`, a Claude
implementer and an implementer review plan.

| Run | Candidate | Result |
| --- | --- | --- |
| 1 | `3368e0ea`, packet `8c6284c013a4` | conclusive `findings` (9), 144 s, `native_skill_binding: established`, attempt exit 0 |
| 2 | the review fixes, before the challenge, packet `e63a3b0a8b91` | conclusive `findings` (8), 184 s: the stdin-offset proof (finding 1) holds against the real CLI, which reads its prompt to the end |

Both runs passed the three capability probes, ran with no tool, and ended in
a schema-valid answer the controller accepted. Their findings were triaged
with the review: most repeat review findings 2, 7, 0, 12 and the profile
change adopted in plan review finding 0. Four more were adopted with a
failing test first (`ReviewFindings.test_live_*`): a malformed line no
longer hides a tool item before a quota; an empty `concern_results` is
malformed; an unpaired surrogate in a reply no longer crashes the
controller; and, following `scripts/AGENTS.md` ("an absent or unverifiable
registry costs the owner-skill binding, never the review"), a Codex home
without the installed skill registry reviews without the owners and reports
`native_skill_binding: unavailable` instead of refusing. Recorded: copying
an installed skill can race a concurrent update of the user's own registry
(threat model); the lifecycle labels in the features probe are the
wrapper's own check, carried unchanged.

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `a875090c` against
`bb3cc417`, Codex (`gpt-6.2-sol`), 10 findings (5 P1, 5 P2), 339 s. Each
adopted row has a case (`ReviewFindings.test_c*`) that failed on `a875090c`
(59 tests, 5 failures and 4 errors) and passes on the fix, and a killing
mutation (M24–M32, all red).

Method checkpoint: findings 2, 3 and 4 are the class the review's findings
2 and 3 already raised: in which order the stream audit, the transport
failure and the concern evidence decide. Patching each order again would
leave the next combination open, so the judge now follows one rule: a Codex
stop moves to the next client only when its stream could be audited (no
violation, no damaged line, no dropped events; for a verdict, the prompt
file read to its end) and nothing the run said or wrote carries concern
evidence. Everything else only chooses the reason code.

| # | Finding | Disposition | Test |
| --- | --- | --- | --- |
| 0 | a launcher can read a prefix of stdin and seek to its end | recorded: a binary on the developer's own `PATH` that forges the offset is a hostile local environment, outside the plan's threat model; the offset proves what Codex itself read, and the real CLI reads its prompt to the end (live run 2) | — |
| 1 | an empty agent message after `turn.completed` counts as a completed answer | adopted: the completing message must say something | `test_c1_an_empty_message_is_not_a_completed_answer` |
| 2 | dropped events before a quota, or a damaged line before a timeout, still cascade | adopted: both are terminal on every outcome; a killed run's unterminated last line is the only line excused | `test_c2_lost_audit_evidence_wins_over_a_cascading_failure` |
| 3 | a helper holding the pipes makes the reap drop the tool event it read | adopted: the reap keeps what it read when it stops waiting | `test_c3_a_tool_event_survives_a_helper_that_holds_the_pipes` |
| 4 | a finding in the answer file does not hold a quota or timeout stop | adopted: the answer file of any outcome counts as concern evidence, never as a verdict | `test_c4_a_finding_in_the_answer_file_holds_a_transport_stop` |
| 5 | a rotated credential is deleted with the private home | recorded: as with the wrapper, whose trap removed its run directory; the stop says the link was replaced, and the recovery is a new login. Copying a live credential to a second place widens where it lives | — |
| 6 | without a TOML parser quoted keys are misread | adopted: without `tomllib` only an empty Codex config is read, for both runners | `test_c6_without_tomllib_any_configured_codex_is_unreadable` |
| 7 | an interrupt during the timeout handling skips the reap | adopted: the timeout branch runs shielded | `test_c7_an_interrupt_during_timeout_handling_still_reaps` |
| 8 | scanning a very long message for concern evidence can outlast the deadline | recorded: the wrapper scanned the same reviewer text with the same patterns; the text comes from the provider the developer chose | — |
| 9 | a probe's exit 129 reads as a missing capability | adopted: an interrupt | `test_c9_a_probe_exit_129_is_an_interrupt` |

## Delta, the last external pass

`delta.json`: `review_diff.py --mode review` on `bed9a26f` against
`a875090c` (the challenged commit), Codex (`gpt-6.2-sol`), 12 findings
(3 P1, 5 P2, 4 P3), 248 s. No further external pass follows; each finding is
settled by a case that fails first (`ReviewFindings.test_d*`, 65 tests,
5 failures and 3 errors on `bed9a26f`) with a killing mutation (M33–M40, all
red), by source evidence, or with a reason.

Finding 0 was a regression of the challenge fix: keeping what a reap read
when a helper held the pipes also let a reviewer that exited 0 be credited on
output that stopped short. That path is shared with daily review, so the fix
is in `run_child`: output the reap could not drain is never read as an
answer, as a cut-off answer never was.

| # | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| 0 | an answer whose stream could not be drained is credited | adopted: a run the reap could not drain is a timeout | `test_d0_an_answer_whose_stream_could_not_be_drained_is_not_credited` |
| 1 | a whole last event without its newline is dropped from the audit | adopted: only a last line that does not parse is excused | `test_d1_a_complete_last_event_without_its_newline_is_audited` |
| 2 | dropped events after an earlier failure are missed | adopted: dropped events anywhere in the stream are terminal | `test_d2_dropped_events_after_a_failure_are_found` |
| 3 | joining the answer and the messages hides a structured finding | adopted: each source is scanned on its own | `test_d3_d4_d5_concern_evidence_is_read_from_each_source_on_its_own` |
| 4 | an answer file with invalid UTF-8 loses its finding | adopted: not a verdict, but its text counts as concern evidence | same test |
| 5 | a damaged-stream stop scans only the raw stream | adopted: the decoded messages and the answer are scanned too | same test |
| 6 | a deeply nested answer crashes the concern scan | not reproduced: `concern_fields` on three nesting shapes at depths 500 to 5,000 returns a result (probe, not committed) | — |
| 7 | an unauditable killed run keeps no streams | adopted: the streams are kept as for a transport failure | `test_d7_an_unauditable_killed_run_keeps_its_streams` |
| 8 | an unreadable answer file aborts the attempt | adopted: an answer that cannot be read is no answer | `test_d8_an_unreadable_answer_file_does_not_hide_a_tool_event` |
| 9 | the reap test leaves its helper running | adopted: the test stops it | `test_c3_a_tool_event_survives_a_helper_that_holds_the_pipes` |
| 10 | `scripts/AGENTS.md` ties the prompt read to fallback | adopted: the prompt read and a drained stream are conditions of a verdict | `skills/code-review/scripts/AGENTS.md` |
| 11 | `challenge.json` is cited but absent | adopted: the review, challenge and delta results are committed beside this file | `challenge.json` |

## Commits

The reviewed candidates were local commits, folded before push into one code
commit and one evidence commit; the tree is identical to the unfolded branch,
kept locally as `backup/slice7-pre-fold`.

| Pass | Candidate | Kept on |
| --- | --- | --- |
| plan review | `366e0daa` | this branch |
| review, live run 1 | `3368e0ea` | `backup/slice7-pre-fold` (local) |
| challenge | `a875090c` | `backup/slice7-pre-fold` (local) |
| delta | `bed9a26f` | `backup/slice7-pre-fold` (local) |

The landed code commit is the delta candidate's code plus the delta fixes
and their tests, settled by the cases and mutations above and not reviewed
again (see "Delta").

After the delta two record-only changes landed with the fold: one test was
renamed after the private R0 audit flagged its old name (the audit gives the
line, not the term), and the impact-chain gate asked for a second register
row, for `skill-extraction-workflow`, whose firing-path gate carries the
wrapper's waiver.

The branch was then rebased onto `c46f1c4b` (`main` after PR #271, which
touched only hooks and its own specs; no conflict). The plan commits
`366e0daa` and `bb3cc417` became `ecd93b21` and `646aeeb1`; the pre-rebase
branch is kept locally as `backup/slice7-pre-rebase`, and every local lane
was run again on the rebased branch.
