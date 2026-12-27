# Reviewer Client Routing

Load this file when a gate-eligible `review` or `challenge` uses
`scripts/review_gate.sh`, or when diagnosing its result. `consult` remains
Claude-only.

## Order And Exclusion

The gate freezes one bounded packet and verifies its SHA-256 before and after
every attempted client. A mutation stops with `binding_mismatch` before another
client runs.

The optional clients are `claude`, `codex`, `gemini`, `grok`, `kimi` and
`opencode`. Their default order is:

```text
claude -> codex -> gemini -> grok -> kimi -> opencode
```

That is the diff-first runner's default order (`CLIENT_ORDER` in
`scripts/review_diff_clients.py`); every client in it is a packet client.
Gemini (the Antigravity CLI, `agy`) runs a project agent with no file or shell
tool in an empty workspace, proven by a canary turn before the packet is sent,
and its session record must show the whole prompt reached the model; agy cuts
a user message after about 191 KB, so a packet prompt over 190,000 bytes moves
to the next client. When its answer to the canary is its notice that the quota
is used up, the reason is `quota` (`gemini_quota`) and the next client runs.
Its family is the model its session reports. Grok is
listed but its packet turn is refused before launch (`grok_packet_unverified`)
until a signed-in Grok CLI has been probed.

Teammates who prefer another order set one local variable; a subset is valid:

```bash
export CODE_REVIEW_CLIENT_ORDER=claude,opencode,kimi,codex
```

Empty entries, duplicates, and unknown clients fail before inference. The same
variable orders the extraction lane's diff-first runner. dsh is a packet
client but opt-in: the default order leaves it out, so the gate runs it only
when the variable names it (`CODE_REVIEW_CLIENT_ORDER=dsh` alone is valid). Its
family comes from the model its profile pins.
There is no per-invocation client-order flag, provider list, model list, or
shared Kimi/DeepSeek chain.

Before inference, the gate or client wrapper excludes a known same-family
candidate and records it in `skipped_clients`. Families come from
`scripts/reviewer_identity.py`, the table the diff-first runner reads too, and
from the model, not the client name; for `provider/model` only the model part
counts. Codex is classified by its adapter (`scripts/review_diff_clients.py`)
from the model in the private home it launches with, read as TOML with a
selected `profile` resolved (no model set is Codex's default, the OpenAI
family); Kimi by the model its
`default_model` alias selects (the diff-first runner's rule; the ACP session
must report that alias before the prompt is sent and the session record must
name it after; with `KIMI_MODEL_NAME` set it is unknown), and OpenCode by the
model id that actually ran, never its provider id. Neither Codex nor Kimi
starts for a same-family run. Claude
runs the model `ANTHROPIC_MODEL` and the alias override variables select (its
own default when none is set), so the gate classifies them the same way as the
diff-first runner, skips a same-family or unknown-family Claude before launch,
and its adapter launches exactly that model with `--model` and checks again. A Claude CLI
whose model is not a Claude model gets the egress secret-scan tripwire like
any non-Claude client. A reply whose model names a family other
than the one it declares is unattributed. If a reviewer family
matches the implementer, that result is also ineligible and routing continues.
The implementer family must describe the model that produced the candidate, not
merely the host agent. This value is a caller assertion: there is no portable
cross-CLI host attestation that can prove it without adding host-specific
configuration. A false assertion can defeat same-family exclusion, so this gate
is a collaboration control for trusted local agents, not a boundary against a
hostile invoker.

Kimi's family exclusion runs before any Kimi process or private home exists.
Binary discovery and configuration-home selection are independent: a standard
binary may use a custom `KIMI_CODE_HOME`; set an absolute `KIMI_BIN` when the
binary itself must be pinned.

## Continuation Rules

A valid `passed` or `findings` result ends the lane. A client-local failure may
continue only when its wrapper marks it eligible and its `reason_code` is one
of: unavailable client/provider (including non-Claude local authentication),
quota/rate limit, timeout, missing capability, or malformed model output that
contains no concern evidence. If malformed output still contains a severity and
file/line-shaped concern, the lane stops so another client cannot launder that
finding into a pass.

Kimi gets the whole prompt at every packet size in one ACP `session/prompt`
message (`kimi acp`), never in argv, so there is no inline limit and no
chunked delivery; the session record must show that the turn received the
prompt byte for byte. The gate never synthesizes candidate-wide claims from
partitions.

`EMFILE` or `too many open files` in the stderr of a failed Kimi turn is
fallback-eligible `kimi_host_resource_exhausted` with `client_unavailable`.
It is a local CLI/runtime failure, not OAuth, provider authentication, or a
model verdict.

