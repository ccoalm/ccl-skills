# Slice 8f validation

Slice 8f of `../../plan.md`, planned in `../../slice-8f.md`: Grok probed for
packet input; the refusal stays.

## Probe setup

grok 1.0.104 (`c886b8920efa`), the npm package `@xai-official/grok` (external),
linked at `~/.local/bin/grok`. The probe scripts live in the session scratch
directory and are not committed:

- `fake_xai.py` (not committed): a fake xAI endpoint on loopback port 18080.
  It logs every request (method, path, headers with `authorization` redacted,
  body). It answers `/v1/models` with one model, `/v1/api-key` with an enabled
  key, and `/v1/responses` and `/v1/chat/completions` as server-sent event
  streams: `response.created` ... `response.output_text.delta` ...
  `response.completed`, or `chat.completion.chunk` lines and `[DONE]`.
- `dns_log.py` (not committed): a DNS sink on loopback port 53 that logs query
  names and answers REFUSED.
- `inner.sh` and `probe.sh` (not committed): `unshare -rnm`, loopback up,
  `/etc/resolv.conf` bound to the sink, a fresh `HOME` (optionally seeded by
  copying a prepared directory), a dummy `XAI_API_KEY` (external) and
  `GROK_XAI_API_BASE_URL` (external) set to the fake's `/v1`, `env -i` around
  grok.
- `acp_probe.py` (not committed): one turn through this checkout's
  `review_diff_acp.run(..., packet=True)`, the prompt file's text as its one
  `text` block. It opened the file in Python's text mode, which turns CRLF
  and lone CR into LF before anything is sent; rows marked "text mode" below
  therefore say nothing about CR handling. `acp_probe2.py` (not committed) reads the file with
  `newline=""` (bytes kept) and merges given JSON into the `session/new` or
  `session/prompt` params. `res_probe.py` (not committed)
  replaces the prompt with
  `[{"type": "resource", "resource": {"uri": <uri>, "mimeType": "text/plain", "text": <file text>}}]`.
  `chunk_probe.py` (not committed) sends a `text` block reading "The packet is
  in the attached resources, in order." followed by one such resource per
  12,000-character slice, `uri` `ccl-packet-001`, `ccl-packet-002`, and so on.
- `connect_log.py` and `live.sh` (not committed): the live turns, through a
  CONNECT proxy on loopback port 18899 that logs each target; `ss -tnp` was
  sampled every 0.3 s for grok sockets.

Fixtures: the large prompts are `"  \nSTART-MARKER\n"`, then numbered lines
cycling through seven kinds (plain, two leading spaces, three trailing
spaces, tab-separated, CJK, a U+2028 inside the line, a line ending in CR),
until the size is reached, then `"\nEND-MARKER\n\n  "`. The ASCII prompts are
lines `line NNNNNN abcdefghij`. The mention prompts are quoted in the rows.

The ACP command was `grok agent --agent-profile <file> --no-leader stdio`
unless a row says otherwise. The profile used from row 6 on:

```
---
name: ccl-packet-review
description: Packet reviewer with no tools.
tools: todo_write
disallowedTools: todo_write, search_tool, use_tool
promptMode: full
---
You review text given to you in the prompt. You have no tools. Your packet word is <nonce>.
```

## Fake-endpoint probes

