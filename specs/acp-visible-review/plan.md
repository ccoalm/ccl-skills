# Visible, protocol-driven reviewers for the diff-first runner

`review_diff.py` runs each reviewer as a child process and reads its text
answer only after the process exits. While it runs, the person or agent that
asked for the review sees one stderr line per attempt and nothing about what
the reviewer is doing, and every client needs its own output parser. This
round adds two ways to run a reviewer that keep the runner's verdict,
candidate binding and result envelope unchanged:

- an Agent Client Protocol (ACP) transport, used for the Antigravity (`agy`)
  and Grok CLIs, which streams the reviewer's thoughts, tool calls and answer
  as structured events into a live transcript the caller can follow;
- an opt-in Orca host, which starts each reviewer as a visible Orca worker
  session and collects its answer.

It improves autonomy and quality: two more independent model families become
available to the daily runner, and a stalled or wandering reviewer is visible
while it runs instead of after a 15-minute timeout.

## Charter and implementation boundary

| Field | Decision |
| --- | --- |
| Purpose | Make daily review progress observable and add reviewer families, without weakening the runner's read-only boundary or verdict rules. |
| Scope | `review_diff.py`, `review_diff_clients.py`, new `review_diff_acp.py` and `review_diff_orca.py`, their tests, `references/diff-first-runner.md`, the code-review entry text, `scripts/AGENTS.md`, the shard-1 test list. `review_gate.sh` and its wrappers are unchanged. No iterative-program watermark applies. |
| Depth | Generator/tooling change plus routing text. |
| Result classification | Failure/correction: the user reports the process-call runner feels unstable and gives no sense of the review's progress. |
| Matching analysis | Live ACP probes against both new CLIs (`evidence/acp-write-probes.md`); protocol fields read from a live `initialize` and `session/new`; the earlier Orca child-session reviews the user ran and accepted. |
| Failure boundary | Do not let a reviewer write to the repository under review; do not let a timed-out, cancelled or unparseable answer become a verdict; do not change exit codes, stdout lines or the result envelope CI and the PR reminder read. |
| Lifecycle impact | Implementation verification of every change that owes review; debugging of review stalls; onboarding on hosts that run inside Orca or tmux. Product intent, design and launch acceptance are unchanged. |
| Evidence plan | Live probes first, then the protocol schema as served by the agents, then the CLIs' own `--help` and bundled docs. |
| Completion standard | RED tests before each module exists, GREEN after; `make test`; heavy lane and sanitization; independent review and challenge; one live review through each new client and one through the Orca host on a real diff. |

Artifact classification: `gate implementation`; risk route: `shared-gate`,
`security-review` (reviewer write boundary, two new egress providers),
`external-integration` (three external CLIs). Baseline `origin/main` at
`72306ff`, branch `acp-visible-review`.

Implementation boundary record:

- Implementation-mechanics owners loaded in-session: `python-service-dev`
  (runner and modules), `terminal-cli-dev` (new flags and progress lines).
- `multi-agent-delegation` decision: `local`. The slices share
  `review_diff.py`, `review_diff_clients.py` and the attempt/result
  vocabulary, so they are not independent by context boundary; the review
  and challenge passes over the finished diff run in parallel.
- Visible UI: terminal surface only (flags, stderr lines, a transcript file);
  design record below, class `narrow-visible`.
- `feature-risk-router` inventory: run in-session; tags above; no stop reason.
- Test-case-first: the cases in the acceptance matrix are written as failing
  tests before each module.
- Gate disposition: technical design gate triggered (shared gate, external
  consumers of the result envelope) — this plan plus the independent review
  and challenge; high-risk resilience `not-applicable` (no money, data
  migration or tenant data); visible-UI checkpoint triggered (below);
  cross-repo coordination `not-applicable`.

## Design

### Read-only boundary for ACP reviewers

The probes falsified the first design, which relied on rejecting ACP
permission requests: the Antigravity agent edits workspace files without
asking, and the Grok agent asks nothing when the user's config auto-approves.
The boundary is therefore layered, and the first layer does not depend on the
agent at all:

