# OpenCode 2 plugin entry point

OpenCode 2.4 rejects the CCL plugin, so on 2.4 no CCL hook runs: no
bootstrap, no worktree or merge guards, no stop backstop. This plan adds an
OpenCode 2 entry point to the same plugin file. It keeps the 1.x entry point,
refuses OpenCode versions the combined file is not verified on, and makes the
host smoke prove the plugin finished setup on 2.x.

Requester's direction, in order: fix the post-release host smoke's OpenCode
plugin-load stage for OpenCode 2.4+, through the normal flow, without an npm
release. Then, after the diagnosis below showed that the plugin itself fails
to load on 2.4, port the plugin to OpenCode 2.

Baseline: `86e3ab8a` (`main`, the 0.19.1 release).

## Diagnosis

| # | Command (OpenCode 2.4.4 (external) on `PATH`, isolated `HOME`) | Observed |
| --- | --- | --- |
| D1 | `npm --prefix packages/ccl-skills-npm run smoke:host` on the 0.19.1 and 0.19.0 tarballs | fails at `stage=opencode-plugin-load-v1` |
| D2 | `opencode debug config` | prints a JSON array of config sources (`[{"type":"directory",...}]`), with no `plugin` field |
| D3 | `opencode debug agents --standalone --print-logs` with `packages/opencode-plugin/ccl-skills.ts` in `plugins/` | `failed to load plugin ... Plugin must export a default definition with an id and an effect or setup function` |
| D4 | `opencode debug config --standalone --print-logs`, same file | `loading plugin`, then exit before the load result: `debug config` cannot show a load failure |

So the smoke stage fails because the 2.x `debug config` no longer prints a
merged config. Fixing that check alone would make the smoke report a plugin
that OpenCode 2 never loads.

## OpenCode facts this plan relies on

Observed with a private home and probe plugins (not committed). Live turns
used `opencode run --standalone` with a real model. Hook contracts were
cross-checked against the OpenCode v2.4.4 source tag
(`packages/plugin/src/effect/session.ts`, `packages/core/src/session/prompt.ts`,
`packages/util/src/patch.ts`, `packages/core/src/tool/plugin/shell.ts`).

Loader:

- 2.4.4 accepts a file plugin whose default export is an object with a
  string `id` and a `setup(context)` function (or an `effect`). Extra keys
  are ignored. A default function is refused (`Expected object`). A throw in
  `setup` logs `failed to load plugin ... plugin.id=<id>`. `loading plugin`
  is logged before the import, so it does not prove setup finished.
- 1.4.0 and later 1.x read a default export object with `server()`
  (`readV1Plugin`). With `default: { id, server, setup }` and a named
  function export, 1.18.15 and 1.19.6 initialize the plugin exactly once.
- 1.0.0 through 1.3.x call every export as a function
  (`for (const [_name, fn] of Object.entries(mod))`), so a default object
  makes them throw. `readV1Plugin` first appears in 1.4.0 (checked in the
  1.2.0, 1.3.0, 1.4.0, 1.15.0 and 1.17.0 binaries).

OpenCode 2.4.4 plugin context, as used here:

