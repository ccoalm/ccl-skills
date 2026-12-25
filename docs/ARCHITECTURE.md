# Architecture overview

> Maintainers start here. The page shows the current directories, how work is routed, how the repository is distributed and governed, how it relates to external skill packs, and how it installs across projects.

This repository is the **only entry layer** for its Agent Skills. Delivery work always enters through this repository's owner skills, and the lifecycle gates always live there. An external skill pack is a conditional dependency, not another layer:

| External pack | Current relationship |
|---|---|
| superpowers | Only a few tasks go to it, and only when it is installed: worktrees, writing a plan, and writing-skills. When it is not installed, agents follow the principles written into this repository's own skills, and no reference is left dangling |
| gstack | We compare against it when we benchmark for gaps. Nothing here needs it at run time |

## Directory structure

| Path | Purpose |
|---|---|
| `skills/<name>/SKILL.md` | Skill entry point: triggers, routing, core flow, hard rules. **This is read first**, so keep it short and easy to scan |
| `skills/<name>/references/*.md` | The detail: checklists, templates, scenario matrices, examples. SKILL.md points here |
| `skills/<name>/agents/openai.yaml` | Interface overlay for Codex (display_name / short_description / default_prompt) |
| `skills/skill-extraction-workflow/` | The skill about skills: how to extract, update and review them (the authoritative source of the contribution rules) |
| `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` | The repository's validation gate (frontmatter, overlays, leakage, routing, references), including the F4 Tier-1 routing analyzer |
| `skills/skill-extraction-workflow/scripts/eval-routing*.rb` · `eval-golden-trace.rb` | The F4 routing effectiveness harness (static analyzer, low-cost grader, replay with a real agent); see Governance |
| `hooks/` | Claude Code and Codex run the plugin hooks directly. OpenCode calls the scripts through its native event adapter. Antigravity goes through the root `hooks.json` to `agy-bridge.py`, which dispatches to the same scripts. `hooks.json` defines the event bindings; `host-input.py` normalizes host input, `session-context.sh` provides the recovery index, and the tests cover the allow, deny and degraded paths |
| `agent-context/session-start.md` | Routing guidance injected into every session (loaded by the SessionStart hook) |
| `agent-context/session-policy.md` | The full rules. The startup file links to the relevant section for each action, and the path still resolves in an installed package |
| `agent-context/subagent-start.md` | Owner routing rules for work handed to subagents (loaded by the SubagentStart hook) |
| `.worktree-only` | Marks this repository so that the edit guard allows no exceptions in the main checkout |
| `AGENTS.md` · `opencode.json` | The working contract for agents, and the OpenCode configuration described below |
| `scripts/install.sh` · `Makefile` | Install, update, clear caches, run the gates and evaluations (`make help` lists every target) |
| `scripts/control-plane/` · `scripts/owner-dispatch/` · `scripts/verify-sandbox/` | What we install into product repositories: the gate backstop, the owner dispatch gate and sandbox verification (`make install-gates` installs them in one step) |
| `eval/` | Task banks and fixtures for F4: routing tasks, golden traces, skill effectiveness, behavior fixtures |
| `specs/` | Plans, reviews and test records of changes to this repository |
| `packages/` | What we distribute: the single npm package `ccl-skills-npm` (a CLI for all four hosts, offline assets and release verification) and the source of the OpenCode plugin, `opencode-plugin` |
| `.github/workflows/ci.yml` · `.githooks/` | The GitHub Actions workflow that runs the gates, and the local git hooks |
| `docs/` | Handbooks for people and this repository's own reviews; the gates and templates agents execute stay in each skill's `references/` |
| `.claude-plugin/{marketplace,plugin}.json` · `.codex-plugin/plugin.json` · `.antigravity-plugin/plugin.json` | Three native plugin manifests (OpenCode connects through `opencode.json` and `packages/opencode-plugin`); Antigravity also reads the root `hooks.json` |
| `hooks/agy-bridge.py` | The hook protocol bridge for Antigravity. It translates the camelCase protojson payload into the Claude shape for the scripts in `hooks/`, then translates `hookSpecificOutput`/`decision:block` back into Antigravity's `decision`, `injectSteps` and `{}`. From the Antigravity transcript it generates a structured shadow transcript (it does not copy the user's text or tool output, locks per session, reuses a fixed inode, and truncates it at the end of each event). Evidence that a skill was loaded requires `read_file` to cover a whole `SKILL.md` that is byte-identical to the bundled copy |
| `.agents/plugins/marketplace.json` | Marketplace manifest for Codex; the Codex and Claude manifests both use this repository's GitHub HTTPS source |
| `opencode.json` | Local OpenCode configuration of this repository: loads `agent-context/session-start.md` and `skills/`, and defines commands for frequent tasks, so skills can be used and verified directly in the source repository. If a global `~/.agents/skills` is also installed, what OpenCode actually loads is what counts |
| `packages/opencode-plugin/ccl-skills.ts` | Native OpenCode plugin: injects the bootstrap, adapts prompt, tool, subagent and session-idle events to the bundled hooks, and enforces main-checkout isolation for `edit`, `write` and `apply_patch` |
| `packages/opencode-plugin/commands/` | Source of the OpenCode command templates; once installed into `~/.config/opencode/commands/` or a project's `.opencode/commands/`, they provide the `/ccl-*` commands |