1. **Scratch copy.** The runner copies the candidate's tracked and untracked,
   not-ignored files into a private scratch directory (no `.git`), and the
   ACP reviewer runs there with the prompt naming the copy. A write lands in
   the copy, which is deleted after the attempt. Only regular files are
   copied, each opened one path component at a time with `O_NOFOLLOW`: no
   symlink is copied and none is read through, even one swapped in while the
   copy runs (the first design recreated in-copy links, and an independent
   review showed two such links chaining out of the copy); a copy over the
   size cap fails the attempt as `reviewer_launch_failed` and the next
   reviewer runs. The agent's `PWD` names the copy.
2. **The agent's own enforcement.** Grok runs as
   `grok --sandbox read-only --permission-mode dontAsk agent --no-leader stdio`:
   the command-line mode outranks the user's config, so it asks before every
   write, and the kernel sandbox blocks writes outside its home and temp dirs.
   Antigravity runs as `agy acp --sandbox` (shell restricted) and the session
   is switched to `plan` mode.
3. **Permission answers.** The client advertises no `fs` or `terminal`
   capability and refuses every permission request with the agent's
   `reject_once` option, or cancels when it offers none (never
   `reject_always`, which the agent may remember). No answer is taken from a
   session the client did not open, nor from any session before `session/new`
   names the review's own.
4. **Post-run checks.** The copy is digested before and after the run; a
   reviewer that changed it is `reviewer_failed`, because its answer may
   describe the files it changed rather than the candidate. The existing
   candidate digest is compared after the run; a change voids the verdict as
   `candidate_changed`.

Round 3 decision (`narrow`): the boundary drew same-class findings in two
review rounds, from link escapes to a copy-time swap race and writes into or
beyond the copy. The root is that Antigravity's built-in editor writes without
a permission request, which no ACP answer can stop. The boundary is stated as
it is: the copy keeps writes away from the user's files, plan mode stopped
every write in the live probes, and the two digests detect a write that
reaches the copy or the candidate and void the attempt. A write elsewhere is
neither prevented nor detected by the runner.

Round 4 decision (`simplify`): the challenge on the round-3 head again found
permission findings (a request before the session id was known, and a kind
changed by `tool_call_update`), the third round in a row on that layer. In the
live transcripts both agents read files in their working directory without a
permission request; the only reads they asked for were outside the copy, and
the other requests were shell commands and edits. Granting read kinds bought
nothing the copy needs, so the client now refuses every request and keeps no
tool-call kinds. The remaining findings of that round were point fixes to the
copy limit, the digest framing, the cleanup, the model checks and the Orca
lifecycle; the boundary and its layers are unchanged.

Accepted trade-off, recorded in `scripts/AGENTS.md`: the ACP agents load
their own user configuration (credentials and model settings live there, and
neither CLI offers a credential-only home). Their hooks and MCP servers can
therefore run, inside the agent's sandbox and against the scratch copy. The
reviewer can read files the user can read and sends what it reads to its
provider, as with every other client.

### ACP transport (`review_diff_acp.py`)

A stdlib JSON-RPC 2.0 client over the agent's stdio, ACP protocol version 1:

- `initialize` with `clientCapabilities: {fs: {readTextFile: false,
  writeTextFile: false}, terminal: false}`; a response with another protocol
  version fails the attempt.
- `session/new` with the copy as `cwd` and no MCP servers. The model comes
  from `models.currentModelId`, else the `model` entry of `configOptions`.
  Its family is checked against the implementer here, before any prompt: an
  unknown or same family ends the attempt as `reviewer_family_unknown` or
  `same_family` and the runner moves on, exactly like a skipped client.
- Optional `session/set_mode`; its failure is recorded, not fatal.
- `session/prompt` with the runner's prompt. `stopReason: end_turn` is a
  completed answer; any other stop reason (including `cancelled` that the
  client did not request) is `reviewer_failed`. The prompt states there is no
  shell, edit or network access. The first live runs showed both agents
  ending a turn without an answer after a refused request (an empty
  `end_turn`, a `cancelled`); such a turn gets one follow-up prompt in the same
  session asking for the final answer, and a second one is not retried.
