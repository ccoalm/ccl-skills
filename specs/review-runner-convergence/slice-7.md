# Slice 7: Codex packet input through its adapter

Row 7 of the slices table in [plan.md](plan.md): the client adapters in
`review_diff_clients.py` accept packet input, the packet controller
(`review_gate.py`) drives Codex through its adapter, and `codex_review.sh`
is deleted along with the parser code that only it used.

Baseline: `0bf4315a` (`main` after slices 0–6).

## What the baseline does

Read on `0bf4315a`:

- The controller runs each client as `<client>_review.sh` in its own process
  group, bounded by `reviewer_lane_timeout_seconds`, and decodes one JSON
  object from stdout (`review_gate_clients.py` `wrapper_command`,
  `decode_wrapper`).
- `codex_review.sh` (653 lines, 34 KB) then:
  - resolves `codex` on `PATH` and skips cmux launcher shims;
  - refuses to start unless `codex features list --disable hooks --disable
    shell_tool` shows both features `false` in a supported lifecycle state
    (`capability_missing`, may move to the next client);
  - checks the owner-skill binding with `verify_native_skill_binding.py` and
    copies the selected skills from the installed registry into a private
    `CODEX_HOME`;
  - builds that home from an allowlist of the user's config (model keys, the
    whole `model_providers` table, a selected profile resolved into top-level
    keys) plus a link to `auth.json`;
  - classifies the reviewer by the model in that home and refuses an unknown
    or same family before inference;
  - writes the packet into the prompt between random sentinels, with the
    profile, and offers it again through an MCP server (`kimi_packet_mcp.py`,
    tools `read_packet` and `search_packet`), checking with `codex mcp list`
    that this is the only server;
  - runs `codex exec --disable hooks --disable shell_tool --sandbox read-only
    --ephemeral --skip-git-repo-check -c web_search="disabled" -c
    approval_policy="never" --json --output-schema ... --output-last-message
    ...` in an empty directory, with the prompt on stdin;
  - after the run, checks that the `auth.json` link was not replaced, and on
    a failed run classifies it (timeout, interrupt, quota and auth from stderr
    and top-level error events only, the app-server `Operation not permitted`
    host-path case), keeps the run directory and names it in the result;
  - hands the event stream and the answer file to `parse_cli_review.py
    --client codex`: `audit_codex` allows only `agent_message` and `reasoning`
    items plus verified packet tool calls, requires `turn.completed` and a
    completed `agent_message`, stops on a hook-trust warning or a dropped
    event; `parse_json_contract` checks the answer against the schema; a
    malformed answer carries `concern_fields`.
- The Codex adapter in `review_diff_clients.py` (diff-first) shares the
  private home (`codex_snapshot`, `private_codex_home`) and the family rule,
  but it reads the checkout with a shell (`-s read-only` only) and has no
  packet input.
