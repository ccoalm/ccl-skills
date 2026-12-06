# Slice 8f: Grok probed for packet input

Slice 8e ([slice-8e.md](slice-8e.md), "Grok") put Grok in the packet gate's
client list but refused its packet turn before launch
(`grok_packet_unverified`). Three things about Grok had not been observed:
which tools it offers under a restriction, whether it cuts a long prompt, and
what its session record holds. This slice observes them and decides whether
to drop or narrow the refusal.

Result: **the refusal stays.** Grok can run with no tool at all, and its
record shows what the model received, including a cut of the prompt. But
Grok reads any file the prompt names with `@<path>` and attaches the file's
text to the model request, with no tool call. No flag, deny rule,
sandbox profile or prompt shape that fits a packet turns this off. A packet is
the candidate's own text, so a candidate could have Grok send any readable
file to the model before any check can act. On the probe host that included
`/proc/self/environ`, which holds the API key. The packet gate's promise is
that the reviewer reads only the packet, so Grok cannot take packet input.

Baseline: `6cd9f1ed` (`main` after slice 8e, PR #279).

## Probes

The probe scripts are not committed; they stay in the session scratch
directory. Their request payloads and fixtures are described in
[evidence/slice-8f/validation.md](evidence/slice-8f/validation.md) so the
probes can be rebuilt. They drove grok 1.0.104 (`@xai-official/grok`, npm
global) over ACP with `review_diff_acp.run(..., packet=True)`, in two setups:

- **Fake endpoint.** A fresh temporary `HOME`, a dummy `XAI_API_KEY`, and
  `GROK_XAI_API_BASE_URL` pointed at a fake xAI service on a loopback port. The
  fake logged every request body and answered in the Responses and Chat
  Completions stream formats. Everything ran inside `unshare -rnm`: loopback
  only, with `/etc/resolv.conf` bound to a loopback DNS sink that logs query
  names.
- **Live.** The development gateway's xAI channel
  (`GROK_XAI_API_BASE_URL=https://api.umodelverse.ai/v1`). The key came from
  the gateway's configuration and went only into the child's environment.
  Telemetry, Mixpanel, error reporting, feedback and the auto-updater were
  switched off by their `GROK_*` variables, and `HTTPS_PROXY` pointed at a
  logging CONNECT proxy. There were two turns.

Results, with commands and counts in the validation file:

| # | Question | Observed |
| --- | --- | --- |
| 1 | requests per ACP turn (headless `grok -p` the same) | `GET /v1/models`, `GET /v1/api-key`, `GET /`, then three `POST /v1/responses`: a session title (the first ~7 KB of the prompt), the turn, and a "dashboard line" summary that carries the prompt and the answer. Under `grok -p`, a model the endpoint lists but grok does not know went to `/v1/chat/completions` |
| 2 | other connections | fake endpoint: no DNS query at all. Live: every CONNECT the proxy saw went to `api.umodelverse.ai:443`, and every grok socket in the 0.3 s `ss` samples went to the proxy. A short direct connection between samples, or one by IP address, would not have been seen (no `strace` on the host) |
| 3 | tools under `agent stdio` by default | 26: shell, `read_file`, `write`, `search_replace`, `list_dir`, `grep`, subagents, schedulers, `web_search`, image and video generation, `search_tool`/`use_tool` (MCP) and others |
| 4 | top-level `--tools` and `--disallowed-tools` before `agent` | **silently ignored** under `agent stdio`: the same 26 tools, no warning |
| 5 | `agent --agent-profile <file>` with `tools: todo_write` and `disallowedTools: todo_write, search_tool, use_tool` | `tools: []` in the request, and `tool_definitions.json` in the record is `[]`. `tools: []` alone keeps all 26; `tools: todo_write` alone keeps the two MCP meta-tools |
| 6 | `promptMode: full` in the profile | the system prompt is the profile's body exactly; `extend` (the default) appends it to grok's own prompt |
| 7 | a missing profile path, or frontmatter grok cannot parse | grok exits 1 before `initialize` answers (`--agent-profile path ... No such file`, `failed to parse agent definition`): no silent fallback |
| 8 | canary with a nonce only the profile holds (live, `grok-4.7`) | answered the nonce, `end_turn`, no tool call; that session's record: `tool_definitions.json` `[]`, the assistant entry equal to the streamed answer, its `model_id` the session's model |
| 9 | other context the model receives, empty home | a `<user_info>` message (OS, shell, workspace path, date, and a `<rules>` block holding one rule grok ships by default) and a `<system-reminder>` listing grok's bundled `deep-research` workflow; the prompt arrives as `<user_query>\n` + prompt + `\n</user_query>` |
| 10 | the same with a seeded home | text from `~/.grok/AGENTS.md`, `~/.grok/rules/*.md`, `~/.claude/CLAUDE.md`, `~/.claude/rules/*.md` and the name and description of a skill in `~/.claude/skills/` reach the request under the no-tool profile; `~/.agents/AGENTS.md` does not |
| 11 | the session record | `$HOME/.grok/sessions/<cwd, percent-encoded>/<session id>/`, the directory named by the ACP session id: `chat_history.jsonl` (system, the user messages, `reasoning`, the assistant message with `model_id`), `system_prompt.txt`, `tool_definitions.json`, `prompts/`, `summary.json` (sandbox profile and whether it was enforced). Each probe's record held what its request held, the cuts and attachments of rows 13–15 included. Retries were not provoked, so whether a retried generation leaves its own entry is unobserved |
| 12 | prompts of 62,721 / 94,070 bytes (ASCII, LF), and one of 89,025 bytes mixing CRLF, lone CR, CJK, U+2028, tabs and edge spaces | arrived whole, byte for byte, in the request and the record |
| 13 | prompts of 104,535 / 125,442 / 200,040 / 500,043 / 1,000,045 bytes | **cut**: the model gets about the first 92–99 K characters, then a note that the rest "is saved verbatim in" `.../prompts/prompt_0.txt` and an instruction to read the missing lines from it. The turn still ends `end_turn`, exit 0 |
| 14 | CR in the prompt: CRLF and a lone CR, in a 32-byte prompt | kept: the request holds the prompt byte for byte. Inside a `resource` block CR does become LF (row 20) |
| 15 | `@/etc/hostname`, `@/proc/self/environ`, `@<file under /tmp>`, `@~/.grok/config.toml` in the prompt | **each file is read by grok itself and attached** to the user message as `<attached_files><file_contents path=... isFullFile="true">`; no tool call, no ACP tool update, no permission request. `/proc/self/environ` put the API key into the request. `@inside.txt` (missing), `file:///etc/hostname` and `[x](/etc/hostname)` attached nothing |
| 16 | row 15 under `--sandbox read-only`, `strict`, `minimal` | the same four files attached. Under `strict` the record's `summary.json` says `enforced: true`: the sandbox does not cover this reader, or the profile allows these paths |
| 17 | row 15 with `--deny Read`, `--deny 'Read(/**)'`, or `permissionMode: dontAsk` in the profile | still attached. Whether these rules govern ordinary tool calls was not probed |
| 18 | `session/prompt` with `_meta: {"verbatim": true}` | drops the `<user_query>` wrapper and still attaches the files |
| 19 | the packet as an ACP `resource` block instead of `text` | no mention is read, but the text comes back line-numbered (`1→...`), and a resource over about 5,000 estimated tokens (~13.6 K characters) is skipped: the model gets `skipped="true" reason="file too large ... Use read_file tool"`, and the text is spilled to `/tmp/grok-test-sessions-<pid>/pasted/` |
| 20 | a 200,040-byte packet as 16 resource blocks of 12,000 characters (one run; the blocks were sent with their CRs) | blocks 1–5 arrived whole but with CR turned into LF, block 6 arrived cut to 10,305 characters while still marked `isFullFile="true"`, blocks 7–16 were dropped silently: 69,817 of 185,172 characters; `end_turn` |
| 21 | row 15 live (`grok-4.7`) with a synthetic file holding a random word | the model answered the word; no tool call; `tool_definitions.json` `[]` |

## What would release the refusal

| Condition | Status |
| --- | --- |
| R1. The reviewer runs with no file or shell tool, proven before any candidate byte and again for the packet process | **met as observed**: a profile with an empty tool set (row 5), a nonce canary whose record shows no declared tool (row 8), and a missing or bad profile fails loudly (row 7). An adapter would audit `tool_definitions.json` and the system prompt for both the canary and the packet session, as 8e does for agy |
| R2. The record binds the answer to the generation that produced it: the declared tools, the system prompt, the user message that generation received, and one answer equal to the stream on the session's model | **open**: in the turns observed (rows 8, 11) the record held one assistant entry, equal to the streamed answer, with the session's model. But it keeps one entry per message, not per request, and retries were not provoked. A retry that sent a shortened prompt might leave the original user entry and only the final answer, so the record alone does not yet show what the answering generation received. Settling it needs probes that force a retry both before and after a generation has started streaming (the fake endpoint refusing the first request, and cutting its first stream midway), capture every request, and show whether the record identifies the request that produced the accepted answer |
| R3. The model receives the packet byte for byte, or the turn is never a pass | **met with a size cap**: prompts up to 94,070 bytes arrived whole, CR included (rows 12, 14); larger ones are cut (row 13), and the cut shows in the record, so a record audit refuses the turn. To let the next client take a larger packet instead, an adapter would refuse a packet over a cap under 94,070 bytes before launch, as 8e's 190,000-byte agy cap does |
| R4. Nothing outside the packet leaves in any request: the client reads no file named in the prompt, or the packet can be sent in a form it does not read | **not met**: `@<path>` is read and sent with no tool call (rows 15, 21), in the turn request and again in the dashboard-line request (row 1). The flag, deny-rule and sandbox routes all failed to stop it (rows 16–18). The only form it does not read held ~13.6 K characters per block and, in one run, delivered five blocks whole, one cut and ten not at all, silently (rows 19–20). The record shows the attachment, so an audit could refuse the turn, but only after the file has gone to the provider. A release probe must account for everything grok sends from launch to exit: every request to the endpoint (title, turn, dashboard line) and any connection to another destination, observed in a network namespace whose only route is a logging endpoint. Allowed in a request are the authorization header, grok's fixed request fields, the profile's system prompt, grok's own context (row 9, once R5 holds) and the packet; anything else fails |
| R5. No local instruction text reaches the reviewer beyond grok's own fixed context | **not met as probed**: the user's grok and Claude-compatible rule files and skill listings enter the request under the no-tool profile (row 10). A private grok home, or the compatibility scans switched off, would have to be shown to remove them |

R4 alone keeps the refusal; R2 and R5 are open as well. Narrowing the
refusal to packets with no `@` mention was rejected: every unified diff has `@@` hunk headers, and grok's mention syntax
is not documented. A filter would have to guess every form grok accepts,
and one missed form sends a readable file, the API key included, to the
provider. Releasing Grok needs one of:

- a grok option, honored under `agent stdio`, that turns off `@` file
  attachments in prompts. The probe that shows it is row 15 attaching
  nothing to any request;
- or a prompt form that grok does not parse for mentions and that carries,
  byte for byte, every packet up to a per-client cap. A packet over the cap
  would move to the next client, as for agy.

Either one then needs R2 and R5 settled, R3's cap, and the adapter 8e
describes for agy: the launch command (`agent --agent-profile <workspace file> --no-leader
stdio`, profile as in rows 5–6), a record reader for `chat_history.jsonl` and
`tool_definitions.json`, and the canary.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` (slices table, Layering), `slice-8e.md` ("Grok", "Verification", A20), `evidence/slice-8e/validation.md`; this file |
| Scope | this file and `evidence/slice-8f/`; `plan.md` slices table row 8f; `slice-8e.md` "Grok" and "Verification" point here |
| Out of scope | any change to the refusal, the controller, the ACP transport, Grok's daily path; the user's grok settings and credentials; committing the probe scripts (they stay in the session scratch directory). The `Grok` class comment in `review_diff_clients.py` still gives 8e's reason (nothing observed on a signed-in CLI). It is left for the next slice that changes Grok's code: the impact-chain gate requires a RED-baseline row with a changed test for any code edit, and a comment has no behavior to make RED |
| Implementation owner | `python-service-dev` (loaded); no code changes |
| Delegation | `local`: one sequential probe line, nothing independent to split |
| Visible UI | no rendered surface; for a caller of `review_gate.sh`, nothing changes: a Grok packet attempt is still `grok_packet_unverified`, cascade, nothing launched |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`, since the decision keeps a gate refusal; `security-review` (change arm): a read outside the packet with no tool call, keeping the refusal is the security decision, read-only first pass only; `external-integration`: probes against a fake endpoint, two live turns on the development gateway |
| Test-case first | behavior-neutral: no case is RED on the baseline. A20 (`test_acp_packet.py`, `test_review_client_order.sh`) pins the kept refusal and is rerun |
| Artifact class | `spec/plan` and `status sync` |

## Security questions

1. Caller-controlled inputs: the packet (the candidate's text, including any
   `@<path>`), the caller's environment (the ACP child inherits it minus Git
   routing, so an exported `XAI_API_KEY` reaches grok), the user's grok and
   Claude-compatible configuration.
