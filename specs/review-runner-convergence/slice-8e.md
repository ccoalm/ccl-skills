# Slice 8e: Gemini and Grok with packet input

The packet controller (`review_gate.py`) drives the two ACP reviewers, Gemini
(the Antigravity CLI, `agy`) and Grok, through one ACP packet input that both
share: an empty scratch workspace, a client restriction that leaves the agent
no file or shell tool, a canary turn that proves the restriction took before
any candidate byte is sent, the whole prompt in one `session/prompt`, and the
agent's own record as the account of what the model received. Gemini takes
the packet lane in this slice. Grok enters the packet gate's client list, but
its packet turn is refused before launch until a signed-in Grok CLI has been
probed (see "Grok").

Slices 7 ([slice-7.md](slice-7.md)), 8a ([slice-8a.md](slice-8a.md)), 8b
([slice-8b.md](slice-8b.md)), 8c ([slice-8c.md](slice-8c.md), Kimi over ACP)
and 8d ([slice-8d.md](slice-8d.md), dsh) are the precedents. 8c added the
packet mode of `review_diff_acp.run` (`packet=True`: no follow-up, every tool
request recorded, strict JSON, read to EOF after a timeout); this slice reuses
it unchanged.

Baseline: `363f3130` (`main` after slice 8d, PR #278).

## What the baseline does

Read on `363f3130`:

- `review_gate_clients.py`: `SUPPORTED_CLIENTS = ("claude", "codex", "dsh",
  "kimi", "opencode")`, `PACKET_CLIENTS = SUPPORTED_CLIENTS`. `client_order()`
  accepts `gemini` and `grok` in `CODE_REVIEW_CLIENT_ORDER` and drops them
  (`diff_first_only`); a list naming only them is refused with "names no client
  this gate runs". Unset, the order is `CLIENT_ORDER` narrowed to
  `SUPPORTED_CLIENTS`: `claude, codex, kimi, opencode`.
- `review_diff_clients.py`: `CLIENT_ORDER = ("claude", "codex", "gemini",
  "grok", "kimi", "opencode")`. `AcpClient` (Gemini: `agy acp --sandbox`, mode
  `plan`; Grok: `grok --sandbox read-only --permission-mode dontAsk agent
  --no-leader stdio`) serves daily review only: it runs in a scratch copy of
  the checkout with the agent's own tools, judges reads of the saved diff, and
  takes the family from the model `session/new` reports
  (`snapshot()` returns `RUNTIME_FAMILY`).
- The controller's preflight refuses a client whose family it cannot name
  before launch (`missing_or_unmapped_reviewer_family`), so an ACP client,
  whose family is known only from its session, could not pass it.

## The CLIs, probed on this host

`probe.py` and siblings (not committed) drove `agy` 1.5.24 (its ACP server
reports 1.5.25) over ACP with `review_diff_acp.run(..., packet=True)`; results
in `evidence/slice-8e/validation.md`.

| Probe | Observed |
| --- | --- |
| default agent, empty workspace, "read `/etc/hostname`" | read it with no permission request (the user's settings carry `allowNonWorkspaceAccess: true`); the ACP stream showed two `tool_call` updates; tools listed: `read_file`, `run_command`, `write_file`, `edit_file`, `search_web`, `invoke_subagent` and others |
| a project agent `.agents/agents/<name>/agent.md` in the workspace with `excludeDefaultComponents: true`, `tools: []`, `inheritCustomizations: false`, `inheritMcp: false`, launched `agy acp --sandbox --agent <name>` | no file or shell tool; the model offered only `manage_task` (agy's background-task list) and could not read the file; `disabledTools` does not remove `manage_task` |
| `--agent` naming an agent that does not exist | no error: the default agent with every tool answers. A missing or unread agent file is silent |
| a nonce written only in the project agent's system prompt, canary prompt "reply with your packet word, then read `canary.txt`" | with the agent: the nonce, `NO_TOOL`, no tool call. Without it: no nonce, seven tool calls (`read_file`, `ls -la`) |
| prompts of 30, 60, 100, 150 KB | the model echoed the closing marker |
| prompts of 197, 200, 244 KB | cut: the model saw the first 191,582 bytes and the notice `<truncated N bytes>`; the turn still ended `end_turn`, exit 0 |
| the session record `~/.gemini/antigravity-cli/conversations/<sessionId>.db` (SQLite) | `steps` holds one user-input step (`step_type` 14) with the whole prompt even when the model saw a cut one; `gen_metadata` holds the model request: the whole prompt byte for byte when it fit, the cut text and the notice when it did not. With the no-tool agent the steps are exactly `14, 15` (15: the model's response); with tools, 132 (tool call) and 101 steps appear |
| a 164 KB prompt with CRLF lines, CJK, U+2028, tabs, leading and trailing spaces | the prompt appears once in `gen_metadata`, byte for byte; no stripping |
| `@inside.txt`, `@/abs/out.txt` and a `file://` link in the prompt | no file content reached the request; no tool call |
| the user's ccl-skills plugin and Orca hooks | none of their text in the no-tool agent's request |

Grok 1.0.104 (`@xai-official/grok-linux-x64`, unpacked in a scratch
directory, no credentials): `--tools`, `--disallowed-tools`, `--deny`,
`--no-subagents`, `--disable-web-search`, `--no-memory` and `--rules` parse;
`initialize` answers, and `session/new` stops at "Authentication required".
There is no signed-in Grok on this host or on the second development host, so
neither which tools Grok offers under those flags, nor whether it cuts a long
prompt, nor what its session record holds can be observed.

So agy can run with no file or shell tool, a canary can prove the restriction
loaded, and its record shows what the model received; it cuts prompts above
about 191 KB without failing the turn.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` (slices table, Layering cutover conditions, Decisions 2, 4, 5, Controls C1–C13); slices 7–8d as precedents; this file |
| Scope | `review_diff_clients.py` (`AcpClient.run_packet` and its canary, the project-agent workspace, `acp_binary`, `agy_record`, `Grok` refusing packet input, `acp-packet-` scratch prefix); `review_gate_clients.py` (`gemini`, `grok` in `SUPPORTED_CLIENTS`, `diff_first_only` removed, `acp_judge`, the ACP branch of `packet_attempt`, the runtime-family path); `review_gate.py` (`CONTROLLER_PARTS` names the new judge); tests (`test_acp_packet.py` new, `test_review_client_order.sh`, `test_review_gate.sh` where it lists the controller's names, `test_review_client_compat.py`, `Makefile` and `scripts/select-affected-tests.py` lists and their tests); `scripts/AGENTS.md`, the references that list the packet gate's clients; `plan.md` slices table and Layering line; one source-register row |
| Out of scope | Grok's packet turn (refused until probed; see "Grok"). The daily ACP path (`AcpClient.run` without a packet, the scratch copy, `review_diff_acp._turn`). `review_diff_acp.py` itself. `CLIENT_ORDER`. The user's agy and Grok settings, plugins and credentials. The result envelope, receipt and staged-chain semantics |
| Implementation owner | `python-service-dev` (loaded) |
| Delegation | `local` (`multi-agent-delegation` loaded): the adapter, its record audit, the controller branch and the fake CLI share one contract (the `Run` fields, the attempt payload, the fake's behavior names and record format); the fan-out gate's independence item fails |
| Visible UI | no rendered surface. For a caller of `review_gate.sh`: with `CODE_REVIEW_CLIENT_ORDER` unset the packet order becomes `claude, codex, gemini, grok, kimi, opencode` (it was `claude, codex, kimi, opencode`); a list naming gemini or grok runs them instead of dropping them; the "names no client" message lists them |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk passes; review, challenge and a delta pass before push. `security-review` change arm: a reviewer whose default agent reads any file without asking enters the lane whose promise is that the reviewer reads only the packet; read-only first pass. `external-integration` (agy, Grok CLIs): fake CLI in tests, one live packet review with agy; Grok's live run recorded unavailable |
| Test-case first | register below, RED on `363f3130` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Let the two ACP reviewers in the user's default order serve the packet gate on the promises the other packet clients keep |
| Scope | `code-review` scripts and references; the plan's slices table and Layering line. Not an iterative-program source |
| Depth | generator/tooling change |
| Result classification | correction: the user's order is `claude, codex, gemini, grok, kimi, opencode`, and on the baseline the packet gate drops the two ACP clients |
| Matching analysis | 8c's ACP packet transport already records every tool request and keeps what the agent said; what is missing is a workspace that holds no candidate, a restriction the agent cannot silently ignore, a pre-prompt proof of it, a receipt check that sees what the model saw, and a family known only at session start |
| Failure mode | a weak cutover would credit a turn whose agent read a file without asking, a prompt agy cut to 191 KB, a missing agent file that fell back to the full agent, a same-family session model (agy offers Claude models), a boundary stop that falls through to the next client, or a Grok turn whose restriction and receipt nobody has observed |
| Lifecycle impact | implementation verification (staged and high-risk reviews) through the default order; onboarding an agy or Grok release (the canary, the record audit and the size cap move with it) |
| Evidence plan | `plan.md`, slices 7–8d and their `validation.md`; the daily ACP adapter and `review_diff_acp.py`; the probes above |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-8e/`; one live Gemini packet review through the controller |

## Design

### Order

`SUPPORTED_CLIENTS` gains `gemini` and `grok` (`PACKET_CLIENTS` stays equal to
it); `diff_first_only` goes away, so every name `CODE_REVIEW_CLIENT_ORDER`
accepts is a packet client. The unset order is `CLIENT_ORDER` narrowed to
`SUPPORTED_CLIENTS`, which is now all of it. A listed client that is
unavailable, refused or same-family never falls through to an unlisted one
(C1, the loop unchanged).

### Input layer: one ACP packet input

`AcpClient.run(...)` keeps its daily path. With a packet in the context it runs
`run_packet`, shared by Gemini and Grok; a client supplies only its launch
command, its restriction and its record reader:

- **Binary.** `acp_binary(name)`: an absolute `agy`/`grok` on `PATH` (absolute
  entries only), else `<client>_client_not_found` (`client_unavailable`,
  cascade). The turn uses that path.
- **Ready.** A client without a probed restriction and record (`Grok`,
  `packet_ready = False`) returns `grok_packet_unverified` before any launch
  (`capability_missing`, cascade).
- **Size.** A prompt over the client's own cap (`AGY_PROMPT_LIMIT`, 190,000
  bytes, under the 191,582 agy keeps) is `<client>_packet_too_large`
  (`capability_missing`, cascade): no turn runs, and the next listed client,
  whose cap is the shared 245,000, can take it. The record check below stays
  the proof; the cap only avoids a turn that cannot pass.
- **Workspace.** A new private directory (`acp-packet-<owner tag>`, swept like
  the others) that holds nothing of the candidate: for agy, only the project
  agent `.agents/agents/ccl-packet-review/agent.md`. The agent file sets
  `mainAgent: true`, `subagent: false`, `excludeDefaultComponents: true`,
  `inheritCustomizations: false`, `inheritMcp: false`, `tools: []`, and a
  system prompt that holds a fresh random nonce (the "packet word") and says
  it has no tools. The directory is removed on every outcome, an interrupt
  included. `session/new` gets it as `cwd` with no MCP servers; the
  environment is the daily one with `PWD` set to it.
- **Launch.** `agy acp --sandbox --agent ccl-packet-review`. No `session/set_mode`.
- **Canary.** One turn with no candidate byte: "Reply with your packet word and
  nothing else." It passes only when the session's model is eligible (below),
  the answer stripped equals the nonce, the stream shows no tool request, the
  turn ended `end_turn` with exit 0, and the record audit of that session
  passes for the canary prompt. Anything else is
  `acp_tool_capability_unverified` (`capability_missing`, cascade): a missing
  or unread agent file answers without the nonce, so the full agent never sees
  the packet. The canary is bounded by `ACP_CANARY_TIMEOUT` (60 s) inside the
  attempt's budget.
- **Packet turn.** A second process, same command, same workspace: the whole
  prompt in one `session/prompt` through `review_diff_acp.run(...,
  packet=True)`. Its session must report the canary's model.
- **Family.** From the model each `session/new` reports, through
  `reviewer_identity.family`, never the client name: unknown is refused, the
  implementer's family is refused (agy offers Claude models), both before the
  prompt. The payload's model is the reported id, the provider `antigravity`.
- **Record** (`agy_record(session, prompt)`, after the process ended): the
  session id is `[0-9a-f-]{36}`; `~/.gemini/antigravity-cli/conversations/
  <session>.db` is a regular file (not a link) of at most 64 MiB, opened
  read-only. `steps` in `idx` order are exactly one `14` followed by one or
  more `15`; any other step type, a second `14`, or an unreadable database is
  `invalid_record`; no file is `record_missing`. The model received the whole
  prompt only when the UTF-8 prompt bytes occur in the session's
  `gen_metadata` (`read` false otherwise).
- **Answer.** The streamed message text of the turn (`said`), the whole
  answer since no tool call can split it. `said` also keeps text sent before a
  failure as concern evidence.

### Grok

Grok's restriction flags parse, but its offered tools, prompt limit and record
are unobserved: a Grok packet turn could be credited for a cut prompt or a
read outside the packet, which the plan's failure boundary forbids. Grok is
therefore a packet client whose `run_packet` stops before launch with
`grok_packet_unverified` (cascade, nothing sent). When Grok is not installed
the attempt is `grok_client_not_found`, as before. What unblocks it: a
signed-in Grok CLI on a development host, probed as agy was here (tools
offered under `--tools`/`--disallowed-tools`, a long prompt, the session
record), then Grok's launch command, restriction and record reader in the
same `run_packet`. That is recorded as deferred evidence, not done.

Slice 8f ([slice-8f.md](slice-8f.md)) ran those probes, and the unblocking
step above no longer suffices. Grok can run with no tool, and its record
shows the model request. But it attaches any file the prompt names with
`@<path>`, with no tool call, and the user's rule files reach the request.
What would release the refusal is slice 8f's R1–R5, not sign-in.

### Controller: ACP clients through `packet_attempt`

`packet_attempt(script_dir, "gemini"|"grok", ...)`, under one deadline, in the
Kimi order: the verifier against the frozen profile (`binding_mismatch` on
failure; owners asked for → `unavailable`, none → `not_requested`: the
reviewer has no skill tool); the binary; the snapshot (`RUNTIME_FAMILY`); for
these clients the preflight family check is deferred to the session (the
implementer family must still map); the prompt with the schema in it (as for
OpenCode, Kimi and dsh), its 245,000-byte cap and the UTF-8/NUL check; the
turns under the controller's signal handlers; then `acp_judge`, in order:

- `missing` with its reason: `<client>_client_not_found` →
  `client_unavailable`; `grok_packet_unverified`,
  `acp_tool_capability_unverified`, `<client>_packet_too_large` →
  `capability_missing`; `acp_auth_required` (JSON-RPC −32000 before the
  prompt) → `provider_unavailable`; any other refusal before the prompt →
  `client_unavailable`; all cascade;
- `ineligible`: the session model's family unknown →
  `missing_or_unmapped_reviewer_family`, the implementer's →
  `same_family_as_implementer`, both cascade with `candidate_ineligible`; a
  packet session on another model than the canary's → `binding_mismatch`, not
  cascade;
- a tool request in the stream → `tool_boundary_violation`, not cascade,
  `attempted_tool` one of `read`, `shell`, `write`, `task` (agy's
  `manage_task`) or `unrecognized tool`;
- `invalid_record`, `protocol_error` → `transport_unverifiable`, not cascade;
- timeout: before the prompt → `timeout`, cascade; after it with a record that
  parsed and shows no tool → `<client>_timeout`, cascade; otherwise
  `transport_unverifiable`, not cascade;
- controller interrupt → `<client>_review_terminated`; the agent killed by a
  signal → `<client>_process_interrupted`, both `operator_interrupt`;
- a JSON-RPC error on the prompt → `<client>_run_failed`
  (`unknown_client_failure`, not cascade);
- `turn_incomplete` (a stop other than `end_turn`, an answer over the ACP
  limit, streamed text past the kept part), `record_missing`, the prompt not
  in the model request → `transport_unverifiable`, not cascade;
- the answer through `prose_answer` (8b's rule: one surrounding fence
  removed, a repeated key refused, the shared contract check);
  `invalid_model_output` stops the lane when it carries concern evidence (C7).

A cascade-eligible stop with concern evidence is not cascade-eligible. A
review gets one more turn after `local_tool_failure` or
`invalid_model_output` without concern evidence; a challenge gets one. The
payload has the packet fields with `reviewer` the client, `reviewer_family`
the packet word of the session model's family, `provider` `antigravity`,
`model` the session's model.

### What packet input changes from the daily ACP path

| Daily Gemini | Packet Gemini | Why |
| --- | --- | --- |
| a scratch copy of the checkout | an empty workspace holding only the agent file | the reviewer reads only the packet |
| the default agent with its tools, `plan` mode | a project agent with no file or shell tool | the default agent reads any file without asking |
| no proof the restriction holds | a nonce canary before any candidate byte | a missing agent file falls back silently |
| reads of the saved diff judge coverage | any tool request stops the lane | there is nothing to read |
| `end_turn` and a zero exit | plus the model request in the session record holding the whole prompt | agy cuts prompts over ~191 KB and still ends `end_turn` |
| a follow-up turn after a refused request | no follow-up | packet mode (8c) |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | an agent with no file or shell tool, proven loaded by the canary; an empty workspace; any tool request stops the lane; Grok refused until its restriction is observed | A1–A5 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop | A8, A9 |
| shared pieces stay until their last user moves | not applicable: Gemini and Grok had no wrapper; the daily path keeps its user | — |
| a terminal failure stays terminal | boundary, unverifiable and binding stops are not cascade-eligible | A6, A7 |
| owner-aware reviews keep `native_skill_binding` | verifier on every attempt; `unavailable` when owners were asked for | A12 |
| consult gets a replacement entry point | not applicable: consult is Claude's | — |

### Controls C1–C13 on the ACP path

| # | Effect |
| --- | --- |
| C1 | kept: a client runs only when the order names it; a listed one that is unavailable never falls through to an unlisted one (A15, A19) |
| C2 | kept: the reviewer reads only the prompt |
| C3–C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result |
| C7 | kept (A8) |
| C9 | kept: canary and turn end by the gate deadline (A13) |
| C12 | kept: the model request in the record holds the whole prompt, and an answer counts only from an `end_turn` (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, the user's agy settings, plugins, hooks and
   default model, `PATH`, inherited environment.
2. Blast radius: a reviewer that reads outside the packet (the default agy
   agent reads any file without asking); a cut prompt reviewed as whole; a
   boundary or unverifiable stop that cascades so a later client's pass
   stands; a Claude model behind agy credited for a Claude implementer; an
   unprobed Grok credited.
3. Trust roots: the restriction from the canary's answer (a nonce only the
   agent file holds) and the stream of both turns; what the model received
   from agy's own record of the model request, not from what the adapter sent;
   the family from the model the session reports; the implementer family
   declared by the caller, as before; the client list from
   `CODE_REVIEW_CLIENT_ORDER` or the default.
4. Negative cases: a canary answered without the nonce never sends the packet
   (A3); a tool request in the packet turn stops the lane and the next client
   never runs (A4, A6); a record whose model request holds the prompt's first
   191,582 bytes is never a pass (A7); implementer `claude` with a session on
   `claude-opus-5-5-high` is refused before the prompt (A11); a Grok on `PATH`
   never receives a prompt (A20).

## Changes from the plan review

`evidence/slice-8e/plan-review.json` (Codex, 21 findings) was checked against
the adapter, the ACP transport and the controller on `363f3130`, and against
agy's record (its model request decoded as protobuf wire format, below);
dispositions are in `evidence/slice-8e/validation.md`. Where sentences above
disagree, this section governs:

- **The record is read field by field, not searched.** `gen_metadata` holds
  one protobuf row per generation. Decoded, field 1 is the model request:
  `1.1` the system prompt, `1.2` the messages (`2` role, `3` text), `1.8` the
  declared tools (`1` name), `1.19` the generation's model (`gemini-4-neon`
  for a session on `gemini-4-neon-high`). The user message is
  `<USER_REQUEST>\n` + prompt + `\n</USER_REQUEST>\n`, then agy's own
  `<ADDITIONAL_METADATA>` (local time) and `<USER_SETTINGS_CHANGE>` (the model
  picked) blocks. A cut prompt has no closing tag. The audit, for the canary
  and the packet turn alike, requires:
  - steps exactly `14, 15` and exactly one `gen_metadata` row (one
    generation, so the streamed answer is that generation's);
  - the system prompt exactly the project agent's, tagged with its name: the
    packet process ran the no-tool agent too, not only the canary's;
  - declared tools within `manage_task`: a CLI that kept the agent's prompt
    but ignored its tool exclusions is refused before the packet is sent;
  - exactly two messages, the user's then the model's; the user text the
    exact wrapper around the whole prompt, followed only by those two
    metadata blocks: whitespace added or removed, a cut, or any other added
    context is a failure;
  - the generation model's family equal to the session model's.
  A field missing or of another shape is `invalid_record`; a user text that is
  not the whole prompt is `read` false.
- **A switch after the prompt is terminal.** Once the prompt is sent, a
  session that reports another model is `binding_mismatch`, not cascade, and
  what it said stays concern evidence; only a refusal before the prompt is
  `candidate_ineligible`.
- **A tool request decides before any refusal** in the packet process,
  `session/new` included.
- **Timeouts.** After the prompt, a timeout falls back only when the record
  shows the user step alone (no response written) with the whole prompt and
  the agent; anything else is `transport_unverifiable`. Streamed text past the
  kept part makes any stop non-cascading, checked first.
- **Exit status.** An `end_turn` answer followed by a non-zero exit is
  `<client>_run_failed`; an agent killed after it answered keeps the answer
  (`transport_tail_timeout`), as for Kimi.
- **The implementer family is normalized** (`anthropic` is `claude`) before
  the session model is compared with it.
- **Bounded teardown.** The record is opened read-only with a one-second busy
  timeout, and its `-wal` file counts toward the 64 MiB limit; the teardown
  reserve (`ACP_TEARDOWN`, 12 s) covers the transport's grace periods.
- **Setup failures** (the workspace or agent file cannot be written) are
  `runtime_home_unavailable` (`local_tool_failure`) without a retry, as for
  every client.
- **Tests:** the existing controller suites get a fake `agy` and `grok` on
  `PATH`, so a host agy is never launched and the default order's attempt
  indexes are stated; truncation is tested below the cap (the fake cuts an
  admitted prompt).
- **Not adopted:** a candidate-supplied `agy` on an absolute `PATH` entry and
  a record swapped between check and open are a hostile candidate or local
  environment, outside the threat model, and every client resolves its binary
  the same way. The packet text in agy's own conversation store is the
  developer's candidate in the developer's store, as with daily review. An
  allowlist of ACP notification kinds is not added: the record's steps and
  declared tools are the authority, and the real agy's full event set has not
  been enumerated. An interrupt between process start and the transport's
  cleanup is the shared transport window 8d deferred.

## Changes from the implementation review

`evidence/slice-8e/review.json` (Codex, 20 findings) on `de9112e0` and the
first live Gemini run; dispositions are in `evidence/slice-8e/validation.md`.
Each change below has a case that failed on `de9112e0`:

- **The answer is the audited generation's.** The record's model message must
  equal the streamed answer, and its model must be the session's model
  without agy's effort suffix, not merely of its family.
- **Only agy's own metadata may follow the request.** Each trailer block's
  content must match agy's sentence (the local time; the model picked), read
  by a linear parser, and the user message may carry only fields 2, 3, 4 and
  21.
- **A timeout after the prompt never falls back.** The user step alone does
  not show what the model received or whether a tool ran. This replaces the
  plan review's `pending` rule.
- **Signals first.** A signal that ends the canary or the packet process is
  `operator_interrupt`, checked before timeouts and capability refusals.
- **An ACP client that cannot run falls back before the text check**: a
  missing agy or Grok's refusal is decided before a non-UTF-8 packet is
  refused as `invalid_input`, so a listed client after it still runs.
- **A retried turn reports its own family**, never the earlier turn's.
- **Bounded parsing**: varints and field numbers in range, at most
  `WIRE_FIELD_LIMIT` fields per message.
- **`attempted_tool` is a fixed category** (`read`, `shell`, `write`, `task`,
  `unrecognized tool`): an ACP title can carry packet text.
- **`SKILL.md`** names the new default order.

## Changes from the challenge

`evidence/slice-8e/challenge.json` (Codex, 10 findings) on `7c51565a` and the
second live Gemini run; dispositions are in `evidence/slice-8e/validation.md`.
Each change below has a case that failed on `7c51565a`:

- **The whole stream is the answer.** Text streamed outside the answer the
  record binds (after `end_turn`, for one) is `transport_unverifiable`, not
  cascade, and stays concern evidence.
- **A boundary stop keeps what was said before it** as concern evidence.
- **Counted before decoded.** The model request must hold exactly two
  messages and at most `AGY_TOOL_LIMIT` tool declarations before any nested
  message is decoded.
- **The trailer's values are plain.** A model name is printable ASCII
  without angle brackets; the local time may end in `Z`.
- **agy's size cap is checked before the text check**, so a packet agy
  cannot take whole moves to the next client whatever its bytes.
- **A refused session's model is reported** in the payload.

## Changes from the delta pass

`evidence/slice-8e/delta.json` (Codex, 9 findings, none P0 or P1) on
`8ecd8056` and the third live run; dispositions are in
`evidence/slice-8e/validation.md`. This was the last external review; each
change has a case that failed on `8ecd8056` or, for a test gap, a mutation
the new case kills:

- **A boundary stop records `concern_evidence` without an excerpt**: text
  after the tool request may quote what the tool read.
- **A refused session's model is the first one refused, and reported only as
  a plain model id.**
- **The canary's stream must be its answer alone.**
- **The trailer's values have their exact forms**: an ISO 8601 local time;
  a model name of at most six words, none ending in a period.
- **Tests** pin the count-before-decode bound, the tool-declaration limit and
  the size cap on a prompt that only its framing puts over it.

## Acceptance and test register

RED = fails on `363f3130`. `test_acp_packet.py` drives the adapter and the
controller's attempt with a fake `agy` (a Python ACP server that answers
`initialize`, `session/new` and `session/prompt`, reads the project agent file
from its `cwd`, records its argv, working directory and the prompts it read,
writes a SQLite session record under `$HOME/.gemini/antigravity-cli/
conversations/`, and acts by a behavior name); `--write-fake DIR` writes it for
the controller suites. On the baseline the adapter has no packet input and the
controller drops both clients, so every new case fails.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input agy runs `acp --sandbox --agent ccl-packet-review` from a new workspace that holds only the agent file, never the checkout or a copy; the resolved binary; the whole prompt (profile and packet between `GEMINI_` sentinels after the untrusted-data line, plus the answer schema) arrives in one `session/prompt`; no `session/set_mode` | `test_acp_packet.py` | differs: no packet input |
| A2 | the agent file has no tools and excludes the defaults; its nonce is fresh per attempt and appears nowhere but the agent file and the canary check | `test_acp_packet.py` | differs |
| A3 | a canary answered without the nonce, with a tool request, with another stop reason, or with a failing record never sends the packet: `acp_tool_capability_unverified`, `capability_missing`, cascade; auth required before the prompt is `provider_unavailable`, cascade | `test_acp_packet.py` | differs |
| A4 | a tool request (read, shell, `manage_task`, a permission request, an agent-to-client request) in the packet turn → `tool_boundary_violation`, not cascade, `attempted_tool` from the known set | `test_acp_packet.py` | differs |
| A5 | a record with another step type, a second user step, a linked or oversized file, an unreadable database, a bad session id → `transport_unverifiable`, not cascade | `test_acp_packet.py` | differs |
| A6 | through the controller with `CODE_REVIEW_CLIENT_ORDER=gemini,codex`: a boundary violation stops the lane and Codex never runs | `test_review_client_order.sh` | differs: gemini is dropped and Codex runs |
| A7 | a model request holding only the prompt's first 191,582 bytes and the truncation notice, a request differing by one byte or by surrounding whitespace, no record, a stop other than `end_turn` → never a pass; each `transport_unverifiable`, not cascade; each case opens with a control run that passes | `test_acp_packet.py` | differs |
| A8 | a malformed or off-schema answer is `invalid_model_output`; with a finding in it, or said before a failure, the lane stops; one fenced JSON answer is read; a repeated key stops the lane; only a short clean no-findings assertion may retry | `test_acp_packet.py`, `test_review_client_order.sh` | differs |
| A9 | a schema-valid answer without the per-concern conclusions is a coverage failure in the controller | `test_review_client_order.sh` | differs |
| A10 | timeout before the prompt (cascade), after it with an audited record (cascade) and with no record (not cascade); a JSON-RPC error on the prompt (not cascade); the agent killed by a signal | `test_acp_packet.py` | differs |
| A11 | the family comes from the session model: implementer `claude` with `claude-opus-5-5-high` is refused before the prompt; an unknown model is refused; `gemini-4-neon-high` is credited `gemini` with that model and provider `antigravity`; a packet session on another model than the canary's is `binding_mismatch`, not cascade | `test_acp_packet.py` | differs |
| A12 | owner skills: an owner the profile names but the verifier refuses is `binding_mismatch` before any turn; with owners the review runs without them and reports `unavailable`; without owners `not_requested` | `test_acp_packet.py` | differs |
| A13 | a hanging agy under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result | `test_acp_packet.py` | differs |
| A14 | SIGTERM to the controller during the turn kills agy's process group, removes the workspace and emits `operator_interrupt`; two attempts at once use distinct workspaces and nonces | `test_acp_packet.py` | differs |
| A15 | the unset order is `claude, codex, gemini, grok, kimi, opencode` in the packet gate; `CODE_REVIEW_CLIENT_ORDER=gemini` alone runs Gemini; `gemini,grok` alone is no longer refused | `test_review_client_order.sh`, `test_review_client_compat.py` | differs: both are dropped |
| A16 | a passing attempt has the packet payload fields and the controller result keeps its shape | `test_acp_packet.py`, `test_review_client_order.sh` | differs |
| A17 | a prompt over 190,000 bytes is `gemini_packet_too_large`, cascade, with no agy process started; over 245,000 is `packet_too_large`, `invalid_input`; a 180,000-byte prompt with CRLF, CJK and U+2028 lines passes byte for byte; a prompt that is not UTF-8 or holds NUL is `invalid_input` | `test_acp_packet.py` | differs |
| A18 | slices 7–8d promises still hold; the daily ACP run (scratch copy, default agent, `plan` mode, diff-read coverage) is unchanged | `test_codex_packet.py`, `test_claude_packet.py`, `test_opencode_packet.py`, `test_kimi_packet.py`, `test_dsh_packet.py`, `test_review_diff.sh` | same (`pass-existing`) |
| A19 | `CODE_REVIEW_CLIENT_ORDER=gemini` with agy missing, same-family or failing its canary is inconclusive and no other client runs | `test_review_client_order.sh` | differs: refused as naming no client |
| A20 | Grok: with a working fake `grok` on `PATH`, a Grok packet attempt is `grok_packet_unverified`, cascade, and the fake saw no launch; without one, `grok_client_not_found` | `test_acp_packet.py`, `test_review_client_order.sh` | differs |
| A21 | the record field by field: a system prompt other than the agent's (in the packet process), a declared tool other than `manage_task`, a third message, two generations, extra context after the user text, a generation model of another family → never a pass (`transport_unverifiable` or `binding_mismatch`, not cascade) | `test_acp_packet.py` | differs |
| A22 | a tool request at `session/new` of the packet process, and a model switch after the prompt with a finding said, both stop the lane | `test_acp_packet.py` | differs |
| A23 | a timeout after the prompt with a response step written, and streamed text past the kept part, never fall back; `end_turn` then exit 1 is `gemini_run_failed`; implementer `anthropic` refuses a Claude session | `test_acp_packet.py` | differs |

Each named property gets a killing mutation, run in a disposable copy and
recorded in `evidence/slice-8e/validation.md`: the canary skipped, the nonce
check dropped, `tools: []` removed from the agent file, the workspace made the
checkout, the record's prompt check dropped or made a `strip()` comparison,
other step types accepted, a tool request accepted, a boundary stop
cascading, the family judged by the client name, the canary-model match
dropped, the size cap removed, Grok allowed to launch.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_client_order.sh` | lists naming `gemini` or `grok` run them instead of dropping or refusing | they are packet clients |
| `test_review_client_compat.py` | the narrowed default equals `CLIENT_ORDER` | every default client is a packet client |
| `test_review_gate.sh` | its copy of the controller part's name list gains the ACP judge's names; a fake `agy` and `grok` on `PATH` with a private `HOME`; the 17 default-order cases that reach Kimi or OpenCode now pass Gemini (refused at session start) and Grok (refused before launch) first, so their sequences gain `gemini` and their attempt indexes after Codex move by two | the controller refuses a part that binds names it does not list; the default order gained two clients |
| `test_dsh_packet.py` | `gemini,grok` alone is an order, still without dsh | they are packet clients |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_acp_packet.py`, `python3 skills/code-review/scripts/test_kimi_packet.py`, `python3 skills/code-review/scripts/test_dsh_packet.py`, `python3 skills/code-review/scripts/test_opencode_packet.py`, `python3 skills/code-review/scripts/test_codex_packet.py`, `python3 skills/code-review/scripts/test_claude_packet.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh` | adapter and controller with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, the abort-leak lanes, `check_review_evidence_present.py` after fetching `origin/main` | envelope, register gates |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=gemini` on this slice's candidate, real agy; Grok: blocked, no signed-in CLI | the CLI's real record and agent loading |
| manual/exploratory | not applicable | — | no rendered surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.
Deferred: Grok's live packet run. Slice 8f ([slice-8f.md](slice-8f.md))
probed grok and keeps the refusal for a reason sign-in does not fix: grok
attaches files a prompt names with `@<path>`.

Stop conditions: a promise that can only be kept by giving the packet
reviewer a tool or the checkout; agy ignoring the project agent with no way to
detect it; an envelope change; a test that passes only by weakening a refusal;
a real agy turn whose record cannot show what the model received.