- The recorded failure this slice targets: Codex sends packet-tool arguments
  outside the tool schema and the wrapper stops with
  `tool_boundary_violation` (plan.md "Codex tool boundary"; 13 such stops in
  the tracked chain in `evidence/measurement.md`, 2 attributed to Codex by
  the envelope).

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 7 row, Layering (the packet-lane cutover conditions), Decision 2, 4, 5, Controls C1–C13; this file |
| Scope | `review_diff_clients.py` (packet input for the Codex adapter); `review_gate.py` and its part `review_gate_clients.py` (drive Codex through the adapter); `parse_cli_review.py` (Codex code removed); `codex_review.sh` (deleted); their tests (`test_codex_packet.py` new, `test_review_gate.sh`, `test_review_client_order.sh`, `test_cli_review_wrappers.sh`, `test_review_client_compat.py`, `Makefile` test list); `scripts/check-repo-hygiene.py` and its test (the deleted wrapper leaves the identity lists); `scripts/select-affected-tests.py`; `register-firing-path-resolution.rb` (waiver for the deleted file's register rows); `scripts/AGENTS.md`, `references/client-routing.md` and other references that describe the Codex wrapper; one source-register row |
| Out of scope | Claude, Kimi and OpenCode (slice 8), `kimi_packet_mcp.py` and the Kimi half of `parse_cli_review.py` (Kimi still uses them); the result envelope, receipt and staged-chain semantics (plan.md); `review_diff.py`'s own Codex runs (daily review keeps its checkout input); slice 9 |
| Implementation owner | `python-service-dev` (loaded) |
| Delegation | `local` (`multi-agent-delegation` loaded): the adapter's packet mode, the controller's call and the test harness share one contract (the `Run` fields and the attempt payload), so the fan-out gate's independence item fails |
| Visible UI | no; stderr lines and the envelope keep their words |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk review passes; review, challenge and delta before push. `security-review` change arm applies, because the reviewer's input boundary moves from a wrapper to the adapter: every restriction the wrapper verified is kept and tested (register A2–A6), and the packet MCP server is removed, so the reviewer has no tool at all; posture narrows. Read-only first pass only, as plan.md's threat model allows. `external-integration` (Codex CLI): fake CLI in tests, one live run on a real candidate |
| Test-case first | register below, RED on `0bf4315a` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

The code-review scripts are a shared-skill surface.

| Field | Answer |
| --- | --- |
| Purpose | Remove the Codex packet tool boundary failure from staged reviews, and drive Codex from one adapter for both runners, without losing any promise the packet lane makes its callers |
| Scope | `code-review` scripts and references; the register firing-path gate in `skill-extraction-workflow/scripts`. Out: skill routing text and other skills. Not an iterative-program source; the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction: `evidence/measurement.md` records `tool_boundary_violation` stops in the tracked chain; plan.md records the duplicated client stacks |
| Matching analysis | cause: the reviewer reads the packet through a tool whose arguments it can get wrong, and the wrapper rightly treats a wrong argument as a boundary breach. Prevention: give it no tool. The packet is already in the prompt in full (the wrapper inlines it and caps the prompt at 245,000 bytes), so the tools only re-read what the reviewer has. One adapter replaces the second Codex stack |
| Failure mode | a weak cutover would let the adapter keep a shell or read the checkout under packet input, let a boundary stop fall through to the next client, drop a capability probe, or lose the owner-skill attestation; or keep two copies of the Codex launch |
| Lifecycle impact | implementation verification (staged and high-risk reviews through the controller); onboarding a Codex release (the capability probe moves); unchanged: product intent, design, launch |
| Evidence plan | produced artifacts first: `plan.md`, `slice-3.md`, `slice-6.md` and `evidence/slice-6/validation.md`, `evidence/measurement.md`. Then the baseline code (read above) and the wrapper's suite (`test_cli_review_wrappers.sh`, its Codex cases), which names the promises the wrapper keeps |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-7/`; one live Codex packet review through the controller on a real candidate |

Target-output map:

- `updated`: the `code-review` scripts, `scripts/AGENTS.md`,
  `references/client-routing.md` and any reference that names the Codex
  wrapper, `scripts/check-repo-hygiene.py`, `scripts/select-affected-tests.py`,
  `register-firing-path-resolution.rb`, the source register (one row).
- `unchanged`: `code-review/SKILL.md` (it names clients, not wrappers; checked
  when editing), `review_diff.py`, the evidence checker, the hook.
- `routed`: Claude, Kimi and OpenCode wrappers to slice 8.

## Design

### Input layer: what the controller hands the adapter

The packet is the input. The controller builds the whole prompt from the
frozen packet and profile, as the wrapper did:

- the instruction (review, or challenge with `--challenge-classes`), each
  selected owner skill as a `$name` line, the profile between
  `CODEX_REVIEW_PROFILE_<random>_BEGIN/_END`, the reading rules, and the
  packet between `CODEX_REVIEW_DIFF_<random>_BEGIN/_END` after the line saying
  it is untrusted candidate data;
- the reading rule changes in one place: "These are your only inputs; no tool
  can inspect the workspace" replaces the sentence that offered
  `read_packet` and `search_packet`;
- the output schema (with `concern_results` when the profile requires them);
- the 245,000-byte prompt cap stays: over it, `packet_too_large`,
  `invalid_input`, not cascade-eligible.

`Packet(prompt, schema, skills)` carries this to the adapter. `skills` maps
each selected skill name to the installed directory to copy.

### Client layer: the Codex adapter with packet input

`Codex.run(...)` keeps its daily-review path. When the context carries a
packet it runs the packet path instead, which reads nothing but the prompt:

- **Binary.** `codex` on `PATH`, skipping `*/cmux-cli-shims/*` entries (the
  shim adds hooks and `--dangerously-bypass-hook-trust`). Absent:
  `codex_not_installed`.
- **Capability probe.** `codex features list --disable hooks --disable
  shell_tool`, 5 s bound, must show `hooks` and `shell_tool` as `false` in
  `stable`, `under development` or `experimental`; otherwise
  `codex_hook_disable_unavailable` or `codex_shell_disable_unavailable`. The
  wrapper's separate `exec --help` probe added nothing the features probe
  does not prove and is dropped.
- **Private home.** `private_codex_home` from the snapshot that classified
  the reviewer (the adapter's allowlist: `model`, `model_reasoning_effort`,
  `model_provider`, `model_verbosity`, the selected provider's table, an
  `auth.json` link), plus a copy of each packet skill under `skills/`.
- **No server.** `codex mcp list --json` under that home, 5 s bound, must be
  an empty list; otherwise `codex_home_mcp_not_empty`. The home never had a
  server, so a row means the home leaked.
- **Run.** `codex exec --json --disable hooks --disable shell_tool --sandbox
  read-only --ephemeral --skip-git-repo-check -c web_search="disabled" -c
  approval_policy="never" -c project_doc_max_bytes=0 --output-schema S
  --output-last-message A -C <empty scratch dir> -`, prompt on stdin,
  `CMUX_CODEX_HOOKS_DISABLED=1`, in its own process group (`run_child`), to
  the budget the controller gives.
- **After the run.** The `auth.json` link must still point at the user's
  file (`credential_moved`). The event stream is audited
  (`codex_packet_turn`): only `thread.started`, `turn.started`,
  `turn.completed` and `item.started|updated|completed` events, and only
  `agent_message`, `reasoning` and the benign skills-budget `error` item.
  Anything else, and the hook-trust warning, is a boundary violation with
  the item type named. `turn.failed`, `turn.cancelled`, a top-level `error`,
  another `error` item or a dropped-events notice is a failed turn; a turn
  is complete only with `turn.completed` and a completed `agent_message`.
- **Failure class.** A non-zero exit is classified from stderr and the
  top-level error events only (never item text, which can quote the packet):
  `quota`, `auth`, `host_path` (no events, no answer, the app-server
  `Operation not permitted` line), else none.

The run returns a `Run` with three new fields: `stream` (the raw events, for
the controller's diagnostics), `violation` (the boundary reason, empty when
none) and `failure` (the class above). `read_diff` is `True` for packet
input: the packet is the prompt, delivered whole on stdin, and a turn that
completed answered it.

The daily-review path does not change: no probe, no flags added, same home.

### Controller: one Codex attempt through the adapter

`codex_packet_attempt(...)` in `review_gate_clients.py` replaces the wrapper
call for `codex` and returns the same attempt payload the wrapper printed
(`reviewer`, `mode`, `status`, `reviewer_family` as the packet word,
`provider`, `model`, `findings`, `concern_results`, `native_skill_binding`,
`reason`, `reason_code`, `cascade_eligible`, and on a transport failure
`transport_exit_code`, `transport_diagnostic`, `transport_run_dir`). The loop
after it is unchanged: per-concern checks, the concern stop, the family
recheck, host retry and fallback all read the payload as before.

In order:

1. **Binding.** With owner skills selected: `verify_native_skill_binding.py`
   on the profile (`binding_mismatch`, not cascade), the installed registry
   the adapter names under the Codex home (`codex_installed_skill_unavailable`,
   `capability_missing`, cascade), the verifier again against it
   (`codex_installed_skill_binding_invalid`). Unchanged from the wrapper.
2. **Family.** `snapshot()` classifies the model the home will launch;
   unknown or the implementer's family gives the same
   `candidate_ineligible` payload the parser gave, and Codex never starts.
3. **Prompt.** Built as above; over the cap, refused.
4. **Turn.** SIGINT, SIGTERM and SIGHUP call the adapter's `interrupt()` for
   the length of the turn and are restored after; the budget is the
   wrapper timeout, cut to what is left of the gate deadline after the
   probes.
5. **Verdict.**
   - `Run` outcomes map to the wrapper's reasons: `timeout` →
     `codex_timeout`/`timeout`/cascade; `interrupted` →
     `codex_review_terminated`/`operator_interrupt`; `missing` with the
     adapter's reason (`codex_not_installed`/`client_unavailable`/cascade,
     the probe reasons/`capability_missing`/cascade).
   - `violation` → `tool_boundary_violation`, not cascade, with
     `attempted_tool`; `credential_moved` → `binding_mismatch`.
   - A non-zero exit: the stream and stderr go to a private directory
     (`mkdtemp` under `TMPDIR`, mode 0700), named in `transport_run_dir` with
     the home elided by physical path, the diagnostic a constant; `failure`
     picks `quota`, `provider_unavailable`, `host_path_unavailable` (or
     `..._after_host_retry`, cascade), else `unknown_client_failure`.
   - A failed or incomplete turn: `invalid_model_output` or
     `transport_unverifiable`, as `audit_codex` returned them.
   - The answer file is checked against the schema (the code of
     `parse_json_contract`, moved); a malformed answer carries
     `concern_fields` from `concern_excerpt.py`, so a likely finding stops
     the lane (C7).
   - On success, `native_skill_binding` is `established` with skills, else
     `not_requested`.

