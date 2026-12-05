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

Run 1's findings, checked:

- `CONTROLLER_PARTS` does not name the new controller names: refuted;
  `review_gate.py`, outside that packet, names all five;
- a signal during the canary after its prompt is a capability failure that
  falls back: adopted (`canary_killed`, `operator_interrupt`);
- a retried review keeps the first turn's family when the second turn never
  starts a session: adopted (`clean_prose_then_auth`);
- the tests are outside the packet: by design for this run (two files);
- the trailer regex can backtrack: adopted (review finding 13).