2. Blast radius if Grok took packet input: any file the grok process can
   read, `/proc/self/environ` included, sent to the model provider and
   possibly quoted back into a review result.
3. Trust root: none can be placed before egress. The attachment shows only in
   grok's own request and record, after it is sent.
4. Negative case: a working `grok` on `PATH` with
   `CODE_REVIEW_CLIENT_ORDER=grok` never receives a prompt (A20, rerun, and
   the controller run B3).

## Acceptance and test register

| # | Point | Test or evidence | Baseline |
| --- | --- | --- | --- |
| B1 | each probe row above is backed by the recorded runs, payloads and counts | `evidence/slice-8f/validation.md` | — |
| B2 | the refusal is unchanged: a Grok packet attempt is `grok_packet_unverified`, cascade, the fake saw no launch; without grok, `grok_client_not_found` | A20: `python3 skills/code-review/scripts/test_acp_packet.py`, `bash skills/code-review/scripts/test_review_client_order.sh` | pass-existing |
| B3 | through the real controller with the real grok 1.0.104 on `PATH`, `CODE_REVIEW_CLIENT_ORDER=grok` is inconclusive: the first attempt's reason is `grok_packet_unverified`, no grok process starts, and grok writes no session | one `review_gate.sh` review of this slice's candidate, run with a dummy key and a dead loopback endpoint (below) | live |
| B4 | the repository gates hold | `make test`, the CI `repository-gates` run steps, `check_review_evidence_present.py` after fetching `origin/main` | pass |

