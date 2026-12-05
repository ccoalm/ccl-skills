# Slice 8c validation

Slice 8c of `../../plan.md`, planned in `../../slice-8c.md`: Kimi packet input
through its adapter, and the last packet wrapper deleted.

## Probes of the real CLI

`acp_probe.py` (not committed) drove Kimi Code 2.7.2 (`kimi acp`) against the
configured model with the adapter's private home; results are in
`slice-8c.md` (Kimi Code 2.7.2, probed on this host). The record's
`usage.record` `model` was the alias key (`kimi-code/k3.1-pro`), not the
model id the alias selects (`k3.1-pro`).

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `33d8eab8` against
`580245a8`, Codex, 28 findings (7 P1, 17 P2, 4 P3), 248 s. Each was checked
against `kimi_review.sh`, `parse_cli_review.py`, `review_diff_acp.py` and the
adapter on `580245a8`, and finding 8 against the probe record. The adopted
changes are listed in `slice-8c.md` (Changes from the plan review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | an allowlist a release ignores lets the first packet turn read files before any audit | adopted: canary turn audited before the packet (`kimi_tool_capability_unverified`) |
| 1 | a missing or `null` tool snapshot, or an orphan `tool.result`, would pass | adopted: a snapshot after every step, an empty list; `tool.result` a violation |
| 2 | `turn.prompt` may be recorded on receipt while the request is cut later | adopted in part: the first user context message must equal the prompt too, compaction or truncation records are unreadable. Not adopted: a receipt echo. What happens after the history is built is not recorded; the cap is about 70,000 tokens against a 1,048,576-token configured context, and the probe's 270,106-byte prompt was answered from its last line |
| 3 | a text step after the completion markers would be taken as the verdict | adopted: the records end in the last `step.end`, `turn.ended`, `prompt.completed` |
| 4 | a finding in one step and a passing JSON in a later one would pass | adopted: the answer is every step's text, checked against the ACP stream |
| 5 | a finding streamed before a failure is lost when no record is written | adopted: the packet transport keeps every streamed chunk on every outcome |
| 6 | a timeout after the prompt falls back although the turn cannot be audited | adopted: record read on timeout; none or unreadable is `transport_unverifiable` |
| 7 | messages after the `end_turn` response are never read | adopted: read until exit within the grace |
| 8 | `usage.record.model` may name the model id, not the alias | rejected: the real record names the alias key (above); the launched model is the session's reported alias |
| 9 | repeated keys in a record line | adopted: strict parsing |
| 10 | the session id interpolated into a glob, the record opened through a link | adopted: plain-token id, literal directory listing, no-follow open |
| 11 | a relocated `credentials` link to an unrelated directory is linked | rejected: the user's own home under the plan's threat model; the daily adapter links the same way and the verdict is unaffected |
| 12 | a credential directory created in the run is discarded, modes loosened in the run | adopted for the created directory (`kimi_credential_dir_created`, `binding_mismatch`); rejected for modes (threat model) |
| 13 | `~/.kimi-code/bin` and `KIMI_BIN` layouts dropped | adopted: kept |
| 14 | a CLI without `acp` exits before `initialize` and is retried, not fallen back | adopted: `kimi_acp_unsupported`, `capability_missing`, cascade |
| 15 | a mistyped config table raises `TypeError` out of the attempt | adopted: `kimi_config_unreadable` |
| 16 | a quoted top-level key fails the daily config filter | rejected: it refuses with `kimi_config_unreadable` (cascade), never a wrong verdict; the shared filter also serves Codex and the daily path, outside this slice |
| 17 | ACP teardown can outlast the controller's headroom | adopted: a teardown reserve inside the turn's budget |
| 18 | `max_tokens` or `cancelled` would be retried as a failed run | adopted: a typed `turn_incomplete` |
| 19 | a signal after `end_turn` would still pass | adopted: the agent's own exit status kept apart from the ACP result |
| 20 | `-32000` together with the OAuth refresh-lock message would skip the host retry | adopted: the lock message decides first |
| 21 | the stderr quota pattern on a startup error | adopted: stderr classifies only a failed `session/prompt` |
| 22 | an unknown failure becomes retryable `local_tool_failure` | adopted: `unknown_client_failure`, no further turn |
| 23 | exit 75 no longer falls back | adopted: `kimi_retryable_failure`, `provider_unavailable`, cascade |
| 24 | "before any process" conflicts with the verifier running first | adopted: no Kimi process |
| 25 | the coverage case should reach the controller's concern check | adopted: a schema-valid proper subset |
| 26 | A18 is not RED on the baseline | adopted: `pass-existing` |
| 27 | the `mismatch` fixture and the stub-only fixture-reuse contract cannot map onto the fake | adopted: retired, not mapped |

## RED on the baseline

`python3 skills/code-review/scripts/test_kimi_packet.py` on the register
commit `57853990` (code as on `580245a8`): 57 cases, all failing (53
failures, 4 errors). The adapter A7 case first passed on the baseline only
because no packet turn completes there; it now opens with a control run that
must pass, and fails on the baseline like the rest.

## Live runs

All on this machine's Kimi Code 2.7.2 (`kimi-code/k3.1-pro`, from the user's
`default_model`), implementer `claude`.

