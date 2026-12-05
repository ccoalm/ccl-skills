# Slice 8b validation

Slice 8b of `../../plan.md`, planned in `../../slice-8b.md`: OpenCode packet
input through its adapter, and the OpenCode packet wrapper deleted.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `ccd60cb0` against
`5d1b2703`, Codex, 18 findings (3 P1, 12 P2, 3 P3), 357 s. Each was checked
against the wrapper, `parse_opencode_review.py` and the adapter on
`5d1b2703`, and finding 3 against the installed OpenCode 2.4.4 binary, whose
`run --format json` emitter writes `retry` and `background_wait` events
besides the ones the probe saw. All 18 hold. The adopted changes are listed
in `slice-8b.md` (Changes from the plan review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a resolved `allow` after the deny-all would cascade to Kimi | adopted: `tool_boundary_violation`, not cascade (A3) |
| 1 | the export was not bound to the streamed session | adopted: `info.id` must equal the stream's id (A7) |
| 2 | prose findings that `concern_excerpt` cannot see could be retried or cascade | adopted: only a clean no-findings assertion may retry or fall back (A8) |
| 3 | OpenCode's `retry` event would read as an unknown event | adopted: `retry` benign, `background_wait` a violation (A5) |
| 4 | a `stop` followed by a hang at shutdown lost a complete verdict | adopted: exported and credited with `transport_tail_timeout` (A10) |
| 5 | a typed 401 with no finish matched both the incomplete and the auth rule | adopted: a typed error decides before completion (A10) |
| 6 | raw streams kept on ordinary runs | adopted: nothing of a failed run is kept (A10) |
| 7 | an export's tool name copied unbounded into `attempted_tool` | adopted: bounded name (A4) |
| 8 | version probe and `git init` not charged to the deadline | adopted (A13) |
| 9 | an interrupted setup probe would cascade | adopted: `operator_interrupt` (A14) |
| 10 | nested export shapes and replacement-decoded bytes | adopted: strict bytes and shapes (A7) |
| 11 | a `#variant` naming another family reclassified the model | adopted: the reported model has no variant (A11) |
| 12 | a malformed `$OPENCODE_CONFIG` kept the earlier file's model | adopted: a present unreadable config refuses (A11) |
| 13 | `scripts/test_lane_isolation.py` names the deleted suites | adopted (A15) |
| 14 | the concurrency promise had no test | adopted (A14) |
| 15 | "no process" assertions contradict the planned order | adopted: assert no `run` and no prompt |
| 16 | the profile itself names owners | adopted: assert no added loading instruction (A12) |
| 17 | the earlier-finding case did not exercise an eligible fallback | adopted: quota after a finding, paired run without it (A8) |

## RED on the baseline

`python3 skills/code-review/scripts/test_opencode_packet.py` on the register
commit `b299e978` (code as on `5d1b2703`): 42 cases. The first run failed 38
(33 failures, 5 errors); after the A7 controls below were added, 40 fail. The
two that pass on the baseline are the A14 interrupt cases: the daily
OpenCode path already reaps its process group on an interrupt, and through
the controller the baseline sent OpenCode down that daily path, which the
interrupt also stops. Both stay as `pass-existing` rows.

Two A7 cases passed on the baseline only because the old path never credits a
packet turn at all; each now opens with a control run (`passed`) that must
count, so the case fails when nothing can pass.

## Killing mutations

`walk.py` (not committed) copies `skills/code-review` to a scratch
directory per mutation, applies one change and runs the named test. All
fifteen go RED; the tree under review is never edited.

| Mutation | Test |
| --- | --- |
| the packet agent allows `read` | `test_a2_argv_permissions_and_environment` |
| an `allow` after the deny-all accepted | `test_a3_a_resolved_allow_after_the_deny_all_is_a_breach` |
| the prompt passed as an argument | `test_a1_runs_from_the_private_project_with_the_packet_on_stdin` |
| the export's user text not checked | `test_a7_no_positive_stop_or_no_whole_input_is_never_complete` |
| a finish other than `stop` accepted | `test_a7_no_positive_stop_or_no_whole_input_is_never_complete` |
| an OpenCode boundary stop cascades | `test_a4_a6_a_boundary_violation_is_terminal` |
| the family judged by provider | `test_a11_the_launched_model_decides_the_family` |
| a mismatched exported model accepted | `test_a11_an_exported_model_switch_is_a_binding_mismatch` |
| malformed prose treated as cascade-eligible | `test_a8_a_prose_finding_is_never_retried` |
| export bytes decoded with replacement | `test_a7_invalid_export_bytes_are_never_decoded_into_a_match` |
| pipe consumption ignored | `test_a7_a_short_pipe_read_fails_even_when_the_export_claims_the_whole_prompt` |
| packet turns serialized behind one lock | `test_a14_concurrent_turns_overlap_in_their_own_roots` |
| repeated keys not checked | `test_a8_a_repeated_key_cannot_hide_a_finding` |
| the version probe uncapped (the attempt step only) | `test_a13_the_version_probe_is_capped_whatever_the_budget` |
| a `synthetic` message accepted anywhere | `test_a7_a_turn_continued_after_the_output_limit_counts` |

## Review

`review.json`: `review_diff.py --mode review` on `e36b27ad` against
`5d1b2703`, Codex, 28 findings (5 P1, 16 P2, 7 P3), 445 s. Under the plan's
threat model (one developer's own machine), findings that can make a verdict
untrue were adopted; the three that only defend against a hostile local
environment were declined with the reason below. Each adopted fix has a test
that fails on `e36b27ad` (run in a disposable copy of that commit with the new
test file), except where noted as a guard: a guard test passes on `e36b27ad`
because the behavior already held, and a mutation above shows it can fail.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a repeated key in the answer hides a finding | adopted; `test_a8_a_repeated_key_cannot_hide_a_finding` RED on `e36b27ad` |
| 1 | prose said before a quota lets Kimi replace it | adopted; `test_a8_prose_before_a_quota_holds_the_lane` RED |
| 2 | a `retry` after `stop`, a `step_finish` without a `step-finish` part | adopted; both added to `test_a7_no_positive_stop_or_no_whole_input_is_never_complete`, RED |
| 3 | an answer before the prompt, or from another agent | adopted; same test, RED |
| 4 | an empty config listing or an empty path passed | adopted; `test_a3_a_config_listing_must_name_a_private_source` RED |
| 5 | `stop` then an unclassified error was retried as a local failure | adopted; `test_a7_an_error_after_the_stop_is_unverifiable_and_not_retried` RED |
| 6 | a breach after an unreadable line reported as unreadable only | adopted; `test_a4_a_breach_after_an_unreadable_line_still_decides` RED |
| 7 | a NUL in the session id crashed the export call | adopted; `test_a5_a_malformed_session_id_is_unverifiable_not_a_crash` RED (`ValueError: embedded null byte`) |
| 8 | unknown export messages and non-string text parts dropped silently | adopted; added to the A7 test, RED |
| 9 | an unreadable stream is rescanned into the concern excerpt | declined: the excerpt is bounded and redacted, and the Claude judge does the same; the stop is terminal either way |
| 10 | stderr heuristics applied to a successful turn | adopted; `test_a10_stderr_never_classifies_a_successful_turn` RED |
| 11 | typed usage limits without a status not quota | adopted (types read from the 2.4.4 binary); `test_a10_a_typed_usage_limit_without_a_status_is_quota` RED |
| 12 | SIGTERM to the controller during the version probe | declined: the probe is bounded by the attempt step (at most 10 s) and the controller's handlers are not installed before any client's snapshot, Codex's included; a local signal before the attempt is the operator's own |
| 13 | `git init` through a launcher that leaves a child | declined: the developer's own Git; the call is bounded and the private root is removed |
| 14 | version probe and turn could run different executables | adopted; `test_a11_the_version_probe_runs_the_binary_the_turn_runs` RED |
| 15 | a missing binary reported as unreadable preferences | adopted; `test_a20_a_missing_binary_is_unavailable` RED |
| 16 | a directory `$OPENCODE_CONFIG` or malformed `model` kept an earlier model | adopted; `test_a11_an_unusable_config_override_or_model_refuses` RED |
| 17 | an unbounded model reference copied into attribution | adopted (same test) |
| 18 | quadratic concern scan on a long answer | adopted for OpenCode (8,192-character scan); `test_a8_a_long_or_nested_answer_is_judged_quickly_and_structured` times out on `e36b27ad` (60 s cap). The shared scanner is shared with Kimi and the other judges and is left to its own change |
| 19 | a deeply nested answer raised `RecursionError` | adopted (same test) |
| 20 | the missing-client case could run the host's OpenCode | adopted: run on a PATH of the harness, the suite's Python and system directories, and the case asserts `opencode_not_installed` |
| 21 | an export timeout reported the turn's exit code | adopted; `test_a10_an_export_timeout_reports_no_transport_exit` RED |
| 22 | the UTF-8 export test was not isolated | adopted as a guard: `test_a7_invalid_export_bytes_are_never_decoded_into_a_match` (a complete export whose one difference is a raw invalid byte) |
| 23 | pipe consumption not tested on its own | adopted as a guard: `test_a7_a_short_pipe_read_fails_even_when_the_export_claims_the_whole_prompt` |
| 24 | concurrency test did not prove overlap or distinct roots | adopted as a guard: `test_a14_concurrent_turns_overlap_in_their_own_roots`; the fake's run counter no longer races |
| 25 | A9 and A18 only selected Codex | adopted: OpenCode coverage-failure case in `test_review_client_order.sh` and missing-helper cases in `test_review_gate.sh` |
| 26 | cap and text refusals tested only together and below the real cap | adopted as guards: a 199,000-byte packet passes under the real cap; invalid UTF-8 and NUL refused separately |
| 27 | the dual-track example command lacked `--cwd` and `--intent` | adopted |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `168c056c` against
`5d1b2703`, Codex, 9 findings (7 P1, 2 P2), 464 s. The first attempt of the
same command ended `reviewer_failed` after 379 s (Codex exited 1 and printed
nothing); it was rerun unchanged. Each adopted fix has a test that fails on
`168c056c` (disposable copy of that commit with the new test file).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a provider table with a static request body could replace the packet | declined: the provider table is the developer's own configuration, trusted under the plan's threat model, and the daily path sends the same table |
| 1 | a provider alias to another upstream model is judged by the catalog name | adopted; `test_a11_a_provider_alias_is_judged_by_its_upstream_model` RED |
| 2 | a disabled provider is used anyway | adopted; `test_a20_a_disabled_provider_is_never_used` RED |
| 3 | a tool left running at a timeout falls back | adopted; `test_a4_a_tool_left_running_at_a_timeout_is_a_breach` RED |
| 4 | a stale export's earlier answer is credited | adopted; `test_a7_the_export_must_end_in_the_answer_the_stream_finished` RED |
| 5 | earlier-step prose lost when the final reply is clean | adopted; `test_a8_prose_in_an_earlier_step_survives_a_clean_final_reply` RED |
| 6 | a repeated `findings` key in streamed JSON before a quota | adopted; `test_a8_a_repeated_findings_key_before_a_quota_holds_the_lane` RED |
| 7 | the 8,192-character scan cap still admits cubic backtracking | adopted: 64 lines of 200 characters; `test_a13_a_dotted_answer_is_judged_quickly` times out on `168c056c` (60 s cap). Measured on the shared scan: 1,024 characters of `a.` take 1.7 s, 2,048 take 12.1 s |
| 8 | the version probe was not capped below the attempt budget | adopted; `test_a13_the_version_probe_is_capped_whatever_the_budget` RED |

## Delta

`delta.json`: `review_diff.py --mode review` on `9722a4a3` against `168c056c`
(the challenged commit), Codex, 12 findings (3 P1, 6 P2, 3 P3), 279 s. This
is the last external review; each finding was settled with a test run against
a disposable copy of `9722a4a3` (RED there, green after the fix), a guard
with a killing mutation, or source evidence.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | an alias admitted as Claude reported its catalog name, so the controller's postflight discarded the verdict | adopted: the attempt reports the upstream model; `test_review_client_order.sh` "provider alias is credited as the upstream model's family through the controller", and the adapter half of `test_a11_an_opencode_2_model_id_alias_and_conflicting_ids` RED |
| 1 | OpenCode 2 maps aliases with `modelID`, which was not read | adopted: `modelID` and `id` are both read (both appear in the 2.4.4 binary's model schema), and when the catalog name and an upstream id name two known families the family is unknown; `test_a11_an_opencode_2_model_id_alias_and_conflicting_ids` RED |
| 2 | a timed-out session whose export fails could fall back | adopted: `timeout_unaudited`, `transport_unverifiable`, not cascade, whenever a session exists and its export cannot be read; `test_a7_a_timed_out_session_that_cannot_be_audited_never_falls_back` RED |
| 3 | an empty `messageID` skipped the export binding | adopted; `test_a5_an_empty_message_id_is_unverifiable` RED |
| 4 | provider policy entries are patterns | adopted: entries match as patterns (`deep*`); `test_a20_a_disabled_provider_is_never_used` RED |
| 5 | precedence between files that each enable providers | adopted in the refusing direction: a provider must match every enabled list and no disabled entry, so files that disagree refuse rather than trust the last one (same test) |
| 6 | the 200-character cut could split a locator into another number | adopted: a long line is cut at a space; `test_a8_scanned_text_keeps_whole_locators_and_stays_bounded` RED |
| 7 | splitting millions of lines before keeping 64 | adopted: lines are taken from a bounded prefix (same test) |
| 8 | a repeated-key answer's excerpt could show only a clean conclusion | not reproduced: on `9722a4a3` the excerpt already names the `P1` the reply carried (`test_a8_a_repeated_key_answer_shows_its_finding_in_the_excerpt` passes there); no code change |
| 9 | the running-tool fixture exported a finished session | adopted: the fixture's export is unfinished (`finish` null, `outcome: running`); `test_a4_a_tool_left_running_at_a_timeout_is_a_breach` still finds the tool |
| 10 | the probe-cap test did not assert the cap | adopted as a guard: it records the limit the controller passes; RED under the mutation "version probe uncapped" |
| 11 | `challenge.json` was cited but not in the checkout | adopted: the review, challenge and delta results are committed beside this file |

## Live runs

All on this machine's OpenCode 2.4.4 (`baidu-deepseek/deepseek-v4.1-flash`
(external), from the user's `ccl-review` agent), implementer `claude`.

| Run | Command | Result |
| --- | --- | --- |
| 1 | the adapter's packet turn directly, a 32-byte prompt | completed, read, `OK`, 7 s |
| 2 | the adapter directly, a 44,348-byte packet prompt of this slice's diff | completed, read, a schema answer with findings, 463 s |
| 3 | `review_gate.sh --mode review --base 5d1b2703 --paths` the adapter and the controller part, `CODE_REVIEW_CLIENT_ORDER=opencode`, `--review-harness`, default timeouts | `timeout` after 590 s (the default 600 s attempt) |
| 4 | run 3 with `--timeout 1200 --total-timeout 1500` | `timeout` after 734 s: a review turn gets half of the total budget less 10 s |
| 5 | run 3 with `--timeout 1200 --total-timeout 3000` | `timeout` after 1,190 s |
| 6 | the adapter directly on the 94,737-byte prompt run 5 built (captured without inference), 2,400 s budget | ran 953 s; the export failed the audit (`export_unreadable`) |
| 7 | run 6 again, the raw export kept | ran 1,359 s; the export held two answers cut at the output limit (`finish: length`, reasoning only), each followed by OpenCode's `synthetic` continuation notice, then the answer with `stop`. The audit refused the `synthetic` messages |
| 8 | `review_gate.sh` as run 3 with `--paths` the controller part only, `--timeout 1200 --total-timeout 3000` | conclusive `findings` (5), 395 s, `selected_client: opencode`, `reviewer_family: deepseek`, `provider: baidu-deepseek`, `native_skill_binding: unavailable`, seven concern conclusions; packet `6a148e51a649` |
| 9 | run 8 on the final candidate | conclusive `findings` (2), 545 s, `selected_client: opencode`, `reviewer_family: deepseek`, `native_skill_binding: unavailable`, seven concern conclusions; packet `d4a953b6e4be` |

Runs 3 to 5 were slow turns, not stalls: run 6 shows the same prompt
finishing in 953 s, and run 7 in 1,359 s with two continuations. A packet of
about 95 KB (the repository contracts the controller quotes plus a 42 KB
diff) needs an attempt budget above 1,200 s on this model; a smaller packet,
as in run 8, fits. Run 7 found a defect no fake could show: the audit refused
OpenCode's continuation notice. It is accepted now only right after an answer
cut at the limit (`test_a7_a_turn_continued_after_the_output_limit_counts`,
RED before the change, and the mutation "a synthetic message accepted
anywhere" kills it); the export kept from run 7 then audits clean, with the
whole prompt, the launched model and the answer.

The five findings of run 8 were checked against the code: three P1 claim that
a boundary, unverifiable or nested-answer stop inherits a cascade-eligible
default, but `packet_payload` defaults `cascade_eligible` to `False`, which
the narrowed packet did not show; one P2 asks for Claude's degraded path when
the owner-skill verifier fails, which the plan keeps as `binding_mismatch`
for OpenCode as for Codex; one P2 notes the narrowed packet held no tests.
None changes the code.

Run 9's P1 holds: a stop held only by unclear OpenCode prose carried
`concern_evidence` with no excerpt, though `scripts/AGENTS.md` requires a
fail-closed stop to carry bounded evidence. Such a stop now carries
`concern_excerpt: ["<n> unclear prose line(s), text withheld"]`, never the
prose (`test_a8_prose_before_a_quota_holds_the_lane`, RED before the change).
Its P2 notes again that the narrowed packet held no tests. The implementer family in these runs is a transport
smoke setting as well as the real one (`claude`); run 8 reviewed only the
controller part, so it is not the slice's review evidence (that is
`review.json`, `challenge.json` and `delta.json`).

## History

For the impact-chain gate the code was folded into one commit with its
register rows (`2bbd93e6`) and the evidence into the next. The reviewed
commits `e36b27ad` (review), `168c056c` (challenge) and `9722a4a3` (delta)
and the delta fixes after them are all in `2bbd93e6`. Against the last
pre-fold commit `5336bd36` the branch adds the three review results, one
rename in `test_opencode_packet.py` (the fake's session-id prefix and three
test names, which the private leakage audit flagged; it reports lines, not
terms, and is clean after the rename), and the unclear-prose excerpt from
live run 9, which reviewed the candidate just before that change. The
first `make test` run on the folded tree then failed `test_review_diff.sh`
(`gitenv-oc-toplevel`): the refusal of an empty `debug config` listing, added
for packet input, had also reached the daily path, whose fake prints `[]`.
The refusal is now packet-only (`named=True`), the daily suite passes again,
and `test_a3_a_config_listing_must_name_a_private_source` still holds. The
pre-fold history is kept on local backup branches.

## Local verification

On the final tree (`2bbd93e6` plus this record), with the test virtual
environment first on `PATH`, `umask 022`, and `CCL_SKILL_BASE_REF=origin/main`:

| Command | Result |
| --- | --- |
| `python3 skills/code-review/scripts/test_opencode_packet.py` | 73 tests OK |
| `make -k test-repo-gates test-regressions-fast test-code-review-1 test-code-review-2` with `CCL_BROAD_TEST_REASON=repo-required` | rc=0: `repo_gates_ok`, `regression_fast_lane_ok`, `code_review_shard_1_ok`, `code_review_shard_2_ok` |
| `make test-code-review-abort-leak-1` and `-2` under `unshare --user --map-current-user --pid --fork --mount-proc` | rc=0 each |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | one suite failed in cleanup only: `test_check_ccl_impact_chain_refscripts.sh` printed `ok`, then `rm` hit `.git: Directory not empty` (rc=1). Paired control: the same suite with `gc.auto=0` passed (rc=0), so the cause is a background `git gc --auto` racing the suite's cleanup on this host. After `git repack -d` on the shared object store (loose objects 5,034 → 2,950) the suite passes plain (rc=0); every other heavy suite passed in the full run |
| `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private leakage audit | `ccl_skill_check_clean_ok` |
| `python3 scripts/test_check_skill_count.py`, `python3 scripts/check-skill-count.py .` | OK, `skill_count_ok` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base` the merge base with a freshly fetched `origin/main` | `review_evidence_present_ok: 3 review, 1 challenge` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`, also with `--pr-text-file` on the PR text | `shared_git_surface_gate_ok` |
| `git diff --check origin/main` | clean |

`npm-packages` does not apply: nothing under `packages/` changed.
