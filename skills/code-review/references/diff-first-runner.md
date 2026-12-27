# Diff-First Runner

`scripts/review_diff.py` is the daily-development review and challenge
entrypoint. The reviewer itself reads the diff against the merge base and the
surrounding code, read-only, and answers in text. The runner only picks
independent reviewers, moves on to the next when one fails, binds the verdict
to the candidate, parses the answer and records the result. The reviewer clients,
one adapter per CLI, live in `scripts/review_diff_clients.py`; the Agent Client
Protocol (ACP) transport two of them use is `scripts/review_diff_acp.py`, and
the opt-in Orca host is `scripts/review_diff_orca.py`.

The skill-extraction lane calls the runner through
`skill-extraction-workflow/scripts/extraction_review_gate.sh`, which adds
`--host local` (and `--client-order "$CODE_REVIEW_CLIENT_ORDER"` when that is
set) after the caller's arguments, refuses `--host`, `--client-order` and the
packet controller's chain options, and requires a `--focus` for a challenge.

## Use

```bash
python3 "$CODE_REVIEW_SKILL_DIR/scripts/review_diff.py" --cwd "$PWD" \
  --mode review --implementer-family claude --base origin/main \
  --intent "<requester's own words, then what the change does>"
```

- `--mode review` asks who waits for something from the changed part and what
  each was promised, then for every suspected defect with its failing scenario and
  what could not be confirmed. On replayed changes, asking for suspicions found about
  twice as many known defects as dropping them, at some precision cost, so verify
  each finding before acting on it.
- `--mode challenge` tries to break the candidate, with the review's fixes applied, by
  one more event in every gap and as an attacker; `--focus` names what to look at hardest.
- `--base` is any ref, and the runner saves the diff of the working tree
  against it, so uncommitted edits are covered. A branch (local or
  remote-tracking, the default `origin/HEAD` included) means its merge base
  with HEAD. Any other revision, such as the commit given for a delta pass, is
  diffed directly, so a delta pass after a rebase also shows a change the
  rebase lost. New untracked files are added to the saved diff as new files.
  They are counted, never named, in the prompt: a file name is the candidate's
  own text, and Grok sends any file its prompt names with `@<path>` to its
  model. If git cannot read an untracked file, the run stops
  before any reviewer starts. A binary file, tracked or new, shows only git's
  `Binary files ... differ` line, as in any `git diff`. Every reviewer reads
  that saved diff and does not run `git diff` itself, because the
  repository's git config could replace the output.
- For local review of a committed candidate, add `--snapshot`. This freezes
  HEAD and the resolved base before reviewer selection. The reviewer gets
  a read-only tree of committed regular files (up to 512 MiB) and their
  commit-to-commit patch. Links and submodules appear only in the patch.
  No checkout filters run. The result and receipt name the frozen commit.
  Edits made in the live checkout still need review, even when the snapshot
  passes. A change to the snapshot or its patch invalidates the verdict.
  Without this option the runner continues to check the live tree.
- `--implementer-family` names the model family that wrote the change: `claude`,
  `codex`, `deepseek`, `gemini`, `glm`, `grok`, `groq`, `kimi`, `mistral` or
  `qwen`, an alias (`anthropic`, `openai`, `gpt`, `chatgpt`, `moonshot`,
  `google`, `antigravity`, `xai`) or a model id; for `provider/model` only the
  model part counts, so `openai/claude-opus` is `claude`. The table is
  `scripts/reviewer_identity.py`, which `review_gate.py` and the packet wrappers
  read too. A reviewer of the same family is skipped. A client that can run
  any model (`opencode`) or the value `other` is refused with
  `implementer_family_ambiguous`; pass the family of the model it ran.
