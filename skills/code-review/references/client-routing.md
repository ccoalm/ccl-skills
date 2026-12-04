# Reviewer Client Routing

Load this file when a gate-eligible `review` or `challenge` uses
`scripts/review_gate.sh`, or when diagnosing its result. `consult` remains
Claude-only.

## Order And Exclusion

The gate freezes one bounded packet and verifies its SHA-256 before and after
every attempted client. A mutation stops with `binding_mismatch` before another
client runs.

The optional clients are `claude`, `kimi`, `opencode`, and `codex`. Their default
order is:

```text
claude -> codex -> kimi -> opencode
```

Teammates who prefer another order set one local variable; a subset is valid:

```bash
export CODE_REVIEW_CLIENT_ORDER=claude,opencode,kimi,codex
```

Empty entries, duplicates, and unknown clients fail before inference. The same
variable orders the extraction lane's diff-first runner, so the gate accepts
that runner's own clients (`dsh`, `gemini`, `grok`) in it and passes over
them; a list naming none of the four packet clients fails before inference.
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
`default_model` alias selects (the diff-first runner's rule, checked again on
the config the run launches with; with `KIMI_MODEL_NAME` set it is unknown),
and OpenCode by the
model id that actually ran, never its provider id. Codex never starts for a
same-family run, and Kimi refuses one in its wrapper, before inference. Claude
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

Kimi performs this family exclusion before it creates or seeds a private runtime
home. A runtime copy or permission failure is client-local `client_unavailable`
and may continue to the next configured reviewer after cleanup.
Binary discovery and configuration-home selection are intentionally independent:
a standard binary may use a custom `KIMI_CODE_HOME`; set an absolute `KIMI_BIN`
when the binary itself must be pinned.

## Continuation Rules

A valid `passed` or `findings` result ends the lane. A client-local failure may
continue only when its wrapper marks it eligible and its `reason_code` is one
of: unavailable client/provider (including non-Claude local authentication),
quota/rate limit, timeout, missing capability, or malformed model output that
contains no concern evidence. If malformed output still contains a severity and
file/line-shaped concern, the lane stops so another client cannot launder that
finding into a pass.

Kimi keeps composed prompts up to `MAX_INLINE_PROMPT_BYTES` inline. Larger
packets, up to the wrapper's global packet limit, use a private explicit agent
that exposes only a generated stdio MCP server's
`read_packet(byte_offset, max_bytes)`. Candidate bytes never enter the agent
system prompt or process argv. The tool accepts no path, rechecks the frozen
packet SHA-256 on every call, and returns UTF-8-safe chunks with exact byte
ranges until the parser proves complete coverage. The parser verifies every
chunk body against the frozen packet bytes, so even a physical line larger than
one bounded 48 KB tool result remains reviewable without trusting claimed
offsets. Non-UTF-8 large packets still degrade before alternate delivery. The
gate never synthesizes candidate-wide claims from partitions.

`EMFILE` or `too many open files` from either Kimi preflight or the formal run is
classified as fallback-eligible `kimi_host_resource_exhausted` with
`client_unavailable`. It is a local CLI/runtime failure, not OAuth, provider
authentication, or a model verdict.

Packet/input/binding/tool-boundary failures are terminal. Unknown errors and
legacy inconclusive objects without machine fields are also terminal. Claude or
Kimi `auth_path_unavailable`, and Codex's exact sandbox-only in-process
app-server `EPERM` as `host_path_unavailable`, request one host rerun of the same
gate and packet with `--host-remediation-attempted`; the gate never elevates
itself. Kimi emits its code only for an exact pre-inference OAuth refresh-lock
`EPERM`/`EACCES`. A second Codex occurrence becomes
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
the runnable pair in this skill's `SKILL.md`.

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
- OpenCode runs the `ccl-review` agent without `--model`. A local
  `agent.ccl-review.model` wins when configured; otherwise OpenCode selects
  its ordinary default. This lane drives OpenCode 1's CLI (`run --dir`,
  `debug agent NAME`, top-level `export`), which OpenCode 2 does not have: an
  OpenCode 2 is refused, after the input checks and before any other OpenCode
  call, as `opencode_version_unsupported` (`client_unavailable`,
  cascade-eligible), so the gate moves to its next client. OpenCode 2 reviews
  through the diff-first runner's adapter, and this lane moves onto that
  adapter in `specs/review-runner-convergence/plan.md` slice 8.

`opencode debug agent ccl-review` returns the agent's configured model or
`null`; it is not a general default-model resolver. The wrapper therefore binds
the exported review session's actual provider/model. When debug reports a
configured model, the export must match it. Every assistant message must remain
on the same actual provider/model. The local boundary probe uses at most 60
seconds of the controller-granted wrapper timeout, and its elapsed time is
charged against later run, retry, and export calls. Each call receives only the
remaining wrapper timeout. Model runs also reserve 10% of the original budget,
clamped to 3–10 seconds, so a completed session still has bounded time to export
the verdict after a run-tail timeout. Timeout-tail recovery additionally
requires the export's final assistant message to contain the exact frozen set
of required concern conclusions; an ordinary stop/sentinel without that bound
coverage remains a timeout. Legacy calls with no frozen concern set therefore
never recover a verdict from exit 124.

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