- The answer is the agent message text after the last tool call, so the
  narration between tool calls is never parsed as the verdict.
- Agent-to-client requests other than `session/request_permission` get
  JSON-RPC error `-32601`.
- Timeout: send `session/cancel`, wait 5 s, kill the process group; a
  timed-out answer is never read. A line that is not JSON, or one over the
  line cap, ends the attempt as `reviewer_failed`, since the stream can no
  longer be trusted.

### Live transcript and following it

Every ACP attempt writes a Markdown transcript, mode 600, under
`<git-dir>/ccl-code-review/live/`, appended and flushed per event: a heading
per tool call with its kind and status, thought text, the answer text, and
the stop reason. It can quote repository content, so it stays out of the
result file, like the diagnostics file. The runner prints its path as soon as
the attempt starts:

```text
review: grok reviewing (grok-4.7-build-fast, timeout 900s)
  live: <git-dir>/ccl-code-review/live/2026-12-03T101500Z-review-grok.md
```

`--watch auto|tmux|none` (default `auto`): `auto` and `tmux` open a detached
tmux pane following the transcript when `$TMUX` is set, and close it when the
attempt ends; outside tmux `auto` does nothing and `tmux` prints why.
Subprocess clients have no transcript in this round; their progress stays the
existing one line per attempt.

### Orca host (`review_diff_orca.py`)

`--host local|orca`, default `local`, or `$CODE_REVIEW_HOST`. With `orca`
(requires `ORCA_CLI_COMMAND`, else the run is `not run` with exit 2), each
attempt:

1. refuses a `--model` whose family is the implementer's before starting
   anything;
2. starts a worker: `worker-start --spec-file - --agent <id> --worktree
   current --task-title "code <mode> (<client>)" [--model <id> [--effort
   <level>]] --environment local --json`, where the agent id maps `claude`,
   `codex`, `gemini`→`antigravity`, `grok`, `opencode`; Kimi is not offered
   there and is skipped as `not_offered_by_host`. Every orca call pins
   `--environment local`, runs in its own process group with `GIT_*` routing
   stripped, and on timeout or interrupt has the whole group killed. A failed
   start whose output names a dispatch has that worker stopped;
