# Slice 8d validation

Slice 8d of `../../plan.md`, planned in `../../slice-8d.md`: the opt-in dsh
client with packet input.

## Probes of the real CLI

`probe.py` and `probe_crlf.py` (not committed) drove dsh 0.2.2-rc.5 against
the configured model (`deepseek-official` / `deepseek-v4.1-flash`); results
are in `slice-8d.md` (dsh 0.2.2-rc.5, probed on this host). The installed
package source (external) was read for the failure codes, the record writer
and the headless exit status; the plan's change sections name the modules.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `19bc35ea` against
`059e3d04`, Codex, 18 findings (7 P1, 8 P2, 3 P3), 1,146 s. Each was checked
against the adapter and controller on `059e3d04` and the installed dsh
source. The adopted changes are in `slice-8d.md` (Changes from the plan
review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a non-`tool-*` plugin added after the snapshot, and a shipped dump that reads the user's bundle list | adopted in part: the patched dump runs `dsh_extra_plugins` again on the composition that launches. Rejected: the user's own installed bundles and a profile changed between two launches seconds apart fall outside the plan's threat model; the daily path makes the same check |
| 1 | upload, compaction and the session root are not proven off by the dump | adopted: every `DSH_OFF` plugin off, upload off, roots in the attempt's directory |
| 2 | a profile `personaPrefix` reaches the reviewing model | adopted: the packet patch empties the `system-prompt` config; the dump must show no persona |
| 3 | a record with no policy events passes | adopted: read-only and never must be recorded before `turn/start` (`no_policy` case) |
| 4 | an answer recorded before the prompt passes | adopted: the prompt precedes every request and answer |
| 5 | a killed turn's batched record can miss a tool request | adopted: a started timed-out turn is unverifiable; stdout tool events are violations |
| 6 | a finding in a failed `assistant/attempt` is lost | adopted: attempt text joins `said` (its format corrected after the implementation review, finding 4) |
| 7 | a typed quota record plus an interrupt cascades | rejected: a controller interrupt raises before the judge runs (`dsh_review_terminated`); dsh's own SIGTERM exits through an aborted turn, which is unverifiable |
| 8 | snapshot probes run outside the signal handlers | rejected for the handlers: shared with every client's snapshot. The dumps' process group was adopted after the implementation review (finding 13) |
| 9 | one budget handed to two dumps | adopted: the second dump gets the remainder |
| 10 | the unclassified exit path is unreachable | adopted: corrected in the plan; reworked after the implementation review (finding 9) |
| 11 | a spawn failure after the dumps reads as a missing record | adopted: `dsh_client_not_found`, `client_unavailable`, cascade |
| 12 | dsh rewrites the profile's `cordis.yml` on every start | rejected: the file's content is a constant (`PROFILE_ROOT_CONFIG` (external) in dsh's profile boot), the daily path writes it the same way, and the profile is the user's own |
| 13 | a deep line or a linked record escapes the reader | adopted: `RecursionError` caught, no-follow open, descriptor checks |
| 14 | a model-chosen tool name reaches the result | adopted: `read`, `glob`, `grep`, `sandbox`, else `unrecognized tool` |
| 15 | text checks run after the snapshot | adopted as wording: "before any dsh turn"; the snapshot's read-only dumps run first for every client |
| 16 | the coverage case must reach the controller's concern check | adopted: a non-empty proper subset through the whole controller |
| 17 | the default-order case stops early | adopted: every default client fails cascade-eligibly, then no dump or turn of dsh |

## RED on the baseline

`python3 skills/code-review/scripts/test_dsh_packet.py` from `935e20be`
copied onto a `059e3d04` tree: 33 cases, 32 failing (15 failures, 17
errors). The one that passes is `test_a18_the_daily_patch_is_unchanged`
(pass-existing). Four cases first passed on the baseline because they never
checked that the packet path ran; each now asserts it (the patched dump ran,
the prompt reached stdin, a control run passes first) and fails there.

The same file against the code before the plan-review changes: 8 cases
failing, one per adopted change. The suite after the implementation-review
fixes against `935e20be`: 9 cases failing, one per adopted change.

## Review

`review.json`: `review_diff.py --mode review` on `935e20be` against
`059e3d04`, Codex, 19 findings (5 P1, 11 P2, 3 P3), 355 s. The fixes are in
`3be91330`; `slice-8d.md` (Changes from the implementation review) lists
them.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a `group` row stays enabled although `disabled: true` | adopted: group rows and list configs are refused (the real composition has none) |
| 1 | the shipped dump loads the user's bundles | rejected: the user's own installed bundles, outside the threat model (plan finding 0) |
| 2 | the dump and the turn are two launches | rejected: a profile changed in the seconds between them is a hostile local environment; the record audit still stops any tool |
| 3 | a root such as `<attempt>/../x` passes a prefix check; compression | adopted: exact roots, `compression: none` |
| 4 | failed-attempt text lives in `text-chunks` `texts`, not `text` | adopted: read as `joinAssistantStreamText` reads it (confirmed in `dsh-llm`) |
| 5 | a clean retry in the same turn hides an attempt's finding | adopted: attempt text joins the answer, so the turn's answer is no longer one valid object |
| 6 | content before `turn/start`; a `step/end` after `turn/end` | adopted |
| 7 | a `surfaceOp` replacement rewrites the prompt | adopted: only `append` (real records carry `append`) |
| 8 | `request/context` or an assistant `source` names another model | adopted |
| 9 | dsh exits 1 for `max-tokens` and `aborted`; a crash with no record retries | adopted: confirmed in `dsh-headless`; incomplete and missing are unverifiable before the exit status |
| 10 | a lone `turn/end` with `QUOTA` cascades | adopted: a typed code counts only inside the one turn |
| 11 | a damaged stream reads as "nothing started" | adopted: a timeout falls back only with an empty stream; a non-JSON stdout line is unverifiable |
| 12 | an unreadable or linked record root reads as absent | adopted |
| 13 | snapshot dump groups survive a timeout | adopted: own process group. Rejected: handlers before the turn (shared, plan finding 8) |
| 14 | undecodable patched dump raises | adopted: read as bytes |
| 15 | no committed review evidence | adopted: this directory |
| 16 | the daily dumps lost their 30 s each | adopted |
| 17 | `chmod(0)` under root | adopted: skipped for a privileged process |
| 18 | a host dsh beside Python fails the missing-dsh case | adopted: skipped, not failed |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `3be91330` against
`059e3d04`, Codex, 9 findings (3 P1, 5 P2, 1 P3), 355 s. The fixes are in
`fd69dc6b`; `slice-8d.md` (Changes from the challenge) lists them.

Two earlier attempts with an adversarially worded `--focus` ended
inconclusive (`reviewer_failed`, Codex exit 1 after 206 s and 108 s, no
answer). A pass-through `codex` wrapper on `PATH` (not committed) kept the
event stream of a third attempt: `turn.failed` with "This content was flagged
for possible cybersecurity risk". The provider refused the wording; the
counted run used a `--focus` asking the same questions as correctness checks.
The runner reports this refusal only as `reviewer_failed`; its message is not
in the diagnostics file.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a gateway answers with another model while the request names the pinned one | adopted: `replayState.response` `model`/`responseModel` must be of the pinned family (the field exists in `dsh-llm-pi-ai`) |
| 1 | a user-installed title bundle can send the prompt to its own model | rejected: the user's own installed bundle and configured model, outside the threat model; it does not change the verdict |
| 2 | a cut passing answer joined to a retry with no text passes | adopted: a retried attempt with text makes the turn unverifiable (replaces review finding 5's rule) |
| 3 | a removed record line goes unnoticed | adopted: `seq` must run without gaps (real records number from 0) |
| 4 | a typed failure cascades although the prompt was cut | adopted: typed failures need the whole prompt |
| 5 | the stream's `final` contradicts the record | adopted |
| 6 | 1 MiB of padding pushes a finding out of the evidence | adopted: head and tail kept |
| 7 | a repeated key in a stream line hides a tool event | adopted |
| 8 | `subprocess.run` leaves a dump's helper alive | adopted: the dumps run through the supervised child runner |

## Delta pass

`delta.json`: `review_diff.py --mode review` on `fd69dc6b` against
`3be91330`, Codex, 11 findings (2 P1, 7 P2, 2 P3), 228 s. Each was checked
against the code and the installed dsh 0.2.2-rc.5 source; the fixes are in
`aaaa92cd`, and `slice-8d.md` (Changes from the delta pass)
lists them. Every adopted fix has a case that failed on `fd69dc6b`
(`test_dsh_packet.py`, 7 of 7 changed tests RED, then 38 of 38 green).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | P1: padding on both sides of a retried attempt's finding clips it to blank, so the retry check misses it and a later clean verdict passes; with `QUOTA` the lane falls back | adopted: the retry check reads the whole text; clipped evidence carries a note of what it dropped, so it is never blank and holds the lane (`padded_both_attempt_pass`, `padded_both_attempt_quota`) |
| 1 | P1: the native DeepSeek adapter records the requested model, not the one the provider reported | refuted as a defect, claim narrowed: confirmed in `dsh-llm-deepseek` (external), which reads `message_start` only for usage and passes the requested model on. On that route no dsh record shows the model on the wire, so the check cannot be made stronger; the binding rests on the user's pinned profile, as for every packet client (Codex, Kimi and OpenCode report their CLI's own attribution, never the wire). The code comment and `slice-8d.md` now say so |
| 2 | P2: numbering may start after 0, and unnumbered events are ignored | adopted (`seq_from_six`, `seq_missing`) |
| 3 | P2: a missing stream `final` is accepted, and of two finals the first decides | adopted: exactly one (`final_missing`, `final_twice`) |
| 4 | P2: only the final's reason kind is compared | adopted: the whole reason and the turn's last nonempty answer, as `dsh-headless` (external) summarizes the turn (`final_other_code`, `final_other_text`) |
| 5 | P2: a typed failure falls back although the pipe was not drained | adopted (`short_read_quota`) |
| 6 | P2: a stream line that is a JSON array crashes the key scan or reads as a tool event | adopted (`stream_array`, `stream_pairs`) |
| 7 | P2: Ctrl-C during a snapshot dump leaves the dump running | adopted: the child runner reaps on `KeyboardInterrupt` too (`test_a14_ctrl_c_during_a_dump_kills_what_it_started`) |
| 8 | P2: a finding kept in the clipped tail is past the concern scan, so the stop shows no locator | deferred: the lane already stops without fallback (finding 0's note makes clipped text unclear prose); the scan bound is the shared one for prose clients, kept for its cost, and the withheld excerpt is by design |
| 9 | P3: a dump whose launcher exited while a helper held its stdout past the limit is accepted | adopted (`dump_exit_helper`, `test_a13_a_dump_that_ran_over_its_time_is_refused`) |
| 10 | P3: the cited challenge evidence is missing | adopted: this directory now holds every result |

### Review continuation checkpoint

This slice carries `shared-gate`, so it follows the review continuation
checkpoint rather than the daily two-pass budget. Runs so far: plan review,
implementation review, challenge, delta pass. The delta fixes touch the audit,
the stream check, the child runner and the dump, so they get one more delta
pass, the fifth run, with `--base fd69dc6b` and the findings above in
`--focus`.

The same class keeps returning: each pass finds another way a dsh record or
stream can be incomplete or disagree. Decision: narrow, not remove. Every
check is kept and now states a closed contract (numbering from 0, exactly one
`final` equal to the record's end, a typed failure only for a drained whole
prompt) instead of rejecting single bad shapes. If that pass still finds a
blocking issue, the method changes before any further run: a deep self-review
of the whole record contract against `dsh-session` (external) rather than
another patch.

Outcome: the fifth run found no P0 or P1 (below), so no further run follows.
Its findings are settled with tests that failed first, or with mutations the
new cases kill.

## Fifth review run

`delta-2.json`: `review_diff.py --mode review` on `0ab9e136` against
`fd69dc6b`, Codex, 10 findings (6 P2, 4 P3, no P0 or P1), 285 s, with the
delta pass's findings in `--focus`. This was the last external run; the fixes
below are in the commit after `0ab9e136` and have no later external review.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | P2: a record showing the whole prompt with the pipe undrained ends `run_failed`, which the controller retries | adopted: `prompt_undrained`, `transport_unverifiable`, no retry (`test_a7_a_pipe_not_drained_is_not_an_answer`, through `dsh_judge`) |
| 1 | P2: Ctrl-C inside `Popen`, before it returns, leaves nothing to reap | deferred: the window is the fork and exec handshake before any prompt byte exists; a dump started there holds no candidate data, and closing it needs a SIGINT handler around every snapshot, which all clients share |
| 2 | P2: `seq` of `-0.0` equals 0 in Python | adopted: integers only (`seq_neg_zero`) |
| 3 | P2: an event after the matching `final` is ignored | adopted: the final must be the last stream line (`final_not_last`) |
| 4 | P2: `true` and `1` compare equal | adopted: compared as JSON (`final_type`) |
| 5 | P2: a deeply nested stream array raises `RecursionError` | adopted (`stream_deep`) |
| 6 | P3: two matching finals are not tested | adopted: `final_twice` now repeats the matching final; keeping only the last final goes RED |
| 7 | P3: the whole-text retry check is tested only through the note | adopted: a blank padded attempt before a valid answer passes (`blank_padded_attempt_then_pass`); clipping inside the attempt text goes RED |
| 8 | P3: the patched dump's deadline is untested | adopted (`dump_patched_exit_helper`, `test_a13_a_patched_dump_that_ran_over_its_time_sends_no_prompt`) |
| 9 | P3: the wire-model caveat is wider than the native adapter | adopted: `slice-8d.md` names the pi-ai route, where `responseModel` is checked |

Not adopted from this round's own checks: the private egress scan flags two
fixture keys ending in `pass` in `test_dsh_packet.py`. The same keys exist in
`test_kimi_packet.py` and `test_opencode_packet.py` on main, so they stay as
the suites' shared convention.

## Live runs

All on this machine's dsh 0.2.2-rc.5 (`deepseek-official` /
`deepseek-v4.1-flash`, from the user's profile), implementer `claude`,
`review_gate.sh --mode review --base 059e3d04 --stage build --review-harness
--timeout 1200 --total-timeout 3000` with `CODE_REVIEW_CLIENT_ORDER=dsh` and
`--paths` as listed.

| Run | Candidate and paths | Result |
| --- | --- | --- |
| 1 | `935e20be`; `review_diff_clients.py`, `review_gate_clients.py`, `review_gate.py` | inconclusive `invalid_model_output` "review concern result used invalid values", 846 s, `cascade_eligible: false` with concern evidence; packet `f87125b36647`. The patched dump and the record audit passed; the answer broke the concern rules |
| 2 | `3be91330`; `review_gate_clients.py` | inconclusive `invalid_model_output` "review finding used an invalid schema", 60 s, `cascade_eligible: false`; packet `bc97eff4314c` |
| 3 | the same command again | conclusive `findings` (4 P2), 42 s, `selected_client: dsh`, `reviewer_family: deepseek`, `model: deepseek-v4.1-flash`, `native_skill_binding: unavailable`, seven concern conclusions; packet `bc97eff4314c` |
| 4 | `0ab9e136`; `review_gate_clients.py` | conclusive `findings` (2 P1, 1 P2), `selected_client: dsh`, `reviewer_family: deepseek`, `model: deepseek-v4.1-flash`, `native_skill_binding: unavailable`; packet `618bf3ebb424`. The real record passed the numbering rule and the stream `final` equalled the record's end |
| 5 | `24d9d749`; `review_gate_clients.py` | inconclusive `invalid_model_output` "reviewer omitted or mismatched required per-concern conclusions", packet `cbf29908d001`. The record and stream audits passed (integer numbering, the `final` last and equal to the record as JSON); the answer broke the concern rules, as in runs 1 and 2. Its findings repeat run 4's |
| 6 | `700f4315`; `review_gate_clients.py` | conclusive `findings` (1 P1, 2 P2), `selected_client: dsh`, `reviewer_family: deepseek`, `model: deepseek-v4.1-flash`, `native_skill_binding: unavailable`; packet `cbf29908d001`. The P1 (the controller lists no part names for the new judge) is refuted: `CONTROLLER_PARTS` in `review_gate.py`, outside that packet, names all three; the P2s repeat run 4's |

Between runs 2 and 3 a direct `packet_attempt` for dsh on the same packet
(`probe.py` (not committed), answer saved privately and removed) returned
`findings` with a schema-valid answer: six concerns of 436–783 characters,
five findings. Runs 1 and 2 therefore stopped on the model's answer, not on
the adapter; in both the lane stopped without another client.

Run 3's findings, checked:

- the excerpt scan reads plain text, which is what `said` holds (the
  finding-before-quota cases);
- cleanup on every outcome is covered by the A14 cases;
- `CONTROLLER_PARTS` in `review_gate.py`, outside that packet, names the new
  names;
- `dsh_binary()` resolved twice in `packet_attempt`: adopted in `fd69dc6b`,
  resolved once.

Run 4's findings, checked:

- the adapter's packet hunk and the new tests are outside that one-file packet
  (two findings): by design for this run, which proves the real CLI end to
  end; the whole diff had the review, challenge and delta passes above;
- `snapshot[0]["provider"]` read unguarded: refuted. `dsh_model_config`
  returns None unless provider and model are non-empty strings, and the
  snapshot then refuses with `model_unresolved` before `packet_attempt` reads
  the provider.

`review.json` as committed quoted a path template in backticks, which
`check-spec-references.py` reads as a dead citation; only that pair of
backticks was removed from the result file.

## Killing mutations

`walk.py` (not committed) copies `skills/` to a scratch directory per
mutation, applies one change and runs the named test; the tree under review
is never edited. All 38 go RED (on `935e20be` for the first 19, on
`3be91330` for the next 11 and the two whose text the fixes moved, on
`fd69dc6b` for the last 8). The delta fixes add 11 more, walked on the fix
commit: 10 go RED alone, and the retry check goes RED together with the
note it overlaps. The fifth run's fixes add 8 more, walked on the commit after
`0ab9e136`: all 8 go RED, including the retry check alone, which the blank
padded case now pins without the note.

| Mutation | Test |
| --- | --- |
| `tool-fs` left read-only in the packet patch | `test_a2_the_packet_patch_loads_no_file_tool` |
| the patched-dump check skipped | `test_a2_a_patched_dump_that_still_offers_a_tool_stops_before_the_prompt` |
| the prompt passed as an argument | `test_a1_runs_from_an_empty_directory_with_the_whole_prompt_on_stdin` |
| the prompt compared after `strip()` | `test_a7_a_turn_that_did_not_take_the_whole_prompt_or_complete_is_not_an_answer` |
| a non-completed turn end accepted | same |
| a request offering a tool accepted | `test_a4_tool_use_in_the_record_is_a_violation` |
| a boundary stop cascading | `test_a4_a_boundary_violation_is_terminal` |
| the family judged by the client name | `test_a11_the_family_comes_from_the_pinned_model` |
| a mismatched request model accepted | `test_a11_a_request_naming_another_model_is_a_binding_mismatch` |
| dsh added to `CLIENT_ORDER` | `test_a15_dsh_is_a_packet_client_outside_the_default_order` |
| the persona kept | `test_a2_the_packet_patch_loads_no_file_tool` |
| the persona check skipped | `test_a2_a_patched_dump_that_still_offers_a_tool_stops_before_the_prompt` |
| a request before the prompt accepted | `test_a5_an_unreadable_record_is_reported` |
| a started timed-out turn falls back | `test_a10_timeouts` |
| failed attempts ignored | `test_a10_a_finding_before_a_quota_stops_the_lane` |
| attempt text read from a `text` field | same |
| attempt text kept out of the answer (on `3be91330`) | `test_a8_a_finding_in_a_retried_attempt_never_yields_to_a_later_pass` (absent), since renamed `test_a8_a_retried_attempt_is_never_a_verdict` |
| the exit status read before an incomplete turn | `test_a5_a7_unverifiable_turns_stop_fallback` |
| content before the turn accepted | `test_a5_an_unreadable_record_is_reported` |
| a rewritten history accepted | same |
| a damaged stream accepted | same |
| the `request/context` model ignored | `test_a11_a_request_naming_another_model_is_a_binding_mismatch` |
| an assistant `source` model ignored | same |
| group rows accepted | `test_a2_a_patched_dump_that_still_offers_a_tool_stops_before_the_prompt` |
| roots compared by prefix | same |
| a model-chosen tool name echoed | `test_a4_a_boundary_violation_is_terminal` |
| a missing policy accepted | `test_a4_tool_use_in_the_record_is_a_violation` |
| stream tool events ignored | same |
| the snapshot dumps each get the full packet budget | `test_a13_the_snapshot_dumps_share_one_budget` |
| the daily dumps share one budget | same |
| the provider-reported model ignored | `test_a11_a_request_naming_another_model_is_a_binding_mismatch` |
| a retried attempt accepted | `test_a8_a_retried_attempt_is_never_a_verdict` |
| `seq` gaps accepted | `test_a5_an_unreadable_record_is_reported` |
| a typed failure without the whole prompt | `test_a10_a_typed_failure_falls_back_only_for_the_whole_prompt` |
| the stream's `final` ignored | `test_a5_an_unreadable_record_is_reported` |
| long evidence keeps only its head | `test_a10_a_finding_before_a_quota_stops_the_lane` |
| repeated stream keys ignored | `test_a4_tool_use_in_the_record_is_a_violation` |
| a hanging dump's group left alive | `test_a13_a_hanging_dump_is_killed_with_what_it_started` |
| the retry check run on clipped text, with the clipped-evidence note removed (one walk run; either alone survives, since each catches the padded attempt) | `test_a8_a_retried_attempt_is_never_a_verdict` |
| clipped evidence without the note | `test_a10_a_finding_before_a_quota_stops_the_lane` |
| numbering allowed to start anywhere | `test_a5_an_unreadable_record_is_reported` |
| unnumbered events ignored | same |
| a missing stream `final` accepted | same |
| only the first `final` compared | same |
| only the final reason kind compared | same |
| stream arrays read as objects | same |
| a typed failure without the drained pipe | `test_a7_a_pipe_not_drained_is_not_an_answer` |
| Ctrl-C during a dump not reaped | `test_a14_ctrl_c_during_a_dump_kills_what_it_started` |
| a dump over its time accepted | `test_a13_a_dump_that_ran_over_its_time_is_refused` |
| a non-integer `seq` accepted | `test_a5_an_unreadable_record_is_reported` |
| a `final` that is not the last stream line accepted | same |
| finals compared with Python equality | same |
| a deeply nested stream line raises | same |
| only the last `final` kept | same |
| an undrained prompt not stopped | `test_a7_a_pipe_not_drained_is_not_an_answer` |
| clipping moved back into the attempt text | `test_a8_a_retried_attempt_is_never_a_verdict` |
| the patched dump's deadline check removed | `test_a13_a_patched_dump_that_ran_over_its_time_sends_no_prompt` |

## Target-output map

| Owner or surface | Status |
| --- | --- |
| `code-review` scripts (`review_diff_clients.py`, `review_gate_clients.py`, `review_gate.py`) and `scripts/AGENTS.md` | updated |
| `code-review/references/client-routing.md` | updated |
| `code-review/SKILL.md` (owner key, routing surface) | unchanged: the default order it states does not change |
| the daily dsh path (`Dsh.run` without a packet, `dsh_record`) | unchanged (A18) |
| the extraction lane | not-applicable: it runs `review_diff.py`, not the packet controller |
| Gemini and Grok packet input | routed: slice 8e |
| `skill-extraction-workflow/references/source-register.md` | updated: one impact-chain row |
| `Makefile`, `scripts/select-affected-tests.py` and its test | updated: the new suite registered |

## R0

The private R0 audit reports 137 hits, every one on the token `dsh`. You
waived it as a public CLI name in the review-client compatibility delivery
(see `../slice-8a/validation.md`); no other hit after one test name was
renamed.

On `700f4315` the private audit reports 169 hit lines, every one on the same
token; none other.

## Local verification

On `700f4315`, with `CCL_SKILL_BASE_REF=origin/main` and the private audit
left to its own run (R0 above):

| Lane | Result |
| --- | --- |
| `make test-repo-gates` | rc=0, 450 s |
| `make test-regressions-fast` | rc=0, 143 s |
| `make test-code-review-1` | rc=0, 188 s |
| `make test-code-review-2` | rc=0, 427 s |
| `make test-code-review-abort-leak-1`, `-2` (in a user and PID namespace) | rc=0, 697 s and 352 s |
| `test_check_ccl_regressions.sh --heavy-only` | rc=0, 74 s |
| `test_check_skill_count.py`, `check-skill-count.py`, `check_review_evidence_present.py --base origin/main` | rc=0 each |
| `test_dsh_packet.py` | 39 of 39 |