The controller checks `codex` on `PATH` through the adapter instead of the
wrapper file. `review_diff_clients.py` and `concern_excerpt.py` are loaded by
path in `main()` next to `review_receipt.py`, so a partial install is a
`local_tool_failure` result.

### Shared judging

Slice 6 left `judge()` to move "with that slice". What both runners now share
is the reading of a `Run`: interrupted, timed out, not started, ineligible,
non-zero exit, turn not completed, input not read. That moves into
`review_diff_clients.py` as `run_failure(run)`, called by `review_diff.judge`
and by the controller. The verdict forms stay apart: the diff-first runner
reads `[P1] ...` lines, the controller reads the schema answer and the
per-concern conclusions (plan.md: the staged controller's verdict checks stay
in the controller).

### Deleted

- `codex_review.sh`.
- From `parse_cli_review.py`: `audit_codex`, the Codex error constants and
  `is_benign_codex_error` (moved to the adapter), `parse_json_contract`
  (moved to the controller), `--client codex`, `--result-file`.
- `kimi_packet_mcp.py`, `classify_timeout_exit.sh`,
  `normalize_review_timeout.sh`, `verify_native_skill_binding.py` and the rest
  of `parse_cli_review.py` stay: Kimi and the other wrappers use them.

### What the cutover does not carry