B3 runs with a dummy key and an endpoint nothing listens on, not the gateway
key. This candidate's own text names `/proc/self/environ` with `@`, so if the
refusal had regressed, a keyed run would have sent the key to the provider.
With the refusal in place no grok process starts, so a real key would prove
nothing more.

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | run | `python3 skills/code-review/scripts/test_acp_packet.py`, `bash skills/code-review/scripts/test_review_client_order.sh` | A20 pins the kept refusal |
| integration/contract | run | `make test`, the CI `repository-gates` steps, `check_review_evidence_present.py` | repository and evidence gates |
| E2E/host smoke | run | B3 | the refusal through the real controller with grok installed |
| manual/exploratory | run | the probes above | the deferred observations of slice 8e |

## Changes from the plan review

`evidence/slice-8f/plan-review.json` (Codex, 11 findings) on `6b5c0da2`;
dispositions in the validation file. The sections above include:

- the loopback endpoints are described rather than written as URLs, which
  the public-sanitization gate refuses;
- R1 and R2 cite the live canary's record (declared tools, answer, model) and
  state what was not observed (retries);
- R3 needs a pre-launch size cap (the CR rewrite the plan review asked
  about turned out to be the probe's; see the challenge below);
- R5 is new: a seeded home showed rule files and skill listings entering the
  request;
- B3 runs without the gateway key;
- rows 1, 2 and 17 say which route each observation came from and what the
  socket sampling cannot see; the release form takes a per-client cap;
- slice 8e's "Verification" now points here. The adapter comment is left
  as it is (Boundary record, Out of scope).

## Changes from the challenge

`evidence/slice-8f/challenge.json` (Codex, 6 findings) on `a673b5e4`;
dispositions in the validation file:

- the evidence names are marked `(external)` one by one, which the evidence
  gate requires;
- row 14 is corrected: grok keeps CR. The probe script had read the fixture
  in text mode, so the earlier "CR becomes LF" came from Python, not grok;
- row 20 records which resource blocks arrived and how;
- R2 is open: the record keeps one entry per message, and retries were not
  provoked;
- R4 covers every request grok sends in a turn, the dashboard line included;
- slice 8e's "Grok" section and the plan row name every open condition.

## Changes from the delta review

`evidence/slice-8f/delta.json` (Codex, 6 findings, none P0 or P1) on
`96888443`, the last external review; each was settled by a probe or the
probe scripts' source, recorded in the validation file:

- R2's retry probe covers a retry after streaming has started;
- R4 accounts for every destination until grok exits, and names what a
  request may carry besides the packet;
- row 12 adds an 89,025-byte packet with mixed line endings that arrived
  byte for byte, so R3's cap holds for such text;
- row 20's total is 69,817 characters, and its blocks were sent with CR.

## Follow-up outside this slice

The daily Grok path (`review_diff.py`, `AcpClient.run`) puts candidate text
into Grok's prompt: the list of untracked paths. A path such as
`@/proc/self/environ` (a directory named `@` holding `proc/self/environ`)
would be read by the mention reader row 15 shows. That path also passes the
whole user environment to the agent. Whether a daily Grok review can be made
to attach a file this way is a separate defect check for that path.

## Verification

Local: the layers above. CI: the same lanes on the PR. No deploy. The live
Grok packet review the plan deferred stays deferred, for the reasons R2, R4
and R5 give, not for want of a signed-in grok.

Stop conditions: none hit. This slice changes no refusal, and the refusal it
keeps is the outcome the probes call for.