- `--client-order` defaults to the `order` in the [user config](review-agents.md),
  else `claude,codex,gemini,grok,kimi,opencode`; the opt-in client runs only
  when named.
  - Gemini and Grok load the user's own configuration, hooks and MCP
    servers included (see below). To keep a change away from them, give an
    order without them.
  - The runner does not read `CODE_REVIEW_CLIENT_ORDER`; the
    extraction lane passes it on as this option.
  - Entries are trimmed and lower-cased; an empty list, an empty entry, a
    duplicate or an unknown client is a usage error (exit 2) before any
    reviewer starts.
  - Installed clients of another family run in that order until one answers.
    After a timeout, a failed exit, or an empty or unparseable answer, the
    next one runs.
  - An interrupt, a changed candidate or the total deadline ends the run. So
    does an answer with a line that opens like a finding (`[P0]` to `[P3]`, also
    as a list item or in bold) but does not parse: a later clean answer must not
    replace a likely finding, and one such line voids findings that did parse.
    An interrupt that arrives while an attempt is being torn down (its pane,
    scratch copy or Orca worker) takes effect once that teardown is done.
- The runner works out each client's model family from the user's configuration:
  - **OpenCode:** two sources, which must not name different families: the
    model part of `provider/model` in the user's OpenCode config (the
    `ccl-review` agent's model under `agent` or `agents` when one is set, else
    `model`), and the upstream ids the provider's `models` table maps it to.
    Without a mapping `openai/deepseek-chat` is DeepSeek and
    `openai/house-model` is unknown: a provider name says nothing about it.
  - **Kimi:** the model id that its `default_model` alias selects in the
    parsed `models` table (header, inline or dotted form). When a provider of
    type `kimi` on Moonshot's own endpoint (`moonshot.cn`, `moonshot.ai`,
    `kimi.com`, or no `base_url`) serves an id that names no family, the id
    counts as Kimi; no `default_model` means Kimi's own default. With
    `KIMI_MODEL_NAME` set the family is unknown: Kimi Code may apply it, read
    it as an alias, or drop it, so nobody can tell the model before the run. A
    stream line that is not JSON means the answer was cut off and voids it.
  - **Codex:** `model` in its config, decoded as Codex decodes it.
  - **Claude:** `ANTHROPIC_MODEL`, which it is then launched with (`--model`).
    A Claude alias (`sonnet`, `best`, ..., with or without `[1m]`) or its
    default counts as Claude only when every `ANTHROPIC_DEFAULT_*MODEL` and
    `ANTHROPIC_SMALL_FAST_MODEL` override that is set names a Claude model
    too; otherwise it is unknown.
  - **dsh:** the model of `agent-default-model` in the composed config that
    `dsh --profile headless --dump-config` prints without the runner's patch; a
    computed (`!!js`) model or provider is skipped as `model_unresolved`.
  - Codex and Claude with no model set each count as the family of their own
    default model. Any other unknown model is skipped, and so is a client whose
    config cannot be read or parsed (Kimi, and Codex with a non-empty config,
    need Python 3.11 or later for `tomllib`; Codex's config is read as TOML with
    a selected `profile` resolved, as Codex reads it; dsh needs PyYAML).
  - The config is read once, for the choice and for the launch. The result
    lists skipped clients and why under `skipped`.
- OpenCode must be 2.4 or a later 2.x (`opencode --version`); any other
  version is skipped as `client_version_unsupported` with the version it
  printed, and stderr says `skipped opencode (OpenCode 1.19.0; needs OpenCode
  2.4 or a later 2.x)`. 2.4.0 and 2.4.4 were verified live; 2.2.0 did not import the private
  `auth.json` (HTTP 401), 2.3 is unverified, and OpenCode 3 and later are
  refused until verified. The probe runs on the local host only: an Orca
  worker starts OpenCode its own way. A selected
  provider whose `auth.json` entry is not an API key (an OAuth login) is
  skipped as `credential_import_unsafe`, see Boundary.
- `gemini` (the Antigravity CLI, `agy`) and `grok` can each run models of more
  than one family, so their family is that of the model the session reports
  when it starts, checked before the prompt is sent. If the model is of the
  implementer's family or of an unknown one, that ends the attempt as `same_family` or
  `reviewer_family_unknown`, and the next client runs, as if it had been
  skipped; `attempts[].model` shows the model it reported.