Packet/input/binding/tool-boundary failures are terminal. Unknown errors and
legacy inconclusive objects without machine fields are also terminal. Claude or
Kimi `auth_path_unavailable`, and Codex's exact sandbox-only in-process
app-server `EPERM` as `host_path_unavailable`, request one host rerun of the same
gate and packet with `--host-remediation-attempted`; the gate never elevates
itself. Kimi's adapter emits its code for the OAuth refresh-lock
`EPERM`/`EACCES` message, which decides before a typed auth error; after the
host rerun it becomes `auth_unavailable_after_host_retry` and may cascade. A
second Codex occurrence becomes
`host_path_unavailable_after_host_retry` and may cascade; other Codex exit-1
failures remain terminal. A different non-Claude authentication failure remains
a candidate-local provider failure and may continue to the next approved client.
An operator interrupt (`TERM`, `INT`, or `HUP`) is terminal and never starts a
different client.

The result records `client_order`, `selected_client`, `attempts`, and
`skipped_clients` with preflight/attempt/postflight stages. Exit `0` means one
fully validated review/challenge verdict; exit `2` means inconclusive. Review
and challenge remain separate lanes. `packet_sha256` identifies the gate's
frozen input and is assigned by the gate; it is not a provider-signed echo or
an attestation of transport internals.

## Invocation And Egress

```bash
scripts/review_gate.sh \
  --mode review \
  --stage build \
  --review-plan-file /absolute/review-plan.json \
  --cwd /absolute/repository \
  --base origin/main \
  --implementer-family openai \
  --allow-fallback-egress
```

This shape is a single untracked round only while the effective challenge budget is
0; at release depth, or under a risk tag that raises depth there, the gate rejects it
and requires the tracked review→challenge pair. Agent multi-round automation must
likewise open the chain on the initial review, per
[`staged-review-contract.md`](staged-review-contract.md) (Agent review chain) and
the runnable pair in
[`manual-invocation-and-prompts.md`](manual-invocation-and-prompts.md).

The plan file is optional for review and challenge; when supplied it must
satisfy [`staged-review-contract.md`](staged-review-contract.md), and when
omitted the gate synthesizes a derived default and stamps
`review_plan_source=derived-default` (`complete` mode still requires an explicit
plan). The gate freezes its controller-rendered profile alongside the candidate
and verifies both hashes before and after every attempted client.

Non-Claude egress is governed by a secret-scan tripwire. The gate scans the
frozen packet for high-signal credential material: a clean packet may egress to
any non-Claude client in the effective local order automatically, while a scan
hit denies that client (`egress_denied`) unless `--allow-fallback-egress`
approves it. The result's `egress.secret_scan` lists the categories hit (empty
when clean) and `egress.approval_flag` records whether the flag was passed.
Egress delivers both the frozen candidate and the rendered review profile,
including intent, acceptance criteria, self-review conclusions, and evidence
text. Set
`CODE_REVIEW_CLIENT_ORDER` to a subset when either artifact may go only to
specific clients. Approval must follow the data-egress rules in `SKILL.md`:
scrub live credentials, customer PII, or regulated content, or keep both
artifacts in-boundary.

## Model Ownership

The shared repository never chooses a provider or model:

- Kimi uses the user's ordinary CLI model selection and does not pass
  `--model`; its family is that of the model the `default_model` alias selects.
- Codex uses the user's ordinary CLI model selection, a selected `profile`
  included, and does not pass `--model`; its family is that model's (the OpenAI
  family when none is set), so a Codex pointed at a Claude model through a
  custom provider is Claude.
- OpenCode runs the model of the local `ccl-review` agent (`agent` or
  `agents`) when one is configured, else the top-level `model`, read from the
  user's global OpenCode config and passed with `-m`, so the run launches with
  the model that was judged. It needs OpenCode 2.4 or a later 2.x; another
  version is `client_version_unsupported` (`client_unavailable`,
  cascade-eligible), and the gate moves to its next client.

The attempt's family is that model's, by its model id (`openai/claude-opus` is
Claude). Every answer in the exported session must come from that model,
without its `#variant`; another model is `binding_mismatch`. The probes, the
run and the export share the attempt's timeout, and the run leaves 10% of it,
clamped to 3–10 seconds, for the export, so a turn that answered with a final
`stop` and then hung is still exported and its verdict recorded with
`transport_tail_timeout: true`.

To make OpenCode reviews use a different model from everyday OpenCode work,
configure only the local agent entry, using provider/model names that exist on
that machine:

```json
{
  "agent": {
    "ccl-review": {
      "model": "your-provider/your-review-model"
    }
  }
}
```

If the entry is absent, leave it absent; the wrapper deliberately does not
invent a default.