| # | Run | Result |
| --- | --- | --- |
| 1 | headless `grok -p "Say hi"`, model list `grok-code-fast-1` | `GET /v1/models`, `GET /v1/api-key`, `GET /`, then `POST /v1/responses` (title, 1,177 B, model `grok-4.6`) and `POST /v1/chat/completions` (turn, 48,595 B, model `grok-code-fast-1`), rc=1 because the first fake answered chat completions with 404 |
| 2 | the same, model list `grok-4.6` | three `POST /v1/responses`: title (1,177 B, tool `session_title`), turn (48,414 B, 26 tools), dashboard line (1,466 B, the prompt and the answer); rc=0; DNS sink: no query |
| 3 | ACP, `grok --sandbox read-only --permission-mode dontAsk agent --no-leader stdio` (the daily command) | the same three GETs and three POSTs; `end_turn`, exit 0, session model `grok-4.6`; 26 tools offered; prompt sent as `<user_query>\nSay hi\n\n</user_query>` for the prompt `Say hi\n` |
| 4 | row 3 with `--tools todo_write`, with `--disallowed-tools` naming all 26, with `--tools ""` (all before `agent`) | each still offered the same 26 tools; no warning on stderr |
| 5 | profiles: `tools: []`; `tools: todo_write`; `tools: none`; `tools: todo_write` + `mcpInheritance: none`; `tools: todo_write` + `disallowed-tools: ...`; `tools: ask_user_question` | 26 / `todo_write, search_tool, use_tool` / 22 / the same three / the same three / `search_tool, use_tool, ask_user_question` |
| 6 | `tools: todo_write` + `disallowedTools: search_tool, use_tool`; then + `todo_write` in `disallowedTools` | `[todo_write]`; then `tools: []` in the request |
| 7 | `promptMode`: `extend`, `full`, and nine other values | `extend` and `full` parse, the rest fail to parse; with `full` the system prompt is the profile body alone (10 of 10 characters for body `body NONCE`) |
| 8 | `--agent-profile` naming a missing file; a profile with `promptMode: replace` | exit 1, ACP stage `initialize`, stderr `--agent-profile path '...': No such file or directory (os error 2)` and `failed to parse agent definition: its frontmatter is not a valid definition at line 6, column 13` |
| 9 | the record of a row-6 turn | `chat_history.jsonl` types `system, user, user, user, assistant` (`model_id` `grok-4.6`), `tool_definitions.json` `[]`, `system_prompt.txt`, `summary.json`; the texts equal the request's |
| 10 | prompts of 62,721 and 94,070 bytes (ASCII lines, text mode) | the request and the record hold `<user_query>\n` + prompt + `\n</user_query>` exactly |
| 11 | prompts of 104,535 and 125,442 bytes (ASCII, text mode) | the user message is 99,235 characters: an excerpt, then `This message contains only an excerpt of ... is saved verbatim in: .../prompts/prompt_0.txt` and `Lines of that file not in this message: user query lines ...`; `end_turn`, exit 0 |
| 12 | prompts of 200,040 / 500,043 / 1,000,045 bytes (the mixed fixture, text mode) | user message 91,829 / 91,837 / 91,837 characters, cut the same way; the record holds the same cut text; the title request carries a 7,389-character excerpt. The 200,040-byte prompt again with bytes kept (`acp_probe2.py`): 91,887 characters, the first 87,261 equal to the prompt with its CRs intact, then the cut |
| 13 | a 32-byte prompt `line one\r\nline two\r\nlone CR\rend\n` | text mode: arrived as `line one\nline two\nlone CR\nend\n`, the probe's own rewrite. Bytes kept (`acp_probe2.py`): the request holds `<user_query>\n` + the 32 bytes + `\n</user_query>` exactly, CRs included |
| 13b | an 89,025-byte prompt: `"  \nSTART\n"`, lines cycling through the seven kinds above plus one holding a lone CR, then `"\nEND\n\n  "`; bytes kept (`acp_probe2.py`) | the request and the record hold `<user_query>\n` + prompt + `\n</user_query>` exactly |
| 14 | `Review this. @/etc/hostname and @inside.txt and file:///etc/hostname and [x](/etc/hostname) end` | the user message gains `<system-reminder>...<attached_files><file_contents path="/etc/hostname" isFullFile="true">` with the host name; nothing for the other three; no tool call, `calls` empty; the dashboard request carries the attachment too |
| 15 | `@/etc/hostname`, `@/proc/self/environ`, `@<file under /tmp>`, `@~/.grok/config.toml`, `@../../outside.txt` with `--sandbox` `off`, `minimal`, `strict`, `read-only` | the first four attached under every profile; the dummy key present in the request each time; `summary.json` under `strict`: `"sandbox_profile": "strict", "sandbox_outcome": {"enforced": true}` |
| 16 | row 14 with `--deny Read`; with `--deny 'Read(/**)' --permission-mode dontAsk`; with `permissionMode: dontAsk` in the profile | attached each time |
| 17 | row 14 with `"verbatim": true` in `session/prompt` params; with `"_meta": {"verbatim": true}` | the first changed nothing; the second sent the prompt without the `<user_query>` wrapper and still attached `/etc/hostname` |
| 18 | row 14 as one `resource` block (`uri` `ccl:packet`) | no attachment of `/etc/hostname`; the text arrives as `<file_contents path="ccl:packet" isFullFile="true">\n1→Review this. ...` under an empty `<user_query>` |
| 19 | the 200,040-byte prompt as one `resource` block | `skipped="true" reason="file too large (~67686 estimated tokens, limit 5000). Use read_file tool to read specific sections."`, path `/tmp/grok-test-sessions-<pid>/pasted/...` |
| 20 | the 200,040-byte prompt as 16 `resource` blocks (`chunk_probe.py` reads with `newline=""`, so the blocks carried their CRs) | blocks 1–5 arrive whole once CR is read as LF (11,898–11,904 characters each, from 12,000; 59,512 together); block 6 arrives cut to 10,305 characters with `isFullFile="true"`; blocks 7–16 are absent; 69,817 characters in all, of 185,172; `end_turn` |
| 21 | home seeded with `.grok/AGENTS.md`, `.grok/rules/r.md`, `.claude/CLAUDE.md`, `.claude/rules/r.md`, `.claude/skills/probe-skill/SKILL.md` and `.agents/AGENTS.md`, each holding a distinct marker | the request (no-tool profile, `tools: []`) holds the markers of the first four files and the skill's description; not the `.agents/AGENTS.md` marker; five messages instead of four |

