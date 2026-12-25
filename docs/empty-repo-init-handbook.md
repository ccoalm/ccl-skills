# Setting up an empty repository

This page tells you which skills to call, and in what order, to get from an empty Git repository to one that you can develop in, with tests and a test report. It covers Python (FastAPI, Django, Flask) and Node, including projects that use Vite.

It is a checklist for the mechanical part and does not replace [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md). Whether to build something, and how to split the work, is still decided there. Each step is marked as required, recommended or optional, so take what you need.

| If | Read |
|---|---|
| it is day 1 of the repository | [The phases at a glance](#the-phases-at-a-glance), then [Python](#python-4-steps) or [Node](#node-4-steps) |
| you want to know which steps every stack needs | [Phase 0](#phase-0-setup-for-every-stack) |
| you want to know why a skill is not listed | [Skills you do not need on day 1](#skills-you-do-not-need-on-day-1) |
| your project uses Vite | [What changes with Vite](#what-changes-with-vite) |

## The phases at a glance

| Phase | What you set up | Skills, in this order |
|---|---|---|
| 0 | The basics, once, for every stack | `worktree-isolation` → `agents-file-coverage-gate` → `product-rd-workflow` (goal, scope and acceptance criteria) |
| 1 | The skeleton for your stack | Python: `software-architecture` → `python-service-dev`<br>Node: the skill that [fits what you are building](#choose-the-skill-for-phase-1), and `typescript-dev` as well if you use TypeScript |
| 2 | Testing | `testing-strategy` |
| 3 | Test cases and the report | `test-artifact-management` |
| 4 (can wait) | Release and observability | `platform-release-engineering`, `platform-observability`, `feature-risk-router` |

To call a skill, name it in your prompt: "Use `<skill-name>` to …".

## Phase 0: setup for every stack

After this phase, nobody edits main directly, the root and every directory with source code have an `AGENTS.md`, and every new requirement starts with a charter: a short note on its goal, its scope and how you will know that it is done. An `AGENTS.md` tells AI agents the rules for its directory.

| Step | Skill | When | Needed | Prompt |
|---|---|---|---|---|
| 0.1 | [`worktree-isolation`](../skills/worktree-isolation/SKILL.md) | As soon as the repository exists and has a first commit, because a worktree starts from a commit. `git commit --allow-empty -m "Start the repository"` is enough | **Required** | "Use worktree-isolation to create a worktree with a feature branch for this repository" |
| 0.2 | [`agents-file-coverage-gate`](../skills/agents-file-coverage-gate/SKILL.md) | Once the worktree exists | **Required** | "Use agents-file-coverage-gate to set up AGENTS.md coverage in this repository" |
| 0.3 | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) | When the first real requirement arrives | **Required** | "Use product-rd-workflow to plan this new project: write the charter and the acceptance criteria, and list the skill for each part" |

You must finish 0.3 before you write the first line of application code. It decides the acceptance criteria, where each work product goes, and which parts are risky. Every later skill uses these decisions.

## Python (4 steps)

At the end you have a backend that runs, in FastAPI or a similar framework, with pytest and a test report. Finish Phase 0 before you start.

| Step | Skill | What to do | What you get | Needed |
|---|---|---|---|---|
| P1 | [`software-architecture`](../skills/software-architecture/SKILL.md) | Decide on service boundaries, layers, the database and the queue | An architecture document, such as `docs/architecture.md` | Recommended |
| P2 | [`python-service-dev`](../skills/python-service-dev/SKILL.md) | Build the skeleton: `pyproject.toml`, `uv` or `poetry`, the entry point, the first endpoint, the `pytest` configuration | Code in the repository | **Required** |
| P3 | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Decide on the test layers (unit, integration, e2e), the fixtures and the CI gate | A test plan | **Required** |
| P4 | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | Write the first test cases, link each test to its case with the helper `tc()`, and set up the report | `test/cases/`, the config and the report | **Required** if you manage test cases |

### Prompts for Python

```text
# Phase 0
Use worktree-isolation to create a worktree with the branch feature/<owner>/init for <repo>
Use agents-file-coverage-gate on <repo>: run --check first, then --fix for what is missing

# Phase 1
Use software-architecture to design the service boundaries of <product>
Use python-service-dev to build a minimal FastAPI skeleton that runs, with pytest and uv

# Phase 2
Use testing-strategy to decide the test plan for this repository

# Phase 3
Use test-artifact-management to write the test cases for <requirement>, link the tests, and set up the test report
```

## Node (4 steps)

At the end you have a Node service, a client or a command-line tool that runs, with Vitest or `node --test` and a test report. Finish Phase 0 before you start.

### Choose the skill for Phase 1

| You are building | Skill |
|---|---|
| A Node.js service, a worker or a command-line tool | [`nodejs-service-dev`](../skills/nodejs-service-dev/SKILL.md) |
| A React web app, with or without SSR or Next.js | [`web-react-dev`](../skills/web-react-dev/SKILL.md) |
| A web app in Vue, Svelte or another framework | There is no skill for these here. Use one that your project has installed, or the project's own rules; the [client development handbook](client-dev-handbook.md) says where to look |
| A Flutter, React Native or native app | [`app-cross-platform-dev`](../skills/app-cross-platform-dev/SKILL.md) |
| A mini-program for WeChat, Alipay or Douyin, with Taro or without | [`miniapp-product-dev`](../skills/miniapp-product-dev/SKILL.md) |
| A terminal interface (TUI), or the arguments, help text and output of a command-line tool | [`terminal-cli-dev`](../skills/terminal-cli-dev/SKILL.md) |

With TypeScript, also load [`typescript-dev`](../skills/typescript-dev/SKILL.md) for types, tsconfig and type checking.

### The steps

| Step | Skill | What to do | What you get | Needed |
|---|---|---|---|---|
| N1 | The skill for Phase 1 (table above) | Decide on routes, state, APIs and data, and the build | The architecture and an outline of the skeleton | Recommended |
| N2 | The same skill | Build the skeleton: `package.json`, Vitest or Jest, `tsconfig` and so on | Code in the repository | **Required** |
| N3 | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Decide on the test layers, and on automation in a browser or on a device | A test plan | **Required** |
| N4 | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | Write the first test cases, link each test to its case with the helper `tc()`, and set up the report | `test/cases/`, the config and the report | **Required** if you manage test cases |

### Prompts for Node

Phases 0, 2 and 3 are the same as [for Python](#prompts-for-python).

```text
# Phase 1, depending on what you are building
Use web-react-dev to build a minimal skeleton that runs, with Vite, React and Vitest
Use miniapp-product-dev to build a skeleton for a WeChat mini-program with Taro
```

## What changes with Vite

Vite is a build tool for Node, not a stack of its own. Follow the Node steps and change only the test commands.

| | Node without Vite, such as a mini-program | Project with Vite |
|---|---|---|
| Test command | `node --test ...` or `jest` | `npx vitest run` |
| JUnit output | With `node --test`: `--test-reporter=junit --test-reporter-destination=test/results/junit.xml`. With Jest, see [the table of test commands](../skills/test-artifact-management/references/makefile-template.md#stack-detection--test-and-clean-results-targets) | `--reporter=junit --outputFile=test/results/junit.xml` |
| Scripts in `package.json` | The test command that the repository actually uses | `npx vitest run --reporter=junit --outputFile=...` |
| Installing dependencies | `npm ci` | `npm ci`, or `pnpm install --frozen-lockfile` |

Two things to know about `node --test`:

- It does not create folders. Create `test/results` first, or the run stops with `ENOENT`.
- The TypeScript helper with `tc()` works only with Vitest and Jest. If you manage test cases, use one of these two, so that the report can show which case each test belongs to.

The Makefile template in `test-artifact-management` is general. Check its test command against the one that your repository actually uses. Never copy an example command as it is.

## Skills you do not need on day 1

| Skill | Why not yet | When you will need it |
|---|---|---|
| [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md) | Without application code there is no bug to fix | At the first real bug |
| [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) | Without a concrete change there is no risk to tag | At the first feature that carries risk |
| [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | There is nothing to release | At the first handoff to testing |
| [`platform-observability`](../skills/platform-observability/SKILL.md) | Without traffic there are no metrics | Before launch, to add observability |
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | A single service does not need it | At the first call to another service |
| [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) | It is only for repositories that use an LLM or RAG | When you connect an LLM |
| [`tighten-doc`](../skills/tighten-doc/SKILL.md) | There is no document to edit | At the first formal document |
| [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) | There is no interface to design | At the first interface for users |
| [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md) | It supports other work and loads when something triggers it | When agents work on several tasks at once |
| [`code-review`](../skills/code-review/SKILL.md) | There is no code to review | At the first review |
| [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md) | There are no reusable lessons yet | For a retrospective, or when you have learned something that other projects can use |

## Check that it works

Run these checks one after another. `$CS` is the root of a ccl-skills checkout.

```bash
# Phase 0
bash "$CS"/skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce  # counts tracked and staged files only
git worktree list | head      # should show a worktree that is not main

# Phase 1, for example with Python
uv run python -c "import <your_pkg>; print('ok')"
uv run --group dev python -m pytest tests/ -q

# Phase 1, for example with Node
npm ci && npm test

# Phase 3
make report-run
```

`make report-run` runs the tests and writes `test/results/report.html`. It works if the report opens in a browser and shows your test cases with the results of the linked tests. If a test fails, the command exits with an error, but the report is still there.

## Which skill to call

| Where you are | Call |
|---|---|
| You have an empty Git repository and do not know what to do first | `worktree-isolation` |
| The repository has no `AGENTS.md` | `agents-file-coverage-gate` with `--fix` |
| You do not know what this repository should do, or whether to build it | `product-rd-workflow` |
| You chose a Python backend | `software-architecture`, then `python-service-dev` |
| You chose React for the web | `web-react-dev`, with [the commands for Vitest](#what-changes-with-vite) |
| You chose a mini-program | `miniapp-product-dev`, with [the commands for Node without Vite](#what-changes-with-vite) |
| You chose Flutter or React Native | `app-cross-platform-dev` |
| You chose a command-line tool or a TUI | `terminal-cli-dev` |
| You want to connect pytest or Vitest | `testing-strategy`, then `test-artifact-management` |
| You want managed test cases, or a test report | `test-artifact-management` |
| You want a release gate | `platform-release-engineering` |
| You want monitoring and alerts | `platform-observability` |

## Known gaps

| Gap | What it means for you | What to do for now | Later |
|---|---|---|---|
| The skills for Phase 1 do not guarantee a minimal skeleton | You have to name the stack and the template yourself | Name them clearly in your prompt | An `init` mode in those skills (not part of this page) |
| No single command runs Phases 0 to 3 | You call several skills by hand | Follow the list on this page, one step at a time | Not decided |

## Further reading

- [The `test-artifact-management` skill](../skills/test-artifact-management/SKILL.md): designing test cases, and the test report
- [Automated testing manual](auto-test-manual.md): setting up the cases and the report, step by step
- [The `product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md): the main route for product development
- [Testing handbook](testing-handbook.md): where to start with testing