- `grok` reads any file its prompt names with `@<path>` and sends it to its
  model, with no tool call and under any sandbox. A Grok attempt whose prompt
  holds an `@` anywhere (from `--intent`, `--focus` or a path) is passed over
  as `prompt_names_file` before Grok starts, on either host, and the next
  client runs. When you want Grok to review, keep `@` out of the intent and
  the focus, including any candidate text you quote there.
- `--timeout` is per reviewer attempt (default 900 s). `--total-timeout`
  (default 2400 s) bounds the reviewer attempts: an attempt gets no more than
  what is left of it, and none starts once it has passed (`total_timeout`). The
  limit does not cut short the selection of reviewers (OpenCode's version probe,
  up to 10 s, and dsh's two config dumps, up to 30 s each), the setup and
  teardown around an attempt, or the wait for the receipt lock (up to 30 s), so
  set the host's own command timeout at least 120 s above `--total-timeout`.
- An empty candidate (an empty diff against the base and no untracked file)
  is refused before any reviewer runs (`empty_candidate`), and so is a
  candidate with an untracked entry that is not a regular file, such as a
  symlink or a nested repository, which no reviewer could see
  (`untracked_not_regular`).
- `--out` names the result file; the default is under
  `<git-dir>/ccl-code-review/results/`. Keep it outside the worktree until
  the last pass of a round: an untracked file there is part of the next
  pass's saved diff, so a review result would reach the challenge.
- `--watch auto|tmux|none` (default `auto`) and `--host local|orca` (default
  `$CODE_REVIEW_HOST`, else the user config, else `local`) are described below; `--model
  NAME=ID[:EFFORT]` applies only to the Orca host.

## Following a review

`gemini` and `grok` stream what they do. Each of their attempts writes a
Markdown transcript, mode 600, under `<git-dir>/ccl-code-review/live/`,
flushed as events arrive: the model, each tool call and its status, permission
requests and how they were answered, thinking and answer text, and the stop
reason. Its path is printed as the attempt starts, before the reviewer's first
event, and never goes into the result, because it can quote repository
content:

```text
review: grok reviewing (timeout 900s)
  live: <git-dir>/ccl-code-review/live/2026-12-03T025401Z-review-grok.md
```

Follow it with `tail -f`. With `--watch auto` inside tmux, or `--watch tmux`,
the runner opens a detached tmux pane following the transcript and closes it
when the attempt ends, interrupts included. Outside tmux, `--watch tmux` says
why there is no pane and the run goes on. The other clients keep the one line per attempt shown below.

`--host orca`, from a terminal where Orca sets `ORCA_CLI_COMMAND`, runs each
reviewer as a visible Orca worker in the caller's Orca workspace instead
(`--worktree current`; the prompt names the reviewed checkout, which Orca
need not manage, and tells the worker to work there): it starts
the worker with the prompt plus a private answer file to write, waits for the
worker to settle, reads the file and releases the worker so its tab closes. The
runner stops the worker after a timeout, a refused model, an error Orca reports
for its turn, or a start that failed or was killed but still printed a
dispatch. Each attempt holds back a quarter of its budget, at most 20 s, for
stopping and releasing: polling ends before that time begins, a slow start may use up to half of
it, so that a worker created late is still found, and the stop and release calls
end with the attempt. If a stop call is cut off there, no release follows. A start
killed before it printed anything cannot be found and is left to Orca. Every
call pins `--environment local`, where the answer file is. An answer over 1 MiB counts as a failed run, not a verdict.
If two polls in a row find a worker waiting at the same prompt that only a
person can answer (Orca reports it in `worker-show` as `waitingOnHuman`), it is
stopped and passed over at once, not at its deadline: `codex_hook_review_pending`
when Orca's reason names a hooks review prompt, or names no prompt and the
worker's last 40 lines show Codex's "Hooks need review"; a start Orca reports
blocked on that prompt counts too; `reviewer_waits_for_input` for any other
prompt. The attempt records `waiting_on`, and the next reviewer runs. Before a
Codex worker starts, the runner runs `hooks/codex-hook-trust-sync.py sync`
from its plugin tree, within a quarter of the attempt's working time (at most
60 s, and only when 15 s remain afterwards to stop and reap it), so an approval given
in one Codex home reaches the others when the user enabled that sync; without
it the sync does nothing, and the runner never enables it. The attempt records
the result as `hook_trust_sync` (`not-enabled`, the sync's status, `timeout`,
`skipped`, `failed`, `unknown` or `checker-missing`); the worker starts
whatever the result is.
A stop or release that cannot be confirmed prints
`orca: worker <dispatch> may still be running: <reason>` on stderr. Clients
map to the Orca agents of the same name, `gemini` to `antigravity`; Kimi is
skipped as `not_offered_by_host`. Reviewers are chosen by
the runner's own selection with Orca as the host: a model requested with
`--model` that belongs to the implementer's family, or to no family in the
table, is skipped before any worker starts; when none is requested, a Codex or
Claude whose default model is of the implementer's family is skipped too. The model Orca reports decides the family: the one in the start receipt, else `projection.provider.model` from `worker-show --full`, read on each poll and again when the worker settles (the requested model stands in until then). A model of the implementer's family or of no known family voids the attempt, and no answer counts without that last read: when Orca does not respond to it or responds without the provider, or too little time is left, the attempt fails or times out.
With no model requested, a worker for which Orca names no model before it settles, or within a quarter of the working time (at most 45 s), is passed over as `reviewer_family_unknown` with `model_reported: false`, and the runner says to name one with `--model NAME=<model-id>`. Orca names none for OpenCode and starts it on the config's top-level model, so with no `opencode` model requested the runner asks for the one the local host runs (the `ccl-review` agent's, else the top-level one) and judges the family by it, but only when that OpenCode reads the same config: `orca worktree show` must say the workspace runs its agents on this machine (`hostId` and `executionHostId` `local`), no `OPENCODE_CONFIG_CONTENT` may be set, and no project config in that workspace or around the runner and the reviewed checkout, up to each worktree root, may name providers, be anything but a regular file, or exceed 1 MiB. Otherwise, or when the config cannot be read, or when its model names no known family shared by every upstream id that its provider maps it to, OpenCode starts on Orca's default and is passed over. Orca still starts its own OpenCode agent, without `ccl-review`'s permissions. Only a [declared](review-agents.md) family stands in for a missing model.
`--model codex=<model-id>:high` picks the model and effort Orca starts that
client with; without it Orca uses its own default. OpenCode accepts no effort
level there, so `opencode=<id>:<effort>` is a usage error. Run one runner per
reviewer, each with its own `--out`, to review in parallel. The runner cannot
see an Orca worker's turn, so it cannot check that the reviewer read the
saved diff: the result and receipt record `host: orca`. The pull-request
reminder counts a diff-first result as a pass only with `host: local`, so neither an Orca result nor one recorded before the
host field existed counts.