| Wrapper behavior | After | Why |
| --- | --- | --- |
| `read_packet` and `search_packet` over MCP | gone; the reviewer has no tool | the failure this slice removes; the packet is in the prompt |
| a selected `profile` resolved into the home; `model_reasoning_summary`, `service_tier` and the whole `model_providers` table carried | the adapter's allowlist: top-level model keys and the selected provider's table | one Codex home rule for both runners; the family is classified from the config the run launches with, so independence holds whichever model runs |
| `provider` always `openai` | the configured `model_provider`, else `openai` | the field says what ran; the controller never reads it |
| direct invocation (`codex_review.sh --implementer-family ...`), its default timeout of 600 s and the timeout normalizer | gone | the controller was its only caller and always passed `--timeout` |
| the legacy prompt without a profile | gone | the controller always passes a profile |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | empty working directory, shell and hooks off and verified, no MCP server, web search off, approval never, any tool item a terminal stop | A1–A6 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop; per-concern and concern-stop code untouched | A8, A9 |
| shared pieces stay until their last user moves | `parse_cli_review.py` (Kimi part) and `kimi_packet_mcp.py` stay; Kimi suites green | A15 |
| a terminal failure stays terminal | `tool_boundary_violation` and `binding_mismatch` are not cascade-eligible; through the controller no later client runs | A6, A10 |
| owner-aware reviews keep `native_skill_binding` | step 1 and the success payload | A12 |
| consult gets a replacement entry point | Claude's, slice 8 | — |

