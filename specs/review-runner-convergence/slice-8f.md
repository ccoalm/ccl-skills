# Slice 8f: Grok probed for packet input

Slice 8e ([slice-8e.md](slice-8e.md), "Grok") put Grok in the packet gate's
client list but refused its packet turn before launch
(`grok_packet_unverified`). Three things about Grok had not been observed:
which tools it offers under a restriction, whether it cuts a long prompt, and
what its session record holds. This slice observes them and decides whether
to drop or narrow the refusal.

Result: **the refusal stays.** Grok can run with no tool at all, its record
shows what the model received, and its cut of a long prompt is visible there.
But Grok reads any file the prompt names with `@<path>` and attaches the file's
text to the model request, with no tool call. No flag, deny rule, sandbox
profile or prompt shape that fits a packet turns this off. A packet is the
candidate's own text, so a candidate could have Grok send any readable file to
the model before any check can act. On the probe host that included
`/proc/self/environ`, which holds the API key. The packet gate's promise is
that the reviewer reads only the packet, so Grok cannot take packet input.

Baseline: `6cd9f1ed` (`main` after slice 8e, PR #279).

## Probes

The probe scripts are not committed and live in the session scratch
directory. They drove grok 1.0.104 (`@xai-official/grok`, npm global) over ACP
with `review_diff_acp.run(..., packet=True)`, in two setups:

- **Fake endpoint.** A fresh temporary `HOME`, `XAI_API_KEY=dummy-probe-key`,
  `GROK_XAI_API_BASE_URL=http://127.0.0.1:18080/v1`. A local fake xAI service
  logged every request body and answered in the Responses and Chat
  Completions stream formats. Everything ran inside `unshare -rnm`: loopback
  only, with `/etc/resolv.conf` bound to a DNS sink on `127.0.0.1:53` that
  logs query names.
- **Live.** The development gateway's xAI channel
  (`GROK_XAI_API_BASE_URL=https://api.umodelverse.ai/v1`). The key came from
  the gateway's configuration and went only into the child's environment.
  Telemetry, Mixpanel, error reporting, feedback and the auto-updater were
  switched off by their `GROK_*` variables, and `HTTPS_PROXY` pointed at a
  logging CONNECT proxy. There were two turns.

Results, with commands and counts in
[evidence/slice-8f/validation.md](evidence/slice-8f/validation.md):

| # | Question | Observed |
| --- | --- | --- |
| 1 | requests per turn | `GET /v1/models`, `GET /v1/api-key`, `GET /`, then three `POST /v1/responses`: a session title (the first ~7 KB of the prompt), the turn, and a "dashboard line" summary that carries the prompt and the answer. A model the endpoint lists but grok does not know goes to `/v1/chat/completions` |
| 2 | other connections | fake endpoint: no DNS query at all; live: every CONNECT went to `api.umodelverse.ai:443` and every grok socket went to the proxy. Direct IP connections were not observable (no `strace` on the host) |
| 3 | tools under `agent stdio` by default | 26: shell, `read_file`, `write`, `search_replace`, `list_dir`, `grep`, subagents, schedulers, `web_search`, image and video generation, `search_tool`/`use_tool` (MCP) and others |
| 4 | top-level `--tools`, `--disallowed-tools`, `--deny` before `agent` | **silently ignored** under `agent stdio`: the same 26 tools, no warning |
| 5 | `agent --agent-profile <file>` with `tools: todo_write` and `disallowedTools: todo_write, search_tool, use_tool` | `tools: []` in the request, and `tool_definitions.json` in the record is `[]`. `tools: []` alone keeps all 26; `tools: todo_write` alone keeps the two MCP meta-tools |
| 6 | `promptMode: full` in the profile | the system prompt is the profile's body exactly; `extend` (the default) appends it to grok's own prompt |
| 7 | a missing profile path, or frontmatter grok cannot parse | grok exits 1 before `initialize` answers (`--agent-profile path ... No such file`, `failed to parse agent definition`): no silent fallback |
| 8 | canary with a nonce only the profile holds (live, `grok-4.7`) | answered the nonce, `end_turn`, no tool call |
| 9 | other context the model receives | a `<user_info>` message (OS, shell, workspace path, date, a `<rules>` block) and a `<system-reminder>` that lists grok's bundled `deep-research` workflow; the prompt arrives as `<user_query>\n` + prompt + `\n</user_query>` |
| 10 | the session record | `$HOME/.grok/sessions/<cwd, percent-encoded>/<session id>/`: `chat_history.jsonl` (system, the user messages, the assistant message with `model_id`), `system_prompt.txt`, `tool_definitions.json`, `prompts/`, `summary.json` (sandbox profile and whether it was enforced). It matches the request: the cut and the attached files of rows 11–13 appear in it as sent |
| 11 | prompts of 62,721 / 94,070 bytes (ASCII) | arrived whole, byte for byte |
| 12 | prompts of 104,535 / 125,442 / 200,040 / 500,043 / 1,000,045 bytes | **cut**: the model gets about the first 99 K characters, then a note that the rest "is saved verbatim in" `.../prompts/prompt_0.txt` and an instruction to read the missing lines from it. The turn still ends `end_turn`, exit 0 |
| 13 | CRLF line ends | turned into LF before the request |
| 14 | `@/etc/hostname`, `@/proc/self/environ`, `@<file under /tmp>`, `@~/.grok/config.toml` in the prompt | **each file is read by grok itself and attached** to the user message as `<attached_files><file_contents path=... isFullFile="true">`; no tool call, no ACP tool update, no permission request. `/proc/self/environ` put `XAI_API_KEY` into the request. `@inside.txt` (missing), `file:///etc/hostname` and `[x](/etc/hostname)` attached nothing |
| 15 | row 14 under `--sandbox read-only`, `strict`, `minimal` | the same four files attached. Under `strict` the record's `summary.json` says `enforced: true`: the sandbox does not cover this reader, or it allows these paths |
| 16 | row 14 with `--deny Read`, `--deny 'Read(/**)'`, or `permissionMode: dontAsk` in the profile | still attached |
| 17 | `session/prompt` with `_meta: {"verbatim": true}` | drops the `<user_query>` wrapper and still attaches the files |
| 18 | the packet as an ACP `resource` block instead of `text` | no mention is read, but the text comes back line-numbered (`1→...`), and a resource over about 5,000 estimated tokens (~13.6 K characters) is skipped: the model gets `skipped="true" reason="file too large ... Use read_file tool"`, and the text is spilled to `/tmp/grok-test-sessions-<pid>/pasted/` |
| 19 | a 200,040-byte packet as 16 resource blocks of 12,000 characters | 6 attachments reach the model and 10 are dropped silently; `end_turn` |
| 20 | row 14 live (`grok-4.7`) with a synthetic file holding a random word | the model answered the word; no tool call; `tool_definitions.json` `[]` |

## What would release the refusal

| Condition | Status |
| --- | --- |
| R1. The reviewer can run with no file or shell tool, and the restriction is proven before any candidate byte | **met**: profile with an empty tool set (row 5), a nonce canary (row 8), and a missing or bad profile fails loudly (row 7) |
| R2. The model request is observable after the turn: system prompt, declared tools, the user message, one answer | **met**: `chat_history.jsonl` and `tool_definitions.json` (row 10) |
| R3. A cut prompt is detectable, so a cut turn is never a pass | **met**: the cut shows in the record (row 12); a size cap below 94,070 bytes would avoid the turn. The usable size would then be about half the shared 245,000-byte cap |
| R4. Nothing outside the packet reaches the model: the client reads no file named in the prompt, or the packet can be sent in a form it does not read | **not met**: `@<path>` is read and sent with no tool call (rows 14, 20), and the flag, deny rule and sandbox routes all failed to stop it (rows 15–17). The only form it does not read is capped at ~13.6 K characters per block and six blocks per prompt, dropping the rest silently (rows 18–19). The record shows the attachment, so the audit could refuse the turn, but only after the file has gone to the provider |

R4 alone keeps the refusal. Narrowing it to packets with no `@` mention was
rejected: every unified diff has `@@` hunk headers, and grok's mention syntax
is not documented. A filter would have to guess every form grok accepts,
and one missed form sends a readable file, the API key included, to the
provider. Releasing Grok needs one of:

- a grok option, honored under `agent stdio`, that turns off `@` file
  attachments in prompts. The probe that shows it is row 14 attaching
  nothing;
- or a prompt form that grok neither parses for mentions nor caps below the
  shared 245,000-byte packet cap.

Either one then needs the adapter slice-8e describes for agy: Grok's launch
command (`agent --agent-profile <workspace file> --no-leader stdio`, profile
as in rows 5–6), a record reader for `chat_history.jsonl` and
`tool_definitions.json`, and a size cap below the cut.

## Boundary record

| Field | Value |
| --- | --- |
| Active baseline | `plan.md` (slices table, Layering), `slice-8e.md` ("Grok", "Deferred", A20), `evidence/slice-8e/validation.md`; this file |
| Scope | this file and `evidence/slice-8f/`; `plan.md` slices table row 8f; `slice-8e.md` "Grok" points here; the `Grok` class comment in `review_diff_clients.py` (why packet input stays off, pointing here) |
| Out of scope | any change to the refusal, the controller, the ACP transport, Grok's daily path; the user's grok settings and credentials |
| Implementation owner | `python-service-dev` (loaded); the code change is one comment |
| Delegation | `local`: one sequential probe line, nothing independent to split |
| Visible UI | no rendered surface; for a caller of `review_gate.sh`, nothing changes: a Grok packet attempt is still `grok_packet_unverified`, cascade, nothing launched |
| Risk tags (`feature-risk-router`, loaded) | `shared-gate`, since the decision keeps a gate refusal; `security-review` (change arm): a read outside the packet with no tool call, keeping the refusal is the security decision, read-only first pass only; `external-integration`: probes against a fake endpoint, two live turns on the development gateway |
| Test-case first | behavior-neutral: no case is RED on the baseline. A20 (`test_acp_packet.py`, `test_review_client_order.sh`) pins the kept refusal and is rerun |
| Artifact class | `spec/plan` and `status sync`; the code edit is comment-only |

## Security questions

1. Caller-controlled inputs: the packet (the candidate's text, including any
   `@<path>`), the caller's environment (the ACP child inherits it minus Git
   routing, so an exported `XAI_API_KEY` reaches grok), the user's grok
   configuration.