## Outcomes

| Exit | Status | Meaning |
| --- | --- | --- |
| 0 | `passed` | the whole answer was `No findings.` |
| 1 | `findings` | one or more `[P0-3] title — path:line` findings |
| 2 | `inconclusive` | see `reason_code` |
| 2 | no result | `review: not run` (a git failure before the review: not a repository, unknown `--base`), `review: not recorded` (the result could not be written) or an internal error |

Exit 1 always means recorded findings. A consumer that closes stdout or
stderr early does not change the exit code.

stdout is for programs: one JSON line with `status`, `reason_code`, `result`,
`reviewer` and `elapsed_seconds`, then one line per finding. stderr is for the
person or agent watching, one plain line per step:

```text
review: 3 files changed against 1b2c3d4, head 3f2a1c9, uncommitted edits included
review: skipped claude (same family as the implementer)
review: codex reviewing (timeout 900s)
review: codex timed out after 15m00s; trying opencode
review: opencode reviewing (deepseek/deepseek-chat, timeout 900s)
review: opencode answered in 6m52s
review: findings: 2 (1 P1, 1 P2) from opencode in 21m53s
  result: <git-dir>/ccl-code-review/results/2026-11-03T053400Z-review.json
```

An inconclusive run ends with `review: inconclusive: <why>` and a `  next:`
line naming the step to take, plus `  diagnostics:` when a diagnostics file
was written.