| Need (1.x hook) | 2.4.4 surface | Observed shape |
| --- | --- | --- |
| system prompt (`experimental.chat.system.transform`) | `session.hook("context", cb)` | `{ sessionID, agent, model, system: [{ type: "text", text }], messages, tools }`; a pushed `{ type: "text", text }` reaches the model; pushed entries are not carried to the next call |
| user prompt (`chat.message`) | `session.hook("prompt", cb)`, then events | the hook gets `{ sessionID, messageID, prompt: { text, files, ... }, metadata?, delivery }` while a submitted prompt is prepared, before it is admitted; `session.inbox.cancelled` (`data.inboxID` = that `messageID`) marks a withdrawn prompt |
| tool guard (`tool.execute.before`) | `tool.hook("execute.before", cb)` | `{ tool, info, codemode, sessionID, agent, messageID, id, input }`; a throw blocks the call and the model sees the message; assigning `input` replaces the arguments; Code Mode inner calls fire it too |
| tool result (`tool.execute.after`) | `tool.hook("execute.after", cb)` | adds `status` and `result: { output, content: [{ type: "text", text }], metadata? }`; `result` is copied back when `status` is `completed` |
| stop (`session.idle` event) | `session.hook("experimental.idle", cb)` | `{ sessionID, background }`; runs before the session goes idle, not after an interrupt, a failure or control-only work; `session.synthetic({ sessionID, text })` from it continues the same execution (live: the model answered the injected text, then idle ran again) |
| session directory and parent | `session.get({ sessionID })` | returns the session `Info`: `location.directory` (the session's directory), optional `subpath` (that directory relative to the project), optional `parentID` |
| compaction (`session.compacted`) | `event.subscribe()` | `session.compaction.ended` with `data.sessionID` (failures are `session.compaction.failed`) |
| deletion (`session.deleted`) | `event.subscribe()` | `session.deleted` with `data.sessionID` |
| teardown (`dispose`) | the function `setup` returns | called on shutdown |

Prompt sources in 2.4.4 include the TUI and CLI, the `subagent` tool and
Code Mode `agent()` (child sessions), automations (`metadata.automation`),
goals (`metadata.source`), commands, and the `home_memory` maintenance
session. The prompt hook cannot tell a human prompt from these.

Tool names and arguments that differ from 1.x:

| 1.x | 2.4.4 | Arguments |
| --- | --- | --- |
| `bash` | `shell` | `command`, optional `workdir` (relative to the session directory), `timeout`, `background` |
| `apply_patch` | `patch` | `patchText`; the parser trims header lines and strips `\r` |
| `task` | `subagent` | `agent`, `description`, `prompt` |
| `edit`, `write` | same | `path` (1.x: `filePath`); `~/` is the home directory |
| `skill` | same | `id` (1.x: `name`); result `output.directory` (1.x: `metadata.dir`) |

A completed `shell` result has `output: { exitCode, output, shellID? }`;
`shellID` is present only while the command still runs in the background.

Automations (on by default) run a scheduled shell command or start a child
session without the `shell` or `subagent` tool; they are created with the
`automation_create` tool, whose input carries the `action`. A code
automation's own tool calls fire the tool hooks with the owner's `sessionID`
and `messageID` `msg_aut_<id>_<run>`, and run in the directory saved with the
automation. OpenCode passes an
aliased tool's native tool as `info` to `execute.before`.

Experimental flags that release builds leave off open paths this plan does
not guard: `codemode_agents` (Code Mode `agent()` starts children without
the `subagent` tool), `full_codemode` (Code Mode file APIs bypass the file
tools), `machines` (`name:path` targets on another computer) and
`opencode_api`.

Native skills in `~/.config/opencode/skills` still load in 2.4.4.

## Design

One file, `packages/opencode-plugin/ccl-skills.ts`, keeps every behavior in
the existing `CclSkills` 1.x hook object. A new OpenCode 2 `setup(context)`
builds that object once and translates each 2.4 callback into the matching
1.x call, then writes the result back. The guard, transcript, hazard-card
and stop logic stays in one place, so both entry points enforce the same
rules.

Exports: the named `CclSkills` stays, and the default export is
`{ id: "ccl-skills", server: CclSkills, setup }`.

Shared-code changes (both entry points):

- Hook inputs may carry a `directory`. When present it replaces the
  plugin's fixed directory for that call: hook `cwd`, payload `cwd` and
  relative target paths. 1.x never passes it.
- Bash guards run in the command's effective directory: `workdir`, when
  given, resolved against the call's directory.
- Patch headers are matched on trimmed, `\r`-stripped lines, with any
  character in the path, a superset of what the 2.4 parser accepts.
- Target paths expand `~` and `~/` only for OpenCode 2, joined as OpenCode
  joins them (`~//x` stays under the home directory); 1.x tools take them
  literally.
- A Bash hook gets the effective directory as `cwd` and no `workdir`, so no
  hook applies it twice.

Translation rules (2.x entry point only):

- Each call reads the session once with `session.get` and passes
  `location.directory` as `directory`.
- A call is judged by its native tool (`info.id`, else the called name).
  Names map `shell`→`bash`, `patch`→`apply_patch`, `subagent`→`task`; others
  pass through. The `skill` tool's `id` is passed as `name`. `edit` and
  `write` are judged by `path` alone, the field OpenCode 2 writes to.
- `execute.before` passes a copy of `input` as `args`. Afterwards only keys
  the 2.4 input already had are written back, so a 1.x-only key never
  reaches a 2.4 tool's schema. The subagent `prompt` carries the delegation
  context as 1.x `task` does. Shell advisories that 1.x puts in
  `args.prompt` are kept per call and appended to that call's result.
- Fail closed: an `edit`, `write` or `patch` call with no target the guard
  can read is refused, and a failed `session.get` refuses the call. Any
  throw propagates. Hook registration errors fail `setup`, which OpenCode
  logs as a load failure.
- `automation_create` is checked when the automation is created: a shell
  action naming `git`, `gh`, `glab` or `hub` with push, merge or accept, or
  `curl` or `wget`, is refused, and a prompt to a subagent goes through the
  delegation checks as a `task` dispatch.
- A code automation's own calls (`msg_aut_`) cannot push or merge, and their
  file changes need absolute paths, since the plugin cannot see the
  automation's saved directory.
- `execute.after` runs only for `completed`. It passes the result text and,
  for `skill`, `metadata: { name: <id>, dir: <output.directory> }`. For
  `shell` it passes `exitCode`, marks a final result with no exit code as
  interrupted, and skips the post-merge cleanup reminder while `shellID`
  shows the command still running. Text the 1.x hook adds
  becomes one more `{ type: "text" }` content part.
- `context` passes the entry texts as `system`; strings the 1.x hook adds are
  pushed as `{ type: "text", text }`.
- Every prompt reaches the 1.x merge-authorization prompt hook when it is
  submitted, during preparation and before the next tool call, as Claude
  Code's `UserPromptSubmit` does. A trusted prompt (top-level session, no
  `parentID`, no host `metadata`) passes its text; any other prompt passes
  empty text, which revokes but never grants: child, automation and goal
  prompts are written by a model or a schedule. A cancelled prompt passes
  empty text again, taking back what it granted.
