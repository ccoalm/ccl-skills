# Slice 8c: Kimi packet input through its adapter

Last PR of row 8 in the slices table of [plan.md](plan.md): the packet
controller (`review_gate.py`) drives Kimi through its adapter in
`review_diff_clients.py` with packet input. `kimi_review.sh` is deleted, and
with it the code that only it used. Slices 7 ([slice-7.md](slice-7.md), Codex),
8a ([slice-8a.md](slice-8a.md), Claude) and 8b ([slice-8b.md](slice-8b.md),
OpenCode) moved the other three clients; after this slice the controller runs
no wrapper.

Baseline: `580245a8` (`main` after slice 8b, PR #275).

## What the baseline does

Read on `580245a8`:

- The controller runs Kimi as `kimi_review.sh --implementer-family
  --diff-file --review-profile-file --mode --timeout [--challenge-classes]
  [--skill-registry-root --review-skill ...] [--host-remediation-attempted]`
  (`review_gate_clients.py` `wrapper_command`) and decodes its stdout. Kimi is
  the only client left on that path (`PACKET_CLIENTS` is Codex, Claude,
  OpenCode).
- `kimi_review.sh` (1,229 lines, 55 KB) runs Kimi Code's print mode, `kimi
  --prompt <text> --output-format stream-json`. Print mode takes its prompt
  only from that argument: Kimi Code 2.7.2 has no stdin or prompt-file input
  (`runV2Print` reads `opts.prompt` alone). A Linux process argument holds at
  most 131,072 bytes. So the wrapper:
  - sends a prompt of at most 16,000 bytes inline, under a 120-second cap,
    with a `[tools] enabled = ["*"]` allowlist (`*` matches no built-in tool);
  - sends anything larger through `kimi_packet_mcp.py`, a pathless MCP server
    whose one tool `read_packet` returns hash-bound chunks of the packet, with
    an agent file and an allowlist naming only that tool. `parse_cli_review.py`
    then checks that the chunk reads covered the packet byte for byte (C12,
    "Kimi delivery is checked byte for byte").
- Before the packet it validates the generated config with `kimi doctor
  config` (retrying once without the `[watch]` table), runs a capability canary
  turn that asks for `Read`, `Glob` and `Grep` and refuses any tool call, and
  checks that the config it launches with names the same family as the source
  config.
- It links `credentials/` and `oauth/` back to the user's home, copies the
  rest of the home except a deny list, and after the run checks the links,
  directory identities and file modes (binding swaps and loosened modes are
  terminal).
- It judges the answer with `parse_cli_review.py`: a receipt line copied from
  the end of the packet, then line-based findings (`P0|P1|P2 file:line ...`,
  `CHECK` lines, `NO_BLOCKING_FINDINGS`).
- It classifies a failed run from stderr: timeouts through
  `classify_timeout_exit.sh`, `EMFILE`, quota, auth, an OAuth refresh lock that
  cannot be written (`auth_path_unavailable`, `next_action: host_retry`, then
  `auth_unavailable_after_host_retry` after `--host-remediation-attempted`), an
  unsupported agent file, exit 75, and otherwise `kimi_run_failed`
  (`unknown_client_failure`, not cascade).
- The Kimi adapter in `review_diff_clients.py` serves daily review only: a
  private home holding the config subset (`KIMI_KEYS`, `KIMI_TABLES`) and links
  to `credentials`, `oauth`, `device_id` and `region`, with `[tools] enabled =
  ["Read", "Grep", "Glob"]`; `kimi -p <prompt>` with the whole prompt as one
  argument.
- Helpers only the wrapper uses: `kimi_packet_mcp.py`, `parse_cli_review.py`,
  `normalize_review_timeout.sh`, `classify_timeout_exit.sh`; suites
  `test_kimi_packet_mcp.py` and `test_cli_review_wrappers.sh` (Kimi only since
  slice 7). Other references, checked by `git grep` outside `specs/`:
  - `concern_excerpt.py` names `parse_cli_review.py` in its docstring, and
    `test_concern_excerpt.sh` imports it for four payload-wiring checks;
  - `eval/` only asserts that its own Kimi calibration provider does not name
    `kimi_review.sh` or `parse_cli_review` (`eval/test_skill_effectiveness_trial.py`);
    it never runs either;
  - `packages/ccl-skills-npm` lists `normalize_review_timeout.sh` as a
    required runtime-closure file (`scripts/verify-packed.mjs`,
    `test/host-smoke.test.mjs`, `scripts/check-pack-suite.mjs`), because the
    wrapper sources it;
  - `Makefile`, `scripts/select-affected-tests.py` (and
    `scripts/test_select_affected_tests.py`), `scripts/check-repo-hygiene.py`
    (`IDENTITY_LOADERS` names the parser, `IDENTITY_JUDGES` the wrapper; its
    test `scripts/test_check_repo_hygiene.py` uses the wrapper path as a
    sample), `scripts/test_lane_isolation.py`, and source-register rows whose
    firing path is a deleted file.
  `parse_probe_result.py` has other users (Claude's adapter, `eval/`) and
  stays.

### Kimi Code 2.7.2, probed on this host

A probe (`acp_probe.py` (not committed)) built the adapter's private home
(config subset, the four links, a `[tools]` allowlist) and drove the real CLI
against the configured model (`kimi-code/k3.1-pro`):

| Probe | Observed |
| --- | --- |
| `kimi acp` (Agent Client Protocol over stdio), `initialize`, `session/new {cwd, mcpServers: []}` | protocol version 1; `session/new` answers the session id and `configOptions` whose `model` option's `currentValue` is the config's `default_model` alias |
| one `session/prompt` text block of 270,106 bytes (over the argument limit) | read in full: the last-line token was answered, 15 s; `stopReason: "end_turn"` |
| the session record `sessions/<workdir>/<sessionId>/agents/main/wire.jsonl` in the private home | one JSON object per line: `turn.prompt` whose `input` is one text part equal to the prompt (270,106 bytes); `profile.bind` with `modelAlias`; `llm.tools_snapshot` with the tools offered to the model; loop events `step.begin`, `content.part` (`think`, `text`), `step.end` with `finishReason`; `usage.record` with `model`; `turn.ended` `reason: "completed"`; `prompt.completed` `reason: "completed"` |
| allowlist `["ccl-packet-no-tool"]` (a name that is no tool), prompt asking to `Read` a file | `llm.tools_snapshot` `tools: []`; the model answered that it has no Read tool |
| no `[tools]` table, same prompt | `llm.tools_snapshot` lists 26 tools (`Bash`, `Read`, `Write`, ...); `Read` ran **without a permission request**: ACP `tool_call`/`tool_call_update` updates, and the record has a loop event `tool.call` (`name: "Read"`) and `tool.result`, then a second step |
| no credential links | `session/new` fails with JSON-RPC error `-32000` "Authentication required" (ACP's auth-required code) |
| `kimi doctor config` on a config with `enabled` misspelled `enabledd` | `OK`, exit 0: it does not check nested keys, so it proves nothing about the allowlist |

Read without a permission request means the ACP client's refusals are not a
boundary for Kimi: the allowlist is the boundary, and the record of the turn
is the proof.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 8 row, Current state (size limits), Layering (cutover conditions), Decision 2, 4, 5, Controls C1–C13, Reviewer identity; slices 7, 8a, 8b as precedents; this file |
| Scope | `review_diff_acp.py` (a packet turn: no boundary note, no follow-up turn, the JSON-RPC error code kept); `review_diff_clients.py` (Kimi packet turn, session-record audit, the private home takes its allowlist as a parameter); `review_gate_clients.py` (Kimi through `packet_attempt`, `kimi_judge`, the wrapper command removed); `review_gate.py` (the wrapper branch removed, comments); deleted: `kimi_review.sh`, `kimi_packet_mcp.py`, `parse_cli_review.py`, `normalize_review_timeout.sh`, `classify_timeout_exit.sh`, `test_kimi_packet_mcp.py`, `test_cli_review_wrappers.sh`; tests (`test_kimi_packet.py` new, `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_client_compat.py`, `test_review_gate_abort_leak.sh`, `test_review_gate_fixture_reuse.sh`, `test_concern_excerpt.sh`, `test_codex_packet.py`, `test_opencode_packet.py`, `test_review_diff_acp.py`, `Makefile` lists); `scripts/select-affected-tests.py`, `scripts/check-repo-hygiene.py`, `scripts/test_lane_isolation.py` and their tests; `packages/ccl-skills-npm` runtime-closure list; the register's firing-path waivers; `scripts/AGENTS.md`, `SKILL.md` and the references that name the wrapper |
| Out of scope | `concern_excerpt.py`'s cubic scan on long lines (a separate change; Kimi text is scanned within 8b's bounds). The daily Kimi path (still one argument; plan slice 4's limits row). `parse_probe_result.py` (eval, Claude). The result envelope, receipt and staged-chain semantics. Specs of earlier slices that name the wrapper (history). `eval/`'s own Kimi calibration provider |
| Implementation owner | `python-service-dev` (loaded) |
| Delegation | `local` (`multi-agent-delegation` loaded): the ACP packet turn, the record audit, the controller attempt and the fake CLI share one contract (the `Run` fields, the attempt payload, the fake's behavior names and record format), so the fan-out gate's independence item fails |
| Visible UI | no rendered surface; no command, flag or output changes for a caller of `review_gate.sh` |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk passes; review, challenge and a delta pass before push. `security-review` change arm: the reviewer's input boundary moves from a wrapper to the adapter; each restriction the wrapper verified is kept, replaced by a check of the turn itself, or listed under What the cutover does not carry with its reason; read-only first pass. `external-integration` (Kimi CLI): fake CLI in tests, one live packet review |
| Test-case first | register below, RED on `580245a8` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Drive Kimi from one adapter for both runners and retire the last packet wrapper, without losing a promise the wrapper made its callers |
| Scope | `code-review` scripts and references; the register firing-path gate; the npm package's runtime-closure list. Not an iterative-program source; the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction: `plan.md` records the duplicated client stacks and per-client size limits; Kimi's 16,000-byte inline limit and MCP chunking are one of them |
| Matching analysis | the wrapper's ideas that hold: a private home with a config subset, an allowlist that leaves the reviewer no tool, the whole packet proven delivered, a terminal stop for any tool use. What it duplicates is the launch, the parser, the failure classes and two delivery paths forced by the argument limit. ACP removes that limit, and Kimi's own session record shows what the turn received and offered |
| Failure mode | a weak cutover would credit a turn whose model had tools, a prompt cut or altered on the way, a turn that did not end in `end_turn`, a family read from the client name, or let a boundary stop fall through to the next client |
| Lifecycle impact | implementation verification (staged and high-risk reviews) when Kimi is in the client order; onboarding a Kimi Code release (the record audit moves) |
| Evidence plan | `plan.md`, slices 7, 8a, 8b and their `validation.md`; the baseline wrapper and its suites, which name its promises; the probe above |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-8c/`; one live Kimi packet review through the controller |

## Design

### Input layer

The controller builds Kimi's prompt with `packet_prompt(..., "kimi")` as for
the other clients: the instruction, the profile and the packet between
`KIMI_REVIEW_PROFILE_<random>` and `KIMI_REVIEW_DIFF_<random>` sentinels, the
shared reading rules and challenge checks. Kimi has no answer-schema flag, so
its prompt carries `PACKET_SCHEMA` with "Reply with one JSON object matching
this JSON schema and nothing else", as OpenCode's does. The cap is the shared
245,000 bytes. A prompt that is not UTF-8 text without NUL bytes is refused
before any process: ACP carries the prompt as a JSON string, and the record
check below compares text.

No owner skill is named in a Kimi prompt: loading one needs Kimi's `Skill`
tool, and a packet reviewer has no tool.

### Transport: ACP with packet input

Kimi's packet turn runs `kimi acp` through `review_diff_acp.run`, the ACP
transport Gemini and Grok already use, with a `packet` switch:

- the prompt is sent as is, with no boundary note appended, in one
  `session/prompt` text block, so it can be compared with the record byte for
  byte;
- there is no follow-up turn after a refused request: any tool call,
  permission request, or `fs`/`terminal` request is recorded and ends the
  attempt as a violation;
- a JSON-RPC error keeps its code, so `-32000` (auth required) is a typed
  failure, never a match on its message;
- after `end_turn` the agent's stdin is closed and it gets a short grace to
  exit before its process group is killed, so the record is complete.

The prompt never enters argv, so the argument limit does not apply to any
packet size, and one path replaces both the inline and the MCP delivery.

### Client layer: the Kimi adapter with packet input

`Kimi.run(...)` keeps its daily-review path. With a packet in the context it
runs `run_packet`, which reads nothing but the prompt:

- **Binary.** `kimi` on `PATH`, absolute entries only. Absent:
  `kimi_client_not_found`.
- **Snapshot.** Unchanged: `kimi_snapshot` reads the config once; the family
  is `kimi_config_family` of the model the `default_model` alias selects, and
  unknown when `KIMI_MODEL_NAME` is set.
- **Private home.** `private_kimi_home` with the allowlist as a parameter:
  `[tools] enabled = ["ccl-packet-no-tool"]`, a name no tool has, so no tool is
  offered (a literal name does not depend on how a release reads `*`). No
  hooks, MCP, skills or plugins: only the config subset and the four links.
  The working directory is a new empty directory. The environment is the
  daily path's, with every inherited `KIMI_*` variable removed before the
  adapter's own are set.
- **Session.** `session/new` with `mcpServers: []`; the client offers no `fs`
  or `terminal` capability. The session's model (`currentValue` of the
  `model` config option) must be the config's alias; otherwise the prompt is
  not sent (`kimi_session_model_mismatch`, `capability_missing`, cascade).
  With no alias in the config, the session's model must name the snapshot's
  family.