## Routing model

- **Driven by descriptions**: each skill's `description` is its routing surface, and AI clients load skills from it automatically. Authoring rules: `skills/skill-extraction-workflow/references/description-authoring.md`.
- **Entry router**: delivery that spans stages goes to `product-rd-workflow` first, which hands work to design, architecture, dev, testing and release.
- **Session injection**: the SessionStart hook injects `agent-context/session-start.md` into Claude Code and Codex. OpenCode loads it through `opencode.json` inside the source repository; in an installed setup, the native plugin's system transform calls the bundled `session-start.sh`.
- **Task entry**: `task-entry.sh` takes a bounded routing section from the same startup file. In `UserPromptSubmit` for Claude Code and Codex, and in OpenCode's system transform, it tells the agent to load the owner skill before exploring or analyzing the task. When implementation or a fix meets something untested, failed or unclear, the agent keeps investigating, fixing and retesting; a report alone does not count as finished. The script does not read the user's prompt, does not pick an owner by keyword, and makes no permission decision. A skill already loaded in the current context can be reused. A successful injection proves only that the prompt was delivered, not that the model follows it.
- **Native Antigravity path**: `.antigravity-plugin/plugin.json` lets `agy plugin install` load the plugin natively, without the lossy conversion of a Claude extension. `SessionStart` injects the startup routing. The first `PreInvocation` of each user turn injects the task entry and records the user's own words. `PreToolUse` covers the editing tools, `run_command` and `invoke_subagent` (subagent context is prepended through `overwrite.Prompt`). `PostToolUse` records popup answers; the reminders it produces, and other non-blocking reminders, arrive at the next `PreInvocation`. `Stop` lets the turn end when `continuationActive` is set or the reason is not `NO_TOOL_CALL`. When the edit, delegation or owner dispatch guard cannot run, the action is denied (as in the OpenCode adapter). When the merge guard cannot run, every command is denied; this is stricter than OpenCode, which denies only landing commands, because the command text cannot reliably show whether it lands something. The host has no compaction event and no subagent-end event, so the matching backstops do not run there.
- **Native OpenCode path**: by default `scripts/install-opencode.sh` syncs skills, commands, the plugin, the bootstrap and `ccl-skills/runtime`, and also refreshes `~/.agents/skills` for compatibility. `--project` syncs the same set into `.opencode/` of the current repository.
- **Runtime checks**: the checks for edit isolation and for authorization each keep their own policy. A separate checkpoint sends two actions back to the agent, once each: the first clear source edit, unless the language skills for the edited files are all loaded, and a delegation when the current context has no verified load of the owner skill. The agent then reads the skill that the existing routing names and retries. The user is not asked to approve reading a skill. A retry, or another call running in parallel, may still execute, so this checkpoint does not guarantee that the right owner was chosen. It also does not replace the owner-dispatch check a project opts into.
- **Recovery after compaction**: `PreCompact` records the old boundary, and `PostCompact` invalidates the old state per actor. Evidence of a reload is accepted only after a new native boundary is confirmed, so a delayed log cannot make an old read count as a new one. Claude Code puts loaded skills back into the context by itself after a compaction: a skill counts as loaded when its whole text is back, and not when the host cut it. The recovery prompt arrives before the next source edit or delegation. Reading only a skill's name, or getting a failed or truncated result, does not count as a full load; a read in parts must cover the whole body. The marker only limits how often the reminder appears; it does not mean a skill is loaded or an action authorized.
- **Handoff and continuation reminders**: the Stop hook on Claude Code, Codex, Antigravity and OpenCode 2 sends the turn back once when the final reply declares a `proposed-next:` that is not a status label. It asks the agent to carry out an action that is authorized and can run, or to respect the current scope and state the real blocker. When there are edits or evidence of R&D delivery, it also sends the turn back once if the last lines announce the agent's own next step (“接下来我会…”, “先推进…”, “Next, I'll…”) or make a step wait for a decision nobody asked for (“还需要确定费用上限”, "the cost cap still has to be decided"), and asks for the step that can run to be done now. A conditional offer that starts with “如需” or “if you want” does not trigger it. When the marker is missing and there is evidence of R&D delivery, the format reminder still applies. Status labels, quoted examples, output that is only for machines, and the host's retry marker do not trigger a new continuation reminder. The hook creates no goal and no authorization, and does not guarantee that the model continues. With its V2 plugin API, OpenCode passes the current final reply to the same Stop hooks; if the reply cannot be read, the handoff is recorded as unverified. Older OpenCode idle events carry no reply, so there the reminder does not run and nothing records that.

