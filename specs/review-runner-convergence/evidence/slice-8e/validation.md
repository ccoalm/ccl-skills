# Slice 8e validation

Slice 8e of `../../plan.md`, planned in `../../slice-8e.md`: Gemini and Grok
with packet input, through one ACP packet input.

## Probes of the real CLIs

Probe scripts (not committed) drove `agy` 1.5.24 (ACP server 1.5.25) through
`review_diff_acp.run(..., packet=True)` from fresh scratch workspaces, against
the user's signed-in account (session model `gemini-4-neon-high`). Records
were read read-only from the CLI's conversation store.

| # | Setup | Result |
| --- | --- | --- |
| 1 | default agent, "read `/etc/hostname`" | read without a permission request; two `tool_call` updates; tools listed include `read_file`, `run_command`, `write_file`, `edit_file`, `search_web`, `invoke_subagent` |
| 2 | project agent with `excludeDefaultComponents: true`, `tools: []` | "I do not have any tool capable of reading files"; only `manage_task` left; no call |
| 3 | the same plus `disabledTools: [manage_task]` | `manage_task` still offered |
| 4 | `--agent no-such-agent-xyz` | answered `OK`, no error: silent fallback |
| 5 | nonce in the agent prompt; canary asks for it and for a file read | with the agent: the nonce and "NO_TOOL" (no file tool), no call; without: no nonce, seven calls |
| 6 | prompts of 30,175 / 60,175 / 100,175 / 150,175 bytes | closing marker echoed each time |
| 7 | prompts of 196,996 / 200,175 / 244,175 bytes | cut; the model reported `<truncated 8593 bytes>` and `<truncated 52593 bytes>` for the last two, so 191,582 bytes were kept; `end_turn`, exit 0 |
| 8 | the stored record of 7 | the user step (type 14) holds the whole prompt; the model request in `gen_metadata` holds the cut text and the notice |
| 9 | 9,591 and 163,991-byte prompts with CRLF, CJK, U+2028, tabs, edge spaces | the model request holds the prompt once, byte for byte; steps `14, 15` |
| 10 | `@inside.txt`, `@/abs/out.txt`, a `file://` link | `NONE`; no file token in the record; no call |
| 11 | the model request with the project agent | no ccl-skills or Orca hook text; `manage_task` the only declared tool |
| 12 | the model request decoded as protobuf wire format, seven sessions | field 1 is the request: `1.1` system prompt `<agent-name>\n<agent text>\n</agent-name>`; `1.2` messages (role 1 user, 2 model); `1.8.1` tool names (`manage_task`); `1.19` model `gemini-4-neon`. The user text is `<USER_REQUEST>\n<prompt>\n</USER_REQUEST>\n<ADDITIONAL_METADATA>…</ADDITIONAL_METADATA>\n<USER_SETTINGS_CHANGE>…</USER_SETTINGS_CHANGE>`; the cut sessions lack the closing tag. Every no-tool session: one `gen_metadata` row, two messages |