- `experimental.idle` runs the 1.x stop hooks. A block reason is admitted
  with `session.synthetic`, so the model continues in the same execution.
  An interrupt or failure runs no stop hook, as in Claude Code.
- Compaction runs hooks only for sessions this instance has seen in a hook,
  so one project's instance never acts on another's session. Deletion
  cleanup runs for any session; for one this instance never served it
  changes nothing.

Version support: the npm adapter's install, update and doctor read
`opencode --version` already. They now refuse anything outside 1.4–1.x and
2.4–2.x with `host-unsupported` (exit 4), naming the version. 1.0–1.3 throw
on the combined file. 2.0–2.3 and 3.x have unverified hook contracts (2.3
changed the skill result), and doctor cannot prove the plugin works there.
`scripts/install-opencode.sh` refuses the same versions when an `opencode`
binary is found; with none it installs as before. The README lists the
versions verified: 1.18.15, 1.19.6 and 2.4.4.

Host smoke: `opencode-plugin-load-v1` branches on the OpenCode major. 1.x
keeps the `debug config` `plugin` array check. 2.x sets
`CCL_SKILLS_SETUP_MARKER` and runs
`opencode debug agents --standalone --print-logs` in the workspace. The
plugin writes that marker file only after every hook registered, so the
stage requires the marker plus no `failed to load plugin` line.

Rejected alternatives:

- Fix the smoke check only: it would turn a loading failure into a false
  pass, or keep the smoke red with no fix.
- Two plugin files (one per major): 2.x loads every file in `plugins/` and
  would warn on the 1.x file. 1.0–1.3 would call the 2.x file's default
  object. Install-time selection breaks as soon as the user upgrades
  OpenCode, which is how this defect appeared.
- Rewrite the hooks natively for 2.x: two copies of guard logic that must
  stay identical. Translation keeps one.
- Event stream alone for prompts and idle: no ordering with tool calls, and
  it receives every project's sessions. Grants, revocations and the stop
  hook use the ordered hooks; only cancellation comes from an event.
- Grant on delivery (`session.inbox.delivered`), revoke at preparation:
  tried after the implementation review. The delta review showed it loses a
  revocation queued behind a newer prompt, misses attachment-only prompts,
  and depends on callback order; granting at submission, as 1.x and Claude
  Code do, has none of these.