Executable discovery does not select a provider or model. The Kimi wrapper
uses an absolute executable `KIMI_BIN` when explicitly set; otherwise it checks
`PATH`, `$KIMI_CODE_HOME/bin/kimi` when configured, and finally
`~/.kimi-code/bin/kimi`, the standard Kimi Code install path. Every resolved
path must be absolute and executable before the wrapper changes workspace. A
relative PATH hit is ignored and discovery continues to the validated home
candidates; an explicit relative, missing, or non-executable `KIMI_BIN` fails
before inference. An executable PATH hit keeps normal shell precedence;
operators bypass a broken executable shim with explicit `KIMI_BIN`.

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

Kimi retains the user's credentials and ordinary provider/model settings by
seeding a private writable runtime home from the validated source home. Session,
log, history, telemetry, update, workspace-index, binary, hook, MCP, plugin,
skill, agent, and `AGENTS.md` inputs are excluded so the formal reviewer cannot
inherit executable extensions. Controller-selected native skill names must
match the package-name grammar before they can enter the generated agent body.
The `credentials/` and legacy `oauth/`
directories are never copied: each validated one is linked back to its
user-owned path, because the CLI persists OAuth credentials with an atomic
tmp/fsync/rename write and uses the legacy path for cross-process refresh
locking. A private copy or private lock would silently discard rotation or
split mutual exclusion. A
validated home without a credential directory
(configuration-marker-only) has no credentials to rotate, and the
non-interactive review lane cannot complete an interactive OAuth login, so
nothing credential-bearing is lost there. The wrapper never creates
credential directories in the user's home; a validated home with only one of
the two directories links that directory alone. If the CLI then writes the
sibling path during the run (a legacy-token migration between credential
paths), the write lands in the discarded runtime home and the run is
terminal `kimi_credential_dir_created` on a writable home — deliberately
loud, with the operator remediation of running the CLI once interactively so
the migration persists before re-running the review — and cascade-eligible
`client_unavailable` on a non-writable home, where the write was never
persistable. A symlinked `credentials/`
or `oauth/` entry is resolved to its real directory and the runtime name
links to the resolved path, so a relocated credential store keeps working
provided the home is still independently recognizable as a Kimi home — the
entry marker gate accepts only a kimi/moonshot `config.toml` marker or a
`kimi-code*` marker file under a non-symlinked credential directory, so a
home whose only marker sits behind the relocated symlink fails
`invalid_kimi_home` and cascades before the resolve-and-link phase; a
resolution outside the source home must point at a credential-shaped tree (a
non-linked `kimi-code*` or `mcp` entry), and an entry that is a regular file
or a symlink that does not resolve to a real directory is rejected before
inference as fallback-eligible `client_unavailable` rather than silently
omitted. Binding integrity is verified before run-failure classification,
matching the packet-mutation check: a replaced or missing credential link, a
drift toward more permissive bits on the linked directory, or an unlinked
credential entry (a file, directory, or symlink) created during the run is terminal
`binding_mismatch` against the exact seed-time recorded link set, even when
the run itself fails for a recoverable reason. The wrapper never chmods
user-owned credential state: it cannot distinguish a session fault from a
deliberate concurrent user change, so a drift toward more permissive bits is
reported terminally as `kimi_credential_mode_loosened` and remediation is
left to the owner, while a tightening or same-permissiveness difference is
cascade-eligible `kimi_credential_mode_changed` and never reverted. Mode
comparison machinery failure is checked again with an independent shell bitmask:
confirmed loosening stays terminal, confirmed non-loosening is cascade-eligible
`kimi_credential_mode_check_failed`, and an unclassifiable fallback is terminal.
Mode
verification covers the top-level credential directory only; nested
directory modes and file content stay inside the trusted-input boundary. A
post-run credential scan that itself fails (an unreadable subtree) is
cascade-eligible `kimi_credential_scan_failed`, not a binding replacement. Known
residuals, accepted by the risk owner at landing: the loose-file baseline is
newline-delimited, so a credential filename itself containing a newline can
misattribute the baseline (such names are outside any realistic credential
configuration); and a resolution fault while seeding an ordinary entry is
reported as `kimi_runtime_home_copy_failed` (correct cascade classification,
imprecise reason label). The
created-directory case is gate-terminal by design, not cascade-eligible: a
packet-only review lane has no legitimate path that writes fresh OAuth
credentials, so a new credential directory is both anomalous and
unpersistable, and crediting that run would report a silent credential loss
as green; the valid review result is deliberately discarded with it. On a
non-writable source home the same artifact is instead cascade-eligible
`client_unavailable`, because the write was never persistable there.
Cleanup
never follows the links or repairs permissions through them. Content inside the linked store is
a trusted-input boundary exactly like the OpenCode `auth.json` link: the
wrapper deliberately keeps no snapshot, because restoring one could revert a
legitimate rotation. Non-credential mutable runtime state never
requires writes to the source home. The source must be a directory with a
non-symlink Kimi-specific
marker: `config.toml` with a Kimi/Moonshot `default_model`, provider, or model
entry, a bare `default_model` paired with a Kimi/Moonshot `base_url`, or a
non-symlink `credentials/kimi-code*` or `oauth/kimi-code*` file.
Comments and unrelated free text do not count. A missing, uninitialized,
or broad unrelated path fails this client before copying or inference and remains
eligible to continue to the next configured client. Top-level symlinks are never
seeded into the private runtime home. Recursive copies preserve nested symlinks
without dereferencing their targets and preserve regular-file source modes;
owner-write repair applies only to real directories, not regular files or symlink
targets. The wrapper registers removal of the private home before
seeding, restores removal access on real runtime directories during cleanup,
including partial copy failure and trappable signal paths, and emits at most one
terminal inconclusive result when those paths overlap. `SIGKILL`
or a host crash cannot run cleanup and may leave the private home in `TMPDIR`;
operators treat that as infrastructure cleanup evidence, never review success.
The formal run removes inherited hooks, permissions, MCP, plugins, skills,
agents, and workspace instructions from the private runtime. Its generated
config preserves only provider, model, and thinking settings, then installs a
non-matching global tool allowlist for no-tools delivery. `kimi doctor config`
validates that config. For both inline and MCP delivery, a bounded cooperative
probe attempts forbidden Read/Glob/Grep calls and rejects any observed tool
activity before candidate content is sent; MCP's one packet reader remains
separately constrained by the generated agent, server, and formal parser.

