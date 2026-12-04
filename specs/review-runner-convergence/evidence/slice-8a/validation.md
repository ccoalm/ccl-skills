# Slice 8a validation

Slice 8a of `../../plan.md`, planned in `../../slice-8a.md`: Claude packet
input through its adapter, consult on `claude_consult.py`, and the Claude
packet wrapper deleted.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `1333669d` against
`36865247`, Codex, 25 findings (3 P1, 21 P2, 1 P3), 260 s. Each was checked
against the wrapper and `parse_probe_result.py` on `36865247`; all 25 hold.
The adopted changes are listed in `slice-8a.md` (Changes from the plan
review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a clean-looking result with `terminal_reason: max_turns` could pass | adopted: completion needs the parser's clean-envelope test plus `terminal_reason` and `stop_reason` (A7) |
| 1 | duplicate JSON keys let a later `tools` hide an earlier one | adopted: every line is read with the parser's `loads_strict` (A7) |
| 2 | consult `--include-diff` could read a hard-linked file from outside the repository | adopted (B7) |
| 3 | auth on stderr before any init read as unverifiable | adopted: a failed run's class decides before the init check (A10) |
| 4 | string API statuses, auth text in an errored result, auth on stderr with a clean result | adopted (A7, A10) |
| 5 | an init declaring no tool at all could pass | adopted: the declared set must equal the expected set (A4) |
| 6 | `permissionMode: {}` raises inside the parser | adopted: `init_unverifiable`, no traceback (A7) |
| 7 | A11 expected a GPT model under an `openai` implementer to run, and the payload hard-coded `anthropic` | adopted: the family word comes from the launched model (A11) |
| 8 | a registry whose hash no longer matches should keep the degraded review | adopted: `unavailable`, as the wrapper did; a handoff that omits an owner stays `binding_mismatch` (A12) |
| 9 | without `--review-harness`, a plugin root inside the reviewed checkout | adopted: the wrapper's harness rule kept for packet reviews (A12) |
| 10 | the manifest's symlink check and the `./skills/` form | adopted (A12) |
| 11 | consult's repository and harness boundary text | adopted: the wrapper's boundary text is kept |
| 12 | consult's merge-base default and invalid `--base` refusal | adopted (B8) |
| 13 | `--review-harness` with the harness outside the repository | adopted (B5) |
| 14 | consult under SIGTERM | adopted: handlers reap Claude and print `operator_interrupt` (B9) |
| 15 | the retry after an errored turn | adopted for review and consult, not challenge (A10, B10) |
| 16 | consult `--direct` and the prose path without `--json-schema` | adopted in part: `--direct` is accepted as a no-op; `--json-schema` stays required, recorded in `slice-8a.md` |
| 17 | the challenge prompt's gate-fireability check | adopted for both packet clients (A16) |
| 18 | `lens_id` and `tool_identity` on a passing attempt | adopted (A16) |
| 19 | the per-attempt timeout should include the probe | adopted for both packet clients (A13) |
| 20 | a finding said before a quota through the controller | adopted (A8, client-order suite) |
| 21 | retention of raw Claude streams | adopted: a failed Claude run keeps nothing on disk (A10) |
| 22 | exactly one `--tools ""` and no other tool flag | adopted; the fake builds its init from its argv (A2) |
| 23 | the policy matrix's mutations must reach the adapter's routing | adopted: `claude_packet_turn` takes the parser under test; the sanitizer mutant is detected through the reported names |
| 24 | the shipped consult recipes run as written | adopted (B6) |

## RED on the baseline

The register's tests were written before any code and run against the
baseline code (`b56d802d`: `36865247` plus the plan and the tests):

| Suite | Result on the baseline code |
| --- | --- |
| `test_claude_packet.py` | 46 tests, 14 failures and 92 errors (with subtests). The errors are the missing packet input (`Packet.plugin`, `packet_attempt`, `claude_packet_turn`) and the missing `claude_consult.py`; the failures are the deleted-file check, the recipes, and consult cases that ran against no entry point |

The controller-suite cases for slice 8a (`test_review_client_order.sh`) and
the migrated stub cases were added with the implementation; each case named
in the register fails if its behavior is reverted (killing mutations below).

## Killing mutations

Each named promise was broken in a disposable worktree at the implementation
commit and the named test run (probe script `mutation_probe.py` (not committed)).
The walk was rerun on the review fixes (`7f7757e5`): 19 of 20 turn their test
red, and M17b is equivalent (below).

| # | Mutation | Test |
| --- | --- | --- |
| M1 | a tool added to `--tools` | `test_a2_isolation_flags_and_environment` |
| M2 | prompt-only consult runs with the repository | `test_b1_prompt_only_has_no_tools_and_fences_the_question` |
| M2b | the packet turn runs in the caller's directory | `test_a1_runs_in_an_empty_private_directory_with_the_packet_on_stdin` |
| M3 | a declared tool accepted | `test_a4_any_breach_is_a_boundary_violation` |
| M4 | a boundary stop made cascade-eligible | `test_a4_a6_a_boundary_violation_is_terminal` |
| M5 | drift routed as a breach | `test_a5_drift_alone_routes_elsewhere` |
| M6 | drift decided before a breach | `test_a4_any_breach_is_a_boundary_violation` |
| M7 | the binding verifier skipped | `test_a12_owner_skills` |
| M8 | repository consult without plan mode | `test_b2_repository_mode_reads_with_read_tools_only` |
| M9 | duplicate keys read leniently | `test_a7_an_unverifiable_turn_is_never_complete` |
| M10 | `terminal_reason` not checked | `test_a7_an_unverifiable_turn_is_never_complete` |
| M11 | model text read for the failure class | `test_a10_model_text_cannot_choose_a_failure_class` |
| M12 | the harness rule dropped | `test_a12_the_harness_scope_rule` |
| M13 | consult reads a hard-linked file | `test_b7_include_diff_keeps_links_and_outside_files_out` |
| M14 | a challenge retried | `test_a10_a_transient_error_is_tried_once_more_in_review_only` |
| M15 | the skills-only manifest check skipped | `test_a12_the_plugin_loads_only_with_a_skills_only_manifest` |
| M16 | the probe's time not counted against the attempt | `test_a13_the_per_attempt_timeout_includes_the_probe` |
| M17 | the pipe's unread count not checked | `test_a7_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited` |
| M18 | a result without success markers credited | `test_a7_result_shapes_that_do_not_say_success_are_no_answer` |
| M19 | the init's reported model ignored | `test_a11_the_reported_model_reaches_the_payload` |

M17b (dropping the check that the writer finished) survives and is
equivalent in practice: a writer that has not finished is blocked on a full
pipe, so the unread count already refuses the turn; the check only covers the
moment between two writes. M17 first survived too, because the partial-read
case used a prompt larger than the pipe holds, which the writer check alone
refuses; the case now also reads 10 bytes of a 1,000-byte prompt.

Two mutations first survived and exposed weak tests, both fixed before the
walk above: M7 (a manifest rewrite went through a symlink an earlier case
left, so the hash-mismatch case passed for the wrong reason) and M11 (the
controller case covered only a completed turn; a failed turn whose model
text quotes quota words is now a case).

The init policy oracle (`test_init_policy_matrix.sh`) runs every row through
the adapter's routing and both parser CLI paths: 405 cases, 0 mismatches,
and each of its 7 registered parser mutants is detected.

## Live runs

All on this machine's Claude Code CLI 2.1.322 (`claude-opus-5-5` (external)).

| Run | Command | Result |
| --- | --- | --- |
| 1 | `review_gate.sh --mode review --base origin/main --paths` the consult entry point and the controller part, `CODE_REVIEW_CLIENT_ORDER=claude`, `--review-harness`, implementer `openai` | `transport_unverifiable`, 19 s: "Claude did not read the whole packet" |
| 2 | the same, after the pipe fix below | conclusive `findings` (2), 23 s, `native_skill_binding: established`, `lens_id: code-review:review:no-tools`, seven concern conclusions; packet `8914f3fccba4` |
| 3 | `claude_consult.py` repository mode on a synthetic one-file repository | `findings` (1 P1, correct), `gate_eligible: false`, exit 2, 6 s |
| 4 | `claude_consult.py --prompt-only` | `evidence_only`, `advisory: true`, `untrusted_evidence: true`, exit 2, 3 s |
| 5 | run 2 again on the final candidate (`b7582eca`) | conclusive `findings` (1), 24 s, `model: claude-opus-5-5` (the model the stream reports), `native_skill_binding: established`; packet `6c469071c967` |
| 6 | run 3 again on the final candidate | `findings` (1), `gate_eligible: false`, exit 2 |
| 7 | run 4 again on the final candidate | `evidence_only`, `gate_eligible: false`, exit 2 |

The implementer family `openai` in runs 1 and 2 is a transport smoke setting,
not a review claim: the slice was written by a Claude model, so these runs
are not review evidence for it. Their findings (two in run 2, one in run 5)
name changes the narrowed packet left out (`review_gate.py` and the tests);
they exist in the candidate.

Run 1 found two defects that the fake CLI could not show, both fixed and
covered before run 2:

- The CLI reads its stdin through a fresh open, so the shared file offset
  stays at 0 after it read a 200,000-byte prompt in full (`offset_probe.py`
  (not committed)). The prompt now goes through a pipe, and a turn counts as
  having read it only when the writer got every byte in and the pipe holds
  nothing unread (`PromptPipe`; A7 `partial_read` still fails it).
- The CLI ends a structured answer with `stop_reason: tool_use` and repeats
  the answer as JSON in `result`. `tool_use` is accepted; `max_tokens` is
  not (A7 `max_tokens_stop`), and only a prose result's text counts as what
  the reviewer said, so a clean structured answer under drift still falls
  back (A5).

## Review

`review.json`: `review_diff.py --mode review` on `8bc47a16` against
`36865247`, Codex, 24 findings (7 P1, 10 P2, 7 P3), 358 s, run in a detached
worktree at that commit. A first run on the live checkout ended
`candidate_changed` because the tree was edited during it; it is not counted.
Each adopted row has a case in `test_claude_packet.py` or
`test_review_client_order.sh` that fails on `8bc47a16`.

| # | Finding | Disposition | Test |
| --- | --- | --- | --- |
| 0 | the verdict is not bound to the model the init reports | adopted: the reported model is the attempt's `model`, and the controller refuses a contradicting family | `test_a11_the_reported_model_reaches_the_payload`, slice 8a A11 cases in `test_review_client_order.sh` |
| 1 | a malformed init with a breach, then a quota, cascades | adopted: declared tools are read even when the init is unreadable, and an unreadable init decides before a quota or a timeout | `test_a7_an_unreadable_init_decides_before_a_quota` |
| 2 | a partly read packet followed by a quota cascades | rejected: a quota stop gives no verdict, and the next client reviews the whole packet; reading less of it cannot make the fallback unsafe | — |
| 3 | drift without a result falls back | adopted: drift only on an otherwise complete turn | `test_a7_result_shapes_that_do_not_say_success_are_no_answer` |
| 4 | a whole damaged last line of a killed run is excused | adopted: a last line that parses is judged whole | `test_a7_a_whole_damaged_last_line_of_a_killed_run_is_judged` |
| 5 | a result without success markers, or with status 0, earns a verdict | adopted | `test_a7_result_shapes_that_do_not_say_success_are_no_answer` |
| 6 | a finding only in a result, then a hang, is lost | adopted | `test_a8_a_finding_in_a_result_before_a_hang_holds_the_lane` |
| 7 | auth on stdout before any event loses the host retry | adopted | `test_a10_startup_auth_on_stdout_asks_for_the_host_retry` |
| 8 | `API Error: 401` text and fractional statuses | adopted | `test_a10_each_failure_class_comes_from_transport_fields` |
| 9 | `api_error_status: {}` raises | adopted: contained as no answer | `test_a7_result_shapes_that_do_not_say_success_are_no_answer` |
| 10 | the verifier and the help probe ignore the attempt timeout | adopted | `test_a13_the_help_probe_is_cut_to_the_attempt_timeout` |
| 11 | no retry after a malformed answer | adopted for review and consult | `test_a10_a_malformed_answer_is_tried_once_more` |
| 12 | consult accepts bad finding values and extra fields | adopted | `test_b4_finding_values_and_extra_fields_are_checked` |
| 13 | a slow Git call outlives the consult timeout | adopted | `test_b5_slow_git_ends_inside_the_timeout` |
| 14 | bytes Claude cannot read as text get a verdict | adopted: refused as `invalid_input` | `test_a17_a_packet_claude_cannot_read_as_text_is_refused` |
| 15 | the argv test misses a second `--tools` operand | adopted | `test_a2_isolation_flags_and_environment` |
| 16 | a change to the fake CLI does not schedule the abort-leak probe | adopted in `scripts/select-affected-tests.py` | `scripts/test_select_affected_tests.py` |
| 17 | the policy matrix does not call the judge | rejected: the judge's routing of `init_unverifiable` and `init_drift` is pinned by `test_a7_unverifiable_streams_stop_fallback` and `test_a5_drift_cascades`, killed by M4 and M5 | — |
| 18 | the insufficient-evidence severity summary | adopted | `test_b4_finding_values_and_extra_fields_are_checked` |
| 19 | a flag without its value exits 64 | adopted: JSON `invalid_input`, exit 2 | `test_b5_a_flag_without_its_value_is_a_structured_refusal` |
| 20 | retained diagnostics checked only under `TMPDIR` | adopted: the scratch root is checked too | `test_a10_transport_failures_keep_the_wrapper_words` |
| 21 | a killed zombie reads as alive | adopted: process state read from `/proc` | the interrupt cases |
| 22 | the merge-base case assumes a default branch name | adopted | `test_b8_include_diff_defaults_to_the_upstream_merge_base` |
| 23 | the cited validation record is missing | adopted: this file | — |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `7f7757e5` (the review
fixes) against `36865247`, Codex, 13 findings (4 P1, 9 P2), 311 s, run in a
detached worktree. All 13 hold and are adopted; each has a case in
`test_claude_packet.py` that fails on `7f7757e5`.

| # | Finding | Disposition | Test |
| --- | --- | --- | --- |
| 0 | the model that answered can differ from the one the init names | adopted: an assistant message's model outranks the init's | `test_a11_the_init_reports_the_model_that_ran` |
| 1 | a `server_tool_use` block passes the tool audit | adopted: a closed set of content blocks per message type; any other block is a violation named by its type | `test_a4_a_server_side_tool_is_a_boundary_violation` |
| 2 | a damaged init then a quota, or events without an init then a 429, cascade | adopted: the startup exemption needs no event and no record-shaped line; events without an init are `init_unverifiable` | `test_a7_an_unreadable_init_decides_before_a_quota` |
| 3 | a finding without a severity, then a quota, is not concern evidence | adopted: each finding is rendered as one line with `file:line` | `test_a8_a_finding_without_severity_before_a_quota_holds_the_lane` |
| 4 | repository consult accepts a read outside the repository | adopted: a read tool given a path outside it is a violation | `test_b2_repository_mode_reads_with_read_tools_only` |
| 5 | an empty hang bound crashes the fake Claude, so abort leg 1 loses its target | adopted: empty means the default | abort-leak probe, leg 1 |
| 6 | stripping Git's root can name a sibling directory | adopted: only the newline is removed | — (source) |
| 7 | the harness check's Git call is unbounded and can raise | adopted: bounded by the attempt, and a Git that does not answer leaves the given directory | — (source) |
| 8 | the prompt writer can outlive the turn | adopted: non-blocking writes that stop with the turn | `test_a7_a_reviewer_that_did_not_read_all_of_stdin_is_not_credited` |
| 9 | a non-ASCII digit status raises | adopted: ASCII digits only | — (source) |
| 10 | an array severity raises in consult | adopted | `test_b4_finding_values_and_extra_fields_are_checked` |
| 11 | a consult retry hides what the first answer said | adopted: no retry once the first answer said anything | `test_b10_a_retry_never_hides_what_the_first_answer_said` |
| 12 | `--add-dir=` and similar spellings pass the argv test | adopted | `test_a2_isolation_flags_and_environment` |

## Delta

`delta.json`: `review_diff.py --mode review` on `108e481e` (the challenge
fixes) against `7f7757e5` (the challenged commit), Codex, 20 findings (6 P1,
13 P2, 1 P3), 279 s. It is the last external review. Each finding was settled
against the code: 19 adopted, each with a case that failed on `108e481e`
(68 tests, 5 failures and 9 errors) and passes after; one rejected under the
plan's threat model (daily development on the developer's own machine, a
trusted checkout and CLI).