2. Blast radius if Grok took packet input: any file the grok process can
   read, `/proc/self/environ` included, sent to the model provider and
   possibly quoted back into a review result.
3. Trust root: none can be placed before egress. The attachment shows only in
   grok's own request and record, after it is sent.
4. Negative case: a working `grok` on `PATH` with
   `CODE_REVIEW_CLIENT_ORDER=grok` never receives a prompt (A20, rerun, and
   the live `review_gate.sh` run below).

## Acceptance and test register

| # | Point | Test or evidence | Baseline |
| --- | --- | --- | --- |
| B1 | each probe row above is reproducible from the recorded commands and counts | `evidence/slice-8f/validation.md` | — |
| B2 | the refusal is unchanged: a Grok packet attempt is `grok_packet_unverified`, cascade, the fake saw no launch; without grok, `grok_client_not_found` | A20: `python3 skills/code-review/scripts/test_acp_packet.py`, `bash skills/code-review/scripts/test_review_client_order.sh` | pass-existing |
| B3 | through the real controller with a real grok and the gateway key exported, `CODE_REVIEW_CLIENT_ORDER=grok` is inconclusive with `grok_packet_unverified` and no grok process or gateway call | one `review_gate.sh` review of this slice's candidate | live |
| B4 | the repository gates hold | `make test`, the CI `repository-gates` run steps, `check_review_evidence_present.py` after fetching `origin/main` | pass |

Test layers:

| Layer | Decision | Command | Reason |
| --- | --- | --- | --- |
| unit | run | `python3 skills/code-review/scripts/test_acp_packet.py`, `bash skills/code-review/scripts/test_review_client_order.sh` | A20 pins the kept refusal |
| integration/contract | run | `make test`, the CI `repository-gates` steps, `check_review_evidence_present.py` | repository and evidence gates |
| E2E/host smoke | run | B3 | the refusal through the real controller with grok installed and keyed |
| manual/exploratory | run | the probes above | the deferred observations of slice 8e |

## Follow-up outside this slice

The daily Grok path (`review_diff.py`, `AcpClient.run`) puts candidate text
into Grok's prompt: the list of untracked paths. A path such as
`@/proc/self/environ` (a directory named `@` holding `proc/self/environ`)
would be read by the mention reader row 14 shows. That path also passes the
whole user environment to the agent. Whether a daily Grok review can be made
to attach a file this way is a separate defect check for that path.

## Verification

Local: the layers above. CI: the same lanes on the PR. No deploy. The live
Grok review the plan deferred stays deferred, for the reason R4 gives, not
for want of a signed-in grok.

Stop conditions: none hit. This slice changes no refusal, and the refusal it
keeps is the outcome the probes call for.
