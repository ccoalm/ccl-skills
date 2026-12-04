# Slice 8a: Claude packet input through its adapter

First PR of row 8 in the slices table of [plan.md](plan.md): the packet
controller (`review_gate.py`) drives Claude through its adapter in
`review_diff_clients.py` with packet input, consult moves to a replacement
entry point, and `claude_review.sh` is deleted along with the code that only
it used. Kimi (8b) and OpenCode (8c) are separate PRs.

Baseline: `36865247` (`main` after slice 7, [slice-7.md](slice-7.md)).

## What the baseline does

Read on `36865247`:

- The controller runs Claude as `claude_review.sh <mode> --cwd --diff-file
  --review-profile-file --timeout [--review-harness]
  [--host-remediation-attempted] [--focus] [--skill-registry-root
  --review-skill ...]` (`review_gate_clients.py` `wrapper_command`), decodes
  its stdout, and judges eligibility from `fallback_eligible` and
  `next_action` instead of `cascade_eligible` (`review_gate.py`, Claude only).
  Before the attempt, `default_client_family` classifies Claude by
  `ANTHROPIC_MODEL` (or its default model) and skips a same-family or
  unknown-family Claude in preflight.
- `claude_review.sh` (1,297 lines, 58 KB) then, for review and challenge:
  - reads the frozen packet and profile (refusing a symlink, a hard link, a
    NUL byte, a profile over 40,000 bytes);
  - verifies the owner-skill binding with `verify_native_skill_binding.py`;
    with owner skills a failed check gives `unavailable`, without them
    `binding_mismatch`;
  - refuses `policy_denied` when the harness is inside the reviewed
    repository and `--review-harness` is absent;
  - reads `claude -p --help` and refuses `capability_missing` (fallback)
    unless it offers `--tools`, `--strict-mcp-config` and `--mcp-config`,
    `--setting-sources`, `--safe-mode`, `--output-format` and `--verbose`;
  - runs `claude --print --tools "" --strict-mcp-config --mcp-config
    '{"mcpServers":{}}' --setting-sources "" --safe-mode
    [--plugin-dir <ccl plugin root> | --disable-slash-commands]
    [--no-session-persistence] [--effort low] --output-format stream-json
    --verbose [--json-schema S]` from the repository root, prompt on stdin,
    with `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and
    `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`, through `run_claude_capture.py`;
    the plugin is loaded only when its manifest declares nothing but skills;
  - checks the init event and tool use with `parse_probe_result.py
    --require-empty-init --expected-tools StructuredOutput
    --allow-expected-tool-use --runtime-surface-only`, then routes the
    returned reason **text** through `emit_runtime_inconclusive` (`case`
    arms on phrases such as "runtime isolation" and "unrecognized
    surface-shaped init field");
  - parses the answer with `parse_review_json.py`, stops the lane on concern
    evidence in a malformed answer (`concern_excerpt.py`), classifies
    failures with `classify_envelope.py` and stderr greps (auth → host
    retry, quota → fallback, permission denials → `tool_boundary_violation`),
    and tries a review twice (a challenge once).
- `claude_review.sh consult` answers a bounded question: `--prompt-only`
  (no tools, pasted evidence fenced as untrusted data) or repository mode
  (`Read,Grep,Glob`, `--add-dir <repo>`, `--permission-mode plan`), a dirty
  tree refused unless `--include-diff`; the result carries `consult_scope`,
  `tool_identity`, `gate_eligible: false`, `advisory` and
  `untrusted_evidence`, and exits 2 even when it answers.
- The Claude adapter in `review_diff_clients.py` serves daily review only:
  `Read`, `Grep`, `Glob` over a saved diff, no packet input.
- Helpers only `claude_review.sh` uses: `run_claude_capture.py`,
  `classify_envelope.py`, `parse_review_json.py`. `parse_probe_result.py`
  is also the runtime validator of `eval/skill-effectiveness` (Claude
  reviewer calibration), so it stays. `init_policy_matrix.py` reads the
  wrapper's `case` arms to check that no CLI-supplied field name can steer
  routing (its policy F).

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` slice 8 row, Layering (cutover conditions), Decision 2, 4, 5, Controls C1–C13; [slice-7.md](slice-7.md) as the precedent; this file |
| Scope | `review_diff_clients.py` (Claude packet and consult turns); `review_gate.py` and its part `review_gate_clients.py` (Claude through the adapter; the Codex-only helpers become client-neutral packet helpers); `claude_consult.py` (new consult entry point); deleted: `claude_review.sh`, `run_claude_capture.py`, `classify_envelope.py`, `parse_review_json.py` and their suites (`test_claude_review_probe.sh`, `test_classify_envelope.sh`, `test_parse_review_json.sh`); `init_policy_matrix.py` and its suite (route through the adapter's classifier); tests (`test_claude_packet.py` new, `test_codex_packet.py`, `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_gate_abort_leak.sh`, `test_concern_excerpt.sh`, `test_review_client_compat.py`, `Makefile` lists); `scripts/select-affected-tests.py`, `scripts/check-repo-hygiene.py` if it names the wrapper, the source register's firing-path waiver; `SKILL.md`, `agents/openai.yaml`, `scripts/AGENTS.md` and the references that name `claude_review.sh`; comments in `parse_probe_result.py` |
| Out of scope | Kimi and OpenCode (8b, 8c): `kimi_review.sh`, `opencode_review.sh`, `kimi_packet_mcp.py`, `parse_cli_review.py`, `parse_opencode_review.py`, `normalize_review_timeout.sh`, `classify_timeout_exit.sh` stay. `parse_probe_result.py` logic (eval uses it). The daily review path of the Claude adapter, the result envelope, receipt and staged-chain semantics. Specs of earlier slices that name the wrapper (history) |
| Implementation owner | `python-service-dev` (loaded); `terminal-cli-dev` (loaded) for the consult entry point's command contract |
| Delegation | `local` (`multi-agent-delegation` loaded): adapter turn, controller attempt, consult entry and the fake CLI share one contract (the `Run` fields, the attempt payload, the fake's behavior names), so the fan-out gate's independence item fails |
| Visible UI | no rendered surface. The consult command changes its path (`claude_review.sh consult` → `claude_consult.py`); its flags (minus the review-only ones it refused anyway), JSON output and exit codes are kept and tested (B1–B6) |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`: the controller decides staged and high-risk passes; review, challenge and a delta pass before push. `security-review` change arm: the reviewer's input boundary moves from a wrapper to the adapter; every restriction the wrapper verified is kept and tested (A2–A6), and the routing on reason text becomes routing on parsed fields, which removes the text-steering class; read-only first pass. `external-integration` (Claude CLI): fake CLI in tests, one live packet review and one live consult |
| Test-case first | register below, RED on `36865247` before the code |
| Artifact class | `gate implementation` (controller, adapter) |

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Drive Claude from one adapter for both runners and give consult a home outside the wrapper, without losing a promise the Claude wrapper made its callers |
| Scope | `code-review` scripts and references; the register firing-path gate. Out: other skills' routing text. Not an iterative-program source; the plan's slice table is the watermark |
| Depth | generator/tooling change |
| Result classification | failure/correction: `plan.md` records the duplicated client stacks and the disagreeing identity rules; the wrapper is the second Claude stack |
| Matching analysis | the wrapper's isolation is sound (no tools, empty MCP, no setting sources, safe mode, verified from the init event); what it duplicates is the launch, the parsing and the failure classes. One adapter keeps the isolation and drops the copy. The text routing that `init_policy_matrix.py` polices exists only because a shell wrapper could read nothing but a reason string |
| Failure mode | a weak cutover would let the packet turn keep a tool or run in the checkout, let a boundary stop or an unverifiable stream fall through to the next client, lose the owner-skill attestation, or drop consult's prompt-only/repository split and `gate_eligible: false` |
| Lifecycle impact | implementation verification (staged and high-risk reviews), consult recipes, onboarding a Claude CLI release (the help probe and init audit move) |
| Evidence plan | `plan.md`, `slice-7.md`, `evidence/slice-7/validation.md`; the baseline wrapper and its suites (`test_claude_review_probe.sh`, `test_parse_review_json.sh`, `test_classify_envelope.sh`), which name its promises |
| Completion standard | register green, RED recorded; the code-review suites, `make test`, `regression-heavy`; review, challenge and one delta pass under `evidence/slice-8a/`; one live Claude packet review through the controller and one live consult |

## Design

### Input layer

The controller builds Claude's prompt the way slice 7 builds Codex's, from
the frozen packet and profile as bytes: the instruction ("Review" or
"Adversarially challenge" this diff "using the controller-frozen staged
review profile"), each owner skill as a `/ccl-skills:<name>` line, the
profile between `CLAUDE_REVIEW_PROFILE_<random>_BEGIN/_END`, the shared
reading rules, and the packet between `CLAUDE_REVIEW_DIFF_<random>_BEGIN/_END`
after the untrusted-data line. Both clients get the same answer schema
(`status`, `concern_results`, `findings`) and the same 245,000-byte prompt
cap, so one contract check reads both answers. The slice 7 helpers whose
content is client-neutral are renamed (`codex_payload` → `packet_payload`,
`codex_packet_prompt` → `packet_prompt`, `codex_contract`, `codex_invalid`,
`codex_concerns` → `packet_*`, `CODEX_SCHEMA` → `PACKET_SCHEMA`,
`CODEX_READING` → `PACKET_READING`, `CODEX_PROMPT_LIMIT` →
`PACKET_PROMPT_LIMIT`), and one `packet_attempt(script_dir, client, ...)`
replaces `codex_packet_attempt`; per client stay only the prompt's skill
line, the sentinel prefix, the reason words and the failure mapping
(`codex_judge`, `claude_judge`). Codex keeps its kept-stream directory;
Claude keeps nothing (Changes from the plan review).

### Client layer: the Claude adapter with packet input

`Claude.run(...)` keeps its daily-review path. With a packet in the context
it runs `run_packet`, which reads nothing but the prompt:

- **Binary.** `claude` on `PATH`, absolute entries only. Absent:
  `claude_not_installed`.
- **Capability probe.** `claude -p --help`, bounded by 5 s and the deadline.
  It must offer `--tools`, `--strict-mcp-config`, `--mcp-config`,
  `--setting-sources`, `--safe-mode`, `--output-format`, `--verbose` and
  `--json-schema`; otherwise `claude_isolation_flag_unavailable`
  (`capability_missing`, cascade). `--json-schema` becomes required: the
  wrapper ran without it on an older CLI and parsed prose. Flags parsed as
  tokens (a `--tools,` or `--tools=` token counts), as the wrapper did.
- **Run.** `claude -p --tools "" --strict-mcp-config --mcp-config
  '{"mcpServers":{}}' --setting-sources "" --safe-mode --output-format
  stream-json --verbose --json-schema S`, plus `--no-session-persistence`
  and `--effort low` when offered, `--model M` when the snapshot names one,
  and either `--plugin-dir P` (below) or `--disable-slash-commands` when
  offered. Working directory: an empty private directory under the scratch
  root (`claude-work-` prefix, swept like the others), never the checkout.
  Environment: `git_environment()` plus the two `CLAUDE_CODE_DISABLE_*`
  variables. The prompt reaches Claude through a pipe on stdin: a writer
  thread puts it in and closes its end, this side keeps the read end, and
  the turn counts as having read the packet only when the writer got every
  byte in and the pipe holds nothing unread (`FIONREAD`) when Claude is
  done. A file's offset cannot prove this: the live run showed the CLI
  reopens its stdin and leaves the shared offset at 0 after reading all of
  it. `run_child` bounds the turn to the budget the controller gives.
- **Owner skills.** The packet names the CCL plugin root. It is loaded with
  `--plugin-dir` only when the CLI offers the flag and the root's
  `.claude-plugin/plugin.json` is a regular file that declares `skills` as
  `./skills` and no `agents`, `commands`, `hooks` or `mcpServers`, as the
  wrapper required; otherwise the review runs without owners. The adapter
  records `native_skill_binding` in `meta`: `established` when loaded,
  `unavailable` when skills were asked for and not loaded.
- **Audit** (`claude_packet_turn`, on every outcome, a timeout included).
  The init and tool checks are `parse_probe_result.py`'s functions
  (`init_surface_state`, `invoked_tool_names`), loaded by path, so the
  vocabulary and drift rules in `scripts/AGENTS.md` stay in one place; the
  routing reads their returned sets, never a reason string:
  - Every line must be a JSON object; one that is not makes the stream
    unreadable (`invalid_event_stream`). For a killed run only an
    unterminated last line that does not parse is excused.
  - A declared tool other than `StructuredOutput`, an invoked tool other
    than `StructuredOutput`, a non-empty `mcp_servers`, an unsafe
    `permissionMode`, or `permission_denials` on the result is a boundary
    violation, named; it decides first, even when drift is also present
    (policy E).
  - No init event, or an init missing `tools` or `mcp_servers` or carrying
    them in the wrong type, is `init_unverifiable`.
  - Only an unrecognized surface-shaped field or an unverifiable authority
    knob, with no breach, is `init_drift`: the lane cannot verify isolation,
    which routes to another client (`capability_missing`, cascade), as
    `scripts/AGENTS.md` requires.
  - A turn completed only with a final `result` event of subtype `success`,
    `is_error` false and a `structured_output` object (or a `result` string,
    which the contract check then reads); `said` keeps every assistant text
    block and every `StructuredOutput` input, as concern evidence only.
  - `failure` (quota, auth) is read from the result envelope's
    `api_error_status` and error fields, stderr, and stream lines that are
    not JSON: never from model text, which can quote the packet.

### Controller: Claude through `packet_attempt`

`packet_attempt(script_dir, "claude", ...)` follows slice 7's order with one
deadline: the verifier against the frozen profile on every attempt
(`binding_mismatch` on failure, `skill_verifier_missing` without it); the
family of the model Claude will launch (`snapshot()`: `ANTHROPIC_MODEL` or
the default, unknown or the implementer's family refused before any
process); the prompt and its cap; the turn under the controller's signal
handlers; then the verdict, in order:

- a boundary violation → `tool_boundary_violation`, not cascade, with
  `attempted_tool`;
- `invalid_event_stream` or `init_unverifiable` → `transport_unverifiable`,
  not cascade (the wrapper said `tool_boundary_violation`; both stop the
  lane, and the new word says what is known);
- `init_drift` → `capability_missing`, cascade;
- timeout → `claude_timeout`/`timeout`, cascade; controller interrupt →
  `claude_review_terminated`/`operator_interrupt`; Claude exited by a
  signal or 129/130/137/143 → `claude_process_interrupted`;
  `claude_not_installed` → `client_unavailable`; the probe reason →
  `capability_missing`;
- a failed turn: quota → `quota`, cascade; auth → `auth_path_unavailable`
  with the controller's host retry, or after `--host-remediation-attempted`
  `auth_unavailable_after_host_retry`, cascade (the wrapper's words, which
  `review_gate.py` already reads for Claude); anything else →
  `local_tool_failure`, not cascade (the wrapper's word; the controller
  never cascaded it);
- the prompt file not read to its end, or no completed turn →
  `transport_unverifiable`;
- the answer through the shared contract check: `invalid_model_output`
  with concern evidence from each source on its own, stopping the lane
  when there is any (C7);
- on success `native_skill_binding` from the adapter (`established`,
  `unavailable` or `not_requested`).

Every cascade-eligible stop with concern evidence is not cascade-eligible.
The payload has the Codex attempt's fields with `reviewer: "claude"`,
`reviewer_family` the packet word (`claude` for a Claude model), `provider: "anthropic"`,
`model` the launched model or null. In `review_gate.py` Claude's eligibility
reads `cascade_eligible` like every other client, `claude_status` goes
(the contract check sets the status), and the preflight family skip stays:
it reads the same environment the adapter launches with, and the attempt
checks again.

### Consult: `claude_consult.py`

A small entry point next to the controller, loaded scripts by path like the
controller:

- `claude_consult.py --extra QUESTION [--cwd PATH] [--prompt-only]
  [--include-diff [--base REF]] [--review-harness]
  [--host-remediation-attempted] [--timeout SECONDS]
  [--allow-prompt-only-advisory]`; the timeout defaults to 600, is clamped
  to 1,200 and refused below 5 or non-integer. Usage errors exit 64; every
  result, an answer included, exits 2 with one JSON object on stdout, as
  before.
- The wrapper's input refusals stay, each `invalid_input` or
  `policy_denied`: an empty question; `--prompt-only` with
  `--include-diff`; `--allow-prompt-only-advisory` without `--prompt-only`;
  not a Git repository; the harness inside the repository without
  `--review-harness`; a dirty tree in repository mode without
  `--include-diff`.
- Prompt-only runs the packet turn's flags (no tools, empty working
  directory) with the question fenced between
  `CLAUDE_REVIEW_PROMPT_ONLY_EVIDENCE_<random>` sentinels. Repository mode
  runs `--tools Read,Grep,Glob --add-dir <repo> --permission-mode plan` from
  the repository root with the same isolation flags; its audit expects
  those three tools plus `StructuredOutput`. With `--include-diff` the diff
  against `--base` (else `HEAD`) and new untracked regular files are
  appended between `CLAUDE_REVIEW_DIFF_<random>` sentinels.
- The answer schema and the result words are the wrapper's: `status`
  `answer`/`findings`, or `evidence_only`/`prompt_only_findings` for
  prompt-only; `consult_scope`, `tool_identity`, `gate_eligible: false`,
  `advisory` and `untrusted_evidence` (true for prompt-only, whose findings
  carry `source: prompt-only-advisory`); `evidence_sufficient` false or
  missing → `inconclusive`/`invalid_model_output`; a breach, a failed turn
  or a timeout → `inconclusive` with the packet turn's codes; never
  fallback.
- Consult has no implementer, so no family check, as before.

### Deleted

- `claude_review.sh`, `run_claude_capture.py`, `classify_envelope.py`,
  `parse_review_json.py`; their suites `test_claude_review_probe.sh`,
  `test_classify_envelope.sh`, `test_parse_review_json.sh`, whose promises
  are rows below in `test_claude_packet.py`.
- The Claude cases of `test_review_client_compat.py` and the
  `claude_review.sh` greps of `test_concern_excerpt.sh` (the item now
  scans the controller part).
- `init_policy_matrix.py` stops reading wrapper `case` arms: each row runs
  through the adapter's `claude_packet_turn` and its verdict class is read
  from the returned fields, plus the parser's own pass/refuse on both of
  its CLI paths for the eval caller. Its mutation walk keeps running
  against the parser.

### What the cutover does not carry

| Wrapper behavior | After | Why |
| --- | --- | --- |
| running Claude from the repository root | an empty private directory | the reviewer has no tool; the checkout is outside its input |
| running without `--json-schema` on an older CLI, review and consult alike | `capability_missing`, cascade (consult: inconclusive) | the prose path is the one the schema replaced; `--direct` stays accepted by consult as a no-op |
| raw captures deleted on exit | still never kept: a failed Claude run keeps no stream on disk (unlike Codex) and its payload carries a constant diagnostic | the wrapper kept nothing, and a Claude stream echoes the packet |
| `tool_boundary_violation` for an init missing its isolation fields | `transport_unverifiable`, still terminal | what is known is that isolation is unverifiable, not breached |
| `--direct`, `--include-diff` and `--focus` on review/challenge, direct invocation | gone | the controller was the only caller and never passed them |
| `claude_review.sh consult` | `claude_consult.py` | the wrapper is deleted; the recipes move in this PR |

### Cutover conditions (plan.md, Layering)

| Condition | How this slice meets it | Register |
| --- | --- | --- |
| packet input means the reviewer reads only the packet | no tools, empty MCP, no setting sources, safe mode, empty working directory, verified from the init event and tool use | A1–A6 |
| the staged controller's verdict checks stay | the payload enters the unchanged loop | A8, A9 |
| shared pieces stay until their last user moves | `parse_cli_review.py`, `kimi_packet_mcp.py` and the timeout helpers stay for Kimi and OpenCode; `parse_probe_result.py` stays for eval | A15 |
| a terminal failure stays terminal | boundary and unverifiable stops are not cascade-eligible; through the controller no later client runs | A6, A7 |
| owner-aware reviews keep `native_skill_binding` | verifier on every attempt, plugin load reported by the adapter | A12 |
| consult gets a replacement entry point | `claude_consult.py`; recipes moved before the wrapper is deleted | B1–B6 |

### Controls C1–C13 on the Claude path

| # | Effect |
| --- | --- |
| C1 | unchanged: `CODE_REVIEW_CLIENT_ORDER` limits the clients; a listed Claude that is unavailable never falls through to an unlisted client (A20) |
| C2 | kept and narrowed: the reviewer reads only the prompt |
| C3–C6, C8, C10, C11, C13 | unchanged: the controller builds the packet and the result |
| C7 | kept (A8) |
| C9 | kept: probe and turn end by the gate deadline (A13) |
| C12 | kept: an answer counts only from a successful `result` event, the prompt read to its end and a stream drained (A7) |

## Security questions

1. Caller-controlled inputs: the packet and profile (the candidate's own
   text), `--implementer-family`, `ANTHROPIC_MODEL` and the alias variables,
   `PATH`, the consult question.
2. Blast radius: a reviewer with a tool reads files outside the packet; a
   boundary or unverifiable stop that cascades lets a later client's pass
   stand; a misread family credits a same-family review; a CLI field name
   that steers routing turns a breach into a fallback.
3. Trust roots: the restrictions are verified from the stream Claude itself
   emits (init event, tool use, result), not assumed from flags; routing
   reads parsed fields, so no CLI-supplied text chooses a class; the family
   from the model the adapter launches; the implementer family is declared
   by the caller, as before.
4. Negative cases: an init declaring `Bash` or `Write`, a non-empty
   `mcp_servers`, `permissionMode: bypassPermissions`, or a `tool_use` of
   `Read` stops the lane and no later client runs (A6); a field literally
   named `unrecognized surface-shaped init field` cannot change a breach's
   class (A6, policy matrix); implementer `claude` with Claude as the only
   listed client is inconclusive and never reaches another client (A20).

## Changes from the plan review

`evidence/slice-8a/plan-review.json` (Codex, 25 findings) was checked
against the wrapper and parser on `36865247`; the dispositions are in
`evidence/slice-8a/validation.md`. The design above is amended as follows,
and where a sentence above disagrees, this section governs:

- **Completion** needs the final `result` to be structurally clean by the
  parser's own test (`envelope_structurally_clean` on the envelope and
  stderr: no `is_error`, no API error status, no `permission_denials`, a
  success subtype, no auth or quota marker on stderr), plus
  `terminal_reason` absent or `completed` and `stop_reason` absent,
  `end_turn` or `tool_use` (the live CLI ends a structured answer on its
  `StructuredOutput` call), never `max_tokens`. A result's text repeats a
  structured answer whole, so only a prose result's text and a structured
  answer's findings count as what the reviewer said.
- **Strict records.** Every line is parsed with the parser's
  `loads_strict` (duplicate keys refused); a parser exception on a
  malformed init (`permissionMode: {}`) is `init_unverifiable`, never a
  traceback. The declared tool set must equal the expected set exactly.
- **Order.** A violation decides first; then a timeout or interrupt; then a
  failed run's class (auth, quota) whether or not an init arrived; only a
  run that exited 0 is judged for `init_unverifiable`. Auth and quota read
  the parser's `api_status_int` (string or number), its `has_auth_marker`
  and `QUOTA` over stderr, the non-JSON lines and an errored envelope's own
  `result`; never assistant text.
- **Retry.** As the wrapper did, a review (and consult) whose turn ended in
  an errored envelope with no failure class, no violation and no concern
  evidence is tried once more inside the attempt's budget; a challenge is
  not retried.
- **Budget.** The turn's budget is the requested per-attempt timeout less
  the time the attempt already spent (verifier, probe), cut to the gate
  deadline; slice 7's Codex attempt gets the same fix.
- **Identity.** `reviewer_family` is the packet word of the launched
  model's family; `provider` is `anthropic`. A passing Claude attempt also
  carries the wrapper's `lens_id` (`code-review:review:no-tools`,
  `code-review:challenge:no-tools-adversarial`) and `tool_identity`
  (`code-review:no-tools`).
- **Owner skills** keep the wrapper's degraded path: the controller first
  checks that the handoff names exactly the profile's owners
  (`binding_mismatch` otherwise); a failing verifier then gives
  `unavailable` with owners and `binding_mismatch` without, as in the
  wrapper. The harness-scope rule stays: a plugin root inside the reviewed
  repository needs `--review-harness`, and `--review-harness` with the root
  outside it is refused, both `policy_denied`. The manifest must be a
  regular file, not a symlink, and `skills` may be `./skills` or
  `./skills/`.
- **Challenge prompt.** The packet prompt for a challenge carries the
  wrapper's check list, including the gate-fireability / bypass-by-omission
  check, for both clients.
- **Consult** keeps the wrapper's repository and harness boundary text, the
  upstream merge base as the default `--include-diff` base and refusal of
  an invalid `--base`, the untracked-file rules (no symlinks, no hard links,
  nothing that resolves outside the repository), SIGINT/SIGTERM/SIGHUP
  handlers that reap Claude and print an `operator_interrupt` result, the
  one retry above, and `--direct` as a no-op.
- **Policy matrix.** `claude_packet_turn` takes the parser module as a
  parameter, so `init_policy_matrix.py` and its mutation walk exercise the
  alternate parser through the adapter's routing; the field-name sanitizer
  mutant moves to the parser's CLI path, the only place reason text is
  still produced.
- **Tests added**: duplicate-key init, `tools: []`, malformed
  `permissionMode`, terminal `max_turns` with a clean-looking result,
  string `api_error_status`, auth on stderr before init, a finding then
  quota through the controller (Kimi never runs, excerpt emitted), a
  transient error then a pass, the per-attempt budget, exactly one
  `--tools ""` and no other tool flag (the fake builds its init from its
  argv), hard-linked and symlinked untracked files in consult, the
  merge-base default, consult under SIGTERM, and the shipped recipes run as
  written.

## Changes from the implementation review

`evidence/slice-8a/review.json` (Codex, 24 findings) changed the adapter and
the consult entry point as follows; dispositions are in
`evidence/slice-8a/validation.md`:

- A verdict needs a result that says success positively: subtype
  `success`, `is_error` false and no `api_error_status` at all (a status of
  0 or a fraction is no status a reader can trust).
- An init that is present but unreadable or missing its isolation fields
  decides before a timeout or a provider failure; a run with no init at all
  (a startup failure) is classified by its failure first. Declared tools are
  read even when the rest of the init cannot be. A killed run's last line
  that parses is judged whole.
- Drift is reported only for a turn that otherwise completed.
- What the reviewer said includes a result's structured findings, so a
  finding in a result followed by a hang holds the lane.
- Auth and quota are read from stdout lines before any event too, and from
  `API Error: 401` text.
- The init's reported model is the attempt's `model`, so the controller's
  check refuses a run whose model contradicts the launched family.
- A review (and consult) also gets one more turn after a malformed answer
  with no concern evidence; the verifier, the help probe and each turn are
  bounded by the attempt's own timeout.
- A Claude packet that is not UTF-8 text without NUL bytes is refused
  (`invalid_input`), as the wrapper refused NUL.
- Consult checks finding values and refuses extra top-level fields, keeps
  the severity summary on insufficient evidence, answers a flag without its
  value with a JSON refusal, and keeps every Git call inside its timeout.

## Acceptance and test register

RED = fails on `36865247`. `test_claude_packet.py` drives the adapter, the
controller's attempt and `claude_consult.py` with a fake `claude` CLI (a
script that records its argv, environment, working directory and stdin and
answers by a behavior name); `--write-fake DIR` writes it for the controller
suites. On the baseline the adapter has no Claude packet input and the
entry point does not exist, so every new case errors; the behavior column
says whether the wrapper already behaves as the case requires.

| # | Point | Test | Behavior on baseline |
| --- | --- | --- | --- |
| A1 | under packet input Claude runs in an empty private directory, never the checkout; stdin carries the profile and packet between sentinels after the untrusted-data line, and names each skill as `/ccl-skills:<name>` | `test_claude_packet.py` | differs: the wrapper ran from the repository root |
| A2 | the argv has `--tools ""`, `--strict-mcp-config`, `--mcp-config '{"mcpServers":{}}'`, `--setting-sources ""`, `--safe-mode`, `--output-format stream-json`, `--verbose`, `--json-schema`; no `--add-dir`, no `--permission-mode`; both `CLAUDE_CODE_DISABLE_*` variables set | `test_claude_packet.py` | same |
| A3 | a help text without one of the required flags, a failing or hanging help probe refuse with `capability_missing`, cascade, and the turn never runs | `test_claude_packet.py` | same, but for `--json-schema` |
| A4 | a declared `Bash`, `Write` or `Read`, an invoked tool other than `StructuredOutput`, a non-empty or dict `mcp_servers`, `permissionMode: bypassPermissions`, `permission_denials` → `tool_boundary_violation`, not cascade; breach plus drift reports the breach | `test_claude_packet.py` | same |
| A5 | an unrecognized non-empty container or a missing `permissionMode`, alone, is `capability_missing`, cascade; a field name spelling a routing phrase does not change any class | `test_claude_packet.py`, `test_init_policy_matrix.sh` | same |
| A6 | through the controller with `CODE_REVIEW_CLIENT_ORDER=claude,kimi`: a boundary violation stops the lane and Kimi never runs | `test_review_client_order.sh` | same |
| A7 | a non-JSON line (even before a clean result), no init, an init missing `tools`, no `result`, an `is_error` result, a prompt not read to its end → never a pass; the unverifiable ones are `transport_unverifiable`, not cascade, and through the controller Kimi never runs | `test_claude_packet.py`, `test_review_client_order.sh` | differs in the word (`tool_boundary_violation`) |
| A8 | a malformed or off-schema answer is `invalid_model_output`; with a finding in it or in an assistant text block, the lane stops instead of trying the next client; exit 2 recorded | `test_claude_packet.py`, `test_review_gate.sh` | same |
| A9 | a schema-valid answer without the per-concern conclusions is a coverage failure in the controller (existing loop, now fed by the fake CLI) | `test_review_gate.sh` | same |
| A10 | timeout (its partial stream kept), Claude exiting by a signal, quota from `api_error_status` 429 or stderr and not from model text quoting quota, auth with and without `--host-remediation-attempted`, an errored envelope; each with its reason, code and cascade; through the controller quota moves to the next client and auth asks for `host_retry` | `test_claude_packet.py`, `test_review_gate.sh` | same, but the words of the timeout and interrupt reasons |
| A11 | the family comes from the launched model: implementer `claude` with the default model is refused before any process; an unknown model is refused; a Claude model in `ANTHROPIC_MODEL` is launched with `--model` and named in the payload; a GPT model there is attributed `openai` (refused under an `openai` implementer, credited as `openai` under a `moonshot` one), never `anthropic` | `test_claude_packet.py` | same |
| A12 | owner skills: an owner the profile names but the handoff omits is refused before the turn; a registry whose hash no longer matches reviews without owners (`unavailable`); with a skills-only manifest (regular file, `./skills` or `./skills/`) the plugin is loaded and the result is `established`; a symlinked manifest, one declaring hooks, none, or no `--plugin-dir` reviews without it (`unavailable`); a plugin root inside the reviewed repository without `--review-harness`, or `--review-harness` with the root outside it, is `policy_denied` | `test_claude_packet.py` | same |
| A13 | a hanging Claude under a 30 s gate deadline is killed and the gate ends inside the deadline with a timeout result | `test_review_gate.sh` | same |
| A14 | SIGTERM to the controller during the turn kills Claude's process group and emits `operator_interrupt`; the abort-leak probe still finds no orphan | `test_claude_packet.py`, `test_review_gate_abort_leak.sh` | differs: the controller died and the wrapper ran on |
| A15 | `claude_review.sh`, `run_claude_capture.py`, `classify_envelope.py`, `parse_review_json.py` are gone; no script or reference names them as runnable; the controller builds no `claude_review.sh` command; Kimi and OpenCode suites and `test_parse_probe_result.sh` pass | `test_claude_packet.py` source check, existing suites | differs |
| A16 | a passing Claude attempt has the packet payload fields and the controller result keeps its shape | `test_review_gate.sh` | differs in `provider`/`cascade_eligible` |
| A17 | a prompt over 245,000 bytes is `packet_too_large`, `invalid_input`, not cascade; a CRLF packet near the limit reaches stdin byte for byte | `test_claude_packet.py` | differs: no cap |
| A18 | a missing `review_diff_clients.py`, `parse_probe_result.py` or `concern_excerpt.py` is a `local_tool_failure` result, each paired with a control run that passes | `test_review_gate.sh` | differs |
| A19 | slice 7's Codex promises still hold through the shared helpers | `test_codex_packet.py` (renamed calls only) | same |
| A20 | `CODE_REVIEW_CLIENT_ORDER=claude` with Claude unavailable, or same-family, is inconclusive and no other client runs | `test_review_client_order.sh` | same |
| B1 | consult prompt-only: no tools, empty working directory, the question fenced as untrusted evidence; `evidence_only` with `gate_eligible: false`, `advisory: true`, `untrusted_evidence: true`, `tool_identity: code-review:no-tools`, exit 2 | `test_claude_packet.py` | same |
| B2 | consult repository: `--tools Read,Grep,Glob`, `--add-dir <repo>`, `--permission-mode plan`, cwd the repository root; reads by those tools pass the audit, a `Bash` use does not; `answer` with `gate_eligible: false`, exit 2 | `test_claude_packet.py` | same |
| B3 | findings: `findings` (repository) and `prompt_only_findings` with `source: prompt-only-advisory` | `test_claude_packet.py` | same |
| B4 | `evidence_sufficient` false or missing → `inconclusive`, `invalid_model_output`, findings kept | `test_claude_packet.py` | same |
| B5 | refusals: empty question, `--prompt-only --include-diff`, advisory flag without prompt-only, outside Git, dirty tree in repository mode, harness inside the repository without `--review-harness`, a bad timeout; an unknown flag exits 64 | `test_claude_packet.py` | same |
| B6 | the shipped consult recipes in `SKILL.md`, `references/manual-invocation-and-prompts.md` and `agents/openai.yaml` name `claude_consult.py` and each flag they pass exists in its parser | `test_claude_packet.py` | differs |

Each named property in the new tests gets a killing mutation, run in a
disposable copy and recorded in `evidence/slice-8a/validation.md`: a tool
added to `--tools`, running in the checkout, accepting a declared tool,
letting a boundary stop cascade, routing drift as a breach and a breach as
drift, skipping the verifier, consult repository mode without
`--permission-mode plan`.

Existing expectations this slice changes:

| Suite | Change | Why |
| --- | --- | --- |
| `test_review_gate.sh`, `test_review_client_order.sh`, `test_review_gate_abort_leak.sh` | the Claude stub wrapper becomes the fake `claude` CLI on the harness `PATH`; behavior names and state files stay (the fake extracts packet and profile from its stdin) | the controller no longer runs a Claude wrapper |
| `test_review_gate.sh` | the per-attempt timeout cases read Kimi's recorded timeout; the wrapper-default and normalizer probes cover two wrappers | the adapter receives a budget, not a `--timeout` flag |
| `test_codex_packet.py` | calls `packet_attempt(..., "codex", ...)` | the helper is shared |
| `test_review_client_compat.py`, `test_concern_excerpt.sh` | Claude wrapper cases removed or pointed at the controller part | the code they test moved |
| `test_init_policy_matrix.sh` | the oracle routes through the adapter | the wrapper arms are gone |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | add, run | `python3 skills/code-review/scripts/test_claude_packet.py`, `python3 skills/code-review/scripts/test_codex_packet.py`, `bash skills/code-review/scripts/test_review_gate.sh`, `bash skills/code-review/scripts/test_review_client_order.sh`, `bash skills/code-review/scripts/test_init_policy_matrix.sh`, `bash skills/code-review/scripts/test_parse_probe_result.sh`, `bash skills/code-review/scripts/test_concern_excerpt.sh`, `bash skills/code-review/scripts/test_cli_review_wrappers.sh`, `python3 skills/code-review/scripts/test_review_client_compat.py`, `bash skills/code-review/scripts/test_review_diff.sh` | adapter, controller and consult with a fake CLI |
| integration/contract | run | `make test`, `regression-heavy`, `bash skills/code-review/scripts/test_review_gate_abort_leak.sh`, `check_review_evidence_present.py` after fetching `origin/main`, the eval suite that loads `parse_probe_result.py` | envelope, register gates, the parser's other caller |
| E2E/host smoke | add, run | one `review_gate.sh` review with `CODE_REVIEW_CLIENT_ORDER=claude` on this slice's candidate under a non-Claude implementer, and one `claude_consult.py --prompt-only` and one repository consult, real Claude CLI | the CLI's real flags, init event and stream |
| manual/exploratory | not applicable | — | no rendered surface |

## Verification

Local: the layers above and the impact chain with
`CCL_SKILL_BASE_REF=origin/main`. CI: the same lanes on the PR. No deploy.

Stop conditions: a promise that can only be kept by giving the packet
reviewer a tool or the checkout; an envelope change; a test that passes only
by weakening a refusal.