| # | Finding | Disposition | Test |
| --- | --- | --- | --- |
| 0 | a later message's model can relabel a verdict another model gave | adopted: the model of the message that carried the structured answer decides | `test_a11_the_structured_answer_s_model_decides` |
| 1 | an absolute Glob pattern searches outside the repository | adopted: a pattern's base directory is checked like a path | `test_b2_repository_mode_reads_with_read_tools_only` |
| 2 | a harness probe that times out admits the attempt | adopted: no answer from Git is a refusal | `test_a12_a_harness_probe_that_does_not_answer_refuses` |
| 3 | an off-schema finding field loses its concern evidence | adopted: a finding with other fields is also kept whole on one line | `test_a8_a_finding_without_severity_before_a_quota_holds_the_lane` |
| 4 | a tool result for no call passes | adopted: `orphan_tool_result` | `test_a4_a_server_side_tool_is_a_boundary_violation` |
| 5 | a BOM-prefixed init or a JSON array escapes the startup exemption | adopted: no exemption once any line holds a record's brace | `test_a7_an_unreadable_init_decides_before_a_quota` |
| 6 | `~` and surrounding spaces in a read path | adopted: paths are trimmed and expanded as the CLI does | `test_b2_repository_mode_reads_with_read_tools_only` |
| 7 | a symlink retargeted between the read and the audit | rejected: a race on the developer's own checkout during their own consult is outside the plan's threat model | — |
| 8 | an event whose `type` is a list raises | adopted: a record the audit cannot read makes the stream unreadable, never a traceback | `test_a7_malformed_records_never_raise` |
| 9 | a NUL in a read path raises | adopted: such a value counts as outside | `test_a4_a_root_scope_holds_its_own_paths`, `test_b2_repository_mode_reads_with_read_tools_only` |
| 10 | `select` refuses a descriptor past 1023 | adopted: the writer polls | `test_a7_a_pipe_on_a_high_descriptor_still_feeds_the_child` |
| 11 | stripping more than Git's terminator from the root | adopted in consult and the harness check: exactly one newline removed, bytes kept | — (source) |
| 12 | a 5,000-digit status raises | adopted: at most three digits | `test_a7_malformed_records_never_raise` |
| 13 | consult offers the host retry before refusing an unverifiable turn | adopted | `test_b4_unverifiable_activity_decides_before_auth` |
| 14 | a finding stated in a consult's `answer` is lost to a retry | adopted: a structured answer's text is what it said | `test_b10_a_retry_never_hides_what_the_first_answer_said` |
| 15 | the schema refusal drops the first answer's findings | adopted | `test_b10_a_retry_never_hides_what_the_first_answer_said` |
| 16 | a transport diagnostic blocks a consult retry | adopted: only concern evidence blocks it | `test_b10_a_retry_never_hides_what_the_first_answer_said` |
| 17 | the duplicate-key startup case had a valid record first | adopted: the damaged init is the first record | `test_a7_an_unreadable_init_decides_before_a_quota` |
| 18 | a wrongly typed block is echoed into the result | adopted: `block:invalid` | `test_a4_a_server_side_tool_is_a_boundary_violation` |
| 19 | a repository at `/` reports its own paths as outside | adopted | `test_a4_a_root_scope_holds_its_own_paths` |