- **Record.** After the process ends, the adapter reads
  `sessions/*/<sessionId>/agents/main/wire.jsonl` in the private home (one
  match, a regular file of at most 16 MiB, UTF-8 without replacement), then
  removes the home.
- **Audit** (`kimi_packet_audit` on the ACP outcome and the record):
  - A tool call (ACP `tool_call` or `tool_call_update`, a `tool.call` loop
    event, a `content.part` other than `think` and `text`), a permission or
    `fs`/`terminal` request, a non-empty `llm.tools_snapshot`, or an agent
    directory other than `main` is a boundary violation naming the tool (at
    most 64 characters of `[A-Za-z0-9_.:-]`, else `unnamed tool`).
  - Every record line is a JSON object with a string `type`; otherwise
    `invalid_record`. Record types the audit does not use are tolerated (they
    carry no tool surface: tools reach the model only through
    `llm.tools_snapshot` and run only as `tool.call`); a loop event type other
    than `step.begin`, `content.part`, `step.end`, `tool.call` and
    `tool.result` is `invalid_record`.
  - Read: exactly one `turn.prompt`, whose `input` is exactly one text part
    equal to the prompt. Anything else is `read_diff` false.
  - Model: `profile.bind`'s `modelAlias` and every `usage.record` `model` must
    be the launched alias; otherwise `model_mismatch`.
  - Completed: ACP `stopReason` `end_turn`, the last `step.end`
    `finishReason` `end_turn`, a `turn.ended` with `reason: "completed"` and a
    `prompt.completed` with `reason: "completed"`. Otherwise `turn_incomplete`.
  - Answer: the `text` parts of the last step. `said` keeps the text of every
    step, so a finding said before a failure still counts as concern evidence.
  - `failure`: `auth` from JSON-RPC `-32000`; for a failed run with no typed
    error, from stderr as the wrapper did (quota, auth, `EMFILE`, the OAuth
    refresh lock). Never from text the model wrote.
