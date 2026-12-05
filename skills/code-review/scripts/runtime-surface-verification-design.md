# Formal-invocation runtime verification design

## Decision

Claude and OpenCode do not make a separate model request to test tool behavior.
A cooperative canary describes only that response, adds latency and cost, and
cannot turn the wrapper into a hard sandbox. Gate evidence comes from the formal
review/challenge invocation itself.

Codex follows this shape: one formal invocation that audits its own event
stream. OpenCode additionally runs the non-inference `opencode debug config`
and `opencode debug agents` commands to prove its private config and its
deny-all agent before the formal session.

Kimi is the one exception, for a reason the decision above does not cover: it
has no non-inference command that shows the tools it will offer (`kimi doctor
config` accepts a misspelled allowlist key), and its session record lists the
offered tools only once a step starts. So before the candidate is sent it runs
one canary turn with no candidate byte in it and judges Kimi's own record of
that turn (`llm.tools_snapshot` empty, no tool call), never the model's words.
The formal turn's record is audited the same way.

## Claude evidence

The formal Claude stream must contain a parseable `system/init` record. The
runtime judge requires:

- the exact expected built-in tool set (`StructuredOutput` only for schema-based
  packet modes; `Read,Grep,Glob` plus `StructuredOutput` for repository consult);
- an empty `mcp_servers` list;
- only reviewed init metadata fields and values, where `slash_commands`,
  `terminal_slash_commands`, `skills`, and `plugins` are vocabulary that may
  hold any value;
- no tool invocation outside the expected set;
- a structurally clean result envelope with no error, API status, permission
  denial, auth, or quota signal.

Missing init evidence, malformed JSONL, unknown fields, unexpected tools, and
permission denials fail closed. The Claude adapter (`review_diff_clients.py`,
`claude_packet_turn`) reads those sets, never a reason string, and the packet
controller or `claude_consult.py` then validates the answer against its schema.

## OpenCode evidence

Before inference, `debug config` must list only the private config, and `debug
agents` must resolve the `ccl-review` agent to a `*`/`*` deny followed only by
denies, so every action is denied; a resolved `allow` is a boundary violation.

The formal run gets the prompt on stdin. Its event stream must hold only turn
events of one session, no tool or background job, and end in a `step_finish`
with reason `stop`. The export of that session must hold one user message equal
to the prompt, answers from the launched model only, and a last answer finished
with `stop`. No probe session or probe export exists.

## Verification

- `test_claude_packet.py` asserts the exact argv and runtime surface of the
  Claude adapter's packet and consult turns.
- `test_parse_probe_result.sh` exercises the stream-init and tool-use judge.
- `test_opencode_packet.py` asserts the OpenCode adapter's argv, deny-all agent,
  stream and export audits, and that concurrent packet turns use their own
  private roots and export their own sessions.