- `reason_code` is the last attempt's: `reviewer_timeout`,
  `reviewer_launch_failed`, `reviewer_failed` (non-zero exit), `empty_answer`
  or `unparseable_answer` when every reviewer failed, `operator_interrupt`
  (exit 130, 137 or 143, or a signal to the runner), or `no_eligible_reviewer`
  (also when all attempts were passed over for their run-time model, their
  prompt or a prompt only a person can answer),
  `total_timeout`, `turn_incomplete`, `diff_not_read`, `quota_used_up` (agy, which gives its quota notice as
  its answer; the attempt's `quota_resets_at` holds the reset), `empty_candidate` or `untracked_not_regular`.
  Each attempt's own status is in `attempts`. A failed attempt's text is never
  a verdict and never reaches the next one, and a timed-out answer is never
  read.
- An answer counts only from a turn that ended in the client's own success
  event and whose reads returned the whole saved diff:
  - Codex (`exec --json`): the last turn event is `turn.completed` (a top-level `error` it retried does
    not count against it), and commands that name the diff and exit 0 printed it, each output counting only
    up to 32 KiB so the reviewer reads in pages within Codex's default output budget (a tool call that asks
    Codex for a smaller budget can still be cut, which the event stream does not show). A command names the
    diff by its absolute path, or by its path from the directory Codex was started in, given as a complete path
    (`../change.diff` under `--snapshot`); another spelling of that path does not count, nor does a name that is complete only after a `cd`, a variable or a glob;
  - Claude (`stream-json`): a `result` event of subtype `success` with stop
    reason `end_turn`, and `Read` or `Grep` results on the diff;
  - OpenCode (`--format json`): the last step finishing with its own `stop`,
    no completed tool other than `read`, `grep`, `glob` or `list` (one would
    mean its permissions did not hold), and completed `read` or `grep` parts
    on the diff, a relative path taken from OpenCode's own project directory;
  - dsh: its session record, not stdout (whose tool results are cut at about
    8 KiB), shows one turn, in the `read-only` sandbox with approval policy
    `never` from its start, a user text block equal to the prompt, every
    model request naming the pinned provider and model and offering only
    `glob`, `grep` and `read`, no call to another tool, no compaction, an
    answer after the last tool result and a `turn/end` that completed, with
    nothing of the turn before its start or after its end; reads are `read`
    or `grep` calls on the diff with their full results, one per call, a
    multi-line result over 32 KiB not counting. A record that fails any of
    these is `turn_incomplete`, and the private diagnostics say which;
  - Kimi: the `session.resume_hint` line, printed only after a completed
    turn, and `Read` or `Grep` results on the diff;
  - Gemini and Grok: `end_turn`, and completed tool calls of kind `read`
    in the session whose location or path field names the copy's diff (a
    follow-up prompt keeps what the session already read).

  Every distinct line of the diff must come back whole and exact across
  those reads, except for the carriage return of a CRLF line. It is
  matched with or without the prefix a read or search tool puts before it
  (`12<tab>`, `12: `, `Line 12: `, or the saved diff's own name in
  `change.diff:12:`). A carriage return shown as `\r` also matches, and so does
  the Latin-1 form of a line that is not UTF-8.
  So one page of a long diff, a `stat` or an error message is not a read,
  and neither is a line the tool cut (Claude Code and OpenCode cut at 2000
  characters): a diff with a longer line needs a client that shows it
  whole. Codex output over 32 KiB never counts, so Codex cannot cover a
  longer line. A line that occurs twice counts once. The prompt tells the reviewer
  that only a read of the whole diff counts, gives the diff's size in bytes
  and lines, and asks for pages of at most 16,000 bytes (a longer line is a page of its
  own), saying that a read of several lines over 32 KiB does not count: a reviewer that pages by line count overshoots
  where lines are long, and when it reads the pages that did not count again, it can leave
  lines out.
  Otherwise the attempt is `turn_incomplete` or `diff_not_read` and the next
  client runs, unless its answer, or what it said in a turn that did not
  finish, contains a line that looks like a finding; that ends the run, just as
  an unparseable finding does. The private diagnostics of a `diff_not_read` attempt say how
  many distinct lines came back and name the first missing ones.
