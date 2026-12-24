# Architecture

This page is for maintainers, and for everyone who wants to know how the parts fit together. If you want to change something, read [Contributing](CONTRIBUTING.md) next.

The repository has two parts:

- **Skills** are instructions for an agent. Each one is a folder with a `SKILL.md`, which the agent reads when a task needs it.
- **Hooks** are small scripts that the coding tool runs at fixed points of a session. They bring the routing rules into the session, remind the agent, and refuse some actions.

The skills work without the hooks. But then nothing checks whether the agent has read them.

## How a task finds its skill

Three things help the agent to pick the right skill:

1. **The description of each skill.** The tool shows the agent the name and the `description` of every skill. [How to write a description](../skills/skill-extraction-workflow/references/description-authoring.md) has the rules for this text.
2. **The routing rules** in [`session-start.md`](../agent-context/session-start.md). A hook adds them when a session starts. They say which skill is responsible for which kind of result. The full rules are in [`session-policy.md`](../agent-context/session-policy.md), and the short file links to the right section for each action.
3. **A reminder with every message.** The hook `task-entry.sh` adds the most important part of these rules again, so that the agent loads the skill before it looks into the task. The script does not read your message, picks no skill, and decides nothing about permissions.

All of this is advice. It proves that the agent got the text, not that it follows it.

### Who does what

For every result, one skill is responsible. We call it the owner.

| Question | Answer |
| --- | --- |
| Who is responsible for this result? | Its owner. A narrow request goes straight there. Skills with similar tasks name each other in their descriptions, so that it is clear where one ends and the next one starts |
| Who takes over when the work moves on? | `product-rd-workflow` takes work that has several stages. It passes the work to the skills for requirements, architecture, code, tests, review and release, one after the other |
| What applies at every stage? | The rules about risk, worktrees, permissions, review, observability and checks. They bind every owner, but do not take the work over |

You need all three answers to understand the whole. A plain list of skills, or a fixed chain, would leave something out.

A skill names another one for one of four reasons: the task belongs there, a step is passed on and comes back, a rule is defined there, or the other skill has to change too when this one does.

### Other skill packs

Work always starts with a skill of this repository, even if you have other packs installed. The checks along the way are ours too.

- **superpowers:** if it is installed, a few steps use it: worktrees, writing a plan, and writing skills. If not, the agent follows what our own skills say. So a skill may never depend on it.
- **gstack:** we only compare ourselves with it, to find gaps.

## What the hooks do

[`hooks/hooks.json`](../hooks/hooks.json) lists which script runs at which event:

