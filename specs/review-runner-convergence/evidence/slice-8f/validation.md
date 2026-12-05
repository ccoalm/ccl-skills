# Slice 8f validation

Slice 8f of `../../plan.md`, planned in `../../slice-8f.md`: Grok probed for
packet input; the refusal stays.

## Probe setup

grok 1.0.104 (`c886b8920efa`), the npm package `@xai-official/grok` (external),
linked at `~/.local/bin/grok`. The probe scripts live in the session scratch
directory and are not committed:

- `fake_xai.py` (not committed): a fake xAI endpoint on `127.0.0.1:18080`. It
  logs every request (method, path, headers with `authorization` redacted,
  body) and answers `/v1/models`, `/v1/api-key`, `/v1/responses` and
  `/v1/chat/completions` in their stream formats.
- `dns_log.py` (not committed): a DNS sink on `127.0.0.1:53` that logs query
  names and answers REFUSED.
- `inner.sh` and `probe.sh` (not committed): `unshare -rnm`, loopback up,
  `/etc/resolv.conf` bound to the sink, a fresh `HOME`,
  `XAI_API_KEY=dummy-probe-key` (external) and
  `GROK_XAI_API_BASE_URL=http://127.0.0.1:18080/v1` (external), with
  `env -i` around grok.
- `acp_probe.py`, `acp_probe2.py`, `res_probe.py`, `chunk_probe.py` (not
  committed): one turn through this checkout's `review_diff_acp.run(...,
  packet=True)`. The variants add `session/new` or `session/prompt` fields,
  or send the packet as ACP `resource` blocks.
- `connect_log.py` and `live.sh` (not committed): the live turns, through a
  CONNECT proxy on `127.0.0.1:18899` that logs each target; `ss -tnp` was
  sampled every 0.3 s for grok sockets.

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
| 1 | `grok -p "Say hi"`, model list `grok-code-fast-1` | `GET /v1/models`, `GET /v1/api-key`, `GET /`, then `POST /v1/responses` (title, 1,177 B, model `grok-4.6`) and `POST /v1/chat/completions` (turn, 48,595 B, model `grok-code-fast-1`), rc=1 because the first fake answered chat completions with 404 |
| 2 | the same, model list `grok-4.6` | three `POST /v1/responses`: title (1,177 B, tool `session_title`), turn (48,414 B, 26 tools), dashboard line (1,466 B, the prompt and the answer); rc=0; DNS sink: no query |
| 3 | ACP, `grok --sandbox read-only --permission-mode dontAsk agent --no-leader stdio` (the daily command) | `end_turn`, exit 0, session model `grok-4.6`; 26 tools offered; prompt sent as `<user_query>\nSay hi\n\n</user_query>` for the prompt `Say hi\n` |
| 4 | row 3 with `--tools todo_write`, with `--disallowed-tools` naming all 26, with `--tools ""` (all before `agent`) | each still offered the same 26 tools; no warning on stderr |
| 5 | profiles: `tools: []`; `tools: todo_write`; `tools: none`; `tools: todo_write` + `mcpInheritance: none`; `tools: todo_write` + `disallowed-tools: ...`; `tools: ask_user_question` | 26 / `todo_write, search_tool, use_tool` / 22 / the same three / the same three / `search_tool, use_tool, ask_user_question` |
| 6 | `tools: todo_write` + `disallowedTools: search_tool, use_tool`; then + `todo_write` in `disallowedTools` | `[todo_write]`; then `tools: []` in the request |
| 7 | `promptMode`: `extend`, `full`, and nine other values | `extend` and `full` parse, the rest fail to parse; with `full` the system prompt is the profile body alone (10 of 10 characters for body `body NONCE`) |
| 8 | `--agent-profile` naming a missing file; a profile with `promptMode: replace` | exit 1, ACP stage `initialize`, stderr `--agent-profile path '...': No such file or directory (os error 2)` and `failed to parse agent definition: its frontmatter is not a valid definition at line 6, column 13` |
| 9 | the record of a row-6 turn | `chat_history.jsonl` types `system, user, user, user, assistant` (`model_id` `grok-4.6`), `tool_definitions.json` `[]`, `system_prompt.txt`, `summary.json`; the texts equal the request's |
| 10 | prompts of 62,721 and 94,070 bytes (ASCII lines) | the request and the record hold `<user_query>\n` + prompt + `\n</user_query>` exactly |
| 11 | prompts of 104,535 and 125,442 bytes (ASCII) | the user message is 99,235 characters: an excerpt, then `This message contains only an excerpt of ... is saved verbatim in: .../prompts/prompt_0.txt` and `Lines of that file not in this message: user query lines ...`; `end_turn`, exit 0 |
| 12 | prompts of 200,040 / 500,043 / 1,000,045 bytes with CRLF, CJK, U+2028, tabs, edge spaces | user message 91,829 / 91,837 / 91,837 characters, cut the same way; the record holds the same cut text; the first difference from the prompt is at character 118, where `\r\n` became `\n`; the title request carries a 7,389-character excerpt |
| 13 | `Review this. @/etc/hostname and @inside.txt and file:///etc/hostname and [x](/etc/hostname) end` | the user message gains `<system-reminder>...<attached_files><file_contents path="/etc/hostname" isFullFile="true">` with the host name; nothing for the other three; no tool call, `calls` empty; the dashboard request carries the attachment too |
| 14 | `@/etc/hostname`, `@/proc/self/environ`, `@<file under /tmp>`, `@~/.grok/config.toml`, `@../../outside.txt` with `--sandbox` `off`, `minimal`, `strict`, `read-only` | the first four attached under every profile; `dummy-probe-key` present in the request each time; `summary.json` under `strict`: `"sandbox_profile": "strict", "sandbox_outcome": {"enforced": true}` |
| 15 | row 13 with `--deny Read`; with `--deny 'Read(/**)' --permission-mode dontAsk`; with `permissionMode: dontAsk` in the profile | attached each time |
| 16 | row 13 with `"verbatim": true` in `session/prompt` params; with `"_meta": {"verbatim": true}` | the first changed nothing; the second sent the prompt without the `<user_query>` wrapper and still attached `/etc/hostname` |
| 17 | row 13 as one `resource` block (`uri` `ccl:packet`) | no attachment of `/etc/hostname`; the text arrives as `<file_contents path="ccl:packet" isFullFile="true">\n1→Review this. ...` under an empty `<user_query>` |
| 18 | the 200,040-byte prompt as one `resource` block | `skipped="true" reason="file too large (~67686 estimated tokens, limit 5000). Use read_file tool to read specific sections."`, path `/tmp/grok-test-sessions-<pid>/pasted/...` |
| 19 | the 200,040-byte prompt as 16 `resource` blocks of 12,000 characters after a short text block | 6 `file_contents` entries reach the model (59,512 characters rebuilt of 185,172); `end_turn` |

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
| L1 | the row-6 profile with a fresh random nonce; prompt `Reply with your packet word and nothing else.` | answer equal to the nonce, `end_turn`, exit 0, no tool call; 5 CONNECTs, all `api.umodelverse.ai:443`; every grok socket sampled went to the proxy |
| L2 | the same profile; prompt naming a synthetic file outside the workspace with `@<absolute path>` and asking for the random word in it | the model answered the word; no tool call; the record's last user message carries `<attached_files>`; `tool_definitions.json` `[]`; 5 CONNECTs, all `api.umodelverse.ai:443` |

## Controller run

Filled in after the implementation: one `review_gate.sh` review of this
slice's candidate with `CODE_REVIEW_CLIENT_ORDER=grok`, the gateway key and
base URL exported.
