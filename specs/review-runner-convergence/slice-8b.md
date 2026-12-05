# Slice 8b: OpenCode packet input through its adapter

Second PR of row 8 in the slices table of [plan.md](plan.md): the packet
controller (`review_gate.py`) drives OpenCode through its adapter in
`review_diff_clients.py` with packet input, and `opencode_review.sh` is
deleted along with the code that only it used. Slice 8a
([slice-8a.md](slice-8a.md)) moved Claude. Slice 8a's plan first numbered
Kimi 8b and OpenCode 8c; OpenCode went first, so it is 8b, Kimi moves to 8c,
and `slice-8a.md` now carries those numbers.

Baseline: `5d1b2703` (`main` after slice 8a, PR #274).

## What the baseline does

Read on `5d1b2703`:

- The controller runs OpenCode as `opencode_review.sh --implementer-family
  --diff-file --review-profile-file --mode --timeout [--challenge-classes]
  [--skill-registry-root --review-skill ...]` (`review_gate_clients.py`
  `wrapper_command`) and decodes its stdout. OpenCode gets no preflight
  family check: the wrapper names the family it ran.
- `opencode_review.sh` (1,247 lines, 55 KB) probes `opencode --version` and
  refuses any major of 2 or later as `opencode_version_unsupported`
  (`client_unavailable`, cascade): it drives OpenCode 1's `run --dir`,
  `debug agent NAME` and top-level `export`, which OpenCode 2 removed. On a
  host with OpenCode 2 (this one runs 2.4.4) the packet lane never reaches
  OpenCode at all.
- On OpenCode 1 it: builds a private XDG data and state root with only
  `auth.json` linked in; writes a `ccl-review` agent that denies every tool
  except the named owner skills; proves that surface before inference from
  `opencode debug agent ccl-review` (every tool `false`, `skill` only with
  owners); sends the prompt as an attached file (`--file`); exports the
  session; and judges it with `parse_opencode_review.py`: the reviewer's
  family from the exported provider and model, a final step that finished
  with `stop`, the agent's tools, and a line-based answer
  (`P0|P1|P2 file:line ...` or `NO_BLOCKING_FINDINGS`). It retries a
  clean-prose first reply once, stops the lane on concern evidence in a
  malformed one (`concern_excerpt.py`, `egress_schema.py`), and keeps
  timeout artifacts only in a `--diagnostic-dir` the controller never
  passes.
- The OpenCode adapter in `review_diff_clients.py` serves daily review only,
  on OpenCode 2.4 or later within 2: a private XDG config, data, state and
  cache root holding the snapshot's model, its provider table and the
  approved API-key credential; a `ccl-review` agent allowed `read`, `grep`,
  `glob` and `list` over the checkout and the saved diff; `opencode run
  --standalone`, with the whole prompt as one process argument. A Linux
  process argument holds at most 131,072 bytes (`MAX_ARG_STRLEN`): a
  237,129-byte argument fails with `Argument list too long` (probe below).
- Helpers only the wrapper uses: `parse_opencode_review.py` and
  `egress_schema.py`, with their suites `test_parse_opencode_review.sh`,
  `test_opencode_review_retry.sh`, `test_opencode_review_concurrency.sh` and
  `test_egress_schema.sh`. `normalize_review_timeout.sh`,
  `classify_timeout_exit.sh`, `parse_cli_review.py`, `concern_excerpt.py`
  and `verify_native_skill_binding.py` have other users (Kimi, the
  controller) and stay. `eval/` drives OpenCode through its own provider and
  only asserts that it does not name `parse_opencode_review`.

### OpenCode 2.4.4, probed on this host

A probe (`oc_probe.py` (not committed)) built the adapter's private root with
an agent whose only permission is `*`/`*`/`deny` and ran it against the
configured model:

| Probe | Observed |
| --- | --- |
| `opencode debug agents --standalone` | the agent's effective permission list: OpenCode's defaults (an `allow` for `*`, `ask` for `.env` reads), then the configured `*`/`*`/`deny`, then two built-in `deny` rules. The last matching rule decides, so every action is denied |
| prompt as one 237,129-byte argument | `Argument list too long` before OpenCode starts |
| prompt on stdin, no message argument | read in full: the 237,129-byte prompt's last line was answered; the turn's input was 48,455 tokens, its system prompt about 430 (no tool schemas offered) |
| `opencode session export <id> --standalone` | the session as JSON: one `user` message whose `text` equals the stdin bytes exactly and whose `files` is empty; each `assistant` message with its `model` (`providerID`, `id`), `content` parts (`text`, `reasoning`) and `finish`; an `idle` message and `info.outcome` `succeeded` |
| `--format json` events | `step_start`, `text`, `step_finish` with `part.reason: "stop"`, each with the session id |
| an invalid API key | an `error` event `{"type":"provider.auth","status":401,...}`, exit 1, the export's assistant `finish: "error"` and `outcome: "failed"` |

The "OpenCode reads about 50 KB at a time" limit seen in daily review is the
`read` tool's page size. Packet input uses no tool, and the export proves
the session holds the whole prompt.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 8 row, Layering (cutover conditions), Decision 2, 4, 5, Controls C1–C13, Reviewer identity; [slice-7.md](slice-7.md) and [slice-8a.md](slice-8a.md) as the precedents; this file |
| Scope | `review_diff_clients.py` (OpenCode packet turn; the private root takes the agent's tools as a parameter); `review_gate_clients.py` (OpenCode through `packet_attempt`, `opencode_judge`); `review_gate.py` comments; deleted: `opencode_review.sh`, `parse_opencode_review.py`, `egress_schema.py` and their suites `test_parse_opencode_review.sh`, `test_opencode_review_retry.sh`, `test_opencode_review_concurrency.sh`, `test_egress_schema.sh`; tests (`test_opencode_packet.py` new, `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_client_compat.py`, `Makefile` lists); `scripts/select-affected-tests.py`, `scripts/check-repo-hygiene.py`, the register's firing-path waivers; `scripts/AGENTS.md` and the references that name the wrapper; `slice-8a.md` (the 8b/8c numbers only) |
| Out of scope | Kimi (8c): `kimi_review.sh`, `kimi_packet_mcp.py`, `parse_cli_review.py`, `normalize_review_timeout.sh`, `classify_timeout_exit.sh` stay. `parse_probe_result.py` (eval). The daily review path of the OpenCode adapter (still one argument; plan slice 4's limits row), the result envelope, receipt and staged-chain semantics. Specs of earlier slices that name the wrapper (history). Consult: it is Claude-only (`claude_consult.py`), so no OpenCode consult entry exists to move |
| Implementation owner | `python-service-dev` (loaded) |
| Delegation | `local` (`multi-agent-delegation` loaded): adapter turn, export audit, controller attempt and the fake CLI share one contract (`Run` fields, attempt payload, the fake's behavior names and session file), so the fan-out gate's independence item fails |
| Visible UI | no rendered surface; no command, flag or output changes for a caller of `review_gate.sh` |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk passes; review, challenge and a delta pass before push. `security-review` change arm: the reviewer's input boundary moves from a wrapper to the adapter; every restriction the wrapper verified is kept or replaced by a stronger check and tested (A2–A6); read-only first pass. `external-integration` (OpenCode CLI): fake CLI in tests, one live packet review |
| Test-case first | register below, RED on `5d1b2703` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Drive OpenCode from one adapter for both runners, so the packet lane can use the OpenCode that is installed, without losing a promise the wrapper made its callers |
| Scope | `code-review` scripts and references; the register firing-path gate. Out: other skills' routing text. Not an iterative-program source; the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction: `plan.md` records the duplicated client stacks; on this host the wrapper refuses the installed OpenCode, so the packet lane has no OpenCode reviewer |
| Matching analysis | the wrapper's isolation idea is sound (private runtime, deny-all agent proven before inference, exported session as the record of what ran); what it duplicates is the launch, the parser and the failure classes, and it is tied to OpenCode 1's commands. The adapter already builds the private OpenCode 2 root; packet input needs a deny-all agent, stdin delivery and an export audit |
| Failure mode | a weak cutover would let the packet turn keep a read tool, send the prompt where it can be cut (an argument or an attached file read 50 KB at a time), credit an answer without a positive `stop` finish, attribute the family by provider, or let a boundary stop fall through to the next client |
| Lifecycle impact | implementation verification (staged and high-risk reviews) on hosts with OpenCode 2; onboarding an OpenCode release (the version gate and the export audit move) |
| Evidence plan | `plan.md`, `slice-7.md`, `slice-8a.md`, `evidence/slice-8a/validation.md`; the baseline wrapper and its suites, which name its promises; the probe above |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-8b/`; one live OpenCode packet review through the controller |

## Design

### Input layer

The controller builds OpenCode's prompt with `packet_prompt(..., "opencode")`
as it does for Codex and Claude: the instruction, the profile and the packet
between `OPENCODE_REVIEW_PROFILE_<random>` and `OPENCODE_REVIEW_DIFF_<random>`
sentinels, the shared reading rules and challenge checks. OpenCode has no
answer-schema flag, so its prompt also carries `PACKET_SCHEMA` with the line
"Reply with one JSON object matching this schema and nothing else". The cap
is the shared 245,000 bytes. The prompt is refused before any process when
it is not UTF-8 text without NUL bytes, as for Claude: OpenCode reads stdin
as text, and the export check below compares text.

No owner skill is named in an OpenCode prompt. Loading one needs OpenCode's
`skill` tool, and a packet reviewer has no tool (What the cutover does not
carry).

### Client layer: the OpenCode adapter with packet input

`OpenCode.run(...)` keeps its daily-review path. With a packet in the context
it runs `run_packet`, which reads nothing but the prompt:

- **Binary.** `opencode` on `PATH`, absolute entries only. Absent:
  `opencode_not_installed`.
- **Snapshot.** Unchanged: `opencode --version` must be 2.4 or a later 2.x
  (else `Unavailable("client_version_unsupported")`), the model of the
  `ccl-review` agent or the top-level model, its provider table, and the
  provider's API-key credential (an OAuth entry is `Unavailable`).
- **Private root.** `private_opencode_root` with no tools: the agent's only
  permission is `*`/`*`/`deny`, and no directory is readable. The project is
  the empty Git repository it already makes; the environment is
  `opencode_environment()` with the private XDG roots and the
  `OPENCODE_DISABLE_*`/`OPENCODE_PURE` switches the daily path sets.
- **Before inference**, each bounded by `OPENCODE_CONFIG_TIMEOUT`, the
  attempt's timeout and the deadline:
  - `opencode debug config --standalone` lists only sources inside the
    private root (`opencode_sources_outside`); otherwise
    `opencode_config_outside_private_home`.
  - `opencode debug agents --standalone` shows the `ccl-review` agent with a
    permission list in which a `*`/`*`/`deny` rule is followed only by
    `deny` rules, so the last matching rule denies every action; otherwise
    `opencode_agent_not_deny_all`. Missing agent, unreadable output or a
    timeout are the same refusal. This replaces the wrapper's `debug agent`
    proof, which OpenCode 2 does not have.
  Both refusals are `capability_missing`, cascade: the prompt was never
  sent, and another client may verify its isolation.
- **Run.** `opencode run --standalone --agent ccl-review -m <model> --title
  ccl-code-review --format json`, no message argument, from the private
  project, the prompt on stdin through `PromptPipe` (slice 8a). No prompt
  byte is in argv, so the process argument limit does not apply. The turn's
  budget is the attempt's timeout less the time already spent and an export
  reserve (a tenth of the timeout, between 3 and 10 seconds), cut to the
  deadline.
- **Export.** With the session id from the stream, `opencode session export
  <id> --standalone` from the same project, bounded by the rest of the
  budget, before the private root is removed.
- **Audit** (`opencode_packet_turn` on the stream, `opencode_export_audit` on
  the export):
  - Every non-empty stream line is a JSON object of type `step_start`,
    `text`, `reasoning`, `step_finish` or `error`, all with one session id;
    otherwise `invalid_event_stream`. For a killed run only an unterminated
    last line that does not parse is excused.
  - A `tool_use` event, or an export content part other than `text` and
    `reasoning`, is a boundary violation naming the tool.
  - `failure` comes from `error` events only: status 401 or 403 or a type
    naming auth is `auth`; 402 or 429 or a type naming a rate limit or quota
    is `quota`; and from stderr for a failed run with no `error` event. Never
    from text the model wrote.
  - Completed: the stream's last event is a `step_finish` with reason
    `stop` and no `error` came after it, and the export is a JSON object
    whose last assistant message has `finish: "stop"` and whose
    `info.outcome`, when present, is `succeeded`. Otherwise no answer
    (`turn_incomplete`).
  - Read: the pipe was drained and the export holds exactly one `user`
    message, its `text` equal to the prompt and its `files` empty. A prompt
    that reached the session cut short (the 50 KB page, a dropped tail) is
    `read_diff` false.
  - Model: every assistant message names `providerID/id`; one that differs
    from the launched model (without its `#variant`) is
    `model_mismatch`. The launched model is what the attempt reports.
  - Answer: the text parts of the last assistant message. `said` keeps the
    text of every step, so a finding said before a failure still counts as
    concern evidence.
- The private root, which holds the credential and the session database, is
  removed on every outcome, an interrupt included.

### Controller: OpenCode through `packet_attempt`

`PACKET_CLIENTS` gains `opencode`; the controller builds no
`opencode_review.sh` command. `packet_attempt(script_dir, "opencode", ...)`
follows the Codex order under one deadline: the verifier against the frozen
profile (`binding_mismatch` on failure); the snapshot (`Unavailable` →
`client_unavailable`, cascade; an unreadable config →
`opencode_home_preferences_unreadable`, `capability_missing`, cascade); the
family of the snapshot's model by `reviewer_identity.family`, which reads
the model part of `provider/model`, so `openai/claude-opus` is `claude` and
a custom provider is judged by its model id; unknown or the implementer's
family refused before any process; the prompt, its cap and the text check;
the turn under the controller's signal handlers; then `opencode_judge`, in
order:

- a boundary violation → `tool_boundary_violation`, not cascade, with
  `attempted_tool`;
- `invalid_event_stream` → `transport_unverifiable`, not cascade;
- `model_mismatch` → `binding_mismatch`, not cascade (the wrapper's word for
  a session whose model was not the requested one);
- timeout of the turn or the export → `opencode_timeout`/`timeout`,
  cascade; controller interrupt → `opencode_review_terminated`/
  `operator_interrupt`; OpenCode exited by a signal or 129/130/137/143 →
  `opencode_process_interrupted`/`operator_interrupt`;
  `opencode_not_installed` → `client_unavailable`, cascade; a pre-inference
  refusal → `capability_missing`, cascade;
- a failed turn: quota → `opencode_quota`/`quota`, cascade; auth →
  `opencode_auth_unavailable`/`provider_unavailable`, cascade (the wrapper's
  code); anything else → `opencode_run_failed`/`local_tool_failure`, not
  cascade;
- no session id, an export that failed or is not a JSON object →
  `transport_unverifiable`, not cascade (the wrapper's words);
- the prompt not read whole, or no positive `stop` finish →
  `transport_unverifiable`, not cascade;
- the answer, with one surrounding Markdown code fence removed, through the
  shared contract check: `invalid_model_output`, stopping the lane when it
  carries concern evidence (C7);
- on success `native_skill_binding`: `unavailable` when the profile names
  owners, else `not_requested`.

Every cascade-eligible stop with concern evidence is not cascade-eligible. A
review gets one more turn after `local_tool_failure` or
`invalid_model_output` without concern evidence, as for Claude (the wrapper
retried a clean-prose reply once); a challenge gets one turn. The payload has
the packet fields with `reviewer: "opencode"`, `reviewer_family` the packet
word of the launched model's family, `provider` the model's provider part,
`model` the launched model. Nothing of a failed run is kept, as for Claude:
the stream can quote the packet and the export holds it.

### Deleted

- `opencode_review.sh`, `parse_opencode_review.py`, `egress_schema.py` and
  their suites; their promises that still apply are rows below in
  `test_opencode_packet.py`.
- The OpenCode cases of `test_review_client_compat.py`; the wrapper-default
  and timeout-normalizer probes of `test_review_gate.sh` cover Kimi only.
- `IDENTITY_LOADERS` in `check-repo-hygiene.py` drops the parser.
- Register rows whose firing path was a deleted file keep resolving through
  `EXEMPT` waivers bound to their digests, as slice 8a did.

### What the cutover does not carry

| Wrapper behavior | After | Why |
| --- | --- | --- |
| OpenCode 1 commands, OpenCode 2 refused | OpenCode 2.4 or a later 2.x; another version is `client_unavailable` | the adapter's version gate; OpenCode 1 is not what the host runs |
| owner skills through the `skill` tool, `native_skill_binding: established` | no tool; owners requested → `unavailable` | a packet reviewer has no tool; the controller accepts `unavailable` as a valid review with weaker skill evidence. Loading owners through OpenCode 2 is a later change with its own live proof |
| prompt as an attached file | prompt on stdin, compared whole with the export | the attachment goes through the `read` tool's 50 KB page |
| line-based answer (`P0|...`, `NO_BLOCKING_FINDINGS`, `CHECK` lines) | the shared JSON schema | one contract check for every packet client |
| the format-repair retry only for a clean-prose reply | one more review turn for a malformed answer or errored turn with no concern evidence | the same rule as Claude; a reply with concern evidence is never retried |
| timeout artifacts in `--diagnostic-dir` | nothing kept | the controller never passed the directory, and the stream can quote the packet |
| `runtime_isolation`, `credential_binding` and `timeout_diagnostic` fields | gone | nothing reads them; the credential is a private copy, never a link |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | deny-all agent proven before inference, no readable directory, private config proven, any tool use stops the lane | A1–A6 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop | A8, A9 |
| shared pieces stay until their last user moves | Kimi's helpers stay; `egress_schema.py` goes with its last user | A15 |
| a terminal failure stays terminal | boundary, unverifiable and binding stops are not cascade-eligible; through the controller no later client runs | A6, A7 |
| owner-aware reviews keep `native_skill_binding` | verifier on every attempt; `unavailable` reported when owners were asked for | A12 |
| consult gets a replacement entry point | not applicable: consult is Claude's and moved in slice 8a | — |

### Controls C1–C13 on the OpenCode path

| # | Effect |
| --- | --- |
| C1 | unchanged: `CODE_REVIEW_CLIENT_ORDER` limits the clients; a listed OpenCode that is unavailable never falls through to an unlisted client (A20) |
| C2 | kept and narrowed: the reviewer reads only the prompt |
| C3–C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result |
| C7 | kept (A8) |
| C9 | kept: probes, turn and export end by the gate deadline (A13) |
| C12 | kept and strengthened: an answer counts only from a positive `stop` finish in the stream and the export, with the session's user message equal to the prompt (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, the user's OpenCode config (model,
   provider table), `auth.json`, `PATH`, inherited `OPENCODE_*` variables.
2. Blast radius: a reviewer with a tool reads files outside the packet; a
   boundary or unverifiable stop that cascades lets a later client's pass
   stand; a family read from the provider credits a same-family review; a
   prompt cut short is reviewed as if whole.
3. Trust roots: the permission list OpenCode itself resolves (`debug
   agents`), the stream and the exported session, not the config the adapter
   wrote; the family from the launched model's id and the exported model;
   the implementer family declared by the caller, as before. Inherited
   `OPENCODE_*` variables are stripped, as on the daily path.
4. Negative cases: a resolved permission list with an `allow` after the
   deny-all, a `tool_use` event, or a tool part in the export stops the lane
   and Kimi never runs (A4, A6); implementer `claude` with OpenCode on
   `openai/claude-opus-5` or `custom-gw/claude-sonnet-5` is refused before
   any process (A11); an export whose user text is the first 51,200 bytes of
   the prompt is never a pass (A7).

## Changes from the plan review

`evidence/slice-8b/plan-review.json` (Codex, 18 findings) was checked against
the wrapper, the parser and the adapter on `5d1b2703` and against the
installed 2.4.4 binary; the dispositions are in
`evidence/slice-8b/validation.md`. The design above is amended as follows,
and where a sentence above disagrees, this section governs:

- **A resolved `allow` is a breach.** `debug agents` that answers with the
  agent and a permission list allowing anything after the deny-all is
  `tool_boundary_violation`, not cascade, as the wrapper's agent proof was;
  only a probe that cannot answer (missing agent, unreadable output,
  timeout, a config source outside the private root) is
  `capability_missing`, cascade.
- **The export is bound to the stream.** `info.id` must equal the stream's
  session id; a missing or different id is `transport_unverifiable`.
- **Malformed prose stays terminal.** An OpenCode answer that fails the
  contract is retried, or may fall back, only when the whole reply is a
  clean no-findings assertion with no finding-like token (the wrapper's two
  patterns, ported); any other malformed reply carries `concern_evidence`
  and stops the lane.
- **OpenCode's own events.** `retry` (a provider retry it scheduled) is
  read as benign; `background_wait` names background jobs, which only tools
  start, and is a boundary violation.
- **A completed turn survives a tail timeout.** A run killed after its last
  `step_finish` with `stop` is still exported; with a complete export the
  verdict counts and the attempt records `transport_tail_timeout: true`.
- **Precedence.** A violation decides first; then an unreadable stream or a
  session/export mismatch; then a typed `error` event's class (auth, quota),
  even after a `stop`; then a timeout or interrupt; then completion and the
  whole-input check.
- **Nothing of a failed run is kept**, as for Claude: a stream can quote the
  packet. The payload carries a constant diagnostic.
- **Bounded names.** `attempted_tool` is a tool name of at most 64
  characters from `[A-Za-z0-9_.:-]`, else `unnamed tool`.
- **Setup is bounded and supervised.** The version probe, `git init` of the
  private project, both `debug` probes and the export run through
  `run_child` (process group, interrupt) and end by the attempt's timeout
  and the gate deadline; a probe killed by a signal or interrupted is
  `operator_interrupt`, not cascade.
- **Strict export reading.** The export's bytes must be UTF-8 (no
  replacement), and every nested shape is checked before use; a shape that
  does not fit is `transport_unverifiable`, never a traceback.
- **The reported model has no variant.** The attempt's `model` is
  `provider/model` without `#variant`, so the controller's family check reads
  the model that ran.
- **A present config file that cannot be read refuses.** `opencode_config`
  raises on an unreadable or malformed `opencode.json`, `opencode.jsonc` or
  `$OPENCODE_CONFIG` instead of keeping an earlier file's model; the packet
  attempt reports `opencode_home_preferences_unreadable`, cascade, and the
  daily runner skips OpenCode as `config_unreadable`.
- **Concurrency.** Two packet turns at once use distinct private roots and
  each exports its own session (the deleted concurrency suite's promise).
- **Housekeeping.** `scripts/test_lane_isolation.py` drops the entries of
  the deleted suites.
- **Tests sharpened.** Refusals before inference assert that `run` never
  starts and no prompt is sent (the verifier and `--version` may run); A12
  checks that no skill-loading instruction is added outside the profile; the
  earlier-finding case uses a quota after the finding, paired with a run
  without the finding that does fall back.

## Changes from the implementation review

`evidence/slice-8b/review.json` (Codex, 28 findings) changed the adapter and
the judge as follows; dispositions are in `evidence/slice-8b/validation.md`:

- The answer is parsed once more with repeated keys refused: a later
  `status` or `findings` cannot hide an earlier one, and such an answer
  stops the lane.
- Prose OpenCode said before a failure holds the lane unless it is a short,
  clean no-findings assertion; OpenCode text is scanned for concerns only up
  to 8,192 characters (the shared scan is quadratic on unbroken text), and
  longer text holds the lane on its own.
- The stream's last event must be a `step-finish` part with reason `stop`; a
  `retry` after it, or an unclassified `error` after it, leaves the turn
  incomplete (`transport_unverifiable`, not retried). A boundary breach is
  still found after a line that cannot be read. A session id must be a plain
  token.
- The export's answers must come after its one prompt and from the
  `ccl-review` agent; only `user`, `assistant` and `idle` messages and string
  text parts are accepted.
- The config listing must name at least one source, each a non-empty path in
  the private root.
- stderr classifies only a run that failed. OpenCode's typed usage limits
  (`provider.quota`, `provider.*-limit`) are quota with or without a status.
- The version probe runs the absolute `opencode` the turn runs; with none on
  `PATH` the attempt is `opencode_not_installed` (`client_unavailable`).
- A config whose `model` is set but is no `provider/model[#variant]`
  reference of at most 200 characters, or a `$OPENCODE_CONFIG` that is not a
  regular file, refuses.
- An export that runs out of time reports no transport exit code.

## Changes from the challenge

`evidence/slice-8b/challenge.json` (Codex, 9 findings) changed the adapter
and the judge as follows; dispositions are in `evidence/slice-8b/validation.md`:

- The stream's `step-finish` names its `messageID`, and the export's last
  answer must be that message, so a stale export cannot supply an earlier
  answer.
- A turn that times out before its stop is still exported, so a tool left
  running is found as a boundary violation instead of a fallback.
- A provider table that maps the catalog name to another upstream model `id`
  is judged by that upstream model.
- A provider the user disabled (`disabled_providers`, or left out of
  `enabled_providers`) is unavailable.
- Prose in an earlier step holds the lane even when the final reply is a
  clean assertion; streamed JSON with a repeated key is read as prose.
- OpenCode text is scanned for concerns only up to 64 lines of 200
  characters (the shared scan is cubic on a long line).
- The version probe is capped at 10 seconds whatever the attempt's budget.

## Changes from the delta pass

`evidence/slice-8b/delta.json` (Codex, 12 findings):

- The attempt reports the model that answers: the upstream model a provider
  alias maps to. Aliases are read from `modelID` (OpenCode 2) and `id`; when
  the catalog name and an upstream id name two known families, the family
  is unknown.
- A timed-out turn with a session whose export cannot be read is
  `transport_unverifiable`, not a fallback. A `step-finish` with an empty
  `messageID` is unverifiable.
- Provider policy entries match as patterns; a provider must match every
  enabled list and no disabled entry.
- A long line is cut for the concern scan at a space, from a bounded prefix
  of the text.

## Changes from the live runs

The real 2.4.4 CLI showed a shape the fake did not: when the model's
reasoning hits the output-token limit, the step finishes with `length`,
OpenCode adds a `synthetic` message ("Your last response hit the output token
limit…") and a new assistant message continues. The export audit accepts a
`synthetic` message only right after an answer that finished with `length`;
anywhere else it is unreadable. The turn is still credited only from the
last answer's `stop`.

A stop held only by unclear prose names it in `concern_excerpt` ("<n>
unclear prose line(s), text withheld") and never relays the prose.

## Acceptance and test register

RED = fails on `5d1b2703`. `test_opencode_packet.py` drives the adapter and
the controller's attempt with a fake `opencode` CLI (a script that answers
`--version`, `debug config`, `debug agents`, `run` and `session export`,
records its argv, environment, working directory and stdin, stores the
session it ran for the export, and answers by a behavior name); `--write-fake
DIR` writes it for the controller suites. On the baseline the adapter has no
OpenCode packet input and the controller runs the wrapper, so every new case
fails; the behavior column says whether the wrapper already behaved as the
case requires on OpenCode 1.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input OpenCode runs from the empty private project, never the checkout; stdin carries the profile and packet between `OPENCODE_` sentinels after the untrusted-data line, plus the answer schema; argv carries no message | `test_opencode_packet.py` | differs: an attached file; OpenCode 2 refused |
| A2 | the argv is `run --standalone --agent ccl-review -m <model> --title ccl-code-review --format json`; the private config's agent permits nothing (`*`/`*`/`deny` only) and names no readable directory; inherited `OPENCODE_*` variables are not passed | `test_opencode_packet.py` | differs |
| A3 | a resolved permission list with an `allow` after the deny-all, no `ccl-review` agent, unreadable `debug agents` output, a config source outside the private root, or a hanging probe refuse with `capability_missing`, cascade, and `run` never starts | `test_opencode_packet.py` | same in kind on OpenCode 1 |
| A4 | a `tool_use` event (any tool, any status) or an export content part of type `tool` → `tool_boundary_violation`, not cascade, naming the tool | `test_opencode_packet.py` | same |
| A5 | an unknown event type, a non-JSON line (even before a clean finish), two session ids → `transport_unverifiable`, not cascade | `test_opencode_packet.py` | differs in the word |
| A6 | through the controller with `CODE_REVIEW_CLIENT_ORDER=opencode,kimi`: a boundary violation stops the lane and Kimi never runs | `test_review_client_order.sh` | same |
| A7 | no `step_finish`, a last finish other than `stop`, an `error` after a `stop`, no session id, an export that fails, is not JSON, lacks `finish: "stop"` or says `outcome: failed`, an export whose user text is the prompt's first 51,200 bytes or differs by one byte, a user message with files, a prompt not drained from the pipe → never a pass; each is `transport_unverifiable`, not cascade, and through the controller Kimi never runs | `test_opencode_packet.py`, `test_review_client_order.sh` | same in part: the wrapper had no whole-input check |
| A8 | a malformed or off-schema answer is `invalid_model_output`; with a finding in it, or said in an earlier step before an error, the lane stops instead of trying the next client; one fenced JSON answer is read; exit 2 recorded | `test_opencode_packet.py`, `test_review_gate.sh` | same |
| A9 | a schema-valid answer without the per-concern conclusions is a coverage failure in the controller (existing loop, fed by the fake CLI) | `test_review_gate.sh` | same |
| A10 | timeout of the turn and of the export (nothing of either kept), OpenCode exiting by a signal, quota from an `error` event's status 429 or 402 and from stderr, auth from status 401 or type `provider.auth`, model text quoting "rate limit" or "401" choosing no class, an unclassified error; each with its reason, code and cascade; through the controller quota moves to the next client | `test_opencode_packet.py`, `test_review_gate.sh` | same, but the words |
| A11 | the family comes from the launched model: implementer `claude` with `openai/claude-opus-5` or `custom-gw/claude-sonnet-5` (agent or top-level model) is refused before any process; an unknown model id is refused; a `deepseek` model is credited `deepseek` with provider `deepseek`; an export naming another model is `binding_mismatch`, not cascade | `test_opencode_packet.py` | differs: the wrapper parser judged by provider before slice 3 and refuses OpenCode 2 now |
| A12 | owner skills: an owner the profile names but the verifier refuses is `binding_mismatch` before the turn; with owners the review runs without them and reports `unavailable`; without owners `not_requested`; no skill name in the prompt | `test_opencode_packet.py` | differs: the wrapper loaded them on OpenCode 1 |
| A13 | a hanging OpenCode under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result; the probes and the export are cut to the attempt's timeout and the deadline | `test_review_gate.sh`, `test_opencode_packet.py` | same |
| A14 | SIGTERM to the controller during the turn kills OpenCode's process group, removes the private root and emits `operator_interrupt`; the abort-leak probe still finds no orphan | `test_opencode_packet.py`, `test_review_gate_abort_leak.sh` | differs: the wrapper ran on |
| A15 | `opencode_review.sh`, `parse_opencode_review.py`, `egress_schema.py` and their suites are gone; no script or reference names them as runnable; the controller builds no OpenCode wrapper command; Kimi's wrapper and parser suites pass | `test_opencode_packet.py` source check, existing suites | differs |
| A16 | a passing OpenCode attempt has the packet payload fields (`reviewer`, `reviewer_family`, `provider`, `model`, `concern_results`, `findings`, `native_skill_binding`) and the controller result keeps its shape | `test_review_gate.sh`, `test_opencode_packet.py` | differs in `provider`/`model` |
| A17 | a prompt over 245,000 bytes is `packet_too_large`, `invalid_input`, not cascade; a 240,000-byte prompt with CRLF lines (over the 131,072-byte argument limit) reaches stdin byte for byte and passes; a prompt that is not UTF-8 or holds NUL is `invalid_input` | `test_opencode_packet.py` | differs: no stdin path |
| A18 | a missing `review_diff_clients.py` or `concern_excerpt.py` is a `local_tool_failure` result for an OpenCode-only order, paired with a control run that passes | `test_review_gate.sh` | differs |
| A19 | slice 7's Codex and slice 8a's Claude promises still hold through the shared helpers; the daily OpenCode path's argv and permissions are unchanged | `test_codex_packet.py`, `test_claude_packet.py`, `test_review_diff.sh` | same |
| A20 | `CODE_REVIEW_CLIENT_ORDER=opencode` with OpenCode not installed, of an unsupported version, or same-family, is inconclusive and no other client runs | `test_review_client_order.sh` | same |

Each named property in the new tests gets a killing mutation, run in a
disposable copy and recorded in `evidence/slice-8b/validation.md`: allowing
`read` in the packet agent, accepting an `allow` after the deny-all,
passing the prompt as an argument, skipping the export's user-text check,
accepting a finish other than `stop`, letting a boundary stop cascade,
judging the family by provider, accepting a mismatched exported model.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_gate.sh`, `test_review_client_order.sh` | the OpenCode stub wrapper becomes the fake `opencode` CLI on the harness `PATH`, with a private XDG config and data home holding a `deepseek` model and an API-key credential; behavior names and state files stay (the fake extracts packet and profile from its stdin) | the controller no longer runs an OpenCode wrapper |
| `test_review_gate.sh` | cases that used wrapper-only words (`review_native_skill_stream_timeout`, `oversize_inline`) for OpenCode use Kimi or the adapter's words | those words came from the deleted wrapper |
| `test_review_client_order.sh` | "OpenCode reviewer families accepted by its parser" reads the family from the fake's model | the parser is gone |
| `test_review_client_compat.py` | OpenCode wrapper cases removed | the code they test is gone |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_opencode_packet.py`, `python3 skills/code-review/scripts/test_codex_packet.py`, `python3 skills/code-review/scripts/test_claude_packet.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `bash skills/code-review/scripts/test_cli_review_wrappers.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh`, `bash skills/code-review/scripts/test_concern_excerpt.sh` | adapter and controller with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, `bash skills/code-review/scripts/test_review_gate_abort_leak.sh`, `check_review_evidence_present.py` after fetching `origin/main` | envelope, register gates |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=opencode` on this slice's candidate, real OpenCode 2.4.4 | the CLI's real flags, permission list, stream and export |
| manual/exploratory | not applicable | — | no rendered surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.

Stop conditions: a promise that can only be kept by giving the packet
reviewer a tool or the checkout; an envelope change; a test that passes only
by weakening a refusal.