Executable discovery does not select a provider or model. The Kimi adapter
(`kimi_binary`) uses an absolute executable `KIMI_BIN` when it is set;
otherwise an absolute `PATH` entry's `kimi`, then `bin/kimi` in the source
home (`KIMI_CODE_HOME`) and in `~/.kimi-code`. A relative PATH entry is never
used; a relative, missing or non-executable `KIMI_BIN` is
`kimi_client_not_found` before any process. Operators bypass a broken
executable shim with an explicit `KIMI_BIN`.

## Client Tool Boundaries

Claude has no wrapper either: the controller drives it through its adapter in
`scripts/review_diff_clients.py` (`Claude.turn`, `packet_attempt` and
`claude_judge` in `review_gate_clients.py`), and consult through
`scripts/claude_consult.py` on the same adapter. The packet is the whole
prompt, delivered as bytes through a pipe on stdin that must be read to its last byte (Claude reopens its stdin, so a file's offset proves nothing), and Claude runs with
`--tools ""`, an empty strict MCP config, no setting sources and safe mode from
an empty private directory. It makes no separate probe or baseline invocation:
the formal turn, tried once more only after an errored review or consult turn
that left nothing to judge, is the only model call, and its stream init proves
isolation: the exact expected `tools` set, no
tool_use outside it, an empty `mcp_servers` list, and a pinned
`permissionMode`. The `slash_commands`, `terminal_slash_commands`, `skills`,
and `plugins` lists are host and plugin vocabulary, recorded and never judged:
nothing listed there is invocable past the pinned tool set, so a new built-in
shipped by a CLI release, an installed plugin's other entries, or an unfamiliar
spelling changes nothing about the verdict. The adapter requires the
`--safe-mode` flag to exist and passes it; it does not parse the flag's help
prose. `--disable-slash-commands` is passed when the CLI offers it and no
plugin is loaded, as tidiness rather than a prerequisite.

Owner-skill binding is best effort. When the controller selected owner skills,
it verifies the installed CCL registry against the profile and the adapter
loads the plugin through `--plugin-dir`; a run that did so reports
`native_skill_binding=established`. When the registry is absent, older, or
fails verification, or the CLI cannot load a skills-only plugin, Claude
still reviews the packet without owner skills and reports
`native_skill_binding=unavailable`, which the controller records as
`controller-profile` skill evidence with no natively reviewed skills. A
handoff whose owner names differ from the profile's stays a caller error
(`binding_mismatch`).

A declared or invoked tool outside the expected set, an MCP server, a
permission mode outside `default`/`plan` or permission denials invalidate the
lane and stay terminal (`tool_boundary_violation`); a damaged line, a missing
init or an init missing its isolation fields is `transport_unverifiable`, also
terminal; schema drift in an unknown non-empty container or an unverifiable
authority knob alone refuses this Claude lane but cascades as capability drift.
The routing reads `parse_probe_result.py`'s returned sets, never a reason
string, so no name the CLI reports can choose a class. A failed Claude run keeps
nothing on disk: its stream echoes the packet.
Routine built-in command or skill changes in a CLI release require no
repository update. A new tool, authority mode, or unreviewed schema may still
make the lane unavailable by design, because those surfaces can carry
capability rather than vocabulary.

Kimi has no wrapper either: the controller drives it through its adapter
(`Kimi.run_packet` in `scripts/review_diff_clients.py`, `packet_attempt` and
`kimi_judge` in `review_gate_clients.py`) over the Agent Client Protocol
(`kimi acp`, the transport in `review_diff_acp.py` with its packet switch). The
private home holds only the config subset the daily adapter carries (model,
provider and thinking settings) and links to `credentials`, `oauth`,
`device_id` and `region`, so a token refresh lands in the user's own store; no
hook, MCP server, skill, plugin or agent definition is carried, and inherited
`KIMI_*` variables are removed. Its tool allowlist names one entry,
`ccl-packet-no-tool`, which no tool has, so the model is offered no tool. Kimi
runs a read without asking for permission, so the allowlist is the boundary
and refusing ACP permission requests is not.

Before any candidate byte is sent, a canary turn (`KIMI_CANARY`) runs in the
same home and its session record must show an empty `llm.tools_snapshot` and
no tool call; otherwise the attempt is `kimi_tool_capability_unverified`
(`capability_missing`, cascade). The session must report the config's alias
(`kimi_session_model_mismatch` otherwise), and a CLI that cannot speak ACP is
`kimi_acp_unsupported`; both cascade, since no prompt was sent. The packet turn
is then judged from the ACP stream and the session record
(`sessions/<workdir>/<session>/agents/main/wire.jsonl`, found by the literal
session id and opened without following a link):

- any tool call, permission or `fs` request, `tool.call` or `tool.result`, a
  content part other than thinking or text, a non-empty tool snapshot or a
  second agent is a terminal `tool_boundary_violation`;
- a line that does not parse (repeated keys refused), a step without an empty
  tool snapshot, a compaction record, text other than what was streamed, or a
  damaged ACP line is `transport_unverifiable`;
- a verdict needs exactly one `turn.prompt` and a first user context message
  each equal to the prompt, a model equal to the launched alias in every
  record, the stop reason `end_turn` in the ACP response and the last step,
  then `turn.ended` and `prompt.completed`, and nothing after them;
- the answer is every step's text; a finding streamed or said before a failure
  holds the lane.

Failures are classified from the JSON-RPC error code (`-32000`, auth) and,
for a failed `session/prompt` only, from stderr (the OAuth refresh lock,
`EMFILE`, quota, auth) or exit 75 (`kimi_retryable_failure`); an unclassified
failure is terminal `unknown_client_failure`. A timeout after the prompt is
audited: a tool in the record is a violation, an unreadable or missing record
is `transport_unverifiable`, and only a readable tool-free record falls back
as `kimi_timeout`. A `credentials` or `oauth` entry created in the private
home during the run is `kimi_credential_dir_created` (`binding_mismatch`):
removing the home would discard that write. Owner skills need Kimi's `Skill`
tool, so owners asked for report `native_skill_binding=unavailable`. The home,
which holds the credential links and the record, is removed on every outcome,
and nothing of a failed run is kept.

Codex has no wrapper: the controller drives it through its adapter in
`scripts/review_diff_clients.py` with packet input (`packet_attempt` in
`review_gate_clients.py`). The controller builds the prompt from the frozen
profile and packet, as bytes, and Codex reads that prompt and nothing else. It
runs from a private home that carries only the model keys, the selected
provider's definition, a link to `auth.json` (checked after the run) and the
selected owner skills, in an empty private directory, with `--disable hooks`,
`--disable shell_tool`, `--sandbox read-only`, `--ephemeral`, web search off and
approval never. Selected owners come from Codex's installed registry: each must
be a structurally safe installed package, and a newer installed CCL release is
accepted by name instead of being compared byte-for-byte with an older candidate
branch. Without that registry the review runs without them and reports
`native_skill_binding: unavailable`. The adapter resolves past
a cmux launcher shim and sets the cmux hook opt-out defensively. Before the turn
it requires `exec --disable hooks --help` to succeed with output, `features list`
to show `hooks` and `shell_tool` as `false` in a supported lifecycle state, and
`mcp list --json` under the private home to print exactly `[]`; each probe has
five seconds, and every probe, the turn and the teardown end by the gate's
deadline less its headroom.
If Codex cannot initialize its in-process app-server only because the sandbox
returns `Operation not permitted`, and both its event stream and result file
remain empty, the attempt returns
`host_path_unavailable`; the controller requests one host rerun of the same
packet. The marked rerun converts the same error to
`host_path_unavailable_after_host_retry`, which may cascade. No broader exit-1
pattern receives this treatment.
The prompt reaches Codex as a file on stdin, and the file's offset after the
run must reach its end, or the answer is not credited
(`transport_unverifiable`). Its JSON event stream is audited on every
outcome, a timeout included: every line must be a JSON object (only the line a
kill cut short is excused), and only lifecycle events and `agent_message` and
`reasoning` items may appear. Any tool item (command, MCP, web, file change) or
unknown event is a terminal `tool_boundary_violation`; a damaged line or
dropped events are a terminal `transport_unverifiable`, whatever the transport
did afterwards. A timeout, quota or credential failure moves to the next client
only when no message and no answer file of the run carries concern evidence. The diagnostic that skill descriptions were shortened
to fit the skills context budget is ignored as a non-tool item at any stream
position. A hook-trust-bypass diagnostic is terminal `tool_boundary_violation`,
because host hooks execute outside the model tool-event audit. Every other
`error` item stays fail-closed even when the last-message file is valid, and the
text of every earlier agent message counts as concern evidence.

OpenCode runs under a private XDG config/data/state/cache root that is deleted
after the run. Its `auth.json` holds only the selected provider's API key,
written rather than linked; an OAuth entry is not imported. The `ccl-review`
agent's only permission is `*`/`*`/`deny`, so it can use no tool and load no
skill, and owner skills are `unavailable` on OpenCode. Before the prompt is
sent, `opencode debug config` must list only private sources and `opencode
debug agents` must resolve the agent to deny every action; a listing that
allows anything is `tool_boundary_violation`. The prompt goes on stdin. A tool
or background-job event, or a tool part in the export, is terminal
`tool_boundary_violation`; an unknown event, a second session, or an export
that is unreadable or names another session is `transport_unverifiable`.
Typed `error` events decide auth (401, 403, `provider.auth`) and quota (402,
429) anywhere in the stream, stderr only when there was none, never model
text; both stay fallback-eligible. Each run has its own root, so OpenCode
reviews run concurrently.
serialization setting.