- Skip the stage on 2.x: hides the defect.

## Plan review dispositions

Review: Codex (gpt-6.2-sol), `review_diff.py --mode review` on the first
draft; 6 P1, 8 P2. Each finding was checked against the v2.4.4 source or a
live probe.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 grant provenance: model-written prompts can arm a grant | adopted: top-level sessions without host metadata only (1.x `chat.message` keeps its behavior) |
| 2 | P1 revocation ordering against the event stream | adopted: `session.hook("prompt")`, which runs before admission |
| 3 | P1 shell `workdir` and moved sessions | adopted: per-call `directory` from `session.get`, `workdir` resolved against it |
| 4 | P1 patch headers the 2.4 parser accepts | adopted: trimmed, `\r`-stripped header matching |
| 5 | P1 Code Mode `agent()` delegation | not adopted in code: `codemode_agents` is off in release builds; documented as an unguarded path |
| 6 | P1 translation failure must refuse | adopted: fail closed on unreadable targets and session lookups; registration errors fail setup |
| 7 | P2 server-wide events | adopted: hooks for prompt and idle; events only for sessions this instance has seen |
| 8 | P2 stop backstop after settlement | adopted: `experimental.idle` plus `session.synthetic` |
| 9 | P2 shell completion status | adopted: `exitCode` passed; no reminder while `shellID` is present |
| 10 | P2 shell advisories dropped | adopted: appended to the call's result |
| 11 | P2 unverified 2.x range | adopted: 2.0–2.3 and 3.x refused |
| 12 | P2 source installs on old 1.x | adopted: the same refusal in `scripts/install-opencode.sh` |
| 13 | P2 load logs do not prove setup | adopted: setup marker written after registration |
| 14 | P2 smoke the supplied tarball's plugin | not adopted: the lifecycle stages test the candidate tree by design, and `TGZ_PATH` checks only artifact doctor output; changing that is outside this fix |

## Implementation review dispositions

Review: Codex (gpt-6.2-sol), `review_diff.py --mode review` on `b6088221`;
6 P1, 7 P2, 2 P3. Each finding was checked against the v2.4.4 or v1.19.6
source.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 `subpath` appended to the session directory | adopted: `location.directory` alone (v2.4.4 `session.ts` sets `subpath` relative to the project) |
| 2 | P1 legacy `filePath` shadows the native `path` | adopted: `edit` and `write` judged by `path` |
| 3 | P1 patch path with an internal `\r` or U+2028 | adopted: any character after the header |
| 4 | P1 1.x reads `~/` literally | adopted: home expansion for OpenCode 2 only |
| 5 | P1 a grant armed at preparation survives a cancelled prompt | adopted: a cancelled prompt revokes (`session.inbox.cancelled`); the delivery-time grant first used here was replaced after the delta review |
| 6 | P1 automations skip the guarded tools | adopted: `automation_create` checked at creation |
| 7 | P2 aliased tool names | adopted: judged by `info.id` |
| 8 | P2 `full_codemode` file APIs | not adopted in code: off in release builds; listed with the other unguarded flags |
| 9 | P2 shell advisories lost in Code Mode results | not adopted: appending them to the structured shell output would change data a script parses; advisories never block |
| 10 | P2 no cleanup reminder when a background merge finishes | not adopted: the reminder is advisory, and a missing one leaves branches in place |
| 11 | P2 signal-killed merge gets the reminder | adopted: interrupted when the final exit code is `null` |
| 12 | P2 version read from the first version-shaped text | adopted: the whole `--version` stdout must be one version; a prerelease of x.4.0 is refused; the source installer also needs exit 0 |
| 13 | P2 smoke stub writes the marker without running setup | not adopted: the stub tests the script's decision; V1 tests the marker comes after registration, and V12 runs the real setup |
| 14 | P3 deletion skipped for evicted sessions | adopted: deletion cleanup for any session |
| 15 | P3 test modules left in the temp directory | adopted: removed after import |

## Challenge dispositions