Packets at or below 16 KB stay in the no-tools prompt. Every larger packet uses
a mode-0600 explicit agent whose frontmatter enables only
`mcp__code_review_packet__read_packet`; candidate bytes remain in the private
packet file rather than gaining system-prompt authority. Generated MCP config
binds its pathless server to the one private packet path and hash. The wrapper
hashes the frozen packet and every generated agent/MCP artifact before and
after inference.
It also executes the server's packet validation before Kimi starts, including
the UTF-8 chunk bound. The agent/MCP user prompt never reveals the packet
receipt; the reviewer must obtain it from the packet tail. Mutation is terminal
`binding_mismatch`.

The stream parser accepts only safe Kimi metadata and final assistant text for
no-tools transports. MCP delivery additionally accepts only the exact pathless
tool schema and packet-matching byte chunks; arbitrary paths, other tools, and
incomplete coverage are terminal. A verdict is accepted only when its first
line echoes the packet-specific receipt and the remaining text matches the
review contract. Pre-inference setup and the capability probe are charged
against the controller-granted lane budget, and the probe itself is capped at
60 seconds. MCP review receives
the remaining budget up to the wrapper's 1200-second ceiling; inline
review is additionally capped at 120 seconds because its bounded prompt remains
visible in process argv. Both
use a one-second forced-kill grace; a deadline timeout may cascade, while an
early process signal remains terminal operator interruption. Generated-config or
unsupported explicit-agent input failures remain explicit inconclusive results.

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

OpenCode uses a private XDG data/state runtime for logs, sessions, and state.
Only `auth.json` is linked to the user's normal credential file so a rotated
OAuth refresh token is not stranded in a deleted private copy. The link is
checked after every public debug/run/export command; replacement is terminal.
The temporary `ccl-review` agent denies every built-in, plugin, and MCP tool by
wildcard, then permits native skill loading only for the controller-selected
skill names. The complete diff is already attached to the prompt, so workspace
read/glob/grep access is neither needed nor available. The debug-agent boundary
must resolve with `skill` as the only enabled capability when owner skills were
selected; a zero-owner run requires `skill` to remain disabled. The parser gets
that controller-owned expectation explicitly, so it cannot weaken an
owner-aware run. OpenCode's inert `invalid` pseudo-tool may also be present
because it only reports rejected tool calls. Boundary proofs, event streams,
exports, and stderr stay outside the agent project directory.

If `opencode run` reaches its deadline but the public session export already
binds the same session/provider/model, the event stream itself ends with a
matching `step_finish`/`step-finish: stop`, and the export contains the same
final stop plus schema-valid review text, the parser accepts that verdict and
records `transport_tail_timeout: true`. Export-only completion or any other
incomplete evidence remains a timeout and may
retain only the existing bounded, explicitly requested diagnostic evidence.
HTTP 401/402/429 provider errors can arrive anywhere in a multi-event stream
while stderr stays empty. The wrapper examines the entire bounded stream, so a
later unrelated error cannot erase an earlier authentication, quota, or billing
failure. Those failures remain fallback-eligible instead of becoming terminal
`transport_unverifiable`.

The OpenCode debug-agent surface is a mandatory local structural check; it does
not invoke a model. OpenCode has no separate behavior-canary request. The formal
review session and its export are the only model inference path.

OpenCode calls use separate project/event/export and private XDG paths, so they
run concurrently. The wrapper does not create a shared process lock or expose a
serialization setting.