## Local verification

On `99a9c193` (the code and register at push), with the repository's test
venv first on `PATH`:

| Command | Result |
| --- | --- |
| `make -k test` | green: `test_check_ccl_regressions_fast_ok`, `code_review_shard_1_ok` (13 suites), `code_review_shard_2_ok` (10 suites), `review_gate_abort_leak_ok` for leg 1 on the fake Claude CLI and leg 2 on both fixtures |
| `test_check_ccl_regressions.sh --heavy-only` | `test_check_ccl_regressions_heavy_only_ok` |
| `check-ccl-skills.sh` with the private leakage audit and `CCL_SKILL_BASE_REF=origin/main` | `ccl_skill_check_clean_ok` |
| `check_review_evidence_present.py` against `origin/main` | `review_evidence_present_ok: 3 review, 1 challenge` |
| `shared_git_surface_gate.py` with the PR title and body | `shared_git_surface_gate_ok` |
| `scripts/test_check_skill_count.py`, `scripts/check-skill-count.py` | OK, `skill_count_ok` |
| the egress secret scan over the diff against `origin/main` | no category hit |
| `test_claude_packet.py` | 68 tests OK |

A first `make test` stopped in `test-repo-gates` on `No module named pytest`
(attempted: `make test` with `CCL_BROAD_TEST_REASON=repo-required`, rc=2):
this machine's default `python3` has no pytest; the rerun above used the test
venv.