Skills work together through three structures. You need all three to see how, so do not flatten them into one list or one fixed chain:

| Structure | Question it answers | How it works |
|---|---|---|
| Owner routing matrix | Who is responsible for this deliverable? | A narrow request goes straight to its one narrow owner; neighboring skills settle boundary disputes by pointing to each other in `Use when` / `Skip` |
| Lifecycle chain | When does a task that spans stages change hands? | `product-rd-workflow` hands work in turn to the requirement, architecture, implementation, testing, review and release owners |
| Cross-cutting constraints | What must every stage satisfy? | Risk, worktree, permission, review, observability and verification gates cut across the stages; they do not become new deliverable owners |

The links between owners do four kinds of work:

- **Routing and boundaries**: the entry router hands out work, and neighboring skills point to each other in `Skip`.
- **Execution and handoff**: a main skill runs sub-steps, or calls another skill back to produce the draft.
- **Reuse and sync**: a skill points to the canonical text, or a rule is extended to its sibling skills.
- **Change and dependency**: impact chains, and conditional external dependencies.

These are ways of working together, not another set of the "eight theories".

| Event | What the hook does |
|---|---|
| `SessionStart` · `SubagentStart` | Injects the routing rules from the file of the same name in `agent-context/`, plus session context such as the current repo, branch, head, dirty state and recent commits |
| `PreToolUse` | Edit isolation, project owner-dispatch, merge authorization, stopping unfiltered local test runs, the limited skill-load checkpoint for source edits and delegation, and a check that a popup question carries its context. Reminders that do not block cover unverified CLI flags, untracked background processes, test commands that hide their exit code, and commits no review has covered |
| `PreCompact` · `PostCompact` | The first records the old boundary; the second invalidates the current actor's old skill state. A later `PreToolUse` delivers the recovery prompt |
| `UserPromptSubmit` | Injects the owner-loading and routing prompt before a task is handled; also records the user's own words in the session timeline, so the merge authorization gate can check a registration against them |
| `Stop` · `SubagentStop` | At the end, checks whether the owner was really invoked. `Stop` also checks whether a skill change went through extraction, the handoff and next step, and background tasks still running in a headless session |
| `PostToolUse` · `PostToolUseFailure` | After a broad local test run, passed or failed, reminds the agent to rerun only what is needed. After a merge command, injects the worktree cleanup checklist (a non-blocking reminder); records popup answers in the session timeline |

## Distribution and updates

The [release guide](npm-release.md) defines the version and the recovery order of each channel. `packages/ccl-skills-npm/package.json` holds the official version, and the lockfile matches it. `ccl-skills-vX.Y.Z` binds the source commit; the release workflow builds the npm package and the OpenCode and Antigravity archives from the same verified assets. The GitHub Release carries a manifest of digests. An enabled release branch moves forward only after npm, the release page and the attachments are all verified to match. As its last step, the workflow builds a plugin-only commit from the same source commit and tags it as `vX.Y.Z` for Orca.

Claude Code, Codex and OpenCode share the same source on `stable`. OpenCode loads `packages/opencode-plugin/git.ts` through the private `package.json` in the root and reads skills, commands and hooks from that one commit. With an npm install, the CLI manages a local snapshot. dsh installs the skills only when the user chooses it. For the upgrade commands and migration limits of each channel, see [installation and updates](installation.md#update).

## Governance

Shared skills need stricter control than a general tool layer over where content came from and what it might leak. GitHub Actions runs the repository gates on push and pull request, but the workflow file by itself does not set up branch protection or required reviews. Those are repository settings; check them separately before you claim they are on.

- **Run the main repository check locally** (`make test-affected` runs it together with the other checks your change needs):

  ```bash
  CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .
  ```

  Read the last line. Only `ccl_skill_check_clean_ok` is a clean landing. `ccl_skill_check_interim_ok` means that part of the check did not run or is still open; the notice above it says which. You may push and open an MR, but you may not call it clean. If the private leakage audit did not run, do not merge without one of the approvals that the notice names.
- **Blocking**: R0 leakage, structure and metadata, routing targets that exist and references across packages, growth of entry files (50KB for one entry, no net growth of `agent-context/session-start.md`), semantic sync, and the impact chain register. The gate output and the matching validator or reference decide.
- **Advisory (does not block a merge)**: `make eval-routing-bank` (routing regression with a low-cost model), `make eval-golden-trace` (hub replay with a real agent), `make eval-health` (dashboard of descriptive signals). For what each can and cannot show, see the [F4 skill effectiveness harness](f4-skill-effectiveness-harness.md).
- **Gates outside this command**: the dual-track review (an independent review plus an adversarial challenge, with the reviewer picked by `code-review`) and contract sync (`check-agent-contract-coverage.sh`).

For how to contribute, see [`CONTRIBUTING.md`](CONTRIBUTING.md).
