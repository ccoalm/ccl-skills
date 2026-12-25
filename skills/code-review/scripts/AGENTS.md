# skills/code-review/scripts Agent Contract

Scripts here provide the client adapters both runners use: the Codex,
Claude, OpenCode, Kimi, dsh, Gemini (Antigravity) and Grok adapters, the last
two driven over the Agent Client Protocol. The packet controller drives each
with packet input (dsh only when `CODE_REVIEW_CLIENT_ORDER` names it; Grok's
packet turn is refused until a signed-in Grok has been probed); no client
runs through a wrapper script. Claude
consultation runs through `claude_consult.py` on the same Claude adapter.

Rules:

- Preserve the packet boundary and structured output validation. A packet
  reviewer gets the packet in its prompt and no tool; arbitrary commands and
  workspace access are never permitted. A malformed, timeout, or inconclusive
  attempt is not a pass.
- **`review_diff.py` is the one runner without a packet.** Its reviewer reads
  the repository and `git diff` itself, because packet intake was where review
  calls failed (`specs/diff-first-review/plan.md`). Its boundary is the host's
  own read-only mode instead: Codex runs `-s read-only` under a private
  `CODEX_HOME` with no MCP servers, hooks or plugins, kept outside the system
  temp dir so the sandbox helper can start; Claude gets only `Read`, `Grep` and
  `Glob` with no shell (git can write files through `--output`), no setting
  sources and no MCP servers; OpenCode 2 runs `--standalone` (never the shared
  background service) with a generated `ccl-review` agent
  that denies every permission but reading, under private config/data/state/cache
  dirs with project config and plugins off, from a private empty git project,
  because OpenCode imports `.opencode/plugin` code from its project and parents,
  only after `debug config` lists no config source outside its private home,
  and with a written `auth.json` holding only the selected provider's API key,
  since OpenCode 2 imports that file into a database deleted with the run; another
  OpenCode major is skipped before launch; Kimi Code runs under a private
  home whose global tool allowlist is `Read`, `Grep`, `Glob`, without hooks,
  MCP or workspace trust. Each attempt builds its own private home and is
  read only after a clean exit, so the try-next loop carries nothing from a
  failed attempt into the verdict. The Codex reviewer may run commands inside its
  read-only sandbox, which is the one exception to the no-target-code rule
  below. The reviewer can read files the user can read and sends what it reads
  to its provider; that is the accepted trade-off. Do not
  add a write-capable tool, a shell for Claude, or inherited config to those
  four clients, and keep the result envelope that CI and the pull-request
  reminder read.
- **dsh is judged from its session record.** dsh loads the
  user's own profile, so the adapter refuses a composed config that enables a
  plugin the shipped composition (`--dump-default-config`) lacks or ships as
  another package, then overlays a private patch (shell, web,
  skills, subagents, MCP resources, agent instructions, title request,
  telemetry, session-log upload, pruner, compaction and gateway off; file
  tools read-only; sessions, storage and spill in the attempt's directory;
  the judged model pinned),
  starts it in an empty directory (it reads a `.env` from where it starts) in
  the read-only sandbox with approval policy `never`, and accepts a turn only
  when the session record shows that sandbox and policy, the prompt, the
  pinned model in every request, no tool but `glob`, `grep` and `read`
  offered or called, and one completed turn. stdout is never read for the
  verdict: its tool results are cut. Keep it out of `CLIENT_ORDER` (opt-in):
  the packet gate runs it only when `CODE_REVIEW_CLIENT_ORDER` names it. With
  packet input the patch turns the file tools off too and empties the
  persona; the patched dump must show the whole patch in force before the
  prompt goes in on stdin, and the record must show the prompt byte for
  byte, before any request, with no tool offered or used. A timed-out turn
  that started never falls back: dsh batches its record writes.
