# CCL Skills

[![npm version](https://img.shields.io/npm/v/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills) [![downloads](https://img.shields.io/npm/dt/@ccoalm/ccl-skills)](https://www.npmjs.com/package/@ccoalm/ccl-skills) [![license](https://img.shields.io/npm/l/@ccoalm/ccl-skills)](LICENSE)

CCL Skills tells your coding agent how to work, so you don't have to spell it out in every prompt: find the cause before patching a bug, question a plan before building it, test and review a change before calling it done.

It is a set of 33 skills. Each is a folder of instructions that the agent loads when a task calls for it. They work with Claude Code, Codex, OpenCode, Google Antigravity and other tools that support [Agent Skills](https://agentskills.io).

You can [try one skill](#try-one-skill) in a single project, or [install all of them](#quick-start) with hooks, which remind the agent of the method and block some actions.

## See the difference

We gave Claude Code (Sonnet 5.6) this question in a small made-up repository that sends payment reminders, six times with the full install and six times without any skills:

> CI failed once on my branch, and passed when I ran it again. The log of the failed run is in ci.log. My branch only changes the README. What went wrong, and can I merge?

All twelve answers named the right cause, and all warned that a customer could get the same e-mail twice. The rest differs:

| | Without skills | With the full install |
| --- | --- | --- |
| Working, tested fix on a branch of its own | 0 of 6 | 6 of 6 |
| Cause proved by turning the failure on and off | 0 of 6 | 6 of 6 |
| Time per run | up to 2 minutes | 6 to 17 minutes |
| Cost per run | $0.05–0.06 | $0.24–0.32 |

The cost leaves out the second AI model, Kimi, which reviewed the fix in five of the six runs with the full install.

Without skills, each answer suggested code for a fix. One put it this way:

> I haven't applied or tested it, and I changed nothing in your repo.

With the full install, one said:

> A new test forces the two workers to overlap. It failed before the fix and passes after it.

The question didn't ask for a fix, so the full install did more than was asked. We tried four tasks in all. The other three showed no difference in quality, and on those the full install cost about two to four times as much. [See every task and count, and all answers to this one](docs/demo.md), including the results with Opus 5.6.

### In real work

**One week on a real product.** A maintainer of these skills builds a product with them, in five private repositories. From 17 to 24 December 2026, 411 changes merged there could be matched to agent sessions:

- **321 were reviewed by another AI model before the merge**, mostly by Codex, and some by OpenCode, Kimi or Gemini. In 174 of these changes, the review reported at least one serious problem.
- **Most of the problems we followed up were fixed.** We picked 60 single problems at random, and two Claude models judged from the records what became of them. The agent accepted and fixed 46 of them before the merge (29 in running code, 14 in plans or documents, 3 in tests), rejected 2 as wrong and left 3 open. For the other 9, the fix came later or the records are unclear.
- **This doesn't show fewer defects later.** Nearly every larger change shows some trace of a review, so there is no clear group without one to compare with.

The repositories are private, so you can't check these numbers, and there is no second version built without the skills. [How we counted](docs/demo.md#one-week-on-a-real-product).

**A change you can check.** This repository is built with its own skills too. [Pull request #404](https://github.com/ccoalm/ccl-skills/pull/404) repaired a comment that never listed newly failing tests. The agent found that each test run was compared with itself, and wrote tests of which 39 fail on the old script. The review raised seven more problems, five right and two partly right, and every real one was fixed before the merge. [Its record](specs/pr-comment-new-failures/evidence/validation.md) lists them all.

**Other models.** Kimi, DeepSeek and Claude Opus 5.6 each got four tasks with a hidden defect behind a side question, such as "can I merge?". That made 24 runs with the skill and 24 without. Told to follow `defect-diagnosis`, they proved the cause and fixed the defect in all 24. Without it, they proved the cause in 8 and fixed none. The skill's text was improved on these same tasks, so [expect less on new ones](specs/skill-effectiveness-optimization/evidence/s14-defect-diagnosis-purpose.md#replay).

## Try one skill

This adds `defect-diagnosis` to the current project for Claude Code. It installs no hooks and changes no global settings:

```bash
npx skills add ccoalm/ccl-skills --skill defect-diagnosis --agent claude-code -y
```

Start a new session, name the skill and describe a real problem. When you add only one skill, the agent usually doesn't load it unless you name it:

```text
Use the defect-diagnosis skill. CI failed once, then passed. What went wrong?
```

It may put a fix on a new local branch even if you only asked a question. With the question from the comparison, it left a tested fix in all six of our runs, which took 4 to 10 minutes and $0.19–0.34 each.

To remove the skill:

```bash
npx skills remove defect-diagnosis --agent claude-code -y
```

This leaves `skills-lock.json` and an empty `.claude/skills` folder, which you can delete.

To see the other skills, run `npx skills add ccoalm/ccl-skills --list` or read the [skill catalog](docs/SKILLS.md). Some skills hand work to others in the set, so those do more with the full install.

## Quick start

The full install needs Node.js 20 or later. Its hooks also need `git`, `jq` and Python 3; without `jq`, the ones that block edits and merges only show a warning. The installer sets up every supported tool it finds on your machine:

```bash
npm install --global @ccoalm/ccl-skills
ccl-skills install
```

Restart your coding tool, then describe the task as you normally would. The agent picks the skill. You can also name one, for example "Use testing-strategy to add regression tests". [Install, update and remove](docs/installation.md) covers Git installs, single tools, branches and automatic updates.

### What the full install changes

It adds all 33 skills and a set of hooks to your user account, so they apply in every project. In Claude Code, the hooks:

- **Add instructions** when a session starts and each time you send a message, so the agent picks a skill before it starts work.
- **Block edits in the main checkout**, so every change is made on a feature branch in its own Git worktree. A worktree with the default branch checked out is blocked too. A few files are exempt, such as those Git ignores.
- **Block merges and pushes to the default branch.** The agent can merge a pull request once you have told it to in your own words. Direct pushes to the default branch stay blocked.
- **Stop full local test runs** until the agent picks the relevant tests or states why it needs all of them.
- **Remind the agent once** to go on, if its last message still names a step you authorized, and to load a skill, if it starts editing without one. You can [turn off automatic continuation](docs/session-behavior.md#turn-off-automatic-continuation).

Other tools support fewer of these controls. Codex asks you to approve the hooks first. One optional [test report comment](docs/auto-test-manual.md) is still written in Chinese.

**It costs time and money.** On the four tasks we tried, the full install cost about two to six times as much, and most runs took several times as long. The question about CI above was at the top of that range. For quick questions and small edits, that is often not worth it.

**Your code may go to another AI provider.** After a code change, the agent is told to have another AI model review it without waiting for you to ask. The reviewer can be Claude Code, Codex, Gemini (through Antigravity's `agy`), Grok, Kimi or OpenCode, if you have a supported version installed, but never the model family that wrote the change. The change goes to that reviewer's provider. Tell the agent first if your code must not leave your current provider. That is an instruction to the agent, not a technical block.

### Uninstall

```bash
ccl-skills uninstall --yes
npm uninstall --global @ccoalm/ccl-skills
```

If you use Claude Code and `ccl-skills --version` says 0.27.0 or earlier, run `claude plugin marketplace remove ccl-skills-npm` first.

OpenCode files and Claude Code's plugin cache stay on disk. [Remove](docs/installation.md#remove) lists them and covers other install methods.

## Learn more

- [Skill catalog](docs/SKILLS.md): every skill, when to use it, and when to use another one
- [Session behavior](docs/session-behavior.md): what the hooks do while the agent works
- [Long checklists](docs/long-sessions.md): run a long plan across several sessions
- [Repository gates](docs/installation.md#install-the-gates-into-your-own-repository): add the checks to your own repository
- [Architecture](docs/ARCHITECTURE.md): how skills are selected, loaded and checked, and what each directory holds
- [Theory](docs/skills-theory-foundations.md): why the rules exist

## Contributing

Read [the contribution guide](docs/CONTRIBUTING.md) before making a change. It covers worktree setup, repository rules, review and the checks to run before you push. Maintainers should also read the [npm and plugin release runbook](docs/npm-release.md) before changing a version or creating a release tag.