3. checks the family against the implementer (the receipt's model, else the
   requested model, else the client's fixed family) and stops the worker if
   it is unknown or the same family;
4. polls `worker-show --dispatch <id> --json` until `stage` is `settled` or
   the timeout passes (then `worker-stop`), and reads the answer from the
   private answer file the prompt told the worker to write; an answer over
   the 1 MiB limit is a failed run;
5. releases the worker (`worker-release`), so the tab closes at once. A failed
   stop falls back to one release; a close still unconfirmed is reported on
   stderr as `orca: worker <dispatch> may still be running: <reason>`.

`opencode=<id>:<effort>` is a usage error (exit 2): Orca takes no effort for
OpenCode.

`--model NAME=ID[:EFFORT]` (repeatable) is passed to Orca for that client;
the shared skill names no model itself. The Orca host's boundary is weaker
than the local one: Orca starts its agents with their own approval settings,
so read-only rests on the prompt and the post-run digest check. The reference
says so, and the host is opt-in for that reason.

### Families and order

`grok` joins the known families (`xai` alias); `google` and `antigravity`
alias `gemini`. The default order becomes
`codex,claude,opencode,kimi,gemini,grok`: the new clients run only when the
earlier ones are absent, of the implementer's family, or fail.

## Acceptance coverage

| # | Behavior | Check |
| --- | --- | --- |
| A1 | ACP answer `No findings.` with `end_turn` → `passed`, exit 0 | fake agent, unittest |
| A2 | ACP finding lines → `findings`, exit 1; narration before the last tool call ignored | fake agent |
| A3 | Every permission request refused with the agent's reject option | fake agent records the chosen option |
| A4 | Agent writes into its cwd → user's repository unchanged, verdict stands, copy deleted | fake agent writes a file |
| A5 | Timeout → `session/cancel` sent, process group killed, `reviewer_timeout`, next client runs | fake agent hangs |
| A6 | Unrequested `cancelled`, other stop reasons, crash, non-JSON line, protocol version mismatch → not a verdict | fake agent variants |
| A7 | Runtime model of the implementer's family or unknown → attempt skipped before prompt | fake agent reports model |
| A8 | Transcript written incrementally, mode 600, path on stderr, not in the result file | file checks |
| A9 | `--watch tmux` opens and closes a pane; outside tmux it explains | fake tmux |
| A10 | Orca host: start, settle, answer file, release; timeout → stop; same-family receipt → stop | fake orca CLI |
| A11 | Existing runner behavior unchanged, except the two clients appended to the default order | `test_review_diff.sh` green; its one skipped-line assertion now lists `gemini (not installed), grok (not installed)` |
| A12 | Live: one review each through `agy`, `grok`, and the Orca host on a real diff | evidence file |

## Target-output map

| Owner | Direction | Status | Changed file or reason |
| --- | --- | --- | --- |
| `code-review` | self | updated | `scripts/review_diff*.py`, `scripts/test_review_diff_acp.py`, `scripts/test_review_diff.sh`, `references/diff-first-runner.md`, `scripts/AGENTS.md`, one sentence in the `SKILL.md` body; the `description` routing surface is untouched |
| Result consumers (`check_review_evidence_present.py`, the pull-request reminder hook) | downstream | unchanged | the result envelope, receipt fields, stdout lines and exit codes do not change (A11) |
| `product-rd-workflow` / `code-review` development-completion routing | coordinator | unchanged | callers still run `review_diff.py` the same way; the new flags default to existing behavior |
| `testing-strategy` | downstream | unchanged | the layers used (fake CLIs, unit tests, live runs) are its existing guidance |
| `skill-extraction-workflow` | upstream gate | unchanged | its dual-track gate applies to this change as written; no workflow lesson came out of this round |
| `terminal-cli-dev`, `python-service-dev` | method owners | not-applicable as targets | loaded for implementation; no stack- or terminal-wide rule changes |
| `Makefile` shard 1 | CI dispatch | updated | registers `test_review_diff_acp.py` |

## Design record (terminal surface)

| Field | Content |
| --- | --- |
| slice_id | `review-diff-live-progress` |
| surface | One-shot CLI, stderr progress lines plus a transcript file; optional tmux pane; plain text, no colour, no TTY requirement. |
| consumer_inventory | Callers of `review_diff.py`: agents following `diff-first-runner.md` and `development-completion.md`, the PR reminder hook (reads the receipt), `check_review_evidence_present.py` (reads the result). The last two read files whose fields do not change. |
| trigger_class | `narrow-visible` |
| user_and_task | An agent or person asked for a review and waits up to 15 minutes; they need to know it is progressing and where to look when it is not. |
| state_matrix | started, live (transcript growing), skipped at runtime (family), timed out, failed, interrupted, passed, findings; each has a stderr line. Empty and long transcripts are both valid. |
| behavior_contract | stdout lines, exit codes and the result envelope unchanged; new stderr line `  live: <path>`; new flags `--watch`, `--host`, `--model` with defaults that leave existing invocations unchanged except for the two appended clients. |
| criteria | C1 the transcript path appears before the reviewer's first event; C2 nothing new reaches stdout; C3 a tmux pane never outlives its attempt; C4 an interrupt leaves no reviewer process and no pane. |
| evidence_plan | PTY-free: stderr captured in tests; one real tmux run captured as text in the live evidence. |

## Out of scope

Rewriting the Codex, Claude, OpenCode and Kimi clients onto ACP (they need
adapter packages and their current boundaries are stronger); an Orca
terminal-tab follower for local runs; running several reviewers in one
invocation (callers start one runner per reviewer with its own `--out`).