- **The ACP clients (`gemini`, `grok`) trade inherited config for a copy.**
  Neither CLI offers a credential-only home, so they load the user's own
  config, hooks and MCP servers included. Their boundary is layered instead
  (`specs/acp-visible-review/plan.md`): the runner gives them a private
  scratch copy of the candidate's regular files with no `.git`, opening every
  path component with `O_NOFOLLOW`, so it copies no symlink and reads through
  none (two links that each looked safe alone could chain out of the copy);
  each runs in its own sandbox and permission mode;
  `review_diff_acp.py` offers no `fs` or `terminal` capability and refuses
  every permission request (agents read their cwd without asking); a
  change to the copy fails the attempt and a change to the real tree voids
  the verdict. Keep every layer: live probes showed refusing permission
  requests alone does not stop Antigravity from writing, and the runner
  does not watch paths outside the copy and the candidate.
  Any stop reason other than `end_turn`, a protocol violation, or a timeout
  is never a verdict. Their live transcript stays out of the result file.
- **ACP packet input is one path (`AcpClient.run_packet`).** It runs in an
  empty workspace holding only the client's restriction, never a copy: for
  agy, a project agent with no tools whose system prompt holds a fresh packet
  word. agy falls back to its full default agent without an error when it
  cannot load the agent, so a canary turn with no candidate byte must answer
  the word, and both turns' records (`agy_record`) must show the agent's
  system prompt, no declared tool but `manage_task`, one generation, the
  whole prompt in the exact `<USER_REQUEST>` wrapper followed only by agy's
  own metadata (agy cuts long messages and still ends `end_turn`), the
  session's model less agy's effort suffix, and an answer equal to everything
  the turn streamed. Any tool request stops the lane, and a timeout after the
  prompt never falls back. A client joins only after its restriction and
  record are probed on a signed-in CLI (`packet_ready`); Grok has not been.
- **`review_agents.py` holds the user's config and the availability store.** A
  bad setting stops the run; a broken store never does. Record unavailability
  only from the fields of Orca's answer that name the error, never from text that
  can quote the candidate, and store no such text. An agent of the user's own
  never runs a built-in client's Orca agent, so no name walks around that
  client's family, consent or prompt rules.
- **The Orca host (`review_diff_orca.py`) is opt-in and weaker.** Orca starts
  its agents with their own approval settings, so read-only rests on the
  prompt and the digest check; never make it the default, and always stop or
  release every worker it starts (teardown runs under `clients.shielded()`,
  so a second interrupt waits for it), pinned to `--environment local`.
  `review_diff.py` owns the review flow (candidate, attempts, verdict, result,
  terminal output); `review_diff_clients.py` holds one adapter per CLI behind
  one interface, so a client change stays there and the flow never names a
  CLI. Both files scrub inherited `GIT_*` repository and config-routing
  environment variables through `git_environment()`. stdout stays the
  machine-readable lines, progress goes to stderr, and exit 1 means recorded
  findings only.
- **`git_env.py` holds the only list of inherited Git variables to scrub.**
  Every script in `GIT_ENV_TARGETS` (`scripts/check-repo-hygiene.py`), here and
  in other skills, keeps a function whose whole body returns
  `scrub_git_env(...)` and holds no key list of its own; the checker enforces
  both. Callers load the file by path and compile it themselves: an import
  through `sys.path` could pick up a same-named module, and an import writes
  bytecode into the installed tree. A load failure is an error (exit 2, or a
  `local_tool_failure` result from `review_gate.py`), never exit 1. A new
  script that runs Git against one named repository joins `GIT_ENV_TARGETS`
  rather than copying the list.
- **`reviewer_identity.py` is the only table of reviewer model families.**
  The controller and the diff-first runner with its Orca host read it;
  each keeps its own output words (`packet_word()` for the packet lane), so no
  envelope changes. A family comes from a model, never a client name alone,
  and for `provider/model` only the model part counts. `IDENTITY_LOADERS`,
  `IDENTITY_CALLERS` and `IDENTITY_JUDGES` in `scripts/check-repo-hygiene.py`
  reject a family table (a collection named after families that holds a
  family word), an import by name, or a caller that never calls the module.
  A new family or alias goes in the module, with a row in
  `test_reviewer_identity.py`; a new runner that judges independence joins
  those lists.