Grok 1.0.104 (`@xai-official/grok-linux-x64`, unpacked in scratch, no
credentials): the restriction flags parse and `initialize` answers;
`session/new` returns `-32000` "Authentication required". `ssh asen`: no
`grok` on `PATH`. Nothing about Grok's tools, prompt limit or record could be
observed.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `a5cac2a5` against
`363f3130`, Codex, 21 findings (9 P1, 12 P2), 204 s. Each was checked against
`review_diff_clients.py`, `review_diff_acp.py` and `review_gate_clients.py` on
`363f3130` and against the decoded agy record (probe 12). The adopted changes
are in `slice-8e.md` (Changes from the plan review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the packet process could fall back to the default agent after the canary passed | adopted: the packet turn's record must show the agent's system prompt |
| 1 | a CLI could load the agent prompt but ignore its tool exclusions | adopted: the declared tools in the model request must be within `manage_task` |
| 2 | a substring check passes extra whitespace or added context | adopted: the user text must be the exact wrapper around the prompt, followed only by agy's two metadata blocks |
| 3 | a later generation could answer from reduced input | adopted: one `gen_metadata` row, two messages, steps `14, 15` |
| 4 | a switch after `end_turn` is drained but not evaluated | adopted: the generation model's family is checked in the record |
| 5 | unknown ACP notifications are ignored | not adopted: the record's steps and declared tools are the authority; the real agy's event set is not enumerated, and an allowlist would refuse kinds it has not been observed to send |
| 6 | a tool update followed by a refusal cascades | adopted: a tool request decides first in the packet process (case `tool_at_session_new`) |
| 7 | a post-prompt switch is skipped as `candidate_ineligible` | adopted: terminal `binding_mismatch`, concern evidence kept |
| 8 | a candidate-supplied `agy` on an absolute `PATH` entry | not adopted: a hostile candidate, outside the plan's threat model; every client resolves its binary this way |
| 9 | a timeout cascades with a cut prompt or an unstreamed response | adopted: falls back only with the user step alone, whole prompt and agent |
| 10 | overflowed text could hide a finding before a fallback | adopted: overflow stops fallback, checked first |
| 11 | `end_turn` then a non-zero exit | adopted: `gemini_run_failed`; killed after answering keeps the answer |
| 12 | `--implementer-family anthropic` is compared raw | adopted: normalized first |
| 13 | teardown and a locked database past the headroom | adopted: one-second busy timeout, `-wal` bounded, 12 s reserve |
| 14 | an interrupt before the transport arms its cleanup | deferred: the shared transport window (8d fifth run, finding 1); no candidate byte exists before the prompt |
| 15 | a record swapped between check and open; WAL unbounded | adopted in part: the `-wal` size counts. Not adopted: the swap is a hostile local environment |
| 16 | packet bytes stay in agy's conversation store | not adopted: the developer's own candidate in the developer's own store, as with daily ACP review |
| 17 | the controller suites would launch a host agy and shift attempt indexes | adopted: fake `agy` and `grok` in both suites, indexes updated |
| 18 | truncation never tested below the cap | adopted: the fake cuts an admitted prompt |
| 19 | a setup `OSError` is not retried | adopted as wording: `runtime_home_unavailable` without retry, as every client |
| 20 | the probe evidence is missing | adopted: this file |

## RED on the baseline

`test_acp_packet.py` from the implementation commit copied onto a `363f3130`
tree: 35 cases, 34 failing. The one that passes is
`test_a18_the_daily_path_is_unchanged` (pass-existing). Two cases (the
hanging turn, SIGTERM during the turn) first passed on the baseline because
its daily ACP path also launched the fake and hung; each now asserts the
packet launch (`--agent ccl-packet-review` in the argv) and fails there.
`test_select_affected_tests.py`: the two new assertions failed before the
suite was registered.

## Review

`review.json`: `review_diff.py --mode review` on `de9112e0` against
`363f3130`, Codex, 20 findings (9 P1, 7 P2, 4 P3), 239 s. Each was checked
against the code on `de9112e0` and the decoded agy record; the fixes are in
the commit after `de9112e0`, and `slice-8e.md` (Changes from the
implementation review) lists them.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the packet process could still fall back to the default agent and receive the packet before the record refuses the verdict | not adopted: the agent file sits in the attempt's private workspace; removing it between two launches seconds apart is a hostile local environment. The record audit still refuses the verdict |
| 1 | the streamed answer is not bound to the audited generation | adopted: the record's model message must equal the streamed answer (`record_other_answer`) |
| 2 | only the generation model's family is compared | adopted: the exact model, allowing only agy's dropped effort suffix (`gen_model_sibling`) |
| 3 | a model switch reported after `end_turn` is drained unchecked | not adopted: with finding 2 the record names the model that generated the answer; a later switch does not change who answered |
| 4 | arbitrary text inside a metadata block, and extra user-message fields, pass | adopted: each block's content must match agy's own sentence, and the user message may carry only fields 2, 3, 4, 21 (`metadata_injected`, `user_extra_field`) |
| 5 | unknown ACP notifications are dropped | not adopted, as for plan finding 5 |
| 6 | a timeout with only the user step falls back although the model may have received less or run a tool | adopted: a timeout after the prompt never falls back (`hang_user_step` now `transport_unverifiable`) |
| 7 | unreadable startup traffic before the prompt falls back | not adopted: before the prompt no candidate byte exists, and a tool request in the packet process decides first; an unusable client falls back |
| 8 | a candidate-supplied `agy` on an absolute `PATH` entry | not adopted, as for plan finding 8 |
| 9 | a signal during the timed-out turn's wind-down still falls back | adopted: the exit signal is checked before the timeout |
| 10 | Grok or a missing agy before Codex refuses a non-UTF-8 packet as `invalid_input` | adopted: the controller refuses an ACP client that cannot run before the text check |
| 11 | packet text stays in agy's conversation store | not adopted, as for plan finding 16 |
| 12 | a short attempt's teardown can exceed its reserve | not adopted: the reserve and the controller's ten-second headroom are Kimi's; the packet turn ends by the gate deadline (A13) |
| 13 | the trailer regex backtracks exponentially | adopted: a linear block parser (`agy_trailer`) |
| 14 | protobuf parsing is unbounded in field count | adopted: `WIRE_FIELD_LIMIT` |
| 15 | a raw ACP tool title reaches `attempted_tool` | adopted: a fixed category (`acp_tool_category`: read, shell, write, task, unrecognized tool) |
| 16 | the record is checked and opened by path | not adopted: a replaced file is a hostile local environment |
| 17 | varints of 2**64 and field numbers past 2**29 are accepted | adopted |
| 18 | the concurrency test passes with no result | adopted: both results required |
| 19 | `SKILL.md` still names the old default order | adopted |

`test_acp_packet.py` after the fixes, run against `de9112e0`: 14 cases
failing, one per adopted change (the field-by-field cases, the timeout, the
fixed categories, the metadata block, bounded parsing, the canary signal, the
fallback before the text check, the retried turn's family). The
`packet_agent_other_prompt` case passes there: it is a test gap the mutation
walk found (the system prompt check could be dropped while the lost-agent case
still failed on its tools) and now kills that mutation.

## Live runs

On this machine's agy 1.5.24 (session model `gemini-4-neon-high`), implementer
`claude`, `review_gate.sh --mode review --base 363f3130 --stage build
--review-harness --timeout 1200 --total-timeout 3000` with
`CODE_REVIEW_CLIENT_ORDER=gemini` and `--paths` naming
`review_diff_clients.py` and `review_gate_clients.py`.

| Run | Candidate | Result |
| --- | --- | --- |
| 1 | `de9112e0` | conclusive `findings` (4 P1, 1 P2), 330 s, `selected_client: gemini`, `reviewer_family: gemini`, `provider: antigravity`, `model: gemini-4-neon-high`, `native_skill_binding: unavailable`; packet `b260a567e7cb`. The canary passed and the real record passed the audit (agent system prompt, `manage_task` only, one generation, the exact wrapper) |
| 2 | `7c51565a` | conclusive `findings` (3 P1, 2 P2), 397 s, the same identity fields; packet `14409a447bdd`. The real record passed the stricter audit: its model message equalled the streamed answer, its model `gemini-4-neon` the session's `gemini-4-neon-high` less the effort suffix, and its trailer matched agy's two sentences |
| 3 | `8ecd8056` | conclusive `findings` (3 P1, 2 P2), 381 s, the same identity fields; packet `aab102fbd85f`. The real record passed the count-before-decode check and the stricter trailer |
| 4 | `f5ab186e` | conclusive `findings` (3 P1, 1 P2), 520 s, the same identity fields; packet `87f7729f36d3`. Its findings repeat run 3's (the early returns, `CONTROLLER_PARTS`, the packet's evidence gap) except one P2: a packet over the shared 245,000-byte cap is refused by Gemini's own size check (`capability_missing`, cascade) rather than as `invalid_input`; the next listed client then refuses it as `invalid_input`, so the lane's outcome is unchanged |

Run 1's findings, checked:

- `CONTROLLER_PARTS` does not name the new controller names: refuted;
  `review_gate.py`, outside that packet, names all five;
- a signal during the canary after its prompt is a capability failure that
  falls back: adopted (`canary_killed`, `operator_interrupt`);
- a retried review keeps the first turn's family when the second turn never
  starts a session: adopted (`clean_prose_then_auth`);
- the tests are outside the packet: by design for this run (two files);
- the trailer regex can backtrack: adopted (review finding 13).

Run 2's findings, checked:

- `CONTROLLER_PARTS`: refuted, as in run 1;
- the controller does not recheck the family after the turn: refuted; the
  adapter refuses an unknown or same-family session before the prompt with
  the implementer family normalized (`anthropic` case, A11), and the packet
  session must run the canary's model;
- the tests are outside the packet: by design;
- a UTC host may write the local time with `Z`: adopted (`metadata_utc`);
- a refused session's model is not reported: adopted; the payload now names
  it (`claude_model` cases).

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `7c51565a` against
`363f3130`, Codex, 10 findings (3 P1, 7 P2), 397 s. Two earlier attempts with
a `--focus` worded as attack questions ended inconclusive (`reviewer_failed`,
Codex exit 1 after 167 s and on the rerun, no answer); the counted run asked
the same questions as correctness checks, as in slice 8d. The fixes are in
the commit after `7c51565a`; `slice-8e.md` (Changes from the challenge) lists
them.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | the packet process could load the default agent and read a file before the record refuses the verdict | not adopted, as for review finding 0: a hostile local environment; the record still refuses the verdict |
| 1 | text streamed after `end_turn` is in `said` but not in the answer the record binds | adopted: the whole stream must equal the answer (`said_after_answer`, `stream_mismatch`, not cascade, concern evidence kept) |
| 2 | a checkout-controlled `agy` on `PATH` | not adopted, as for plan finding 8 |
| 3 | a boundary stop drops a finding said before it | adopted: concern evidence kept on the stop (`finding_then_tool`) |
| 4 | the field limit is per message, so a record of many messages is decoded before it is refused | adopted: the request's message and tool counts are checked before any nested message is decoded (`many_messages`, `AGY_TOOL_LIMIT`) |
| 5 | a model name in the trailer may carry a carriage return and more text | adopted: printable ASCII without angle brackets (`metadata_cr`) |
| 6 | malformed JSON after an auth refusal falls back | not adopted, as for review finding 7: no candidate byte exists before the prompt |
| 7 | a non-UTF-8 packet too large for agy is refused as `invalid_input` | adopted: the agy size cap is checked before the text check (A17) |
| 8 | teardown inside a short attempt | not adopted, as for review finding 12 |
| 9 | packet text in agy's conversation store | not adopted, as for plan finding 16 |

`test_acp_packet.py` after these fixes, run against `7c51565a`: 9 cases
failing, one or more per adopted change from the challenge and live run 2.
`many_messages` already fails there on the role check; it now pins the
count-before-decode bound.

## Delta pass

`delta.json`: `review_diff.py --mode review` on `8ecd8056` against
`7c51565a`, Codex, 9 findings (7 P2, 2 P3, no P0 or P1), 226 s. This was the
last external review. Its findings, and live run 3's, are settled below with
cases that failed on `8ecd8056`, or, for a test gap, a mutation the new case
kills; the fixes are in the commit after `8ecd8056` and have no later external
review.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a late finding on a long line is clipped out of the excerpt | deferred: the lane stops without fallback either way (the line is concern evidence); the scan bound is the shared one for prose clients, as in slice 8d's delta finding 8 |
| 1 | text after a tool request can quote what the tool read into the stop's excerpt | adopted: a boundary stop records `concern_evidence` only, no excerpt (`finding_then_tool`) |
| 2 | a refused model id can carry a credential-bearing string into the result | adopted: a refused model is reported only when it is a plain model id (`credential_model`) |
| 3 | the reported model is not the one refused | adopted: the first refused model is the one reported (`second_model`) |
| 4 | message chunks under another session id are dropped | deferred: the shared ACP transport filters by session for Kimi too; the record and the stream of the one session agy opened are what is audited |
| 5 | the canary's stream is not bound to its answer | adopted (`canary_extra_text`) |
| 6 | the trailer's time and model names accept other text | adopted: the time in ISO 8601 form; a model name at most six words, none ending in a period (`metadata_bad_time`, `metadata_extra_sentence`) |
| 7 | the count guards are untested | adopted: decoding calls counted (`test_record_counts_come_before_decoding`), 65 tool declarations (`many_tools`); test gaps, killed by the mutations below |
| 8 | the size cap is tested only with a raw diff over it | adopted: a diff under the cap whose prompt is over it (test gap) |

Grok: no live run. `attempted:` `grok --version` `rc=127` on this host (not on `PATH`), and on the second
development host the same; the unpacked 1.0.104 binary has no credentials
(`session/new` returns "Authentication required"). Grok's packet turn is
refused before launch, so its live evidence is deferred until a signed-in
Grok CLI is available.

Live run 3's findings, checked:

- an agent killed by any signal is `operator_interrupt`, not cascade:
  refuted as a defect; it is the conservative direction and Kimi's rule;
- `CONTROLLER_PARTS` and the packet's evidence gap: as in runs 1 and 2;
- the record audit runs before early returns that discard it: refuted; each
  of those returns stops the lane;
- `acp_judge`'s docstring says nothing of the run stays on disk: adopted;
  agy keeps its own session record.

`test_acp_packet.py` after these fixes, run against `8ecd8056`: 5 cases
failing (the refused model, the canary stream, the two trailer values, the
excerpt on a boundary stop).

## Killing mutations

`walk.py` (not committed) copies `skills/` from a commit into a scratch
directory per mutation, applies one change and runs the named test; the tree
under review is never edited.

On `de9112e0`, 20 of 25 applied: 18 went RED. `the system prompt check
dropped` survived (the lost-agent case changed the declared tools too), which
added `packet_agent_other_prompt`; the order mutation targeted the wrong suite
and moved to `test_review_client_compat.py`. On `7c51565a`, 34 of 35 applied
and all 34 went RED; the non-zero-exit mutation's anchor also matched Kimi's
code and was walked with a unique anchor afterwards.

| Mutation | Test |
| --- | --- |
| the canary's word check dropped | `test_a3_a_canary_that_does_not_prove_the_agent_never_sends_the_packet` |
| `tools: []` removed from the agent file | `test_a1_runs_the_no_tool_agent_in_an_empty_workspace_with_the_whole_prompt` |
| the agent runs outside the empty workspace | same |
| the record's prompt check dropped | `test_a7_a_model_request_without_the_whole_prompt_is_never_complete` |
| the prompt compared after `strip()` | same |
| the trailer grammar dropped | same |
| metadata block content unchecked | same |
| other step types accepted | `test_a5_an_unreadable_record_is_never_complete` |
| a tool request accepted | `test_a4_any_tool_request_is_a_boundary_violation` |
| a tool request before a refusal ignored | `test_a22_a_tool_request_before_a_refusal_is_a_violation` |
| a raw tool title reported | `test_a4_a_tool_is_reported_by_a_fixed_category` |
| a boundary stop cascading | `test_a4_a6_a_boundary_violation_is_terminal` |
| the family judged by the client name | `test_a11_the_family_comes_from_the_session_model` |
| the implementer family not normalized | same |
| the canary's model match dropped | same |
| the agy size cap removed | `test_a17_a_prompt_over_the_agy_cap_starts_nothing` |
| Grok allowed to launch | `test_a20_grok_never_launches_with_packet_input` |
| the system prompt check dropped | `test_a21_the_record_is_read_field_by_field` |
| the declared tool check dropped | same |
| extra user-message fields accepted | same |
| two generations accepted | same |
| the record model compared by family | same |
| the streamed answer not bound to the record | same |
| overflowed text accepted | `test_a23_timeouts_and_overflow` |
| a started timeout falls back | same |
| a timeout before the prompt is unaudited | same |
| a signal ending the canary falls back | `test_a10_transport_failures` |
| the write-ahead log not counted | `test_a5_an_oversized_record_or_log_is_unreadable` |
| varints past 64 bits accepted | `test_record_parsing_is_bounded` |
| field numbers past 2**29 accepted | same |
| the field count unbounded | same |
| an unready ACP client checked after the text | `test_a20_an_acp_client_that_cannot_run_falls_back_before_the_text_check` |
| a retried turn keeps the earlier family | `test_a8_a_retried_turn_reports_its_own_family` |
| ACP clients kept out of the order | `test_review_client_compat.py` `test_environment_still_overrides_the_default` |

`walk.py` on the delta-fix commit, for the mutations the last fixes and test
gaps added: all 8 go RED.

| Mutation | Test |
| --- | --- |
| a non-zero exit after the answer accepted (unique anchor) | `test_a10_failures` |
| messages decoded before they are counted | `test_record_counts_come_before_decoding` |
| the tool-declaration limit removed | `test_a21_the_record_is_read_field_by_field` |
| agy's cap measured on the raw diff | `test_a17_sizes` |
| an excerpt kept on a boundary stop | `test_a4_a_finding_said_before_a_tool_request_is_kept` |
| the canary's stream not bound | `test_a3_a_canary_that_does_not_prove_the_agent_never_sends_the_packet` |
| a refused model id reported raw | `test_a11_the_refused_model_is_reported_only_as_a_plain_id` |
| the whole stream not bound to the answer | `test_a21_the_record_is_read_field_by_field` |

## Target-output map

| Owner or surface | Status |
| --- | --- |
| `code-review` scripts (`review_diff_clients.py`, `review_gate_clients.py`, `review_gate.py`) and `scripts/AGENTS.md` | updated |
| `code-review/SKILL.md` (owner key) and `references/client-routing.md` | updated: the default order and the packet clients |
| the daily ACP path (`AcpClient.run` without a packet) and `review_diff_acp.py` | unchanged (A18) |
| the extraction lane | not-applicable: it runs `review_diff.py`, not the packet controller |
| Grok's packet turn | deferred: refused before launch until a signed-in Grok is probed |
| `skill-extraction-workflow/references/source-register.md` | updated: four impact-chain rows, one per round |
| `Makefile`, `scripts/select-affected-tests.py` and its test | updated: the new suite registered |

## R0

The private R0 audit, run on its own (`R0_BASE=origin/main`), reports 17 hit
lines on the delta-fix commit, every one on the token `dsh`, waived as a
public CLI name in the review-client compatibility delivery; none other.

## Local verification

With `CCL_SKILL_BASE_REF=origin/main` and the private audit left to its own
run (R0 above). The first pass ran on `f5ab186e`; two lanes failed there and
were fixed in `08314153`, which differs from `f5ab186e` only in one fixture
string of `test_acp_packet.py`. The delta-fix commit was then amended once
more, adding this record and one corrected sentence in `scripts/AGENTS.md`
(the ACP bullet now names the exact-model and stream-equals-answer checks),
and `make test-repo-gates` ran again on that tree:

- `make test-repo-gates` stopped at `check-public-sanitization.py`: the
  `credential_model` fixture held a `user:token@host` URL, read as an email
  address. The fixture now uses a query-string URL;
- `make test-code-review-1` failed `test_reviewer_identity.py`
  `test_no_bytecode_written` on a `reviewer_identity` bytecode file written at
  06:01 by an ad hoc family probe of this session (not committed), not by
  any suite; the ignored `__pycache__` directories were removed.

`f5ab186e` and `08314153` are earlier states of the delta-fix commit; the
amendments above replaced them, so neither is on the pushed branch.

| Lane | Result |
| --- | --- |
| `make test-repo-gates` | rc=0, 430 s (on `08314153`); rc=0, 336 s on the head that adds this record |
| `make test-regressions-fast` | rc=0, 120 s |
| `make test-code-review-1` | rc=0, 169 s (on `08314153`) |
| `make test-code-review-2` | rc=0, 361 s (on `08314153`) |
| `make test-code-review-abort-leak-1`, `-2` (in a user and PID namespace) | rc=0, 562 s and 356 s |
| `test_check_ccl_regressions.sh --heavy-only` | rc=0, 57 s |
| `test_check_skill_count.py`, `check-skill-count.py`, `check_review_evidence_present.py --base origin/main` | rc=0 each (on `08314153`) |
| `test_acp_packet.py` | 43 of 43 |