Challenge: Codex (gpt-6.2-sol), `review_diff.py --mode challenge` on
`a8b6b325`; 5 P1, 2 P2, all adopted.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 a queued grant survives a newer prompt | a newer prompt revokes at submission (V7); first fixed by dropping pending grants, replaced after the delta review |
| 2 | P1 `git -C <dir> push` passes the automation check | scheduled commands use a broader landing match (F) |
| 3 | P1 a code automation's shell call can use the session's grant | automation runs (`msg_aut_`) cannot push or merge (F) |
| 4 | P1 `~//x` resolves outside the home directory | joined as OpenCode joins it (V4) |
| 5 | P1 an automation's relative edit resolves against the wrong directory | automation runs need absolute file paths (F) |
| 6 | P2 owner dispatch applies `workdir` twice | Bash hooks get `cwd` without `workdir` (V3) |
| 7 | P2 an empty preparation prompt suspends a target-goal grant | a trusted prompt passes its own text, so a neutral one keeps the grant (G); first fixed with a neutral placeholder, replaced after the delta review |

## Delta review dispositions

Review: Codex (gpt-6.2-sol), `review_diff.py --mode review --base a8b6b325`
on `ecdeddf4`, the last external review; 2 P1, 4 P2, 1 P3. Two P1s and one
P2 came from the delivery-time grant, so it was replaced, not patched: the
prompt hook grants at submission and a cancelled prompt revokes. Each item
was handled with a failing test first.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 a newer prompt drops a queued revocation | resolved by the redesign: every prompt acts at submission (G: stop then status) |
| 2 | P1 an attachment-only prompt keeps a target-goal grant | resolved by the redesign: its empty text is not neutral (G) |
| 3 | P2 pending-grant order depends on lookup completion | resolved by the redesign: no pending grants; a late neutral prompt can only clear a one-shot grant, which fails safe |
| 4 | P2 `cwd`/`Cwd` in shell arguments reach the hook | adopted: Bash hook input drops `workdir`, `cwd` and `Cwd` (V3) |
| 5 | P2 the landing match spans commands | adopted: matched within each command; `git log --grep=merge` is still refused, which only blocks scheduling (F) |
| 6 | P2 unbounded scan of a scheduled command | adopted: commands over 16 KiB are refused (F) |
| 7 | P3 no test for a relative patch move in an automation run | adopted (F) |

## Risk routing (`feature-risk-router`)

- risk tags: `security-review` (the plugin hosts the worktree, merge-authorization, owner-dispatch and delegation guards; this restores them on 2.x and must not open a bypass), `permission-access` (merge grants), `external-integration` (OpenCode host API), `api-contract` (plugin module export shape read by two loader generations), `release-ops` (host smoke is a release check).
- required gates: behavioral guard matrix through the 2.x entry point; live 2.4.4 turn showing a guard block; 1.x load on a real 1.x binary; host smoke on 2.4.4; `code-review` review and challenge; `npm-packages` lanes.
- skippable: visible UI (`visible surface: no`, plugin runtime only); data migration (none).
- stop reasons: none open. Security gate status: `security-first-pass-only`. Parity is checked against the existing guard tests; no dedicated security owner is available.
- security 4 questions: (1) caller-controlled: tool name and arguments, prompt text, prompt metadata, event payloads, all produced by the model, a schedule or the host; (2) blast radius: a forged grant phrase in a model-written prompt would allow a merge, so grants are read only from top-level, metadata-free prompts, and automation runs never use one; an unmapped tool name passes through unchanged, as in 1.x; (3) trust root: the host's callback objects and its own session store (`session.get`), never prompt text, for session identity, directory and parent; (4) negative cases: V3, V4, V7 and V8 below.

## Test-layer decisions (`testing-strategy`)

| Layer | Decision | Command / evidence |
| --- | --- | --- |
| type check | run | `tsc -p packages/opencode-plugin/tsconfig.json` (inside `npm --prefix packages/ccl-skills-npm test`) |
| unit / integration | add | `node --test test/opencode-v2-plugin.test.mjs` (V1–V9, D, F, G), the 1.x suite `test/opencode-hooks.test.mjs`, adapter cases in `test/host-adapters.test.mjs` (V10), `scripts/test_install_opencode_skill_migration.sh` (V11) |
| E2E / host smoke | run | `npm --prefix packages/ccl-skills-npm run smoke:host` on OpenCode 2.4.4 (V12) |
| live / manual | run | private-home 2.4.4 `opencode run` turns with the built plugin (V13); 1.19.6 (external) load with the built plugin |
| full lanes | run | `make test` (umask 022), `npm --prefix packages/ccl-skills-npm test`, `npm --prefix packages/ccl-skills-npm run test:pack` |

