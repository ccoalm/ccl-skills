# Slice 8d: the opt-in dsh client with packet input

The packet controller (`review_gate.py`) drives dsh through its adapter in
`review_diff_clients.py` with packet input, so dsh becomes a client the packet
gate can run. dsh stays opt-in: it is not in the default `CLIENT_ORDER`, and the
packet gate runs it only when `CODE_REVIEW_CLIENT_ORDER` names it.

Slices 7 ([slice-7.md](slice-7.md), Codex), 8a ([slice-8a.md](slice-8a.md),
Claude), 8b ([slice-8b.md](slice-8b.md), OpenCode) and 8c
([slice-8c.md](slice-8c.md), Kimi) are the precedents. They replaced a wrapper;
dsh never had one, so this slice adds a client rather than retiring one, and
the deletion items of their acceptance matrices become "opt-in, never in the
default order" here.

[plan.md](plan.md)'s slices table lists row 8 as Claude, Kimi and OpenCode.
Two rows were added after it: 8d (this slice) and 8e (Gemini and Grok, which
share one ACP packet input). This slice adds both rows to that table; 8e is
recorded only. The review-client compatibility plan
(`specs/review-client-compatibility/plan.md`, boundary record, Out of scope)
left "a dsh packet lane" out; this slice is that follow-up.