## Rebase onto the review-client slice

The review-client slice (OpenCode 2.4+ and the opt-in dsh reviewer) merged to
`main` first, as planned, at `d536afc9`. The branch was rebased onto it; no
merge of `main` was made, and the source register merged as a union.

| Before | After |
| --- | --- |
| `1333669d` | `08c33b12` |
| `b56d802d` | `3617e0d7` |
| `99a9c193` | `e8e9ba94` |
| `1ce7a7b7` | `eb1c7f9e` |

One conflict, in `review_diff_clients.py`: both slices added a prefix to
`SCRATCH_PREFIXES`. The resolution keeps both (`claude-work-` from this slice,
`dsh-` from the review-client slice) and changes nothing else. The other files
both slices touch (`SKILL.md`, `client-routing.md`, `review_gate_clients.py`,
`test_review_client_order.sh`, `scripts/AGENTS.md`) merged without conflict:
the review-client slice edits the OpenCode paragraph, the shared
`CODE_REVIEW_CLIENT_ORDER` acceptance of the diff-first clients and its tests,
none of which this slice's Claude adapter path reads or changes. No behaviour
was changed to resolve the rebase, so no delta review was run for it.

On `eb1c7f9e`, under `umask 022` with the test venv first on `PATH`:

| Command | Result |
| --- | --- |
| `test_claude_packet.py`, `test_codex_packet.py`, `test_review_scratch_cleanup.py` | OK |
| `test_review_client_order.sh` | `review_client_order_tests_ok` |
| `test_opencode_review_retry.sh` | `opencode_review_retry_tests_ok` |
| `test_review_diff.sh` | `test_review_diff: ok` |
| `test_review_gate.sh` | `review_gate_tests_ok` |
| `make -k test-repo-gates test-regressions-fast` | rc=0, `test_check_ccl_regressions_fast_ok` (47 suites) |
| `make -k test-code-review-1 test-code-review-2` | rc=0 |
| `make test-code-review-abort-leak-1`, `-2` (each under `unshare --user --map-current-user --pid --fork --mount-proc`) | rc=0, `review_gate_abort_leak_ok` |
| `test_check_ccl_regressions.sh --heavy-only` | one suite red, then green alone (below) |
| `check-ccl-skills.sh` without the private audit, `CCL_SKILL_BASE_REF=origin/main` | `ccl_skill_check_interim_ok` |
| `check-ccl-skills.sh` with the private audit | `alias_audit_failed`: the one hit is the merged `SCRATCH_PREFIXES` line, on the token `dsh` (below) |
| `check_review_evidence_present.py` against the merge base with `origin/main` | `review_evidence_present_ok: 3 review, 1 challenge` |
| `shared_git_surface_gate.py` with the PR title and body | `shared_git_surface_gate_ok` |
| `scripts/test_check_skill_count.py`, `scripts/check-skill-count.py` | OK, `skill_count_ok` |
| `git diff --check origin/main...HEAD` | clean |

The heavy lane's `test_check_ccl_impact_chain_refscripts.sh` printed its `ok`
and then exited 1 on `rm: cannot remove '/tmp/icrefscripts.*/repo/.git':
Directory not empty` in its cleanup (attempted:
`test_check_ccl_regressions.sh --heavy-only`, rc=1): a background `git gc
--auto` in the suite's own scratch clone still writing while the trap removes
it. Run alone it passed (`test_check_ccl_impact_chain_refscripts.sh`, rc=0).

The private R0 audit lists `dsh`. The token reached `main` with the
review-client slice under that slice's recorded risk-owner waiver; this line
counts as added here only because the rebase merged both prefixes onto it. No
other R0 hit.