## Test-case register

Each case runs RED on the baseline before the code change. Unit cases drive
the 2.x `setup` with a fake context that records registrations and serves
`session.get`.

| ID | Scenario | Layer | Expected on baseline |
| --- | --- | --- | --- |
| V1 | default export is `{ id, server: CclSkills, setup }`; named `CclSkills` stays; no other runtime export; setup writes `CCL_SKILLS_SETUP_MARKER` after registering | unit | fail |
| V2 | `context` adds the bootstrap once as a `{ type: "text" }` entry | unit | fail |
| V3 | `shell` merge command refused without a grant, also under an alias; guards run in `workdir`, and in a nested session's `location.directory` | unit | fail |
| V4 | `edit` (`path`, also `~/` form, also with a harmless `filePath`) and `patch` (indented, CRLF, `\r` or U+2028 in a path) on the protected checkout refused; in a linked worktree allowed; an `edit` with no readable path refused; `session.get` failure refuses | unit | fail |
| D | 1.x keeps `~/` literal: a write to `~/repo/...` under the project is not judged as the home repository | unit | fail |
| V5 | `subagent` gets the delegation context in `prompt`; `shell` input gains no key; a shell advisory reaches the result | unit | fail |
| V6 | `skill` completion from the CCL root records the owner in the transcript; a same-named foreign skill does not | unit | fail |
| V7 | a grant phrase in a top-level prompt arms the grant and a following merge passes; the same phrase in a child session or with `metadata.automation` does not; a cancelled prompt and any later prompt revoke | unit | fail |
| F | `automation_create` refuses a merging shell action (also `git -C`, `cd … && git push`), an over-long command and an unchecked subagent prompt; an automation run cannot merge or edit a relative path, including a patch move; `git status; echo merge queue checked` passes | unit | fail |
| G | a target-goal grant survives a neutral prompt; an untrusted prompt, a non-neutral prompt followed by a neutral one, and an attachment-only prompt suspend it | unit | fail |
| V8 | `experimental.idle` runs the stop hooks and admits a block reason with `session.synthetic`; no stop hook runs without the idle hook | unit | fail |
| V9 | `shell` result with `shellID`, or final with `exitCode: null`, gets no post-merge reminder; completed merge with `exitCode: 0` does | unit | fail |
| V10 | install, update and doctor refuse `opencode` 1.3.0, 2.3.0, 3.0.0, 2.4.0-beta.1, 1.4.0-rc.1 and output with a leading extra line, with `host-unsupported`; 1.4.0, 1.19.6, 2.4.4 and 2.5.0-beta.2 proceed | unit | fail |
| V11 | `scripts/install-opencode.sh` refuses `opencode` 1.3.0, 2.3.0, 3.0.0 and 2.4.0-beta.1 on `PATH` and installs with 2.4.4 | integration | fail |
| V12 | host smoke on 2.4.4: the stage passes with the new plugin; it fails with the baseline plugin | host smoke | fail |
| V13 | live 2.4.4: bootstrap present; protected-checkout edit refused; idle stop hook reachable | live | fail |

## Implementation boundary

- baseline: this plan, branch `ccoalm/opencode-2-plugin`, worktree
  `smoke-opencode-24` (distinct git dir, non-default branch).
- owners loaded: `product-rd-workflow`, `defect-diagnosis` (cause),
  `typescript-dev` (plugin and adapter code), `testing-strategy`,
  `feature-risk-router`; `code-review` at review.
- `multi-agent-delegation`: not plausible. The plugin, adapter and smoke
  edits are serial, and each depends on the one before it.
- visible UI: `visible surface: no`. Plugin runtime and CLI status output
  only; the one new refusal status is machine-readable.
- shared gate: the host smoke is a release check, not a merge gate; the
  stage keeps its pass/fail meaning (the plugin is set up) and gains a 2.x
  branch.
- npm release: out of scope (requester).

## Verification evidence

Recorded in `evidence/validation.md` from actual runs.