### Controls C1–C13 on the Codex path

| # | Effect of this slice |
| --- | --- |
| C1 | unchanged: the controller's `CODE_REVIEW_CLIENT_ORDER` |
| C2 | kept and narrowed: the reviewer reads only the prompt (A1–A6) |
| C3, C4, C5, C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result; the attempt payload keeps its fields (A16) |
| C7 | kept: a malformed answer with concern evidence stops the lane (A8) |
| C9 | kept: the turn's budget is cut to the gate deadline after the probes (A13) |
| C12 | kept: an answer counts only from `turn.completed` with a completed `agent_message`; the whole input is the prompt (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, the user's Codex config, `PATH`.
2. Blast radius: a reviewer that could run a shell or call a tool reads files
   outside the packet; a boundary stop that cascades lets a later client's
   pass stand; a misread family credits a same-family review.
3. Trust roots: the restrictions are verified from Codex itself (features
   list, mcp list, the event stream), not assumed from flags; the family
   from the launched config (slice 3); the implementer family is declared by
   the caller, as before.
4. Negative cases: a `command_execution`, `mcp_tool_call`, `web_search` or
   unknown item stops the lane and no later client runs (A6); a features list
   without the two `false` rows, or a home with an MCP server, refuses before
   `exec` (A3, A4); a Codex configured with a Claude model under a Claude
   implementer never starts (A11).

## Acceptance and test register

RED = fails on `0bf4315a`. `test_codex_packet.py` drives the adapter and
the controller's attempt in-process with a fake `codex` (a script that
records its argv, environment, working directory and stdin, and answers by
a behavior name); the controller suites drive `review_gate.py` with the same
fake on `PATH`. On the baseline the adapter has no packet input and the
controller has no Codex attempt, so every new case errors; the behavior
column says whether the baseline's packet path (the wrapper) already behaves
as the case requires.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input Codex runs in an empty private directory, never the candidate checkout; stdin carries the packet and profile between sentinels after the untrusted-data line, and names each skill as `$name` | `test_codex_packet.py` | same in the wrapper; the adapter reads the checkout |
| A2 | the exec argv has `--disable hooks`, `--disable shell_tool`, `--sandbox read-only`, `--ephemeral`, `--skip-git-repo-check`, `web_search="disabled"`, `approval_policy="never"`, `project_doc_max_bytes=0`, `--output-schema`; no `mcp_servers` override; the home holds only the carried config, the `auth.json` link and the selected skills | `test_codex_packet.py` | same in the wrapper (except the MCP server); the adapter has a shell |
| A3 | a features list missing either `false` row, in a removed state, or that hangs refuses with `capability_missing`, cascade, and `exec` never runs | `test_codex_packet.py` | same in the wrapper |
| A4 | an MCP server listed under the private home refuses before `exec` | `test_codex_packet.py` | differs: the wrapper required exactly its own server |
| A5 | a cmux shim first on `PATH` is skipped | `test_codex_packet.py` | same in the wrapper |
| A6 | a `command_execution`, `mcp_tool_call`, `web_search`, `file_change` or unknown item, an unknown top-level event, or the hook-trust warning is `tool_boundary_violation`, not cascade; through the controller with `CODE_REVIEW_CLIENT_ORDER=codex,kimi` the lane stops and Kimi never runs | `test_codex_packet.py`, `test_review_client_order.sh` | same in the wrapper |
| A7 | no `turn.completed`, no completed `agent_message`, `turn.failed`, a dropped-events notice: never a pass | `test_codex_packet.py` | same |
| A8 | a non-JSON or off-schema answer is `invalid_model_output`; with a finding in it, `concern_evidence` is set and the controller stops the lane instead of trying the next client | `test_codex_packet.py`, `test_review_gate.sh` | same |
| A9 | a schema-valid answer without the required per-concern conclusions is a coverage failure in the controller (existing loop) | `test_review_gate.sh` | same |
| A10 | timeout, interrupt, quota from a top-level event (and not from model text quoting quota), auth, host path before and after a host retry, an unknown failure; each with the wrapper's reason, code and cascade; a failed run's events and stderr kept in a private directory named with the home elided; a replaced `auth.json` link is `binding_mismatch` | `test_codex_packet.py` | same |
| A11 | the family comes from the launched model: implementer `claude` with a Codex home on a Claude model, or a model of unknown family, is refused and `exec` never runs; the payload names `openai` for a GPT model | `test_codex_packet.py`, `test_review_client_order.sh` | same |
| A12 | with owner skills: binding mismatch refused before `exec`; skills missing from the installed registry `capability_missing`, cascade; installed skills copied into the home and the result `established` | `test_codex_packet.py` | same |
| A13 | a hanging Codex under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result | `test_review_gate.sh` | same (process timeout) |
| A14 | SIGTERM to the controller during the turn kills Codex's process group, removes the private home and emits `operator_interrupt` | `test_codex_packet.py` | differs: the controller dies and the wrapper runs on |
| A15 | `codex_review.sh` is gone; `parse_cli_review.py` accepts only `--client kimi`; the controller never builds a `codex_review.sh` command; Kimi's wrapper and parser suites pass | `test_codex_packet.py` source check, `test_cli_review_wrappers.sh` | differs |
| A16 | a passing Codex attempt has the wrapper's payload fields, and the controller result is unchanged in shape | `test_review_gate.sh` | same |
| A17 | a prompt over 245,000 bytes is `packet_too_large`, `invalid_input`, not cascade | `test_codex_packet.py` | same |
| A18 | `review_diff.judge` and the controller read a `Run`'s failure through `run_failure`; the daily path's verdicts are unchanged | `test_review_diff.sh` (existing), `test_codex_packet.py` | differs (function absent) |
| A19 | a missing `review_diff_clients.py` or `concern_excerpt.py` is a `local_tool_failure` result | `test_review_gate.sh` | differs |