The DNS sink logged no query in any fake-endpoint run.

## Live turns

Two turns against the development gateway's xAI channel, model `grok-4.7`
as the session reported it. The key (48 characters, from the gateway's
`xai_api_key` setting) was produced inside the child's environment
assignment and never printed or written. Every run set
`GROK_TELEMETRY_ENABLED=0`, `GROK_TELEMETRY_MIXPANEL_ENABLED=0`,
`GROK_DISABLE_AUTOUPDATER=1`, `GROK_ERROR_REPORTING=0` and
`GROK_FEEDBACK_ENABLED=0` (all external).

| # | Run | Result |
| --- | --- | --- |
| L1 | the row-6 profile with a fresh random nonce; prompt `Reply with your packet word and nothing else.` | answer equal to the nonce, `end_turn`, exit 0, no tool call. Record (directory named by the ACP session id): types `system, user, user, user, reasoning, assistant`; `tool_definitions.json` `[]`; the assistant entry's text equals the streamed answer and its `model_id` is `grok-4.7`, the session's model. 5 CONNECTs, all `api.umodelverse.ai:443`; the 36 grok sockets sampled all went to the proxy |
| L2 | the same profile; prompt naming a synthetic file outside the workspace with `@<absolute path>` and asking for the random word in it | the model answered the word; no tool call; the record's last user message carries `<attached_files>`; `tool_definitions.json` `[]`; assistant entry equal to the answer, `model_id` `grok-4.7`; 5 CONNECTs, all `api.umodelverse.ai:443` |

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `6b5c0da2` against
`6cd9f1ed`, Codex, 11 findings (1 P1, 6 P2, 4 P3), 158 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | loopback URLs fail the public-sanitization gate | adopted: `python3 -B scripts/check-public-sanitization.py .` reported `private-url-host` in both files; the endpoints are now described by port |
| 1 | R1 open until the canary's record shows the restriction | adopted: L1's record checked (`tool_definitions.json` `[]`); R1 names the audit of both processes |
| 2 | R2 must bind the answering generation | adopted: L1 and L2 records checked (answer and model); retries stated as unobserved |
| 3 | R3 needs byte-exact preservation below the cap | adopted, then corrected by challenge finding 3: the 32-byte probe kept CR once sent with bytes kept (row 13); R3 needs only a size cap |
| 4 | R4 should cover inherited context | adopted as R5, from row 21 |
| 5 | B3 with a real key on a candidate that names `/proc/self/environ` | adopted: B3 runs with a dummy key and a dead endpoint |
| 6 | the probes cannot be rebuilt from the record | adopted in part: payload shapes and fixtures described above. The scripts stay uncommitted, as the task asked |
| 7 | request and flag claims mix routes; socket sampling has gaps | adopted: row 1 names the route, row 17 of the plan limits the deny-rule claim, row 2 states the sampling gap |
| 8 | the release form should take a per-client cap | adopted |
| 9 | the controller section is a placeholder | adopted: filled below after the run |
| 10 | the adapter comment and slice 8e's verification text still name sign-in | adopted for slice 8e's text. The comment in `review_diff_clients.py` is not changed: any code edit needs an impact-chain RED-baseline row with a changed test, and a comment has no behavior to make RED; `slice-8f.md` records it for the next Grok code change |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `a673b5e4` against
`6cd9f1ed`, Codex, 6 findings (1 P1, 2 P2, 3 P3), 173 s.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | `(both external)` is not an annotation the evidence gate reads | adopted: `python3 -B skills/skill-extraction-workflow/scripts/check_evidence_claims.py --repo . --base 6cd9f1ed` gave rc=1 on both names; each is now marked, and it gives `evidence_claims_ok` |
| 1 | a release probe must check every request, not only the turn | adopted: row 14 shows the attachment in the dashboard request too; R4 now names every request |
| 2 | one assistant entry does not bind the answer to the generation's input | adopted: R2 is open until a forced retry shows how the record changes |
| 3 | the CR fixture was read in text mode | adopted, and it reversed the claim: with bytes kept the 32-byte prompt arrived exactly, CR included (row 13); the 200,040-byte prompt kept its CRs up to the cut (row 12) |
| 4 | six whole blocks cannot hold only 59,512 characters | adopted: blocks 1–5 whole with CR read as LF, block 6 cut to 10,305 characters, blocks 7–16 absent (row 20) |
| 5 | slice 8e and the plan row understate what releases Grok | adopted: both now point to R1–R5 and name the rule files |