- `unparseable_answer` means the answer was neither findings nor exactly
  `No findings.`; a finding line without its scenario counts too. It often
  says why the reviewer could not finish.
- For any of these, read `diagnostics_path`, relative to the git dir so a
  committed result carries no home directory: a mode-600 file under
  `<git-dir>/ccl-code-review/diagnostics/` with each attempt's answer and
  stderr tail. They stay out of the result because they can quote repository content
  or credentials. Fix the cause and rerun; never read inconclusive as a pass.
- `candidate_changed` means the working tree changed during the review, for
  example an edit or a generated file; rerun on the settled candidate.

The result carries `schema_version: 3`, `mode`, `status`, `selected_client`, findings,
reviewer and implementer family, base, head, candidate digest (of HEAD,
`git diff --binary HEAD` and untracked contents, computed without writing to
git's object store),
elapsed time, every attempt (with the model it ran, and Codex's provider),
the skipped clients and the host (`local` or `orca`).
Finding text is passed through the controller's secret patterns; a match is
replaced by `[REDACTED]` and the finding carries `redacted: true`. The receipt `<git-dir>/ccl-code-review/last-review.json` carries the
fields `hooks/remind-review-covers-head.sh` reads. An inconclusive run whose
every attempt failed for reasons unrelated to the change (a timeout, a failed
launch or exit, an interrupt, a used-up quota, an empty answer, an empty candidate, an untracked entry that is not a regular file) does not
replace a conclusive receipt, unless it overwrote that receipt's own result
file through the same `--out`; a run with any answer that may hide a finding
does. Both runners write the receipt through `scripts/review_receipt.py`,
under one lock on the receipt directory, so the rule is the same for the
packet controller; when that one stops inconclusively on concern evidence or on
findings that missed its deadline, this also replaces the receipt. The field
`conclusive_runs` counts the packet controller's conclusive runs. A diff-first
run carries the count over, so it survives either runner, and so does
`first_recorded_at`. Nothing is written or removed without the lock: if it stays held
for 30 s (the packet controller waits no longer than its own deadline, but
at least 2 s), the
receipt is left as it is and stderr says so, as it does when the receipt
directory cannot be opened; the verdict is emitted either way. The default result and diagnostics file names carry the
process id, so two runs in the same second do not share them.

## Boundary

- Codex runs `exec -s read-only --ephemeral` under a private `CODEX_HOME` that
  holds a link to `auth.json` and the user's top-level model keys plus the
  selected provider's table. MCP servers, hooks and plugins never load, and
  `project_doc_max_bytes=0` keeps the candidate's `AGENTS.md` out of its
  instructions (it stays readable as a file under review). The
  home lives under `$XDG_CACHE_HOME/ccl-code-review/` (default `~/.cache`),
  not the system temp dir, because Codex refuses to create its sandbox helper
  there. Every scratch directory there (private homes, the saved diff, ACP
  copies, Orca answer boxes) is named
  `<kind>-<pid>.<tag>.<random>`, where `tag` hashes the host name, kernel boot
  id and PID namespace. A run deletes its own on exit; a run killed before that
  (SIGKILL, a crash) leaves them, and the next run removes those whose owner
  process no longer exists, on the same tag. Age is never a reason: a long
  run's retries share one saved diff. Directories from another boot, host or
  PID namespace, and older ones whose name gives no owner, are kept; remove those by hand once
  no review is running. Nothing is removed where the boot id or PID namespace
  cannot be read or is empty (there is no `/proc`, as on macOS, or it is
  hidden) or where Python is older than 3.11. The removal follows no symlink, gives up after 10 s
  (the next run continues it), and never fails a review.
- Claude gets `Read`, `Grep` and `Glob` only, `--add-dir` for the saved diff,
  `--permission-mode dontAsk`, no setting sources and no MCP servers. It has no
  shell, because git can write files (`git diff --output=...`).
- OpenCode 2 runs `opencode run --standalone --agent ccl-review -m <model>
  --title ccl-code-review` with private config, data, state and cache dirs.
  `--standalone` gives the command a private server: without it the CLI uses a
  shared background service, which would not see those dirs. Because a title is
  set, OpenCode does not send the prompt off to have one written. The config
  carries only the model, its provider's table and a `ccl-review` agent whose
  ordered `permissions` deny everything, then allow `read`, `grep`, `glob`,
  `list` and reading the repository and the saved diff's directory; project
  config, default and external plugins, Claude Code files, MCP servers and the
  user's plugins never load, and inherited `OPENCODE_CONFIG*` and
  `OPENCODE_PERMISSION` are removed. Before the prompt is sent, `opencode debug
  config` must list no config source outside the private home (a system-wide
  config, say), or the attempt fails and the next client runs. OpenCode 2
  imports `auth.json` into its own database the first time it starts with an
  empty data dir, so the private `auth.json` is written, mode 600, with only the
  selected provider's entry as read at selection (none when the user's has
  none), never linked: a login changed since is never imported, and no other
  provider's key reaches the reviewer. An OAuth entry would be refreshed in that
  private database and lost with it, which can invalidate the user's login, so
  that provider is skipped (`credential_import_unsafe`). Credentials only in
  OpenCode 2's own store, not in `auth.json`, are not imported: that attempt
  fails and the next client runs. OpenCode imports `.opencode/plugin` code from
  its project directory and each parent up to the git root, and no flag turns
  that off, so its project is a private empty git repository and the repository
  under review is read as an outside directory by path.
- Kimi Code runs `kimi -p --output-format stream-json` under a private
  `KIMI_CODE_HOME` with links to the credential files, the top-level model and
  endpoint keys, the model, provider and thinking tables, and a global tool
  allowlist of `Read`, `Grep` and `Glob`. Only its last assistant message is the
  answer, since it also prints the narration between tool calls. A config whose
  carried subset would not parse to the same models is skipped rather than run; hooks, MCP servers, plugins and skill
  dirs stay out, and the workspace is never marked trusted, so project-level
  MCP servers stay off.
- `gemini` runs `agy acp --sandbox` (shell commands restricted) with its session
  switched to `plan` mode; `grok` runs `grok --sandbox read-only
  --permission-mode dontAsk agent --no-leader stdio`, whose command-line
  permission mode outranks the user's config, so every write asks first, and
  whose sandbox blocks writes outside Grok's own home and temp dirs. The ACP
  client offers no file-system or terminal capability and refuses every
  permission request, each time for that request only, so that no refusal is
  remembered. Agents read their working directory without asking, so a refusal
  stops only a shell, an edit, a fetch or, for Antigravity, a read outside the
  copy: Grok's `read_file` read a file outside its copy without asking. Until
  `session/new` names the session, no update counts as part of the review. A
  model the agent switches to is checked after each turn, before any follow-up
  prompt reaches it. That is not enough on its own: live probes showed
  Antigravity editing workspace files without asking. So both run in a private
  scratch copy of the candidate's tracked and untracked, not-ignored files, with
  no `.git`, holding the saved diff as `.ccl-code-review-change.diff`, and the
  agent's `PWD` names the copy. A write lands in the copy, which is deleted
  after the attempt (one a reviewer locked against deletion is named on stderr);
  the copy is hashed before and after without following any link, and a reviewer
  that changed it, or left it unreadable, is `reviewer_failed`, since its answer
  may describe files it changed. The candidate digest check still voids a
  verdict if the real tree changed. Only regular files are copied, each opened
  one path component at a time with `O_NOFOLLOW`: no symlink is copied and no
  file is read through a symlinked directory, even one swapped in during the
  copy, since links that each stay inside the copy can still chain out of it;
  the diff shows their targets. Copy paths in findings are made
  repository-relative. A write elsewhere is not prevented by the runner: in
  `plan` mode Antigravity declined to write inside or outside its directory when
  asked, but nothing else stops it, and only a change to the candidate itself
  voids the verdict. A copy over 512 MiB, or a candidate with its own file of
  that diff name, fails the attempt as `reviewer_launch_failed`. Unlike the
  clients above, these two load the user's own configuration (their credentials
  and model settings live there), so their hooks and MCP servers can run, inside
  their sandbox and against the copy. The prompt tells them that they cannot use
  a shell, edit files or reach the network. Both agents can end a turn without
  an answer when a request is refused, including one the client does not offer
  (Antigravity with an empty `end_turn`, Grok with a `cancelled` the runner did
  not send); the runner then asks once more, in the same session, for the final
  answer. A turn that still ends with any stop reason but `end_turn`, a crash, a
  line that is not JSON or an answer over 1 MiB is `reviewer_failed`, and a
  still-empty answer is `empty_answer`; a different ACP protocol version is
  `reviewer_launch_failed`. A model the agent switches to during the turn must
  pass the family check too. A reviewer killed by a signal ends the run as
  `operator_interrupt`, as for the other clients. Writes to the agent wait on
  the same deadline as reads, so on timeout the runner sends `session/cancel`,
  waits 5 s and kills the process group even when the agent stopped reading. A
  process the agent moved out of its group is not killed; if it keeps the
  agent's pipes open, the runner leaves them open and moves on. The answer is
  the message text after the last tool call.