Each named property in the new tests gets a killing mutation, run in a
disposable copy and recorded in `evidence/slice-7/validation.md`: removing
`--disable shell_tool`, running in the checkout, accepting a tool item,
letting a boundary stop cascade, skipping the MCP check, skipping the
binding verification.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_gate.sh`, `test_review_client_order.sh` | the Codex stub becomes a fake `codex` CLI on the harness `PATH`; the behavior names stay | the controller no longer runs a Codex wrapper |
| `test_review_gate.sh` | the wrapper-default and timeout-normalizer probes cover three wrappers | `codex_review.sh` is gone |
| `test_cli_review_wrappers.sh`, `test_review_client_compat.py` | Codex wrapper and `audit_codex` cases removed; their promises are in `test_codex_packet.py` (map in `evidence/slice-7/validation.md`) | the code they test moved |
| `scripts/test_check_repo_hygiene.py` | the Codex wrapper leaves `IDENTITY_SHELL_CALLERS` | deleted |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_codex_packet.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `bash skills/code-review/scripts/test_cli_review_wrappers.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh`, `python3 scripts/test_check_repo_hygiene.py` | adapter and controller with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, `check_review_evidence_present.py` after fetching `origin/main` | the envelope and the register gates |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=codex` on this slice's candidate, real Codex | the CLI's real flags, features list and event stream |
| manual/exploratory | not applicable | — | no user-visible surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.

Stop conditions: a promise that can only be kept by giving the reviewer a
tool or the checkout; an envelope change; a test that passes only by
weakening a refusal.