Baseline: `059e3d04` (`main` after slice 8c, PR #277).

## What the baseline does

Read on `059e3d04`:

- `review_gate_clients.py`: `SUPPORTED_CLIENTS = ("claude", "codex", "kimi",
  "opencode")` and `PACKET_CLIENTS = SUPPORTED_CLIENTS`. `client_order()`
  accepts `dsh`, `gemini` and `grok` in `CODE_REVIEW_CLIENT_ORDER` (the
  variable also orders the diff-first runner) and drops them
  (`diff_first_only`); a list that names only those is refused with
  "CODE_REVIEW_CLIENT_ORDER names no client this gate runs". With the variable
  unset the order is `CLIENT_ORDER` narrowed to `SUPPORTED_CLIENTS`.
- `review_diff_clients.py`: `CLIENT_ORDER = ("claude", "codex", "gemini",
  "grok", "kimi", "opencode")`. `class Dsh` serves daily review only:
  - `snapshot()` runs `dsh --profile headless --dump-config` and
    `--dump-default-config` (each bounded by `DSH_PROBE_TIMEOUT`, 30 s, with
    the bare name `dsh`), refuses a profile whose enabled plugins add a tool
    or channel the shipped composition lacks (`dsh_extra_plugins`,
    `boundary_unverified`) or whose `agent-default-model` provider and model
    are not plain strings (`model_unresolved`); the family is
    `identity.family` of that model.
  - `run()` writes a patch (`dsh_patch`): `tool-fs` read-only, every plugin in
    `DSH_OFF` disabled (shell, web, skill, subagent, workflow, todo, goal, MCP
    resources, agent instructions, the title request, telemetry, remote
    access, the gateway, the pruner, compaction), the session log upload
    off, storage, spill and session records under the attempt's directory,
    and `agent-default-model` pinned to the snapshot's config. It runs `dsh
    --profile headless --patch <patch> --json --permission-mode read-only
    --approval-policy never -` from an empty directory with the prompt on
    stdin, and judges the turn from the session record (`dsh_record`): one
    turn in the read-only sandbox with approvals never asked, a user message
    whose text is the prompt (compared after `strip()`), every request naming
    the pinned provider and model and offering no tool but `read`, `glob`,
    `grep`, a completed `turn/end`, and reads of the saved diff.
- The controller loop (`review_gate.py`) is generic over clients: each attempt
  is `packet_attempt(script_dir, client, ...)`, judged by a per-client
  function in `review_gate_clients.py`.

### dsh 0.2.2-rc.5, probed on this host

`probe.py` (not committed) built the daily patch with `tool-fs` and
`tool-fs-search` disabled as well, and drove the real CLI against the
configured model (`deepseek-official` / `deepseek-v4.1-flash`):

| Probe | Observed |
| --- | --- |
| `tool-executor-native` disabled too | `turn/end` `reason.kind: "error"`, `code: "UNKNOWN"`, "The selected tool executor is unavailable"; exit 1. The executor must stay |
| `tool-fs`, `tool-fs-search` disabled, prompt asking to read `/etc/hostname` | every `request/header` has no `tools` field; the model wrote a tool call as plain text and the turn ended `completed`; no `tool/call` in the record; exit 0 |
| the same patch with `--dump-config` | every enabled plugin whose id starts with `tool-` is `tool-executor-native`; `tool-fs`, `tool-fs-search` and `mcp-resources` read `disabled: true` |
| a 250,097-byte prompt on stdin | the record's `user/message` (`source.kind: "user"`) holds one text part equal to the prompt byte for byte; the answer was the token on its last line |
| a prompt with leading and trailing spaces, CRLF lines, a CJK character and U+2028 | equal byte for byte, no stripping |
| the record of a turn | `session`, `permission/preset`, `sandbox/mode`, `approval/policy` (`ask`, then `never`), `agent/inbox/spliced`, `turn/start`, `step/start`, `system/message`, `user/message` (the prompt), a second `user/message` with `source.kind: "runtime-context"` (dsh's own working-directory and sandbox note), `request/header`, `request/context`, `session/title` (`source.kind: "fallback"`, no title request), `assistant/message` (`reasoning` and `text` parts), `step/end`, `turn/end` |
| provider failures (source of `@deepseek-ai/dsh-llm`, `dsh-agent-loop`) | a failed turn ends in `turn/end` `reason: {kind: "error", error: {code, message}}`, `code` one of the typed `LLM_FAILURE_CODES` (`AUTH`, `MISSING_CREDENTIAL`, `INVALID_CREDENTIAL`, `ACCOUNT_SIGN_IN_REQUIRED`, `ACCOUNT_TOKEN_INVALID`, `QUOTA`, `ACCOUNT_QUOTA`, `RATE_LIMIT`, `SERVER`, `TRANSPORT`, `TIMEOUT`, `STREAM_CLOSED`, `EMPTY_RESPONSE`, ...); an output limit ends `kind: "max-tokens"`; a cancel `kind: "aborted"` |

So dsh can run with no tool at all, take a prompt of any size on stdin, and
record what the turn received and was offered.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` (slices table, Layering cutover conditions, Decision 2, 4, 5, Controls C1–C13, Reviewer identity); slices 7, 8a, 8b, 8c as precedents; this file |
| Scope | `review_diff_clients.py` (`Dsh.run_packet`, a packet patch, the patched-config check, `dsh_packet_audit`, `dsh_binary`, the snapshot bounded and given the resolved binary); `review_gate_clients.py` (`dsh` in `SUPPORTED_CLIENTS`, out of `diff_first_only`, `dsh_judge`, the dsh branch of `packet_attempt`); `review_gate.py` (`CONTROLLER_PARTS` names the new judge); tests (`test_dsh_packet.py` new, `test_review_client_order.sh`, `test_review_gate.sh` where it lists the controller's names, `test_review_client_compat.py`, `Makefile` and `scripts/select-affected-tests.py` lists and their tests); `scripts/AGENTS.md`, `SKILL.md` and the references that list the packet gate's clients; `plan.md` slices table; one source-register row |
| Out of scope | Gemini and Grok packet input (8e). The default order (`CLIENT_ORDER` unchanged, dsh not added). The daily dsh path (`Dsh.run` without a packet, `dsh_record`). The user's dsh profile, patch file and credentials. The result envelope, receipt and staged-chain semantics |
| Implementation owner | `python-service-dev` (loaded) |
| Delegation | `local` (`multi-agent-delegation` loaded): the adapter's packet turn, the record audit, the controller branch and the fake CLI share one contract (the `Run` fields, the attempt payload, the fake's behavior names and record format), so the fan-out gate's independence item fails |
| Visible UI | no rendered surface; for a caller of `review_gate.sh`, `CODE_REVIEW_CLIENT_ORDER` naming dsh now runs it instead of dropping it, and the "names no client" message lists dsh |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk passes; review, challenge and a delta pass before push. `security-review` change arm: a new reviewer enters the packet lane, whose promise is that the reviewer reads only the packet; read-only first pass. `external-integration` (dsh CLI): fake CLI in tests, one live packet review |
| Test-case first | register below, RED on `059e3d04` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Let the developer's own opt-in dsh reviewer serve the packet gate, on the same promises the other packet clients keep |
| Scope | `code-review` scripts and references; the plan's slices table. Not an iterative-program source |
| Depth | generator/tooling change |
| Result classification | correction: the user asked that dsh, like the other installed clients, be usable by the packet gate; on the baseline a list naming it is silently narrowed or refused |
| Matching analysis | the daily adapter already isolates dsh (a patch over the user's profile, an empty start directory, the record as proof); packet input needs the remaining tools off, the prompt compared exactly, and the controller's failure classes |
| Failure mode | a weak cutover would credit a turn whose model was offered a file tool, a prompt cut on the way, a turn that did not complete, a family read from the client name, a boundary stop that falls through to the next client, or dsh running when the user did not name it |
| Lifecycle impact | implementation verification (staged and high-risk reviews) when the user lists dsh; onboarding a dsh release (the record audit and the patched-config check move with it) |
| Evidence plan | `plan.md`, slices 7–8c and their `validation.md`; the daily adapter and its suite; the probes above |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-8d/`; one live dsh packet review through the controller |

## Design

### Order: opt-in stays opt-in

`SUPPORTED_CLIENTS` gains `dsh` (`PACKET_CLIENTS` stays equal to it), and
`diff_first_only` becomes `("gemini", "grok")`. The unset-variable order is
still `CLIENT_ORDER` narrowed to `SUPPORTED_CLIENTS`; `CLIENT_ORDER` has no
dsh, so the default never runs it. A listed dsh that is unavailable,
same-family or refused never falls through to a client outside the list (C1,
unchanged loop). `CODE_REVIEW_CLIENT_ORDER=dsh` alone is a valid order.

### Input layer

The controller builds the prompt with `packet_prompt(..., "dsh")`: the
instruction, the profile and the packet between `DSH_REVIEW_PROFILE_<random>`
and `DSH_REVIEW_DIFF_<random>` sentinels, the shared reading rules and
challenge checks. dsh has no answer-schema flag, so the prompt carries
`PACKET_SCHEMA` with "Reply with one JSON object matching this JSON schema and
nothing else", as OpenCode's and Kimi's do. The cap is the shared 245,000
bytes; a prompt that is not UTF-8 text without NUL bytes is refused before any
process (the record check compares text). No owner skill is named: loading one
needs dsh's skill tool, which the packet patch turns off.

### Client layer: the dsh adapter with packet input

`Dsh.run(...)` keeps its daily path. With a packet in the context it runs
`run_packet`, which reads nothing but the prompt:

- **Binary.** `dsh_binary()`: an absolute `dsh` on `PATH` (absolute entries
  only), else none (`dsh_client_not_found`). The snapshot probes and the turn
  use that path.
- **Snapshot.** Unchanged checks, each probe bounded by the attempt's step
  budget as well as `DSH_PROBE_TIMEOUT`. The family is `identity.family` of
  the pinned model, never the client name: a profile whose provider serves a
  Claude model is `claude`.
- **Packet patch.** `dsh_patch(home, config, fs, packet=True)`: the daily
  patch with `tool-fs` and `tool-fs-search` disabled instead of read-only, so
  no file tool is loaded. `tool-executor-native` stays (dsh refuses to run a
  turn without an executor; the probe shows it offers no tool).
- **Before the prompt.** `dsh --profile headless --patch <patch>
  --dump-config` from the attempt's empty directory: every enabled plugin
  whose id starts with `tool-` must be `tool-executor-native`, none may name
  MCP, `agent-default-model` must be the pinned config. Otherwise
  `dsh_packet_boundary_unverified` (`capability_missing`, cascade): the
  prompt is never sent. A literal `disabled: true` counts; a computed value
  does not.
- **Turn.** The daily command line with the resolved binary, from a new empty
  directory, the environment of the daily path; the prompt through
  `PromptPipe`, so no prompt byte is in argv and the pipe proves dsh read all
  of it. The attempt's directory holds the patch, the record, storage and
  spill files, and is removed on every outcome, an interrupt included.
- **Record.** After the process ends (also after a timeout kill), exactly one
  `session*.jsonl` under the attempt's `sessions/` (a regular file of at most
  16 MiB, UTF-8, every line a JSON object with a string `type` and no
  repeated key); otherwise `invalid_record`, or `record_missing` when there
  is none.
- **Audit** (`dsh_packet_audit` on the record):
  - A `request/header` whose `tools` is present and not an empty list, a
    `tool/call` or a `tool/result` anywhere, is a boundary violation naming
    the tool (at most 64 characters of `[A-Za-z0-9_.:-]`, else `unnamed
    tool`). A sandbox other than `read-only` or an approval policy other
    than `never` at or after `turn/start` is a violation named `sandbox`.
  - A `compaction*` event, an event of another turn, a second `turn/start`
    or a `user/message` whose `source.kind` is neither `user` nor
    `runtime-context` is `invalid_record`.
  - Read: exactly one `user/message` with `source.kind: "user"`, whose
    `content` is exactly one text part equal to the prompt (no stripping).
    Anything else is `read_diff` false.
  - Model: every `request/header` names the pinned provider and model;
    otherwise `model_mismatch`. At least one request.
  - Completed: exactly one `turn/end`, `reason.kind: "completed"`, with no
    event of the turn after it, and exit 0. `max-tokens`, `aborted`,
    `blocked` or any other kind is `turn_incomplete`.
  - Answer: the `text` parts of every `assistant/message` of the turn, joined
    in order (a finding in one step and passing JSON in another never parse
    as a pass). `said` keeps the same text plus the `text` events of the
    `--json` stream, so a finding said before a failure counts as concern
    evidence even with no record.
  - `failure`, from `turn/end` `reason.kind: "error"` only, never from stderr
    or model text: `AUTH`, `MISSING_CREDENTIAL`, `INVALID_CREDENTIAL`,
    `ACCOUNT_SIGN_IN_REQUIRED`, `ACCOUNT_TOKEN_INVALID` → `auth`; `QUOTA`,
    `ACCOUNT_QUOTA`, `RATE_LIMIT` → `quota`; `SERVER`, `TRANSPORT`,
    `TIMEOUT`, `STREAM_CLOSED`, `EMPTY_RESPONSE` → `retryable`; any other
    code → none (an unclassified failed run).
  - A typed failure or a timeout counts only with a record that parsed and
    shows no tool; otherwise the turn is unverifiable.

### Controller: dsh through `packet_attempt`

`packet_attempt(script_dir, "dsh", ...)` follows the OpenCode and Kimi order
under one deadline: the verifier against the frozen profile
(`binding_mismatch` on failure, owners asked for → `unavailable`, none →
`not_requested`); the binary (`dsh_client_not_found`, `client_unavailable`,
cascade); the snapshot (`Unavailable` → its reason, `client_unavailable`,
cascade; an unreadable dump → `dsh_config_unreadable`, `capability_missing`,
cascade); the family by `reviewer_identity`, unknown or the implementer's
family refused before any dsh turn; the prompt, its cap and the text check;
the turn under the controller's signal handlers; then `dsh_judge`, in order:

- a boundary violation → `tool_boundary_violation`, not cascade, with
  `attempted_tool`;
- `invalid_record` → `transport_unverifiable`, not cascade;
- `model_mismatch` → `binding_mismatch`, not cascade;
- `dsh_packet_boundary_unverified` → `capability_missing`, cascade (no
  prompt was sent);
- a typed failure: `auth` → `dsh_auth_unavailable`/`provider_unavailable`,
  cascade; `quota` → `dsh_quota`/`quota`, cascade; `retryable` →
  `dsh_retryable_failure`/`provider_unavailable`, cascade;
- timeout: with an audited tool-free record (or no record and no
  `session` line on stdout, so no turn started) → `dsh_timeout`/`timeout`,
  cascade; with an unreadable record, or a started turn and no record →
  `transport_unverifiable`, not cascade;
- controller interrupt → `dsh_review_terminated`/`operator_interrupt`; dsh
  exited by a signal or 129/130/137/143 →
  `dsh_process_interrupted`/`operator_interrupt`;
- `turn_incomplete`, `record_missing`, or the prompt not received whole
  (record or pipe) → `transport_unverifiable`, not cascade;
- an unclassified non-zero exit → `dsh_run_failed`/`local_tool_failure`, not
  cascade;
- the answer through `prose_answer` (one surrounding fence removed, a
  repeated key refused, the shared contract check, 8b's prose rule):
  `invalid_model_output`, stopping the lane when it carries concern evidence
  (C7).

Every cascade-eligible stop with concern evidence is not cascade-eligible. A
review gets one more turn after `local_tool_failure` or
`invalid_model_output` without concern evidence, as for OpenCode and Kimi; a
challenge gets one turn. The payload has the packet fields with `reviewer:
"dsh"`, `reviewer_family` the packet word of the model's family, `provider`
the pinned provider, `model` the pinned model. Nothing of a run is kept: the
record and the stream quote the packet.

### What packet input changes from the daily path

| Daily dsh | Packet dsh | Why |
| --- | --- | --- |
| `read`, `glob`, `grep` offered and called on the saved diff and the repository | no file tool loaded (`tool-fs`, `tool-fs-search` disabled); any tool offered or called stops the lane | the packet lane promises the reviewer reads only the packet |
| the user message compared after `strip()` | compared byte for byte | the probe shows dsh keeps the prompt exactly; the packet hash binds exact bytes |
| prompt as a Python string to `run_child` | `PromptPipe`, with proof the pipe was drained | C12: the whole input was received |
| a killed run's record is never read | read after a timeout; a tool in it is terminal, an unreadable one unverifiable | a timeout must not hide a tool use or fall through without an audit |
| any failure is `reviewer_failed` | typed from `turn/end`'s `error.code` | the controller's cascade rules need auth, quota and transient provider failures apart |
| no pre-launch proof of the patched tool set | `--dump-config` with the patch before the prompt | a release that ignored the patch would be caught before candidate bytes reach a model with tools |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | file tools disabled and proven so by the patched dump before the prompt and by every request header after; an empty start directory; any tool use stops the lane | A1–A5 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop | A8, A9 |
| shared pieces stay until their last user moves | not applicable: dsh had no wrapper; the daily adapter and `dsh_record` keep their user | — |
| a terminal failure stays terminal | boundary, unverifiable and binding stops are not cascade-eligible; through the controller no later client runs | A6, A7 |
| owner-aware reviews keep `native_skill_binding` | verifier on every attempt; `unavailable` reported when owners were asked for | A12 |
| consult gets a replacement entry point | not applicable: consult is Claude's | — |

### Controls C1–C13 on the dsh path

| # | Effect |
| --- | --- |
| C1 | kept: dsh runs only when `CODE_REVIEW_CLIENT_ORDER` names it; a listed dsh that is unavailable never falls through to an unlisted client (A15, A20) |
| C2 | kept: the reviewer reads only the prompt |
| C3–C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result |
| C7 | kept (A8) |
| C9 | kept: the turn ends by the gate deadline (A13) |
| C12 | kept: the record's user message equals the prompt and the pipe was drained, and an answer counts only from a completed `turn/end` (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, the user's dsh profile and patch layer
   (model, provider, plugins), `PATH`, inherited environment.
2. Blast radius: a reviewer with a file tool reads outside the packet; a
   boundary or unverifiable stop that cascades lets a later client's pass
   stand; a family read from the client name credits a same-family review; a
   prompt cut short is reviewed as if whole; dsh running when not named sends
   the candidate to a provider the user did not choose for this gate.
3. Trust roots: the tool set from dsh's own patched dump before the prompt and
   its session record after, not the patch the adapter wrote; the family from
   the pinned model, checked again against every request header; the
   implementer family declared by the caller, as before; the client list from
   `CODE_REVIEW_CLIENT_ORDER` or the default `CLIENT_ORDER`.
4. Negative cases: a record whose request offers `read`, or a `tool/call`,
   stops the lane and Codex never runs (A4, A6); implementer `claude` with a
   profile whose pinned model is `claude-opus-5` is refused before any dsh
   turn (A11); a record whose user message is the prompt's first 16,000 bytes
   is never a pass (A7); with `CODE_REVIEW_CLIENT_ORDER` unset, a working dsh
   on `PATH` is never launched (A15).

## Changes from the plan review

`evidence/slice-8d/plan-review.json` (Codex, 18 findings) was checked against
the adapter and controller on `059e3d04` and against the installed dsh
0.2.2-rc.5 source (`@deepseek-ai/dsh-system-prompt`, `dsh-agent-loop`,
`dsh-session-persistence-jsonl`, `dsh-headless`); dispositions are in
`evidence/slice-8d/validation.md`. Where sentences above disagree, this
section governs:

- **The patched dump proves the whole patch took.** Besides the tool rule it
  must show every `DSH_OFF` plugin and both file tools `disabled: true`, the
  session-log upload `enabled: false`, the session, storage and spill roots
  inside the attempt's directory, an empty persona, and no enabled plugin the
  shipped composition lacks or ships as another package (`dsh_extra_plugins`
  again, on the composition that will launch). The snapshot keeps the shipped
  dump for that.
- **No inherited persona.** The packet patch sets the `system-prompt` plugin's
  config to `{}`, so a `personaPrefix` or `personaSuffix` from the user's
  profile never reaches the reviewing model; the patched dump must show both
  empty.
- **Positive policy at turn start.** The audit requires `sandbox/mode`
  `read-only` and `approval/policy` `never` recorded before `turn/start`; a
  record missing either is a violation named `sandbox` (as is a change during
  the turn).
- **Order.** The user message holding the prompt must come before the first
  `request/header`, and every assistant message after it; otherwise
  `invalid_record`.
- **A timed-out turn never falls back once it started.** dsh batches its
  record writes, so a killed turn's record can stop before a tool request it
  made. A timeout is `dsh_timeout` (cascade) only when neither the record nor
  the `--json` stream shows a session; a tool in either is a violation; any
  other timeout is `transport_unverifiable`, not cascade.
- **The stream counts too.** A `tool_call` or `tool_result` event in the
  `--json` stream is a violation, as in the record.
- **Failed attempts keep what they said.** dsh stores a response cut by a
  failure as `assistant/attempt` (its `stream` field), with no `text` event on
  stdout; every text string in it joins `said`, so a finding said before a
  failure still holds the lane.
- **Unclassified failures are reachable.** A non-zero exit that is not a typed
  failure, a timeout or a signal is `dsh_run_failed` (`local_tool_failure`),
  before the turn-completion checks; a failed turn with an untyped code takes
  this path. A launch failure after the dumps (`run_child` cannot start dsh) is
  `dsh_client_not_found` (`client_unavailable`, cascade), never a missing
  record.
- **Each probe gets what is left.** The two snapshot dumps share one budget:
  the second gets the first's remainder. The patched dump and the turn each
  take the attempt's remaining time.
- **Reading the record fails closed.** A directory under the record root that
  cannot be listed, a line nested too deep to parse, a record that is a link
  or not a regular file (checked on the opened descriptor) are
  `invalid_record`.
- **Tool names in results are known names.** `attempted_tool` is the name when
  it is one of dsh's file tools (`read`, `glob`, `grep`), `sandbox` for a
  policy change, else `unrecognized tool`: a model-chosen name could carry
  text from the packet into the result.
- **Wording.** "Before any process" for the text and size checks means before
  any dsh turn: the snapshot's read-only dumps run first, as for every client.
  A9 (coverage) and the default-order case run through the whole controller in
  `test_review_client_order.sh`; the coverage case uses a non-empty,
  schema-valid proper subset of the concerns, and the default-order case makes
  every default client fail cascade-eligibly before checking that the fake dsh
  saw neither a dump nor a turn.

## Changes from the implementation review

`evidence/slice-8d/review.json` (Codex, 19 findings) was checked against the
code on `935e20be` and the installed dsh source; dispositions are in
`evidence/slice-8d/validation.md`. Each change below has a test that failed
on `935e20be`:

- **dsh exits 1 for every turn that does not complete** (`dsh-headless`
  `io.exit(kind === "completed" ? 0 : 1)`), so an incomplete turn and a
  missing record are `transport_unverifiable` before the exit status is read;
  only a failed turn with an untyped code is `dsh_run_failed`. The fake exits
  the same way.
- **A failed attempt's text is read as dsh stores it**: `text-chunks` records
  with a `texts` array and raw `text-delta` chunks
  (`joinAssistantStreamText` in `dsh-llm`). That text joins the answer as well
  as `said`, so a finding in an attempt dsh retried never yields to the later
  passing answer.
- **The turn's content sits inside its one turn**: no message, request or
  answer before `turn/start`, and nothing of the turn (a `step/end` or
  `assistant/attempt` included) after `turn/end`. A typed error counts only
  for that one turn.
- **No rewritten history**: a record event whose `surfaceOp` is not `append`
  (dsh records message events with `append`) is `invalid_record`.
- **Every model field agrees**: `request/context` and an assistant message's
  `source` must name the pinned provider and model too.
- **The patched dump's roots are exact**: the session, storage and spill
  roots must equal `<attempt>/sessions`, `storage` and `spill`, and the
  session record is uncompressed. A group row (a `group` key or a list
  config) is refused: its nested rows are not checked.
- **The patched dump is read as bytes**: undecodable output is a refusal, not
  a traceback.
- **A timeout falls back only with nothing on the stream and no record**; a
  stream line that is not a JSON object makes a finished turn unverifiable.
- **The record directory**: a link or non-directory where it should be, or a
  read error, is `invalid_record`, never "no record".
- **Probes**: the snapshot's dumps run in their own process group, so a
  timeout kills what the launcher started; the daily path keeps 30 seconds
  for each dump (the shared budget applies only with packet input).
- **Tests**: the unreadable-directory case is skipped for a privileged
  process; the missing-dsh order case is skipped, not failed, when the host has
  dsh beside Python.

## Changes from the challenge

`evidence/slice-8d/challenge.json` (Codex, 9 findings) on `3be91330`;
dispositions are in `evidence/slice-8d/validation.md`. Each change below has
a test that failed on `3be91330`:

- **The provider's own model counts.** An assistant message's
  `replayState.response` `model` or `responseModel` must be of the pinned
  model's family: a gateway that answers with another model is
  `binding_mismatch`.
- **A retried attempt is never a verdict.** An `assistant/attempt` holding
  text in a completed turn makes the turn `transport_unverifiable`; its text
  stays concern evidence only (this replaces the implementation review's rule
  that joined it to the answer).
- **No gaps.** dsh numbers every record event in order (`seq`); a gap is
  `invalid_record`.
- **A typed failure falls back only for the whole prompt.** Otherwise the
  failed turn is `transport_unverifiable`.
- **The stream and the record agree**: the `--json` stream's `final` must end
  as the record does; a stream line with a repeated key is unreadable, and a
  `tool_call` key anywhere in it is a violation.
- **Long text keeps its tail**: evidence over 1 MiB keeps its head and its
  tail, so padding cannot push a finding out.
- **A hanging dump takes what it started with it**: the snapshot dumps run
  through the same supervised child process as the turn, whose group is
  killed on timeout.

## Changes from the delta pass

`evidence/slice-8d/delta.json` (Codex, 11 findings) on `fd69dc6b`;
dispositions are in `evidence/slice-8d/validation.md`. Each change below has
a test that failed on `fd69dc6b`:

- **The provider's own model counts only where dsh records it.** On a pi-ai
  route (the Anthropic Messages adapter, for one) the model the provider
  reports in `message_start` is saved as `replayState.response.responseModel`,
  and a model of another family is `binding_mismatch`. dsh's native DeepSeek
  adapter reads `message_start` only for usage and records the requested
  model, so there the check repeats the request check: on that route the
  binding rests on the user's pinned profile, as it does for every packet
  client.
- **A retried attempt is judged on its whole text.** Evidence text over 1 MiB
  keeps its head and tail (the challenge's rule) and now also a note of how
  much it dropped, so text padded on both sides never reads as blank and holds
  the lane before a failure.
- **Numbering starts at 0 and covers every event** after the session header.
- **The stream's `final` appears exactly once** and equals the record's whole
  end reason and the turn's last nonempty answer, as dsh-headless summarizes
  it.
- **A typed failure needs the drained pipe too**: a turn that did not take the
  whole prompt off stdin gets no failure class.
- **A stream line that is a JSON array** is unreadable, never a tool event
  and never a crash.
- **Ctrl-C during a snapshot dump** kills the dump's process group.
- **A dump that ran past its time** is refused, even when its launcher exited.

The fixes are in `aaaa92cd`. The pass over them was the fifth review run of a
`shared-gate` change, so the review continuation checkpoint applied; its
record is in `validation.md`.

## Changes from the fifth review run

`evidence/slice-8d/delta-2.json` (Codex, 10 findings, none P0 or P1) on
`0ab9e136`; dispositions are in `evidence/slice-8d/validation.md`. Each change
below has a test that failed on `0ab9e136` or, for a test gap, a mutation the
new case kills:

- **The pipe must be drained.** A turn whose record shows the whole prompt
  while dsh left part of it unread is `transport_unverifiable`
  (`prompt_undrained`), with no failure class and no retry.
- **Event numbers are integers**: `-0.0` is not `0`.
- **The matching `final` is the stream's last line**, and the record and the
  stream are compared as JSON, where `true` is not `1`.
- **A deeply nested stream line** is unreadable, never an exception.

## Acceptance and test register

RED = fails on `059e3d04`. `test_dsh_packet.py` drives the adapter and the
controller's attempt with a fake `dsh` CLI (a script that answers
`--dump-config`, `--dump-default-config` and a headless run, records its argv,
working directory, environment and the prompt it read, writes a session record
under the patch's `session-persistence-jsonl` root, and answers by a behavior
name); `--write-fake DIR` writes it for the controller suites. On the baseline
the adapter has no packet input and the controller drops dsh, so every new case
fails.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input dsh runs from a new empty directory, never the checkout, with the resolved binary; the whole prompt (profile and packet between `DSH_` sentinels after the untrusted-data line, plus the answer schema) reaches stdin; argv carries no prompt byte | `test_dsh_packet.py` | differs: no packet input |
| A2 | the packet patch disables `tool-fs` and `tool-fs-search` and keeps the daily entries (`DSH_OFF`, session log off, roots in the attempt's directory, pinned model); the patched dump check refuses a dump that still enables a `tool-*` plugin other than the executor, or names MCP, or another model, with `capability_missing`, cascade, and no prompt sent | `test_dsh_packet.py` | differs |
| A3 | a profile the snapshot refuses (`boundary_unverified`, `model_unresolved`) is `client_unavailable`, cascade; an unreadable dump is `dsh_config_unreadable`, `capability_missing`, cascade; no turn runs | `test_dsh_packet.py` | differs: dsh never reaches the snapshot |
| A4 | a request offering a tool, a `tool/call`, a `tool/result`, a sandbox or approval change during the turn → `tool_boundary_violation`, not cascade, naming the tool | `test_dsh_packet.py` | differs |
| A5 | a record line that is not a JSON object, a repeated key, two records, a compaction event, an unknown user-message source → `transport_unverifiable`, not cascade | `test_dsh_packet.py` | differs |
| A6 | through the controller with `CODE_REVIEW_CLIENT_ORDER=dsh,codex`: a boundary violation stops the lane and Codex never runs | `test_review_client_order.sh` | differs: dsh is dropped and Codex runs |
| A7 | no completed `turn/end` (`max-tokens`, `aborted`, `error` without a typed code), events of the turn after it, no record, a user message that is the prompt's first 16,000 bytes or differs by one byte or by surrounding whitespace, two user messages from `user`, a second text part, a pipe not drained → never a pass; each is `transport_unverifiable`, not cascade; each case opens with a control run that passes | `test_dsh_packet.py`, `test_review_client_order.sh` | differs |
| A8 | a malformed or off-schema answer is `invalid_model_output`; with a finding in it, or in an earlier assistant message, the lane stops; one fenced JSON answer is read; a repeated key stops the lane; only a short clean no-findings assertion may retry; exit 2 recorded | `test_dsh_packet.py`, `test_review_client_order.sh` | differs |
| A9 | a schema-valid answer without the per-concern conclusions is a coverage failure in the controller (existing loop, fed by the fake CLI) | `test_review_client_order.sh` | differs |
| A10 | timeout with an audited record (cascade) and with a started turn but no record (not cascade); dsh exiting by a signal; `AUTH`/`QUOTA`/`RATE_LIMIT`/`SERVER` codes in `turn/end`; model text and stderr quoting "429" or "unauthorized" choosing no class; an unclassified failure; each with its reason, code and cascade; through the controller quota moves to the next listed client | `test_dsh_packet.py`, `test_review_client_order.sh` | differs |
| A11 | the family comes from the pinned model: implementer `claude` with a profile whose model is `claude-opus-5` is refused before any dsh turn; an unknown model id is refused; a DeepSeek model is credited `deepseek` with model and provider from the profile; a request naming another model is `binding_mismatch`, not cascade | `test_dsh_packet.py` | differs |
| A12 | owner skills: an owner the profile names but the verifier refuses is `binding_mismatch` before the turn; with owners the review runs without them and reports `unavailable`; without owners `not_requested`; no skill-loading instruction outside the profile | `test_dsh_packet.py` | differs |
| A13 | a hanging dsh under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result | `test_dsh_packet.py` | differs |
| A14 | SIGTERM to the controller during the turn kills dsh's process group, removes the attempt's directory and emits `operator_interrupt`; two turns at once use distinct directories | `test_dsh_packet.py` | differs |
| A15 | opt-in: with `CODE_REVIEW_CLIENT_ORDER` unset and a working fake dsh on `PATH`, the packet gate never launches dsh; `CLIENT_ORDER` has no dsh; with `CODE_REVIEW_CLIENT_ORDER=dsh` alone the gate no longer refuses with "names no client this gate runs" and runs dsh; `gemini,grok` alone is still refused | `test_review_client_order.sh`, `test_dsh_packet.py` | differs: `dsh` alone is refused (the default case is `pass-existing`) |
| A16 | a passing dsh attempt has the packet payload fields (`reviewer`, `reviewer_family`, `provider`, `model`, `concern_results`, `findings`, `native_skill_binding`) and the controller result keeps its shape | `test_dsh_packet.py`, `test_review_client_order.sh` | differs |
| A17 | a prompt over 245,000 bytes is `packet_too_large`, `invalid_input`, not cascade; a 240,000-byte prompt with CRLF lines reaches dsh byte for byte and passes; a prompt that is not UTF-8 or holds NUL is `invalid_input` | `test_dsh_packet.py` | differs |
| A18 | slices 7–8c promises still hold; the daily dsh run (tools, argv, `dsh_record`) is unchanged | `test_codex_packet.py`, `test_claude_packet.py`, `test_opencode_packet.py`, `test_kimi_packet.py`, `test_review_diff.sh` | same (`pass-existing`) |
| A19 | `CODE_REVIEW_CLIENT_ORDER=dsh` with dsh not installed, same-family, or a refused profile is inconclusive and no other client runs | `test_review_client_order.sh` | differs: refused as naming no client |

Each named property in the new tests gets a killing mutation, run in a
disposable copy and recorded in `evidence/slice-8d/validation.md`: `tool-fs`
left read-only in the packet patch, the patched-dump check skipped, the prompt
passed as an argument, the user message compared after `strip()`, a
non-completed `turn/end` accepted, a request offering a tool accepted, a
boundary stop cascading, the family judged by the client name, a mismatched
request model accepted, dsh added to the default order.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_client_order.sh` | `dsh,codex,grok` runs dsh first instead of dropping it; `dsh,gemini` runs dsh instead of refusing | dsh is a packet client |
| `test_review_client_compat.py` | the narrowed default still equals the default's packet clients, which now excludes dsh only because `CLIENT_ORDER` lacks it | the opt-in rule, stated directly |
| `test_review_gate.sh` | its copy of the controller part's name list gains `DSH_UNKEPT_DIAGNOSTIC`, `DSH_STOPS`, `dsh_judge` | the controller refuses a part that binds names it does not list |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_dsh_packet.py`, `python3 skills/code-review/scripts/test_kimi_packet.py`, `python3 skills/code-review/scripts/test_opencode_packet.py`, `python3 skills/code-review/scripts/test_codex_packet.py`, `python3 skills/code-review/scripts/test_claude_packet.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh` | adapter and controller with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, `bash skills/code-review/scripts/test_review_gate_abort_leak.sh`, `check_review_evidence_present.py` after fetching `origin/main` | envelope, register gates |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=dsh` on this slice's candidate, real dsh 0.2.2-rc.5 | the CLI's real record and patched dump |
| manual/exploratory | not applicable | — | no rendered surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.

Stop conditions: a promise that can only be kept by giving the packet
reviewer a tool or the checkout; dsh refusing to run a turn with the file
tools off; an envelope change; a test that passes only by weakening a
refusal; a real dsh turn whose record cannot show the prompt it received.