- **Packet input means the reviewer reads only the packet.** The packet
  controller drives Codex, Claude, OpenCode, Kimi, dsh and Gemini through
  their adapters (`review_diff_clients.py` `Codex.run_packet`, `Claude.turn`,
  `OpenCode.run_packet`, `Kimi.run_packet`, `Dsh.run_packet` and
  `AcpClient.run_packet`,
  `packet_attempt` in `review_gate_clients.py`), not through a wrapper: the
  prompt carries the packet, and the reviewer gets no tool at all. Claude
  runs with `--tools ""`, an empty strict MCP config, no setting sources and
  safe mode from an empty private directory, and `claude_packet_turn` audits
  its stream with `parse_probe_result.py`'s own sets (never a reason string):
  a declared or invoked tool other than `StructuredOutput`, an MCP server, an
  unsafe permission mode or permission denials is a terminal
  `tool_boundary_violation`, an init it cannot read is
  `transport_unverifiable`, and only drift alone falls back
  (`capability_missing`). A Claude stream echoes the packet, so a failed Claude
  run keeps nothing on disk. OpenCode gets the prompt on stdin (never as an
  argument, which holds at most 128 KiB) under an agent whose only permission
  is `*`/`*`/`deny`; before the prompt is sent `debug config` must list only
  private sources and `debug agents` must resolve that agent to deny every
  action (a resolved `allow` is a terminal `tool_boundary_violation`).
  `opencode_packet_turn` makes a tool or background job a terminal violation
  and an unknown event or second session `transport_unverifiable`; a verdict
  needs a last `step_finish` with reason `stop` and an exported session
  (`opencode_export_audit`) bound to the streamed id, holding one user message
  equal to the prompt and answers from the launched model only. Its malformed
  prose stops the lane unless the whole reply is a clean no-findings
  assertion, and a failed run keeps nothing on disk. Kimi runs `kimi acp`
  (the `review_diff_acp.py` transport with `packet=True`: no note appended, no
  follow-up turn, every tool request recorded) under a private home whose tool
  allowlist names no tool, because Kimi runs a read without asking; a canary
  turn with no candidate byte must show, in Kimi's own session record, an empty
  tool snapshot before the prompt is sent, and `kimi_packet_audit` judges the
  packet turn's record: any tool use is a terminal violation, a damaged record
  is `transport_unverifiable`, and a verdict needs one `turn.prompt` and first
  user context message equal to the prompt, an empty snapshot in every step,
  the launched alias in every model field, and `end_turn` followed by
  `turn.ended` and `prompt.completed`. For Codex: Keep every restriction verified from Codex itself before the turn (the
  `exec --disable hooks` and `features list` probes, `mcp list` under the
  private home printing `[]`), the empty private working directory, and the
  stream audit that makes any tool item or unknown event a terminal
  `tool_boundary_violation`. A Codex stop moves to the next client only when
  its stream could be audited (no damaged line, no dropped events) and
  nothing it said or wrote carries concern evidence; a verdict also needs the
  prompt file read to its end and a stream drained to its end. An adapter takes over a client's packet lane only
  once it is restricted as that client's wrapper was; a terminal stop stays
  terminal, the per-concern checks stay in the controller, and the attempt
  payload keeps the wrapper's fields and words. `test_codex_packet.py`,
  `test_claude_packet.py`, `test_opencode_packet.py`, `test_kimi_packet.py`,
  `test_dsh_packet.py` and `test_acp_packet.py` hold the fake Codex, Claude,
  OpenCode, Kimi, dsh, agy and Grok CLIs the controller suites use; `init_policy_matrix.py` crosses the init policy through
  `claude_packet_turn` with the parser under test.
- **`review_gate_*.py` files are parts of `review_gate.py`, not modules.**
  `CONTROLLER_PARTS` in `review_gate.py` names each part and every name it must
  define. The controller reads each part through `read_bounded_regular_file`
  and runs it in its own namespace, so moved code still calls the controller's
  helpers, and a test that replaces one of them on `review_gate` reaches the
  moved code. A part binds exactly its listed names and has no module
  docstring, which would replace the controller's `--help` text; the loader
  rejects anything else. Edit a moved function in its part, never by redefining it in
  `review_gate.py`; the structural probe in `test_review_gate.sh` rejects that,
  and holds the parts to the same no-`read_bytes`/`read_text` rule. A fixture
  that copies `review_gate.py` copies its parts too. A missing or broken part
  is a `local_tool_failure` result, never exit 1, so what `main()` needs to
  report one (`GateError`, `emit`, `load_git_env`, `read_bounded_regular_file`
  and the loader) never moves into a part.