| When | Event | What happens |
| --- | --- | --- |
| A session starts, or goes on after a compaction | `SessionStart` | The agent gets the routing rules and the state of the repository: branch, latest commits, and whether files have changed |
| A subagent starts | `SubagentStart` | It gets the rules for subagents, [`subagent-start.md`](../agent-context/subagent-start.md) |
| You send a message | `UserPromptSubmit` | The reminder from above. Another script saves your words, because the check of merges compares a permission with what you really wrote |
| The agent is about to do something | `PreToolUse` | See the list below |
| A command has ended | `PostToolUse`, `PostToolUseFailure` | After a broad test run, the agent is told to repeat only what is needed. After a merge, it gets the steps for cleaning up the worktree. Your answers to questions are saved, like your messages |
| The agent wants to stop | `Stop`, `SubagentStop` | If the project uses owner dispatch: was the owner loaded? For the main agent also: did a change to a skill follow the workflow for that, is there a next step that it can take, and is something still running in the background of a session without a user? [What the full install does in a session](session-behavior.md#when-the-agent-stops) has more about the next step |
| The tool compacts the conversation | `PreCompact`, `PostCompact` | The skills that were loaded before count as not loaded, because their text is gone |

Before an action, a hook does one of three things:

**It refuses**

- an edit in the main checkout, or in a worktree that is on the default branch. There are a few exceptions, for example files that Git ignores. A repository with a file `.worktree-only`, like this one, allows none in the main checkout
- a merge of a pull request that you have not authorized, and always a push to the default branch or a merge into it on your machine
- an edit without the owner that the project requires. This is owner dispatch, and it runs only if the project has set it up

**It sends the action back, and the agent tries again**

- the first edit of a source file, unless the skills for its language are loaded, and handing work to another agent, if no owner is loaded. The agent loads the skill first
- a local test run that selects nothing. The agent selects tests, or names one of the allowed reasons in the command
- a question to you that does not say what it is about. The agent adds a sentence

**It only reminds the agent**

- to look up a long option in the help of the program, for some programs whose options are often guessed wrong
- that the tool does not report the end of a process that was started with `nohup` or in a similar way
- that a pipe hides the exit code of a test command
- that the latest commit of a pull request has no finished review

A skill counts as loaded when the agent has read the whole `SKILL.md`. Its name alone, or a result that failed or was cut off, is not enough. Several parts count if they cover the whole file. After a compaction, only what is read from then on counts, even if the log of an earlier read arrives late.

The check for a loaded skill is not a lock. The second try goes through, and so does another action that runs at the same time. No hook and no message from a hook ever gives the agent a permission.

### Differences between the tools

| Tool | How it runs the hooks | What is different |
| --- | --- | --- |
| Claude Code, Codex | Directly, from `hooks/hooks.json` | |
| OpenCode | The plugin [`ccl-skills.ts`](../packages/opencode-plugin/ccl-skills.ts) turns OpenCode's events into calls of the same scripts | OpenCode 1 does not pass the last message on, so the check of the next step does not run |
| Antigravity | The `hooks.json` in the root calls [`agy-bridge.py`](../hooks/agy-bridge.py), which translates in both directions | It has no event for a compaction or for the end of a subagent, and questions to the user are not checked |
| dsh | Not at all | It gets only the skills |

**If a script cannot run,** for example because `jq` is missing, Claude Code and Codex show a warning, and the action goes through. OpenCode and Antigravity refuse an edit or a delegation in that case. If the check of merges is the one that cannot run, OpenCode refuses the commands that look like a merge. Antigravity refuses every command, because the text of a command does not reliably show whether it merges something. A reminder that cannot run is left out.

The contract for the scripts, with all details, is [`hooks/AGENTS.md`](../hooks/AGENTS.md).

## Where things are

| Path | What it is |
| --- | --- |
| `skills/<name>/SKILL.md` | The entry of a skill: when to use it, whom to pass work to, the steps, the hard rules. The agent reads it first, so it stays short |
| `skills/<name>/references/` | The details: checklists, templates, examples. `SKILL.md` says when to read which |
| `skills/<name>/agents/openai.yaml` | The name, the short description and the first prompt that Codex shows |
| `skills/skill-extraction-workflow/` | The skill for changing skills. It has the rules for contributions, and in `scripts/` the main check `check-ccl-skills.sh` and the tests of the routing |
| `agent-context/` | The texts that the hooks add to a session, and the full rules behind them |
| `hooks/` | The scripts, their tests, and two programs that you start yourself, for [long checklists](long-sessions.md) |
| `packages/ccl-skills-npm/` | The npm package: the command `ccl-skills`, and the scripts for a release |
| `packages/opencode-plugin/` | The plugin for OpenCode, and the texts of its `/ccl-*` commands |
| `.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`, `.agents/plugins/` | The descriptions of the plugin for each tool, and the catalogues for Claude Code and Codex |
| `scripts/`, `Makefile` | Installing, updating and checking. `make help` lists all commands |
| `scripts/control-plane/`, `scripts/owner-dispatch/` | Checks that you can [install into your own repository](installation.md#install-the-gates-into-your-own-repository) |
| `scripts/verify-sandbox/` | Runs the checks of another repository in Docker, without a network. It always runs from here and is not installed there, so that a change in that repository cannot weaken it |
| `eval/` | Tasks and data for measuring the skills |
| `specs/` | The plans of changes to this repository, with their reviews and test records |
| `docs/` | Guides for people. What an agent needs is in the skills |
| `.github/workflows/`, `.githooks/` | The checks in CI, the release, and a check before each push that you can turn on |
| `AGENTS.md`, `opencode.json`, `.worktree-only` | How agents work in this repository: the contract, the settings for OpenCode, and the mark that nobody may edit in the main checkout |

When you open this repository in OpenCode, `opencode.json` loads the skills and the routing rules from your checkout. If you have also installed the skills in `~/.agents/skills`, look at what OpenCode has really loaded.

## How a version reaches the users

`packages/ccl-skills-npm/package.json` has the version. A release starts with a tag, `ccl-skills-vX.Y.Z`. The workflow builds the npm package and the archives for OpenCode and Antigravity from this commit. When all of them are published and checked, it moves the branch `stable` there. Claude Code, Codex and OpenCode read the plugin from `stable`, so all of them get the same commit. After an install with npm, the command `ccl-skills` manages a local copy instead.

[Publish a release](npm-release.md) has the steps, and [Install, update and remove](installation.md) has the user's side.

## The checks for a change

[Contributing](CONTRIBUTING.md#5-run-the-tests) says what to run before a push. This is what is behind it.

**The main check** is `check-ccl-skills.sh`. `make test-affected` runs it together with the other checks that your change needs. It fails if

- something private is in the repository, such as an internal name or address
- a skill is missing something or has a wrong format, or it names a skill or file that does not exist
- a `SKILL.md` grows beyond 50,000 bytes, or `session-start.md` gets longer at all
- a skill has changed, but not the texts that have to say the same, or the register does not say what the change means for other skills

Its last line is the result:

- `ccl_skill_check_clean_ok`: everything has passed.
- `ccl_skill_check_interim_ok`: a part did not run, or is still open. The lines above say which. You may push and open a pull request, but do not call the change clean. If the search for private names did not run, do not merge without one of the approvals that the message names.

**Two more things block a change:** the reviews, that is, an independent review and then an attempt to break the change, and the check that every folder with source code has an `AGENTS.md`.

**These only inform:** `make eval-routing-bank` (does a small model pick the right skill?), `make eval-golden-trace` (does a real agent pass the work on as it should?) and `make eval-health` (an overview of the numbers). [The page about measuring the skills](f4-skill-effectiveness-harness.md) says what each of them can and cannot show.

GitHub runs the checks for every push and every pull request. Whether a failed check really stops a merge, and whether a review is required, is a setting of the repository on GitHub. Look there before you say so.