| Run | Command | Result |
| --- | --- | --- |
| 1 | `packet_attempt` for Kimi directly, a 7-line synthetic packet, 600 s budget | conclusive `findings` (1), 65 s: the canary turn and the packet turn both audited clean from their records, `model: kimi-code/k3.1-pro`, `provider: kimi-cli`, two concern conclusions |
| 2 | `review_gate.sh --mode review --base eac3a893 --paths` the adapter, the ACP transport and the controller part (a 56,620-byte diff), `CODE_REVIEW_CLIENT_ORDER=kimi`, `--review-harness`, `--timeout 1200 --total-timeout 3000`, on `a1ca7a01` | conclusive `findings` (3), 1,117 s, `selected_client: kimi`, `reviewer_family: moonshot`, `model: k3.1-pro`, `native_skill_binding: unavailable`, seven concern conclusions; packet `7c73cc66bb69` |

## Killing mutations

`walk.py` (not committed) copies `skills/code-review` to a scratch directory
per mutation, applies one change and runs the named test. All twelve go RED;
the tree under review is never edited.

| Mutation | Test |
| --- | --- |
| the allowlist names `Read` | `test_a2_the_private_home_offers_no_tool_and_inherits_no_kimi_variable` |
| a boundary note appended to the packet prompt | `test_a1_runs_acp_from_an_empty_directory_with_the_whole_prompt` |
| the prompt passed as an argument | `test_a17_bytes_reach_the_prompt_unchanged_past_the_argument_limit` |
| the `turn.prompt` check skipped | `test_a7_a_turn_that_did_not_end_or_did_not_receive_the_prompt_is_never_complete` |
| a stop other than `end_turn` accepted | `test_a7_a_turn_that_did_not_end_or_did_not_receive_the_prompt_is_never_complete` |
| a non-empty tool snapshot accepted | `test_a4_any_tool_use_is_a_boundary_violation` |
| a Kimi boundary stop cascades | `test_a4_a6_a_boundary_violation_is_terminal` |
| the family judged by the client name | `test_a11_the_launched_model_decides_the_family` |
| a mismatched recorded model accepted | `test_a11_a_recorded_model_switch_is_a_binding_mismatch` |
| the canary audit ignored | `test_a3_a_canary_turn_runs_before_the_packet_and_a_tooled_canary_refuses` |
| messages after `end_turn` not read | `test_a4_any_tool_use_is_a_boundary_violation` |
| the streamed text not kept for a failure | `test_a8_a_finding_streamed_before_a_failure_without_a_record_holds_the_lane` |

## Review

