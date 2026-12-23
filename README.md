# CCL Skills

[![npm version](https://img.shields.io/npm/v/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills)
[![downloads](https://img.shields.io/npm/dt/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills)
[![license](https://img.shields.io/npm/l/@ccoalm/ccl-skills)](LICENSE)

CCL Skills gives your coding agent a working method for software tasks: find the cause before patching a bug, question a plan before building it, test and review before calling it done.

It is a set of 33 skills, each a folder of instructions the agent loads when a task calls for it. They work with Claude Code, Codex, OpenCode, Google Antigravity, and other tools that support [Agent Skills](https://agentskills.io). Try one skill first, or install all of them with hooks that enforce the method.

## See the difference

We gave Claude Code (Opus 5.6) this prompt in a small sample repository, three times with the `grill-me` skill and three times without:

> Here is my plan, please stress-test it before I start coding: add a "Delete account" button to the settings page. Clicking it calls DELETE /me, which removes the user row straight away and logs the user out.

**Without the skill**, each answer was a report of about 560 words: seven problems, a replacement design, and three or four questions at the end. One opened with:

> **The plan won't work as written.** `DELETE FROM users` will fail for almost every real user, and fixing that the obvious way (cascading deletes) would destroy your invoice records.

**With `grill-me`**, each answer was about 280 words. It named the same blocking problem, then asked for one decision, with a recommendation and the reason:

> **Question 1:** When someone with paid invoices deletes their account, do you remove the `users` row, or keep it with the personal data stripped out?
>
> **Recommended answer:** Keep the row and anonymise it. […]
>
> Do you want to go with anonymising, or does the row have to go? Your answer determines what we settle next: notes shared with other people, then the Stripe subscription.

The skill changes how you work through a plan: one decision at a time. It did not find more problems, and the reports without it listed more of them up front. [Read the prompts and all the answers](docs/demo.md), including a bug fix with the full install.

## Try one skill

This adds `grill-me` and a `skills-lock.json` file to the current project, for Claude Code. It installs no hooks and changes no global settings:

```bash
npx skills add ccoalm/ccl-skills --skill grill-me --agent claude-code -y
```

Start a new session and ask it to `grill me on this plan`. To remove the skill:

```bash
npx skills remove grill-me --agent claude-code -y
```

To see what else there is, run `npx skills add ccoalm/ccl-skills --list`. Some skills hand work to others in the set, so those do more with the full install.

## Quick start

The full install needs Node.js 20 or later. Its hooks also need `git`, `jq` and Python 3; without `jq`, the ones that block edits and merges only show a warning. The installer sets up every supported tool it finds on your machine:

```bash
npm install --global @ccoalm/ccl-skills
ccl-skills install
```

Restart your coding tool, then describe the task as you normally would. The agent picks the skill. You can also name one:

```text
Use defect-diagnosis to find the cause of this failure.
Use testing-strategy to add regression coverage.
```

[Install, update and remove](docs/installation.md) covers Git installs, single tools, branches and automatic updates.

### What the full install changes

Installing adds all 33 skills and a set of hooks for your user account, so they apply in every project. In Claude Code, the hooks:

- **Add instructions** when a session starts and each time you send a message, so the agent picks a skill before it starts work.
- **Block edits in the main checkout** and in a worktree on the default branch, so every change is made on a feature branch in its own Git worktree. A few files a worktree cannot hold are exempt, such as those Git ignores.
- **Block merges and pushes to the default branch.** The agent can merge a pull request once you have told it to in your own words. Direct pushes to the default branch stay blocked.
- **Stop full local test runs** until the agent picks the relevant tests or states why it needs all of them.
- **Send the agent back once** if it starts editing without loading a skill, or stops with authorized work left. You can [turn off automatic continuation](docs/session-behavior.md#turn-off-automatic-continuation).

Other tools support fewer of these controls. Codex asks you to approve the hooks first.

Expect more time and tokens per task. In our sample bug fix, both sides found the cause and added tests. With the full install, the agent worked on a separate branch and left `main` alone, but each run took 40–47 seconds and $0.51–0.56, against 17–19 seconds and $0.13–0.14 without it.

After a code change, the agent is told to have another AI model review it without waiting for you to ask. If you have that model's command-line tool installed, the change goes to its provider. Tell the agent first if your code must not leave your current provider.

Some guides, skill instructions and hook messages are still in Chinese. The agent replies in your language.

### Uninstall

```bash
ccl-skills uninstall --yes
npm uninstall --global @ccoalm/ccl-skills
```

If you use Claude Code and have version 0.27.0 or earlier (`ccl-skills --version`), run `claude plugin marketplace remove ccl-skills-npm` first.

OpenCode files and Claude Code's plugin cache stay on disk. [Remove](docs/installation.md#remove) lists them and covers other install methods.

## Learn more

- [Skill catalog](docs/SKILLS.md): every skill, when to use it, and when to use another one
- [Session behavior](docs/session-behavior.md): what the hooks do while the agent works
- [Long checklists](docs/long-sessions.md): run a long plan across several sessions
- [Repository gates](docs/installation.md#install-the-gates-into-your-own-repository): add the checks to your own repository
- [Architecture](docs/ARCHITECTURE.md): how skills are selected, loaded and checked
- [Theory](docs/skills-theory-foundations.md): why the rules exist

## Repository layout

```text
skills/           Skills, references, and their scripts
agent-context/    Text injected into agent sessions; one file per injecting hook
docs/             Guides for users and contributors
hooks/            Canonical runtime checks consumed by Claude Code, Codex, OpenCode, and Antigravity
scripts/          Installers, gate installers, and repository checks
packages/         Unified npm package and the standalone OpenCode plugin source
eval/             Skill evaluation cases
specs/            Design notes for in-flight repository changes
.claude-plugin/   Claude Code marketplace and plugin manifests
.codex-plugin/    Codex plugin manifest
.antigravity-plugin/ Antigravity plugin manifest (with the root hooks.json)
.agents/          Codex marketplace manifest
.github/          CI workflow
.githooks/        Opt-in local git hooks; enable with `git config core.hooksPath .githooks`
opencode.json     OpenCode config for using the skills from inside this checkout
AGENTS.md         Rules for coding agents working in this repository
.worktree-only    Repository-root marker: no exempt files in the main checkout
```

[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) carries the full table, including what each manifest is for and which hook runs on which event.

## Contributing

Read [the contribution guide](docs/CONTRIBUTING.md) before making a change. It covers worktree setup, repository rules, review, and required checks.

Before pushing, run the checks your change affects with `CCL_SKILL_BASE_REF=origin/main make test-affected`; CI runs the full suites, and every CI check must pass before merge. The [contribution guide](docs/CONTRIBUTING.md) lists the extra checks for some changes and what each CI job runs.

Maintainers should also read the [npm and plugin release runbook](docs/npm-release.md) before changing a version or creating a release tag.