- The private home, which holds the credential links and the record, is
  removed on every outcome, an interrupt included.

### Controller: Kimi through `packet_attempt`

`PACKET_CLIENTS` gains `kimi`; every supported client is now a packet client,
so `wrapper_command`, the wrapper-availability preflight and the wrapper
branch of the attempt loop are removed. `packet_attempt(script_dir, "kimi",
...)` follows the OpenCode order under one deadline: the verifier against the
frozen profile (`binding_mismatch` on failure); the binary (`kimi_client_not_found`,
`client_unavailable`, cascade); the snapshot (an unreadable config →
`kimi_config_unreadable`, `capability_missing`, cascade, the wrapper's words);
the family by `reviewer_identity`, unknown or the implementer's family
refused before any process; the prompt, its cap and the text check; the turn
under the controller's signal handlers; then `kimi_judge`, in order:

- a boundary violation → `tool_boundary_violation`, not cascade, with
  `attempted_tool`;
- `invalid_record` or an ACP protocol error → `transport_unverifiable`, not
  cascade;
- `model_mismatch` → `binding_mismatch`, not cascade;
- a typed failure: auth → `kimi_auth_unavailable`/`provider_unavailable`,
  cascade; quota → `kimi_quota`/`quota`, cascade; `EMFILE` →
  `kimi_host_resource_exhausted`/`client_unavailable`, cascade; the OAuth
  refresh lock → `kimi_auth_path_unavailable`/`auth_path_unavailable`, not
  cascade, `next_action: host_retry`, and after
  `--host-remediation-attempted` →
  `kimi_auth_path_unavailable_after_host_retry`/`auth_unavailable_after_host_retry`,
  cascade, `next_action: fallback` (the wrapper's codes; the controller's
  host-retry rule for Kimi is unchanged);
- timeout → `kimi_timeout`/`timeout`, cascade; controller interrupt →
  `kimi_review_terminated`/`operator_interrupt`; Kimi exited by a signal or
  129/130/137/143 → `kimi_process_interrupted`/`operator_interrupt`;
  `kimi_session_model_mismatch` and a protocol-version mismatch →
  `capability_missing`, cascade;
- an unclassified failed run → `kimi_run_failed`/`local_tool_failure`, not
  cascade;
- the prompt not received whole, a missing record, or no `end_turn` →
  `transport_unverifiable`, not cascade;
- the answer, with one surrounding Markdown code fence removed, through the
  shared contract check, with 8b's prose rule (only a short, clean
  no-findings assertion may retry or fall back; Kimi text is scanned within
  `opencode_scanned`'s bounds): `invalid_model_output`, stopping the lane when
  it carries concern evidence (C7);
- on success `native_skill_binding`: `unavailable` when the profile names
  owners, else `not_requested`.

Every cascade-eligible stop with concern evidence is not cascade-eligible. A
review gets one more turn after `local_tool_failure` or `invalid_model_output`
without concern evidence, as for Claude and OpenCode; a challenge gets one
turn. The payload has the packet fields with `reviewer: "kimi"`,
`reviewer_family` the packet word of the alias's family, `provider`
`kimi-cli` (the wrapper's word), `model` the launched alias. Nothing of a
failed run is kept: the record and the ACP stream quote the packet.

### Deleted

- `kimi_review.sh`, `kimi_packet_mcp.py`, `parse_cli_review.py`,
  `normalize_review_timeout.sh`, `classify_timeout_exit.sh`,
  `test_kimi_packet_mcp.py`, `test_cli_review_wrappers.sh`; their promises
  that still apply are rows below in `test_kimi_packet.py`.
- `wrapper_command` and the wrapper branch in the controller.
- The Kimi wrapper cases of `test_review_client_compat.py`, the
  wrapper-default and timeout-normalizer probes of `test_review_gate.sh`, and
  the parser-wiring checks of `test_concern_excerpt.sh` (replaced by a
  Kimi-judge wiring check).
- `IDENTITY_LOADERS` and `IDENTITY_JUDGES` in `check-repo-hygiene.py` drop the
  parser and the wrapper; its test takes another sample path.
- The npm package no longer requires `normalize_review_timeout.sh`; its
  required-helper case is removed (the updater case still covers the rule).
- Register rows whose firing path was a deleted file keep resolving through
  `EXEMPT` waivers bound to their digests, as slices 8a and 8b did.

### What the cutover does not carry

| Wrapper behavior | After | Why |
| --- | --- | --- |
| print mode, prompt as an argument: inline up to 16,000 bytes, MCP `read_packet` chunks above | ACP, the whole prompt in one `session/prompt` at every size | the argument limit forced two paths; ACP has none, and the record shows the turn received the prompt whole |
| receipt line copied from the packet's end, MCP chunk coverage | `turn.prompt` equal to the prompt byte for byte | a direct check of what the turn received (C12) |
| 120-second cap on inline runs | the attempt's timeout | the cap bounded a prompt visible in argv; no prompt byte is in argv now |
| capability canary turn before the packet | kept, as an ACP canary turn audited from its record (Changes from the plan review); the packet turn's own `llm.tools_snapshot` must also be empty | the canary stops a release that ignores the allowlist before candidate bytes are sent; the turn's own record proves what the reviewing turn was offered |
| `kimi doctor config` admission and its `[watch]` retry | none; `KIMI_CODE_WATCH=0` stays in the environment | the probe shows `doctor` accepts a misspelled allowlist key, so it proves nothing |
| family re-read from the launched config | the session's reported model checked before the prompt and the record's models after | the session reports the model it runs, which is stronger than re-reading the file |
| a copy of the whole home minus a deny list | the config subset and four links (the daily adapter's home) | the copy carried state the reviewer never needs |
| credential link, identity and mode checks after the run | only a credential directory created in the run is caught | link swaps and loosened modes defend against a hostile local environment, which the plan's threat model excludes; the daily adapter links the same way. A created directory is an ordinary CLI write the cleanup would lose |
| `KIMI_BIN` and `~/.kimi-code/bin/kimi` fallbacks | kept for packet input (Changes from the plan review) | a gate launched from a non-interactive shell may not have the home's `bin` on `PATH` |
| owner skills through `--skills-dir`, `native_skill_binding: established` | no tool; owners requested → `unavailable` | as for OpenCode: a packet reviewer has no tool, and the controller accepts `unavailable` as a valid review with weaker skill evidence |
| line-based answer | the shared JSON schema | one contract check for every packet client |
| an unsupported agent file | no agent file | the agent file belonged to MCP delivery |

### Size limits (plan.md, Current state)

| Plan line | After this slice |
| --- | --- |
| "prompt 245,000 (`codex_review.sh`, `kimi_review.sh`, `opencode_review.sh`)" | the controller's `PACKET_PROMPT_LIMIT` (245,000) for every client (A17) |
| "Kimi switches to bounded MCP delivery above 16,000" | no switch: one ACP prompt at every size, checked byte for byte (A1, A7, A17) |
| "Kimi and OpenCode receive the prompt as one process argument" | packet input: no prompt byte in argv for either (A1 here, 8b's A1). Daily review: unchanged, plan slice 4's limits row |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | an allowlist that offers no tool, no MCP, an empty working directory, the turn's tool snapshot proven empty, any tool use stops the lane | A1–A5 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop | A8, A9 |
| shared pieces stay until their last user moves | Kimi was the last user of `parse_cli_review.py`, `kimi_packet_mcp.py`, `normalize_review_timeout.sh` and `classify_timeout_exit.sh`; they go with it | A15 |
| a terminal failure stays terminal | boundary, unverifiable and binding stops are not cascade-eligible; through the controller no later client runs | A6, A7 |
| owner-aware reviews keep `native_skill_binding` | verifier on every attempt; `unavailable` reported when owners were asked for | A12 |
| consult gets a replacement entry point | not applicable: consult is Claude's and moved in slice 8a | — |

### Controls C1–C13 on the Kimi path

| # | Effect |
| --- | --- |
| C1 | unchanged: `CODE_REVIEW_CLIENT_ORDER` limits the clients; a listed Kimi that is unavailable never falls through to an unlisted client (A20) |
| C2 | kept and narrowed: the reviewer reads only the prompt |
| C3–C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result |
| C7 | kept (A8) |
| C9 | kept: the turn ends by the gate deadline (A13) |
| C12 | kept and moved: "Kimi delivery is checked byte for byte" is now the record's `turn.prompt` against the prompt, and an answer counts only from `end_turn` in both the ACP response and the record (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, the user's Kimi config (alias, models and
   providers tables), the linked credentials, `PATH`, inherited `KIMI_*`
   variables (`KIMI_MODEL_NAME` among them).
2. Blast radius: a reviewer with a tool reads files outside the packet (the
   probe shows `Read` runs without a permission request); a boundary or
   unverifiable stop that cascades lets a later client's pass stand; a family
   read from the client name credits a same-family review; a prompt cut short
   is reviewed as if whole.
3. Trust roots: the tools Kimi itself offered the model and the calls it ran,
   from its session record and the ACP stream, not the config the adapter
   wrote; the family from the config's alias and the session's and record's
   models; the implementer family declared by the caller, as before.
   Inherited `KIMI_*` variables are stripped, and `KIMI_MODEL_NAME` makes the
   family unknown before that.
4. Negative cases: a record with a non-empty `llm.tools_snapshot` or a
   `tool.call`, or an ACP `tool_call`, stops the lane and OpenCode never runs
   (A4, A6); implementer `claude` with an alias whose model id is
   `claude-opus-5`, or `KIMI_MODEL_NAME` set, is refused before any process
   (A11); a record whose `turn.prompt` is the prompt's first 16,000 bytes is
   never a pass (A7).

## Changes from the plan review

`evidence/slice-8c/plan-review.json` (Codex, 28 findings) was checked against
the wrapper, `parse_cli_review.py`, `review_diff_acp.py` and the adapter on
`580245a8` and against the probe records; the dispositions are in
`evidence/slice-8c/validation.md`. The design above is amended as follows;
where sentences disagree, this section governs the design above, and each
later "Changes from" section governs the ones before it:

- **A canary turn before the packet.** Before any candidate byte is sent, the
  adapter runs a separate `kimi acp` process in the same private home with
  one short prompt (`KIMI_CANARY`) and audits its record: at least one
  `llm.tools_snapshot`, every one an empty list, no `tool.call` or
  `tool.result`, and `end_turn`. Anything else is
  `kimi_tool_capability_unverified` (`capability_missing`, cascade, the
  wrapper's words): the packet was never sent. A release that ignores the
  allowlist is then caught before the candidate reaches a model with tools.
  The packet turn's own record is still audited the same way.
- **Tool evidence is required, not only tool use refused.** Every step of the
  packet turn must be followed by an `llm.tools_snapshot` whose `tools` is an
  empty list; a missing or non-list snapshot is `invalid_record`, and a
  `tool.result` anywhere is a violation.
- **The context message too.** Besides `turn.prompt`, the first user
  `context.append_message` (the history the request is built from) must hold
  exactly the prompt; a record type naming compaction or truncation is
  `invalid_record`. What Kimi does between that history and the provider
  request is not in the record; the cap (245,000 bytes, about 70,000 tokens)
  is far below the configured context, and the probe's 270,106-byte prompt
  was answered from its last line.
- **Order.** The turn's records end in its last `step.end` (`end_turn`), then
  `turn.ended` and `prompt.completed`; a loop event after `turn.ended` is
  `turn_incomplete`.
- **The answer is every step's text.** The answer is the `text` parts of all
  steps in order (a continuation after an output limit joins the cut step),
  and it must equal the text streamed over ACP; otherwise `invalid_record`. A
  finding in one step and a passing JSON in another therefore never parse as
  a pass.
- **The stream keeps what was said.** In packet mode the ACP transport
  returns every streamed message chunk on every outcome, timeout and failure
  included, and `said` joins it with the record's text, so a finding streamed
  before a failure holds the lane even when no record was written.
- **A timeout after the prompt is audited.** A turn that times out after
  `session/prompt` was sent reads the record: a tool in it is a violation; no
  record or an unreadable one is `transport_unverifiable` (not cascade, as
  8b's `timeout_unaudited`); a readable record with no tool is
  `kimi_timeout`, cascade.
- **Messages after `end_turn` are read.** After the response the transport
  keeps reading the agent's output until it exits within the grace; a tool
  update there is a violation and a damaged line `protocol_error`. The
  agent's own exit status is kept apart from the ACP result: exit 0 is
  required, a signal is `kimi_process_interrupted`, another code
  `kimi_run_failed`; an agent that does not exit within the grace is killed
  and a complete record still counts (`transport_tail_timeout: true`, as in
  8b).
- **Strict record reading.** Each record line is parsed with repeated keys
  refused. The session id must be a plain token (`[A-Za-z0-9_-]{1,128}`); the
  record is found by listing `sessions/*/` directories for that literal name
  and opened beneath the private home without following a link.
- **Stop reasons are typed.** `max_tokens`, `cancelled` or any stop other
  than `end_turn` is `turn_incomplete` (`transport_unverifiable`, no further
  turn), never a failed run.
- **Before the prompt, nothing is guessed from text.** An agent that exits
  or closes its output before answering `initialize` or `session/new` (a
  CLI without `acp`) is `kimi_acp_unsupported` (`capability_missing`,
  cascade). stderr is classified only for a failed `session/prompt`, so a
  startup message holding "429" cannot read as quota. The OAuth refresh-lock
  message decides before a typed `-32000`, so a lock failure still asks for
  the host retry.
- **The wrapper's failure codes stay.** An unclassified failed turn is
  `kimi_run_failed`/`unknown_client_failure`, not cascade, with no further
  turn; exit 75 is `kimi_retryable_failure`/`provider_unavailable`, cascade.
- **Credential directories created in the run.** A `credentials` or `oauth`
  entry in the private home that was not linked at setup is
  `kimi_credential_dir_created` (`binding_mismatch`, not cascade): Kimi wrote
  credential state that removing the home would discard. Modes are not
  checked (threat model).
- **The binary rule keeps the wrapper's layouts.** `KIMI_BIN` when it is an
  absolute executable file; else an absolute `kimi` on `PATH`; else
  `bin/kimi` in the source home or in `~/.kimi-code`.
- **Config shapes that raise.** A config whose tables have values of the
  wrong type (`provider = ["x"]`) is `kimi_config_unreadable`, never a
  traceback.
- **Teardown is inside the budget.** The packet turn's timeout leaves a
  teardown reserve (cancel grace, kill, reader joins) so the attempt ends by
  the gate deadline.
- **Register wording.** "Before any process" for A11 means no Kimi process
  (the verifier may run); A9 uses a non-empty, schema-valid proper subset of
  the required concerns; A18 is `pass-existing` coverage, not RED; the
  controller suites' `mismatch` behavior and the stub-only contract of
  `test_review_gate_fixture_reuse.sh` are retired rather than mapped onto the
  fake (an ACP answer has no mode).

## Changes from the implementation review

`evidence/slice-8c/review.json` (Codex, 25 findings) changed the transport,
the adapter and the audit as follows; dispositions are in
`evidence/slice-8c/validation.md`:

- The record's steps and tool snapshots must come after its `turn.prompt`; a
  snapshot must be the main agent's, inside a step and before that step's
  output; a step that never ends makes the record unreadable.
- A record is `parsed` only when every line reads, every snapshot is a list
  and the prompt is recorded once. A failed or timed-out turn falls back, or
  takes a typed failure class, only with a parsed tool-free record; otherwise
  it is `transport_unverifiable`.
- The packet transport records a tool update whatever session it names, or
  before `session/new` answers; refuses an ACP message with a repeated key;
  keeps reading after a `session/cancel`; keeps the first 1 MiB of streamed
  text and flags the rest, and an overflow is never a verdict.
- The canary's failures keep their class (the OAuth refresh lock asks for the
  host retry, `EMFILE` is `client_unavailable`), and the config the canary
  proved must be unchanged before the packet turn starts.
- A signal while a session starts is `operator_interrupt`, never a missing
  capability. A bare `429` in a message is not quota.
- A credential link replaced in the run, or a credential directory created,
  stops the lane on every path, the canary's and a timeout included.
- Without a configured alias, the canary and the packet session must report
  the same model. The attempt reports the model id the alias selects, so a
  postflight check never reads an alias as a model.
- A private home that cannot be built is removed; the daily ACP path records
  no tool calls (packet input only, bounded).
- The abort-leak probe is selected when the fake Kimi CLI changes.

## Changes from the challenge

`evidence/slice-8c/challenge.json` (Codex, 11 findings) and the live run's
P1 changed the audit and the transport as follows; dispositions are in
`evidence/slice-8c/validation.md`:

- Steps must follow the first user context message as well as `turn.prompt`;
  `step.end` and every content part must name the open step's id.
- A record counts as audited for a failed or timed-out turn only when it has
  no damaged or structural defect (an unknown loop event, compaction, a
  misplaced snapshot), records the prompt once, and every step with output
  has its empty tool snapshot.
- A tool asked for while the packet session starts, or credential state
  changed by then, decides before any refusal.
- An unreadable message after the canary's answer or after a cancel stops the
  attempt (the canary as `kimi_tool_capability_unverified`, the turn as
  `transport_unverifiable`).
- With concern evidence, the OAuth refresh lock stops the lane as
  `provider_unavailable` (not cascade) and asks for no host retry; streamed
  text past the kept 1 MiB counts as unclear prose.
- Removing the private home makes read-only directories writable (never
  following a link) and retries, so the record does not stay behind.

## Changes from the delta pass

`evidence/slice-8c/delta.json` (Codex, 12 findings), the last external
review; each change below has a test that failed before it:

- When the drain grace ends, the agent's process group is killed and its
  output is read to the end; what it already wrote is never left unread, and
  an agent that keeps writing cannot hold the run open. A pre-prompt JSON-RPC
  error is drained the same way, so a tool update sent with it is seen.
- The record's `turn.prompt` and user context message must be the main
  agent's; every loop event names the packet turn's id, as does `turn.ended`;
  a step and its parts need a non-empty id, and a part must fall inside its
  open step.
- Only the last step, still open and silent, may lack a tool snapshot in a
  record that counts as audited.
- A credential change still carries the record's text as concern evidence.
- Removing the private home never follows a link at its root, and opens an
  unreadable root before walking it.

## Acceptance and test register

RED = fails on `580245a8`. `test_kimi_packet.py` drives the adapter and the
controller's attempt with a fake `kimi` CLI (a script that answers
`--version` and `acp`, speaks ACP over stdio, records its argv, environment,
working directory and the prompt it received, writes the session record into
`$KIMI_CODE_HOME`, and answers by a behavior name); `--write-fake DIR` writes
it for the controller suites. On the baseline the adapter has no Kimi packet
input and the controller runs the wrapper, so every new case fails; the
behavior column says whether the wrapper already behaved as the case
requires.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input Kimi runs `kimi acp` from a new empty directory, never the checkout; the whole prompt (profile and packet between `KIMI_` sentinels after the untrusted-data line, plus the answer schema) is one `session/prompt` text block, with no note appended; argv carries no prompt byte; `session/new` has `mcpServers: []` and the client offers no `fs`/`terminal` | `test_kimi_packet.py` | differs: inline argv or MCP chunks |
| A2 | the private home holds only the config subset, the four links and `[tools] enabled = ["ccl-packet-no-tool"]`; no hooks, MCP, skills or plugins; inherited `KIMI_*` variables are not passed; `KIMI_CODE_WATCH=0` | `test_kimi_packet.py` | differs |
| A3 | before the prompt: a session model other than the alias, or a protocol version other than 1, refuses with `capability_missing`, cascade, and no prompt is sent; `session/new` failing with `-32000` is `kimi_auth_unavailable`, cascade, no prompt sent | `test_kimi_packet.py` | same in kind (canary, doctor) |
| A4 | an ACP `tool_call`, a permission request, an `fs` request, a record `tool.call`, a `content.part` of another type, a non-empty `llm.tools_snapshot`, or a second agent directory → `tool_boundary_violation`, not cascade, naming the tool | `test_kimi_packet.py` | same |
| A5 | a record line that is not a JSON object, an unknown loop event type, an ACP line that is not JSON, two records for the session → `transport_unverifiable`, not cascade | `test_kimi_packet.py` | differs in the word |
| A6 | through the controller with `CODE_REVIEW_CLIENT_ORDER=kimi,opencode`: a boundary violation stops the lane and OpenCode never runs | `test_review_client_order.sh` | same |
| A7 | no `end_turn` stop, a last `finishReason` other than `end_turn`, no `turn.ended`/`prompt.completed` `completed`, no record, a `turn.prompt` that is the prompt's first 16,000 bytes or differs by one byte, two `turn.prompt`, a `turn.prompt` with a second part → never a pass; each is `transport_unverifiable`, not cascade, and through the controller OpenCode never runs; each case opens with a control run that passes | `test_kimi_packet.py`, `test_review_client_order.sh` | same in part (receipt and chunk checks) |
| A8 | a malformed or off-schema answer is `invalid_model_output`; with a finding in it, or said in an earlier step before an error, the lane stops; one fenced JSON answer is read; a repeated key stops the lane; only a short clean no-findings assertion may retry; exit 2 recorded | `test_kimi_packet.py`, `test_review_gate.sh` | same |
| A9 | a schema-valid answer without the per-concern conclusions is a coverage failure in the controller (existing loop, fed by the fake CLI) | `test_review_gate.sh` | same |
| A10 | timeout (nothing kept), Kimi exiting by a signal, auth from `-32000` and from stderr, quota and `EMFILE` from stderr of a failed run, the OAuth refresh lock (`host_retry`, then `auth_unavailable_after_host_retry` with `--host-remediation-attempted`), model text quoting "429" or "unauthorized" choosing no class, an unclassified failure; each with its reason, code and cascade; through the controller quota moves to the next client | `test_kimi_packet.py`, `test_review_gate.sh` | same, but the words |
| A11 | the family comes from the launched model: implementer `claude` with an alias whose model is `claude-opus-5` is refused before any process; `KIMI_MODEL_NAME` set is unknown and refused before any process; an unknown model id is refused; a Kimi model is credited `moonshot` with model the alias; a record naming another model is `binding_mismatch`, not cascade | `test_kimi_packet.py` | same in part: the wrapper judged by the config, not the record |
| A12 | owner skills: an owner the profile names but the verifier refuses is `binding_mismatch` before the turn; with owners the review runs without them and reports `unavailable`; without owners `not_requested`; no skill-loading instruction outside the profile | `test_kimi_packet.py` | differs: the wrapper loaded them |
| A13 | a hanging Kimi under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result | `test_review_gate.sh`, `test_kimi_packet.py` | same |
| A14 | SIGTERM to the controller during the turn kills Kimi's process group, removes the private home and emits `operator_interrupt`; the abort-leak probe still finds no orphan; two turns at once use distinct homes | `test_kimi_packet.py`, `test_review_gate_abort_leak.sh` | same |
| A15 | the seven deleted files are gone; no script, reference, `Makefile` list or package list names them as runnable; the controller builds no wrapper command | `test_kimi_packet.py` source check, existing suites, `npm --prefix packages/ccl-skills-npm test` | differs |
| A16 | a passing Kimi attempt has the packet payload fields (`reviewer`, `reviewer_family`, `provider`, `model`, `concern_results`, `findings`, `native_skill_binding`) and the controller result keeps its shape | `test_review_gate.sh`, `test_kimi_packet.py` | differs in `model` |
| A17 | a prompt over 245,000 bytes is `packet_too_large`, `invalid_input`, not cascade; a 240,000-byte prompt with CRLF lines (over the 131,072-byte argument limit) reaches `session/prompt` byte for byte and passes; a prompt that is not UTF-8 or holds NUL is `invalid_input` | `test_kimi_packet.py` | differs: MCP chunks |
| A18 | a missing `review_diff_clients.py`, `review_diff_acp.py` or `concern_excerpt.py` is a `local_tool_failure` result for a Kimi-only order, paired with a control run that passes | `test_review_gate.sh` | same (`pass-existing`) |
| A19 | slices 7, 8a and 8b promises still hold; the daily Kimi argv is unchanged; Gemini and Grok still get the boundary note and the one follow-up turn | `test_codex_packet.py`, `test_claude_packet.py`, `test_opencode_packet.py`, `test_review_diff.sh`, `test_review_diff_acp.py` | same |
| A20 | `CODE_REVIEW_CLIENT_ORDER=kimi` with Kimi not installed, same-family, or `KIMI_MODEL_NAME` set is inconclusive and no other client runs | `test_review_client_order.sh` | same |

Each named property in the new tests gets a killing mutation, run in a
disposable copy and recorded in `evidence/slice-8c/validation.md`: the
allowlist naming `Read`, the boundary note appended, the prompt passed as an
argument, the `turn.prompt` check skipped, a stop other than `end_turn`
accepted, a non-empty tool snapshot accepted, a boundary stop cascading, the
family judged by the client name, a mismatched recorded model accepted.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_gate_abort_leak.sh`, `test_review_gate_fixture_reuse.sh` | the Kimi stub wrapper becomes the fake `kimi` CLI on the harness `PATH`, with a private `KIMI_CODE_HOME` holding a Kimi alias; behavior names and state files stay (the fake extracts packet and profile from the prompt) | the controller no longer runs a Kimi wrapper |
| `test_review_gate.sh` | cases that used wrapper-only words (`review_native_skill_stream_timeout`, timeout diagnostics, the wrapper's default timeout) use the adapter's words | those words came from the deleted wrapper |
| `test_review_client_compat.py`, `test_concern_excerpt.sh` | Kimi wrapper and parser cases removed; the excerpt wiring check moves to `kimi_judge` | the code they test is gone |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_kimi_packet.py`, `python3 skills/code-review/scripts/test_opencode_packet.py`, `python3 skills/code-review/scripts/test_codex_packet.py`, `python3 skills/code-review/scripts/test_claude_packet.py`, `python3 skills/code-review/scripts/test_review_diff_acp.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh`, `bash skills/code-review/scripts/test_concern_excerpt.sh` | adapter and controller with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, `bash skills/code-review/scripts/test_review_gate_abort_leak.sh`, `npm --prefix packages/ccl-skills-npm test`, `npm --prefix packages/ccl-skills-npm run test:pack`, `check_review_evidence_present.py` after fetching `origin/main` | envelope, register gates, package closure |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=kimi` on this slice's candidate, real Kimi Code 2.7.2 | the CLI's real ACP stream and session record |
| manual/exploratory | not applicable | — | no rendered surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.

Stop conditions: a promise that can only be kept by giving the packet
reviewer a tool or the checkout; an envelope change; a test that passes only
by weakening a refusal; a real Kimi turn whose record cannot show the prompt
it received.