`review.json`: `review_diff.py --mode review` on `e12695d0` against
`580245a8`, Codex, 25 findings (10 P1, 12 P2, 3 P3), 258 s. Each was checked
against the code; the adopted ones got a test first, and all sixteen new
adapter and controller cases plus the selector case failed before the change
(`test_kimi_packet.py`: 16 failures of 68; `test_the_fake_kimi_cli_selects_the_abort_leak_probe`
failed). The adopted changes are listed in `slice-8c.md` (Changes from the
implementation review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | answer steps recorded before the prompt still credited | adopted: steps and snapshots must follow `turn.prompt` (A7, `prompt_after_answer`) |
| 1 | the record shows the local history, not the provider request | rejected, as plan finding 2: no record field shows the request; the cap is about 70,000 tokens against the configured 1,048,576-token context, and a 270,106-byte prompt was answered from its last line. Residual risk stated in the plan |
| 2 | an empty snapshot credited to the wrong step or agent; an unclosed step accepted | adopted (A5: `snapshot_after_text`, `snapshot_other_agent`, `open_step`) |
| 3 | the canary may rewrite the config it proved | adopted: config bytes rechecked (A3) |
| 4 | tool updates with another or no session dropped | adopted (A4: `acp_tool_call_other_session`, `acp_tool_call_early`) |
| 5 | quota classified ahead of a damaged record | adopted: no typed failure without a parsed record (A10) |
| 6 | an empty record or a null snapshot counted as parsed | adopted (A10: `hang_null_snapshot`, `hang_empty_record`) |
| 7 | messages after `session/cancel` never read | adopted (A4: `hang_then_cancel_tool`) |
| 8 | a repeated `stopReason` key in an ACP message | adopted: repeated keys refused (A5: `dup_stop_reason`) |
| 9 | a streamed chunk over 1 MiB dropped from `said` | adopted: first 1 MiB kept, overflow flagged (A8: `huge_chunk_then_quota`) |
| 10 | canary failures lose their class | adopted (A10: `canary_oauth_lock`, `canary_emfile`) |
| 11 | a bare `429` in a message read as quota | adopted: the pattern needs a status word (A10: `offset_429_failure`) |
| 12 | a signal while a session starts read as a missing capability | adopted (A14: `signal_at_session_new`) |
| 13 | a credential directory created on the canary or timeout path missed | adopted (A2: `hang_creates_credential`) |
| 14 | a replaced credential link, loosened modes | adopted for the replaced link (A2: `replace_credential_link`); rejected for modes (threat model) |
| 15 | a relocated credential link, a relative `KIMI_CODE_HOME` | adopted for the relative home (links use the absolute source); rejected for relocated links (the user's own home; the daily adapter links the same way) |
| 16 | without an alias the two sessions may run different models | adopted (A11: `second_session_other_model`) |
| 17 | the alias reported as the model is misread in postflight | adopted: the model id the alias selects is reported (A11, A16) |
| 18 | a quoted top-level `default_model` key | rejected, as plan finding 16: refuses with `kimi_config_unreadable` (cascade), never a wrong verdict; the shared filter serves Codex and the daily path |
| 19 | a 5 s attempt's teardown can outlast its reserve | rejected as residual: the overrun needs a helper outside Kimi's process group holding both pipes (a packet turn has no tool to start one); it is then bounded (3 s cancel grace, 5 s kill wait, two 3 s reader joins, less the 1.25 s reserve: under 13 s) against the gate's 10 s headroom, so a deadline can be missed by at most about 3 s and never credits a verdict |
| 20 | a home left behind when building it fails | adopted (A14: `test_a14_a_home_that_cannot_be_built_is_removed`) |
| 21 | the daily ACP path keeps an unbounded call list | adopted: recorded for packet input only, bounded by `TOOL_LIMIT` |
| 22 | prompt and completion-order cases too coarse | adopted: `prompt_only_cut`; the late step is streamed too |
| 23 | the fake's process-group record lacks the leader's start time | adopted |
| 24 | the abort-leak probe not selected for the fake Kimi | adopted (`test_the_fake_kimi_cli_selects_the_abort_leak_probe`) |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `a1ca7a01` (the
review fixes folded and rebased onto `eac3a893`, `main` after #276) against
`eac3a893`, Codex, 11 findings (8 P1, 3 P2), 291 s. The adopted ones got a
test first; the nine new cases failed before the change. The adopted changes
are listed in `slice-8c.md` (Changes from the challenge).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the context message may enter after the turn ran | adopted: steps must follow the first user context message too (A7, `context_after_steps`) |
| 1 | a `step.end` of another step closes the open one | adopted: `step.end` and every part must name the open step's id (A5, `step_end_other_uuid`) |
| 2 | a tool update still queued when the drain grace ends is lost | adopted: what already arrived is read after the grace (no fake can order the race; covered by the transport code path) |
| 3 | a tool asked for while the session starts, then a refusal | adopted: calls and credential state decide before any refusal (A4, `tool_at_session_new`) |
| 4 | a failed step with output and no snapshot counted as parsed | adopted (A10, `quota_step_without_snapshot`) |
| 5 | an unreadable message after the cancel, then a fallback | adopted (A10, `hang_then_cancel_garbage`) |
| 6 | an unreadable message after the canary's answer ignored | adopted (A3, `canary_tail_garbage`) |
| 7 | a finding before the OAuth refresh lock still asks for a host retry | adopted: with concern evidence the lane stops as `provider_unavailable`, not cascade, no host retry (A8, `finding_then_oauth_lock`) |
| 8 | a finding past the kept 1 MiB is lost before a failure | adopted: an overflow counts as unclear prose (A8, `whitespace_chunk_then_quota`) |
| 9 | a 5 s attempt can run about 6.75 s | rejected as residual, as review finding 19: inside the gate's 10 s headroom, and never a credited verdict |
| 10 | a read-only session directory keeps the record after removal | adopted: directories are made writable, without following links, and removal retried (A14, `readonly_session_dir`) |

Run 2's P1 holds: a timed-out turn whose record had a structural defect (an
unknown loop event) still counted as audited and could fall back. `parsed`
now also requires no structural defect (`hang_unknown_event`, RED before the
change). Its two P2: the small-budget teardown overrun is review finding 19's
residual; the missing test sources are the narrowed packet (`--paths` named
three implementation files), not the candidate.

## Delta pass

`delta.json`: `review_diff.py --mode review` on `fb5bca1e` (the challenge
fixes folded) against `a1ca7a01` (the challenged candidate), Codex, 12
findings (8 P1, 4 P2), 171 s. This is the last external review; every
finding was checked against the code and all twelve hold. Each change got a
test first: the seven new cases failed before it (`test_kimi_packet.py`: 7
failures of 80) and pass after.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | after the grace, a non-object line or the too-long marker ends the drain silently | fixed by the redesign in 1: the drain no longer decodes outside `receive`, which refuses both as `protocol_error` |
| 1 | a tool update still in the reader's batch when the queue is empty is lost | fixed: on expiry the group is killed and the output read to its end; a second expiry (a holder outside the group) is `protocol_error`. No fake can order this race; the code path replaces the queue peek |
| 2 | a `step.end` or `turn.ended` of another turn completes the record | fixed (A5 `step_end_other_turn`, A7 `turn_ended_other_turn`) |
| 3 | missing step ids compare equal; a part after `step.end` accepted | fixed (A5 `no_step_ids`, `part_after_step_end`) |
| 4 | another agent's context message accepted as the prompt the main agent saw | fixed (A7 `context_other_agent`) |
| 5 | a failed closed step with no snapshot and no output counted as audited | fixed (A10 `quota_closed_step_without_snapshot`) |
| 6 | a tool update after a pre-prompt error is not read | fixed (A4 `tool_after_session_new_error`) |
| 7 | the early credential stop drops the record's finding | fixed (A2 `record_finding_then_credential`) |
| 8 | a chatty agent keeps the drain looping past the deadline | fixed by 1 |
| 9 | a home replaced by a link makes the retry chmod outside it | fixed (`test_a14_a_home_replaced_by_a_link_changes_nothing_outside`) |
| 10 | an unreadable home root leaves a nested read-only record | fixed (`test_a14_an_unreadable_home_with_a_read_only_record_is_removed`) |
| 11 | the `hang_unknown_event` fixture lacked the context message | fixed: the fixture keeps it, so only the unknown event makes it unaudited |

## Local verification

On the final tree (`1b0311c7` plus this record, rebased onto `eac3a893`), in
a separate worktree, with the test virtual environment first on `PATH`,
`umask 022` and `CCL_SKILL_BASE_REF` at the base:

| Command | Result |
| --- | --- |
| `python3 skills/code-review/scripts/test_kimi_packet.py` | 80 tests OK |
| `python3 skills/code-review/scripts/test_opencode_packet.py`, `test_codex_packet.py`, `test_claude_packet.py`, `test_review_diff_acp.py`, `test_review_client_compat.py`; `bash` `test_concern_excerpt.sh`, `test_review_gate_fixture_reuse.sh`, `test_review_client_order.sh`, `test_review_diff.sh`, `test_review_gate.sh` | rc=0 each, on the tree before the delta fixes; the delta fixes are inside the Kimi adapter and transport, re-covered by the lanes below |
| `make -k test-repo-gates test-regressions-fast test-code-review-1 test-code-review-2` with `CCL_BROAD_TEST_REASON=repo-required` | rc=0, on `2ca2e601` (the final code but for the readiness test below) |
| `make test-repo-gates` on the final tree | rc=0 |
| `make test-code-review-abort-leak-1` and `-2` under `unshare` (external) `--user --map-current-user --pid --fork --mount-proc` | rc=0 each; leg 2 passes for the fallback fixture, now the fake Kimi CLI |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private leakage audit | `ccl_skill_check_clean_ok` |
| `python3 scripts/test_check_skill_count.py`, `python3 scripts/check-skill-count.py .` | rc=0 |
| `npm ci`, `npm test`, `npm run test:pack` in `packages/ccl-skills-npm`, on a copy of the tree | rc=0 each (the package files are unchanged since) |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base` the merge base with a freshly fetched `origin/main` | `review_evidence_present_ok: 3 review, 1 challenge` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main` | `shared_git_surface_gate_ok` |
| `git diff --check origin/main` | clean |

The first abort-leak run failed in its readiness check:
`test_abort_leak_readiness.py` still extracted the deleted Kimi shell stub
from `test_review_gate.sh`. Its Kimi case now drives the fake Kimi CLI over
ACP the way the adapter does (the barrier holds the packet prompt), and both
legs pass. The killing-mutation walk was re-run on the final code: all twelve
mutations still go RED.

Not run: Python 3.14. Nothing here touches `compile`, `exec`, annotations or
the import machinery, so CI's 3.14 runs the same paths the 3.12 lanes did.