- **Keep the probe parser runtime together.** `parse_probe_result.py`
  owns CLI and verdict ordering. `probe_envelope.py` owns strict JSON and
  envelope rules. `probe_init_policy.py` owns init and tool inspection.
  The entrypoint loads the siblings by physical file path and re-exports
  the functions the Claude adapter requires. A missing or broken sibling
  is a load failure, not a probe verdict. Copy all three files into
  installed and mutation fixtures.
- **Never pin a lane to a CLI version's vocabulary — reading it or writing it.**
  `parse_probe_result.py`
  gates on *shape*, not on field/value names: the isolation proof is the exact
  `tools` allowlist plus the tool_use scan, which no init field can bypass.
  Field-name and value whitelists were tried twice (`fast_mode_state`, then
  `capabilities`) and both times a routine CLI release took every Claude lane
  down while proving nothing. So: unknown init fields are tolerated when scalar
  or empty-container, and `agents`/`capabilities` are list-of-strings checks
  with no value vocabulary. Only `permissionMode` stays value-pinned (it widens
  what the runtime may do with no tool added).
  The write side is the same class and was missed once: config a wrapper
  GENERATES and then submits to the runtime's own validator as an admission
  precondition carries a key that release may not know, and rejecting it turns
  the whole lane off. So a generated setting that a per-invocation environment
  variable already carries is belt, not the gate — on rejection regenerate the
  strict subset without it and revalidate, unconditionally rather than by
  matching the runtime's error wording, which is the same pin relocated. Only a
  setting with no second, independent path to the same property may fail the
  lane closed, and admission must never widen on the retry.
- **Skill, command and plugin lists are vocabulary, not a boundary.**
  `slash_commands`, `terminal_slash_commands`, `skills` and `plugins` may hold
  any value and are never judged by name, shape, or origin; only `mcp_servers`
  must still be empty. A third attempt at a vocabulary boundary -- a snapshot
  of the host's own built-in names, later backed by a baseline invocation --
  turned every CLI release that shipped a new skill or command into a Claude
  lane outage. Do not add a name list, a baseline, or an "unclassifiable entry"
  class back; nothing in those lists is invocable past the pinned `tools` set.
  The same holds for the installed CCL plugin: an absent or unverifiable
  registry costs the owner-skill binding (`native_skill_binding=unavailable`),
  never the review.
- **Keep unsafe *values* out of the schema-drift class.** An unrecognized shape
  means this lane cannot verify isolation → fallback-eligible. A known field
  carrying an unsafe value (`permissionMode: "bypassPermissions"`) is a breached
  boundary → terminal. They report through different reasons and different
  buckets (`unknown_fields` vs `unsafe_values`) precisely so a real privilege
  escalation cannot inherit the drift class's softer `next_action`. Any new
  value-pinned field goes in `unsafe_values`.
- When every Claude run goes inconclusive with "unrecognized surface-shaped init
  field", the CLI added a NON-EMPTY list/dict under a name the parser does not
  know — the one shape that could carry a new invocable surface. That reason is
  fallback-eligible (`capability_missing`), not a terminal boundary violation,
  so review routes to another client meanwhile. Recipe: (1) capture a normal
  packet review's stream (the Claude adapter's turn) and diff its init event
  against the parser's known fields; do not add a separate inference probe; (2) decide
  whether the new container is a model-invocable surface — if it is, it belongs
  in the required-empty set, not the allowlist; (3) if it is host metadata, add
  the name to `KNOWN_SAFE_INIT_METADATA_FIELDS` (or give it a shape check),
  never a value whitelist; (4) add RED/GREEN fixtures to
  `test_parse_probe_result.sh` and record the RED round in the slice's own plan
  under `specs/` (see `specs/012-challenge-index-default/plan.md` under
  "Test / register coverage" for the shape); (5) full dual-track before landing.