- dsh runs `dsh --profile headless --patch P --json --permission-mode read-only
  --approval-policy never -`, the prompt on stdin, with
  `DSH_PERMISSION_MODE=read-only`, from an empty private directory: dsh reads a
  `.env` from where it starts, so it never starts in the candidate, and it reads
  the repository by path, like Claude and OpenCode. dsh loads the user's own
  profile (credentials and model settings live there), so before launch the
  profile's composed config, without the runner's patch, is compared with the
  composition dsh ships (`--dump-default-config`): an enabled plugin the shipped
  set lacks, or ships as another package, means that the user's own settings
  added a channel, and dsh is skipped as `boundary_unverified`. The private
  patch, applied after the profile, turns off the shell, background jobs, web
  search and fetch, skills, subagents and workflows, todo and goal tools,
  changing its working directory, MCP resources, the candidate's `AGENTS.md` as
  instructions, the session title request, telemetry, remote access, the API
  gateway, feedback, the result pruner, compaction and the session-log upload;
  leaves the file tools read-only, keeping the profile's own read limits; keeps
  sessions (uncompressed) and storage in the attempt's directory, deleted
  afterwards; and pins the provider and model judged at selection. The sandbox
  is OS-level read-only, and with approval policy `never` no escalation is
  requested. What the model was offered and ran is then checked from the session
  record (Outcomes), which also catches a profile changed between that check and
  the launch. Like Claude Code and OpenCode, dsh's read cuts lines at 2,000
  characters unless the profile raises the limit. Every dsh start regenerates
  its profile's own `cordis.yml`. On the Orca host dsh runs with the user's own
  profile and tools; any provider can serve it, so with no model requested or
  reported its attempt is void.
- The Orca host's boundary is weaker: Orca starts its agents with their own
  approval settings, so only the prompt and the digest check keep the review read-only.
  Use it when seeing the reviewer work matters more than that boundary.
- Every git call the runner makes switches off repository-configured programs:
  fsmonitor, filter drivers (replaced by pass-through), textconv and external
  diff. A repository with an encrypting filter therefore shows its stored
  bytes against the working-tree bytes in the diff.
- The reviewer can read what the user can read and sends it to its provider.
  The prompt tells it not to quote secret values.
- The family of every client is that of its model: Codex by its configured model, Claude by
  `ANTHROPIC_MODEL`, OpenCode and Kimi by model id, dsh by its default
  model's id, pinned at launch and checked in every request, Gemini and Grok
  by the model their session reports; Codex and Claude with no model set count as
  their own default model's family. A provider alias that
  hides the real model (a proxy whose name says nothing about it) is skipped as unknown,
  or counted by the word it does contain; check `attempts[].model` when that
  matters.
