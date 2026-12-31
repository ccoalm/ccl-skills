# hooks Agent Contract

Hooks are plugin-shipped runtime enforcement surfaces. Hosts may execute them on
session start or tool use, so changes here are shared-skill behavior changes.

Rules:

- Keep hooks deterministic, fail-closed where safety requires it, and explicit
  about advisory versus blocking outcomes.
- Do not read secrets or personal config unless the hook's contract documents
  why and how failures degrade.
- Avoid broad filesystem mutation from hooks.
- Non-wording changes require deterministic validation plus independent review
  and adversarial challenge before landing.

- `skill-loading.py` enforces bounded once-per-context-epoch replan checkpoints.
  A `Bash` command reaches the first-edit checkpoint when its parsed write
  targets include a ccl-skills shared-surface file (extraction owner not
  loaded), or a source file inside the session's project (nearest `.git`
  ancestor of `cwd`, else `cwd`; temp directories count only under a `.git`
  root) while the complete current-context summary shows no ccl-skills skill
  loaded. On source edits it also loads the optional `hazard_cards.py` helper
  (skipped before import when `CCL_DISABLE_HAZARD_CARDS` is `1`/`true`/`yes`/`on`;
  any helper failure leaves the checkpoint decision unchanged). An edit-tool call
  whose files all have a loaded owner (`owners_loaded` in `hazard_cards.py`; on the
  shared surface also the extraction owner) passes without spending the attempt,
  so a later edit in another language still meets it. That needs a complete
  current-context summary and the helper. A skill that Claude Code put back in full
  after a compaction counts as loaded. Claude Code's events for a subagent name the main
  session's transcript, so the subagent's own is looked up next to it. A subagent passes
  if either context has every skill that the call needs, but what was put back in the main
  session does not count for it. Starting `web-fetch`, with which Claude Code reads web
  pages, is not a delegation. The product workflow's stage-reference
  note then arrives once as context instead of in the `deny`. `BRIEF_CHECK`, the
  question about the step nobody has seen working, goes out the same way: once per
  context epoch, in the first-edit `deny`, or as context when that edit passes or when
  a shell command writes source while a ccl-skills skill is loaded. Keep it one line, opening as `BRIEF_CHECK_LINE` in the OpenCode plugin expects. The first-edit
  `deny` names unloaded candidate stack owners from `FILE_TYPE_OWNERS` (kept
  equal to `review_gate_profile.py`'s map), and for edit tools both that `deny` and
  later `allow` results carry fixed-text hazard cards (`<= 1,200B`) for the
  classes the payload's edit text or target path matches; shell commands get
  no cards. The helper never reads the target file. Each card is claimed when emitted, at most once per actor, context epoch
  and class; a card the host then drops is not shown again in that epoch.
  OpenCode appends the card lines of an edit's owner-dispatch result to that
  edit's tool output.
- `skill-loading.py` also hands the source files a `Bash` command would write to
  `guard-edit-isolation.sh`, before any checkpoint, and returns its denial. Files in a
  temporary directory are left out unless the command starts in a repository there. That covers
  only writes `bash_write_targets` can resolve (not a path passed through a function or
  a script run from elsewhere). A worktree that the same command creates does not exist
  yet, so a file in it is judged by the checkout around it, and a refusal adds a note to
  split the command. When the guard cannot decide, the result carries a
  `systemMessage` and adds no allow; OpenCode does not show that message.
- `skill-loading.py` runs before every shell command. At its top it imports only what a
  command that writes nothing needs; a function that needs another module imports it. A shell
  command is read with `host_input_paths.py` alone. The whole `host-input.py`, which takes much
  longer to compile, is loaded only to read a transcript or an edit.
- `host-input.py` loads its adjacent `host_input_paths.py`,
  `host_input_prose.py`, and `host_input_records.py` by file path. Install the
  four files together. Missing or unusable siblings are runtime failures,
  not valid empty parse results.
- `remind-review-covers-head.sh` judges the worktree in which the pull-request command
  starts. It asks `host-input.py command-directory`, which follows the folder through the
  text of the command and evaluates nothing. Without an answer, or if that folder does not
  exist, the folder of the call counts. The hook passes its own pattern, so that only one
  place says what a pull-request command is.
- The current-context summary lists the skills that Claude Code put back after a
  compaction in `restored_skills`, with `False` for a text that the host cut. Keep them
  out of `completed_skills`: each reader decides what such a text proves. The
  checkpoints of `skill-loading.py` take whole texts, the end-of-turn checks that ask
  whether the session loaded a skill take any, and the next-step reminders take none.
- Install `guard-merge-authorization.sh` with its adjacent
  `merge-guard-scan.sh` and `merge-guard-grant.py`. Register only the
  entrypoint. A broken module is a hook invocation failure, not an empty
  authorization decision. The existing missing-jq or missing-Git warning
  still takes precedence. The scanner classifies commands; the Python module
  owns the session timeline, `ccl-merge-grant` and the decision on one platform
  merge, and any failure there is a deny.
- `merge-authorization-prompt.sh` records what the user typed and answered in a
  popup. It must never record text an agent or a host wrote: task
  notifications, cross-session messages and subagent prompts stay out. Register
  it for every host event that carries a popup answer.
- A merge subcommand followed only by its help flag (optionally a fixed `2>&1` or
  `/dev/null` redirect) is not a merge; the scanner blanks that one spelling and
  judges the rest of the command. Any other word beside a help flag keeps
  the deny, and so does a command with a continued line or with quotes the scan
  cannot pair exactly (`merge_guard_plain_quotes`).
- `task-entry.sh` asks for chunked skill reads except on a proven Claude Code
  prompt (`CLAUDECODE=1` and a `projects/<dir>/<session id>.jsonl` transcript):
  that host states every cut, the others may drop the middle unmarked.
- A merge grant holds while no covering revocation follows the quoted sentence
  in the timeline. The agent chooses the repository and scope from context.
  Check the quote against the record without inferring scope from its wording.
  Keep the timeline free of counters, locks and per-grant expiry.
- `host-input.py` reads a Codex code-mode turn (tools wrapped in an `exec`
  script) only through its completed `event_msg` `item_completed` records and the
  output that the model received, never the script text: a `FileChange` adds its paths to the edit paths, and a
  `<shell> -c|-lc` `CommandExecution` that exited 0 goes through the same
  byte-compared `SKILL.md` read check as a top-level `exec_command`. Any other
  command shape naming `SKILL.md` stays unverifiable. A skill also counts, however it
  was read, once every line of its installed text is in the tool outputs that the model
  received since the last compaction (`ReceivedSkills`). Never take a command's own
  output for that: a script often prints only a part of it. For the `proposed-next`
  Stop recheck, a completed `defect-diagnosis` read plus an edit inside the
  session `cwd` counts as a delivery, like a `product-rd-workflow`,
  `release-coordination` or `platform-release-engineering` load. A final that
  hands an input or go-ahead back (`hands_back`, last three prose blocks) is
  rechecked after any completed skill load or edit; permission questions and
  announced steps keep the narrower delivery-or-edit evidence. A handoff label wrapped in
  one inline-code pair is still a label. A blocking reminder whose declared action
  names a new or separate session, worktree, agent, chat or terminal
  (`SESSION_DISPATCH`) appends `DISPATCH_STEP`: for a step the current request and
  plan already authorize, launching it is the agent's own action, after checking
  which remaining steps already have a live owner and whose preconditions are
  met; stop, status-only and planning-only outcomes stay as they are.
- The `proposed-next` Stop recheck also tests repository state after a merge:
  when a merge command succeeded in the current user turn (`gh pr merge` or
  `glab mr merge|accept` run in a linked worktree, or `git merge <branch>`
  whose branch is now an ancestor of a non-default target) and that worktree is
  still registered, it blocks once with the `worktree-isolation` teardown
  steps, conditional on the merge having integrated that branch. The session
  working in that tree is not an occupant: the reminder points it at
  `worktree-isolation/scripts/worktree-self-cleanup.sh`, and stays quiet about a tree whose cleanup that script
  already scheduled in this turn. Orca uses one rule for every agent: schedule right after the merge, close the
  original pane three minutes after a final reply with the receipt, and let a user message stop it. The command
  match is best effort and the hook deletes nothing: it skips a merge followed
  by `||` or `&`, here-document bodies, queued merges, and a merge after any
  `cd` other than a `cd <dir> &&` right before it, which sets the directory
  (otherwise the call's). It runs only read-only git commands; the reminder has
  the agent confirm the PR's source repository and branch. For local merges
  too, check continued use regardless of the source branch name.
  Default branches (`main`, `master`, any remote's HEAD), locked
  worktrees (still valid merge targets), a turn whose start it does not find
  (`latest_lines`), and this turn's
  keep words, or a keep word with the worktree's path or branch, stay quiet.
  All git calls share one 1.5 s budget inside the hook's 5 s host timeout; a
  spent budget or any failure is silent. It runs first in the hook, shares the
  turn's one claim with the other reminders, and survives a delivery scan that
  overflows; when it cannot block, the overflow still surfaces.
- A `done` closing of a session whose own Orca workspace has no removal
  scheduled gets one reminder in the whole session, `Own worktree:`, also when
  nothing was merged: remove the tree if the session is finished, or say why
  it stays. Facts decide, never the wording of the reply beyond its last line:
  the workspace that Orca names in `ORCA_WORKTREE_ID` is a linked, unlocked
  worktree on a branch that is not a default one, `origin/HEAD` holds all
  commits of that branch, and the last line does not carry the cleanup receipt
  in the form that `orca_cleanup.py` waits for. A branch
  that waits for its merge therefore stays quiet. So do sessions that
  only inherit the variables of the pane: one that works in another directory,
  and one that the host does not show to be interactive (`claude -p`, `codex
  exec`, Codex helper agents, and every Antigravity session, whose bridge drops
  the entrypoint). Whether the
  session is finished stays the agent's judgment. Any other reminder of the
  same stop comes first, because it means that work is open. This one has a
  claim of its own and neither needs nor uses up the turn's claim. It also runs
  at a retry stop, unless the merge reminder has asked about the same tree. The hook deletes nothing.
- On Codex, a `done` closing while commits of this turn exist only on this
  machine gets one reminder, `Unsubmitted work:`: compare the result with the
  user's goal, then submit it, or name the user's words or the contract that
  keep it local. Two facts decide, never the wording: git printed the commit
  id in this turn, and the commit is on a local branch and on no
  remote-tracking one. A push that git printed after the commit
  (`old..new branch -> branch`) ends the check, because a merge can delete the
  remote branch again; the text of a command never proves a push. A turn
  without that closing pays nothing for the check. It stays quiet without a
  remote, for any other closing line, with `auto_continue: off`, and on other
  hosts. Uncommitted files and commits that print no id (`git commit -q`) do
  not count: they said nothing reliable about unfinished work. It reads the
  turn in the same pass as the cleanup check, shares its time limit and the
  turn's one claim, and joins the other reminders of that stop. It cannot see
  work that stopped after one round and is already pushed.
- On Codex, if the agent responds to our cleanup reminder with a worktree
  hold and no intervening work, use the same single re-stop below to check
  who requested the hold. A worker assignment may appear as a user message.
  Preserve real user limits and occupancy safeguards. The reminder never
  grants authority or schedules cleanup.
- A turn can hold hours of work. A check that needs its start
  must never look for it in a fixed tail: `stop_turn` takes the turn's id
  from the payload (`turn_id`) or from the newest record that carries the
  host's `promptId`, and a check that reads the turn's records takes them
  from `latest_lines`: newest first, each line once, up to 32 MiB. Such a
  reader must also have a time limit (`MERGE_BUDGET_SECONDS`,
  `NOTE_BUDGET_SECONDS`), for reading and for going through the commands: a
  hook that runs past the host's 5 s loses every reminder of that stop. Past
  either limit `TurnOutOfReach` ends the check, so that it never answers from
  part of a turn. A test for such a check puts more than 1 MiB of tool output
  behind the user's message.
- Direct Codex test requests in the current turn get a decision recheck
  without a recognized successful test command. This uses genuine user
  events and command results, never grants authority and cannot certify
  success. A bare claim of missing access on a direct repair request also
  draws a check unless a failed command shows a denial. Neither signal
  decides who has authority. An unresolved request still gets the same
  bounded re-stop after unrelated calls. New tool activity after that cap
  can still trigger independent cleanup and closeout checks. Other hosts
  retain their existing retry rules.
- On Codex, a stop whose previous stop in the same user turn drew this hook's
  continuation reminder or decision recheck, with no tool record (started or
  completed; a `Plan` item is not one) since, gets one `Re-stop check:` block,
  as does one whose only tool records read the guidance the reminder named:
  every completed command, run by `bash`, `zsh` or `sh`, is `cat`, `head`,
  `tail`, `sed -n <range>p`, `grep` or `rg` by bare name with listed options
  over the named files by absolute path (the rules file, the installed policy,
  the user's style file), with no operator or expansion in any word, at least
  one completion, no input to a running shell, and no more calls than
  completed commands (a closed grammar, not Codex's display parse; a nudge,
  not a security boundary, so it does not model commands built to pass it),
  whichever way the host reports the retry and even when the delivery scan
  overflows. A per-user-turn claim and the delivered re-stop prompt itself cap
  it, so the stop after it always ends the turn. A hook prompt (one message can
  carry several, XML-escaped) is this hook's only when its Stop run id names the
  `hooks.json` beside this script and its text starts with one of this hook's
  reason heads; a header counts only at a reason or sentence start. It stays
  quiet when the final is a proven reserved wait or option-question answer with
  no declared action and no contradicting session close, at most eight handoff
  values (a bare quote of the user's words, a `done —` or `none —` relabel or a
  machine-shaped final is not), or when the turn or claim state cannot be
  established. It reads only Codex rollout records; Claude Code transcripts and
  Antigravity, whose bridge never reports a retry, are unchanged.
- In the `proposed-next` Stop recheck, a final that names a step the agent can
  still run (announced, recommended or open, also inside a `done —`/`none —`
  label) is rechecked without work evidence; hand-backs and permission
  questions keep theirs; an unlabelled choice handed back (`hands_decision`: a
  decision left to the user, or a question in the last three prose blocks
  offering alternatives) counts after any tool call other than a skill load
  (`ran_tools`), only without a label; a plain or fact question after edits
  stays quiet.
  `done — <evidence>` is a status label. A
  `blocked: reserved — 「quote」` line needs a restriction or reserved-choice cue
  as well as a source match. A positive instruction or ordinary quality
  finding can draw a decision recheck. The quote (6+
  characters) is in a genuine user prompt in the last 1 MiB, or in the
  committed root `AGENTS.md`/`CLAUDE.md`/`CODEOWNERS` (`git show HEAD:`) or the
  user's global instruction files, and the final names no runnable step; a
  `none` status answer that asks the user to choose between options and names
  no runnable step also ends it. A quote that is not found gets a one-sentence
  correction. Tool output and uncommitted edits are never quote sources. The
  hook reads the user's global instruction files (`~/.claude/CLAUDE.md`,
  `~/.claude/rules/*.md`, `~/.codex/AGENTS.md`, 256 KiB each) only to match the
  quote and never echoes their text; an unreadable file is skipped, which can
  only turn a pass into the one-sentence correction.
- The decision recheck can let the agent confirm a standing hand-back instead
  of repeating it: one line on what changed, then the `proposed-next:` line in
  a §Blockers proof form. The offer appears only when all of these hold:
  - the stop hands back to the user (`hands_back_to_user`) and names no step
    (`names_step`, the detector that also decides the recheck);
  - the section check reports no gap (`sections_note` is empty: sections
    present, or a personal style file turns the check off);
  - the final is at most `CONFIRM_MAX_BYTES` (64 KiB of UTF-8), which also
    keeps the offer's step scan within the Stop timeout;
  - the host is shown to be interactive: not a Claude Code SDK entrypoint
    (`NON_INTERACTIVE_ENTRYPOINT`), and the transcript's first line is
    readable and is not a Codex `session_meta` with source `exec`;
  - no `WAIT_NOTE` is joined, because that text asks for every open question again.
    It replaces the offer's text only: the reminder still spends the format check,
    because it tells the agent to leave the report out;
  - no outstanding-test or unproven-access note is joined, and the turn
    summary exists and shows no requested repair still open
    (`remedy_due`, `checked_repair`), since such a hand-back may not stand as
    it is. A Codex rollout (first record `session_meta`) also needs a complete
    summary (`context_complete`): only Codex records carry an open repair, so
    only there can an unread part hide one. A Claude Code session keeps the
    offer when part of it was not read, because it is past 16 MiB or 20,000
    entries. `CLAUDE_CODE_ENTRYPOINT` identifies Claude Code;
    without it a complete summary is still required, because the Antigravity
    bridge drops it and may run headless.
  Known limit: `codex exec resume` on a thread started interactively keeps its
  first `cli` header, so that run still gets the offer.
  The offer decides only how a standing hand-back is written. Whether it
  stands is still the rules' call, and other reminders joined to the block
  keep their own demands.
- The stop that delivers the offer claims that user turn's `handoff-sections`
  check inside the notice lock, tracked by an internal flag rather than the
  rendered text, so the short reply is not blocked for lacking sections. Like
  the section note, this spends the turn's one format check. When the claim
  state is unavailable, the offer is withdrawn from that stop. On Codex the
  `Re-stop check:` reads the short reply like a rewrite: a proven reserved
  wait ends the turn, while a refused or free-form `blocked:` line is asked
  once more.
- The continuation reminder and the decision recheck keep their Stop reason to
  a few lines: hosts show the reason to the user verbatim (Claude Code shows a
  Stop hook's `additionalContext` too), so the rules live in
  `agent-context/stop-recheck.md` and each reminder names the absolute path of
  the installed copy and the sections to read (§Continuation or §Decision, then
  §Blockers, §Scope limits, §Status-only requests). The path is computed per
  call from the hook's own location, like the handoff-style pointer. Every
  installer that copies `agent-context/` files one by one (the Codex
  marketplace export, the OpenCode runtime) lists that file; edit the rules
  there, never back into a reason string. The one exception is the message rule
  below.
- A reminder says in its own text how to write the message:
  `MESSAGE_TITLES` (what the task is and what it is for, numbers and code names
  explained) and `MESSAGE_KEEPS` (open decisions, failures, untested parts and
  risks stay in). `style_note` carries it, and `proposed_next` adds it to a
  reminder that has no style pointer. Agents rarely open the file with the
  handoff style, so a pointer alone left messages the user could not place. The
  wording won a comparison on 73 real sessions: the new message answered the
  user's question in 62 % of the readings, against 45 % with the old reminder. Do
  not reword it without a new comparison. A personal style file drops
  `MESSAGE_TITLES`, which restates the default style. The re-stop check and `Handoff format check:` were not in the
  comparison and do not add the text. A later-message recheck always carries it,
  also when it joins one of those two or follows another reminder.
- `WAIT_NOTE` joins a reminder when the Stop input lists a running task and the
  final has one handoff line: name the task, do not report again, but repeat
  every open question in full, with what the user must know to decide, and leave
  the rest of the report out. The user often reads only the last message, and a
  text that forbade naming a question made agents drop it. Every such reminder
  carries the whole text, whether or not the detectors see a question, because
  they miss requests such as "say merge". `stop-recheck.md` §Continuation says the
  same; change both together. `awaits_named_task` still sends a message with a
  question back once, and the retry passes.
- `host-input.py` reads one personal file for the `proposed-next`,
  `extraction-overflow` and `question-context` modes: the user's handoff style,
  `${XDG_CONFIG_HOME:-~/.config}/ccl-skills/handoff-style.md` (a relative
  `XDG_CONFIG_HOME` falls back to `$HOME/.config`). Why: its frontmatter
  `proposed_next_alias` adds one localized label beside `proposed-next:` in the
  current final message only (earlier messages count the ASCII label alone),
  the decision recheck (and the continuation reminder, for a hand-back that
  follows it) names the file so the agent formats the hand-back the user's way,
  `auto_continue: off` (also `false` or `no`; anything else keeps it on) turns
  off the Stop reminders that push the agent on (continuation, decision
  recheck, missing handoff line, open repair) while the format, session-close,
  cleanup and later-message checks stay (a hand-back one of those reminders
  would have met still gets the format check), and makes `task-entry.sh` (every
  prompt) and `session-start.sh` (also after compaction) state the opt-out,
  because the standing rules also say to continue; the key counts only at the
  start of a line,
  and a non-empty style body turns off the default-style handoff section check
  (`Handoff format check:`, which otherwise names missing `【A】` (progress) /
  `【B】` (MR/PR summary) sections, and Markdown tables and bold headings when the stop's
  own `proposed-next:` line hands a wait back, once per user turn on decision rechecks, retries,
  and proven reserved waits after a completed skill load or edit) and the popup
  question context check
  (`guard-question-context.sh`, PreToolUse on `AskUserQuestion` and `question`,
  which denies a bare popup ask with no state sentence and fails open on any
  hook or input error; listed in `UNSUPPORTED` in `agy-bridge.py` because the
  bridge does not route `ask_question` before it runs). The read takes at most 32 KiB of UTF-8 from a regular file
  without blocking on special files; the alias is a YAML scalar (one pair of
  quotes, an optional trailing ` #` comment; the key may be indented or have
  spaces before its colon; frontmatter ends at the first `---` line) that must start with a letter and
  hold 1–24 letters (with their combining marks), digits, spaces, dots or
  hyphens, and is not
  `proposed-next` itself, so it cannot open Markdown or swallow a neighbor
  label. Any failure (missing, unreadable, oversized, invalid UTF-8, not a
  regular file, invalid alias) degrades silently to the ASCII label and the
  default style in `agent-context/session-policy.md` §Handoff style (a bullet,
  not a heading, so the pointer names its line range when the file is
  readable). Only the
  file's path enters a hook message, never its text. A user who points the
  file at another location (a symlink) owns that choice, as with their host
  instruction files.
  The alias rewrites only the current final message to `proposed-next:`, line
  by line as `str.splitlines` splits it (the same boundaries as the ASCII
  label, compared in Unicode NFC so a precomposed and a decomposed accent are
  the same label); earlier transcript messages keep the ASCII label, so a new alias
  never reclassifies history. The alias line is parsed with string
  operations, so a long line costs linear time inside the hook's timeout.
  A `done — <evidence>` value is also the session close: it is checked after
  the other rechecks and joins whichever fires (repair, continuation,
  decision, delivery), so a close never replaces one, and a joined wait still
  names the style once; alone it blocks within the turn's one claim, and it
  survives a delivery scan that overflows (it reads only the final and the
  Stop input). It adds no prose reading of its own: it conflicts with another
  handoff value (including a repeated close), with the existing wait,
  permission and hand-back detectors, with `names_step`, and with the Stop
  input's running `background_tasks`. A close beside an open question or a
  failing check that those detectors miss passes; the earlier round's own
  readers for those were removed after four review passes kept finding misses
  in them. Codex and the Antigravity bridge send no task state, so there only
  the detectors count. Quotations are removed line by line before the
  permission and hand-back detectors run, so a quoted checklist item is not a
  hand-back. A later-message block that would ask to repeat the same line
  carries a contradicted close's conflict instead of that instruction. Running tasks are counted whatever their shape; only
  ids made of identifier characters are shown, and task descriptions never
  enter a reminder.
- `agy-bridge.py` adapts Antigravity's hook protocol to these scripts. Policy
  decisions stay in the scripts; the bridge owns only protocol errors, failure
  defaults (edit, delegation, owner-dispatch and merge guards fail closed; a
  merge guard that cannot run blocks every command), verdict aggregation (deny over ask over allow)
  and Stop loop prevention. Its dispatch lists are the binding inventory and must
  equal the command hooks in `hooks.json`; it prints exactly one JSON object per
  event. In `Stop`, `headless-background-stop.sh` stays in `DISPATCH['Stop']`
  for `--bindings` parity with `hooks/hooks.json`, while the runtime loop skips
  spawning it unless `CLAUDE_CODE_ENTRYPOINT` matches `sdk` or `sdk-*`. Its
  shadow transcript (`{key}.jsonl`) holds content only during an
  event and is truncated to zero at event end; in-memory `edit_snippet` text
  forwarded on `PreToolUse:edit` never enters `{key}.jsonl` or `{key}.cache.json`,
  and its incremental parse cache
  (`{key}.cache.json`) stores only structural tags and byte offsets into the
  host transcript (never user prompts, tool output, commands, paths or assistant
  prose) and is swept under `{key}.run.lock` when stale.
- A hook reads its payload fields with one jq call (or zero jq calls on
  `owner-dispatch.sh` `PreToolUse:Bash` when `$PWD` has no `.owner-dispatch.json`
  ancestor and raw stdin cannot name an edit tool), because jq start-up is most
  of a hook's latency. Each value must equal what `$(jq -r '.x // default')`
  gave. A payload the merged read cannot decode that way, or could decode only
  in more than linear time or memory (values over 65,536 characters, NULs,
  long trailing-newline runs), falls back to the per-field reads. A hook
  stalled past the host timeout does not block. `test_hook_field_reads.py`
  pins this against baseline `788470c` for the merge, broad-test and
  edit-isolation guards and the owner-dispatch engine;
  `test_hook_remaining_field_reads.py` pins live `788470c` differential parity,
  stall bounds, peak RSS and jq-spawn counts for `skill-extraction-gate-stop.sh`,
  `remind-review-covers-head.sh`, `remind-post-merge-cleanup.sh` and
  `remind-unverified-cli-flag.sh`.
- `session-start.sh` starts `codex-hook-trust-sync.py sync --from-hook` only
  when the user's consent file
  (`${XDG_CONFIG_HOME:-~/.config}/ccl-skills/codex-hook-trust-sync.json`,
  written by `enable --yes`) exists, detached with all standard streams on
  `/dev/null`; it adds no hook entry. The sync reads personal Codex config and
  writes it only through Codex: it starts `codex app-server` per consented home,
  copies an approval Codex reports as `trusted` in one home into homes where the
  same hook is `modified` or `untrusted` with the same `currentHash`, and writes
  only `trusted_hash` and `trusted_content_hash` of `ccl-skills@ccl-skills:` and
  `ccl-skills@ccl-skills-npm:` entries with `config/batchWrite` and the
  `expectedVersion` it read. It
  never edits `config.toml` itself. Failures degrade silently: a missing or
  failing `codex`, an unreadable config, an unconsented or moved home, a changed
  source or a concurrent writer skips that home and is recorded only in
  `${XDG_STATE_HOME:-~/.local/state}/ccl-skills/codex-hook-trust-sync.last.json`;
  a hook run that finds the lock held exits without touching that file, so it
  keeps the last completed run's result. A manual `sync` exits 1 whenever the
  result is `incomplete`.

- `long_session.py` is a standalone controller shipped beside the hooks.
  Never register it as a Stop command. Only a direct invocation may send the
  specified plan to Claude Code. Keep provider tools disabled and user
  preferences separate from progress in the private home directory
  `~/.ccl-long-session`. Missing usage or unreadable preferences keep the
  current session. An uncertain delivery blocks replay until reconciled.

- `codex_session.py` is a separate, direct development command. Never launch
  it from a hook or an agent. Share the worktree lock and preferences with
  the read-only runner. Only the trusted client may read the login file.
  Forward only the configured model and reasoning effort. Keep model tools
  confined to a disposable copy and verify the exact candidate offline
  before exchanging the one explicitly named source. Never retry uncertainty.

Validation:

- `python3 hooks/test_long_session.py` and `python3 hooks/test_codex_session.py` for both controllers

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`
- `git diff --check`
- `python3 hooks/test_merge_guard_grant.py` and
  `bash hooks/test_guard_merge_authorization.sh` when merge authorization changes
- `python3 hooks/test_agy_bridge.py` when the bridge, `hooks.json` or the root
  `hooks.json` changes
- `python3 hooks/test_hook_field_reads.py` and
  `python3 hooks/test_hook_remaining_field_reads.py` when a hook's payload
  field reads change (`REQUIRE_BASELINE=1` requires `788470c` in local git
  history rather than falling back on shallow clones); regenerate
  `test_hook_field_reads.expected.json` only from the pinned baseline
- `python3 hooks/test_codex_hook_trust_sync.py` and
  `bash hooks/test_session_start.sh` when the hook-trust sync or its start
  changes