- **A fail-closed stop must carry the evidence that justifies it.** When a lane
  refuses to cascade *because* the output may hold a real finding
  (`concern_evidence`), a boolean plus a fixed reason string is not enough: the
  operator is told a finding exists but not what it says, so the documented
  reject-and-rerun remediation runs blind and a false positive is
  indistinguishable from a real one. Emit a bounded, line-selected excerpt
  (`concern_excerpt.py`) — matched lines only, never the raw verdict, which may
  echo the packet and would widen the evidence row past the class a schema-valid
  `findings` result already persists. Wrapper run dirs are deleted on exit and the
  gate unlinks the frozen packet, so anything not in the emitted payload is gone.
  `test_concern_excerpt.sh` is the firing path; keep new stop paths covered by it.
- **Timeout diagnostics separate portable summary from sensitive raw evidence.**
  The ordinary payload may keep bounded counts/types/booleans needed to classify
  a stall, but never raw event, log, prompt, diff, session-id, credential, or model
  text. Raw transport artifacts require an explicit private diagnostic directory,
  restrictive permissions with no extended ACL, a sensitivity marker,
  caller-owned retention, and a test proving credential bindings are excluded.
  A requested owner profile alone
  does not prove a native-skill stall: require positive structured stream-part
  evidence or keep the generic timeout classification.
- Keep review and challenge lanes distinct; do not let one satisfy the other.
- Do not execute target-repo code or grant broad tools from the reviewer lane.
- Parser changes need tests with positive, finding, malformed, and inconclusive
  cases.
- A recipe step here must never cite a repo path that does not exist in this repo — for the specs/ namespace that is now machine-checked and blocking — and a step whose target is absent is not a step, because a contributor cannot run it. Backticked paths in prose are invisible to `check-markdown-links.py`,
  which resolves only Markdown inline-link destinations in tracked `*.md`; the
  gap that leaves is now closed for one namespace by
  `scripts/check-spec-references.py`, which runs in `make test` and CI and fails
  when a backticked specs/ token does not resolve. Verify each cited path
  resolves before landing, and when one is already dead, repoint it at what the
  repo does rather than creating the missing target — back-filling it fabricates
  evidence for a round nobody ran.
- **A path TEMPLATE is not written as a citation.** That checker has no
  exemption: a backticked token beginning specs/ must resolve, full stop, because
  the exemption that used to carve out angle-bracket shapes produced five
  separate bypasses and was deleted. Write a shape by naming it without the
  prefix and leaving the prefix in prose — a `<NNN>-<slug>/plan.md` file under
  specs/ — or put it in a fenced block. Keep the backticks: an unbackticked angle
  bracket is swallowed as an HTML tag when the Markdown renders.

Validation:

- `bash skills/code-review/scripts/test_concern_excerpt.sh`
- `python3 skills/code-review/scripts/test_claude_packet.py`
- `bash skills/code-review/scripts/test_init_policy_matrix.sh`
- `bash skills/code-review/scripts/test_parse_probe_result.sh`
- `python3 skills/code-review/scripts/test_opencode_packet.py`
- `bash skills/code-review/scripts/test_review_gate.sh`
- `bash skills/code-review/scripts/test_review_client_order.sh`
- `python3 skills/code-review/scripts/test_kimi_packet.py`
- `python3 skills/code-review/scripts/test_dsh_packet.py`
- `python3 skills/code-review/scripts/test_acp_packet.py`
- `python3 skills/code-review/scripts/test_review_client_compat.py`
- `bash skills/code-review/scripts/test_code_review_identity.sh`
- `bash skills/code-review/scripts/test_review_diff.sh`
- `python3 skills/code-review/scripts/test_codex_packet.py`
- `python3 skills/code-review/scripts/test_reviewer_identity.py`
- `python3 skills/code-review/scripts/test_review_diff_acp.py`
- `python3 skills/code-review/scripts/test_review_scratch_cleanup.py`