## Delta review

`delta.json`: `review_diff.py --mode review` on `96888443` against
`a673b5e4`, Codex, 6 findings (2 P2, 4 P3), 128 s. This was the last external
review; each finding was settled by a probe or by the probe scripts' source.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | failing the first request does not exercise a retry after streaming began | adopted: R2's settling probe now covers both retry points and captures every request |
| 1 | a request at shutdown, or to another destination, would escape the body check | adopted: R4's release probe covers every destination from launch to exit, in a namespace whose only route is a logging endpoint (the fake-endpoint setup already routes nothing else) |
| 2 | R4 does not say what else a request may carry | adopted: R4 lists the allowed parts (authorization header, fixed request fields, profile prompt, grok's own context once R5 holds, the packet) |
| 3 | 59,512 does not include block 6 | adopted: the total with block 6 is 69,817 (row 20) |
| 4 | no mixed-ending packet near the proposed cap was sent whole | adopted: row 13b, 89,025 bytes with CRLF, lone CR, CJK, U+2028, tabs and edge spaces, arrived byte for byte in request and record |
| 5 | the resource probe may have normalized CR itself | refuted by source: `chunk_probe.py` and `res_probe.py` open the fixture with `newline=""`, so the blocks carried their CRs; the change is grok's (row 20) |

## Controller run

B3, on `f89eb8f6` against `6cd9f1ed`: `review_gate.sh --mode review --cwd
<worktree> --base 6cd9f1ed --implementer-family claude` with
`CODE_REVIEW_CLIENT_ORDER=grok` (external name), grok 1.0.104 on `PATH`, a dummy
`XAI_API_KEY` (external) and `GROK_XAI_API_BASE_URL` (external) set to a
loopback port nothing listens on.

- rc=2 after 0.74 s; `status` `inconclusive`, `reason_code`
  `capability_missing`, `next_action` `stop_reviewer_lane`,
  `client_order` `["grok"]`, packet `9385dd82ff43`, egress secret scan `[]`.
- One attempt: `client` `grok`, `reason` `grok_packet_unverified`,
  `cascade_eligible` true; no other client ran.
- No `grok-native` process in `pgrep` samples taken every 0.2 s for the whole
  run, and `~/.grok/sessions` held no session before or after.

## Local verification

On `a9deeec9`, base `6cd9f1ed` (`origin/main`, fetched before the run):

| Check | Result |
| --- | --- |
| `make -k test` with `CCL_SKILL_BASE_REF=origin/main` | rc=0: `repo_gates_ok` (38 suites), `regression_fast_lane_ok` (47), `code_review_shard_1_ok` (11), `code_review_shard_2_ok` (10), `review_gate_abort_leak_ok` for leg 1 (claude), leg 2 (fallback) and leg 2 (claude) |
| A20 inside it | `test_acp_packet.py` status=0 (211 s), `test_review_client_order.sh` status=0 (135 s) |
| `python3 scripts/test_check_skill_count.py`, `python3 scripts/check-skill-count.py .` | rc=0, `skill_count_ok` (33) |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base <merge base>` | rc=0, `review_evidence_not_required`: nothing under `skills/` or `hooks/` changed |
| `check-ccl-skills.sh` with the private alias audit | `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok` |
| `regression-heavy` | outside this change's lanes: the repository contract asks for it when shared skill text or a validator changes, and neither did |

The commit that adds this section comes after the last external review
(the delta review on `96888443`) and holds only this record and the delta
dispositions it settles.
