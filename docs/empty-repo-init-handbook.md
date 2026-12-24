# Setting up an empty repository: which skills to call, in what order

Call the skills in this order to take an empty Git repository to the point where you can develop in it, it is connected to Feishu, and CI is ready to write results back. The page covers Python (FastAPI/Django/Flask) and Node (including the Vite variant).

It does not replace [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md). This page is a mechanical checklist. Whether to build something and how to split it are still decided through product-rd-workflow. Each step is marked required, recommended or optional, so take what you need.

## Find your part by role

| Who you are | What to read |
|---|---|
| You are on day 1 of a new repository | [The flow at a glance](#the-flow-at-a-glance) → [Python](#python-repository-6-steps) or [Node](#node-repository-6-steps) |
| You want to know which steps every stack needs | [Phase 0](#phase-0-common-setup-for-every-stack) |
| You want to know why a skill is not listed | [Skills you do not need on day 1](#skills-you-do-not-need-on-day-1) |
| You want to know how a Vite project differs from plain Node | [The Vite variant](#the-vite-variant) |

---

## The flow at a glance

```
┌── Phase 0: common setup (every stack, once) ─────────┐
│  worktree-isolation → agents-file-coverage-gate      │
│  → product-rd-workflow (charter / AC)                │
└──────────────────────────────────────────────────────┘
                          ↓
┌── Phase 1: stack skeleton (python OR node) ──────────┐
│  python: software-architecture                       │
│          → python-service-dev                        │
│  node:   nodejs-service-dev / web-react-dev /        │
│          app-cross-platform-dev / miniapp-product-dev│
│          / terminal-cli-dev (pick the one that fits) │
│          with TypeScript, also typescript-dev        │
└──────────────────────────────────────────────────────┘
                          ↓
┌── Phase 2: testing ──────────────────────────────────┐
│  testing-strategy → test-artifact-management         │
└──────────────────────────────────────────────────────┘
                          ↓
┌── Phase 3: test cases in Feishu ─────────────────────┐
│  test-artifact-management sets up or reuses          │
│  the test case Base (lark-base)                      │
│  → connect reports and CI as needed; create other    │
│    Feishu resources only when needed                 │
└──────────────────────────────────────────────────────┘
                          ↓
┌── Phase 4: release and observability (can wait) ─────┐
│  platform-release-engineering                        │
│  + platform-observability                            │
│  + feature-risk-router                               │
└──────────────────────────────────────────────────────┘
```

In each phase, call the skill by name:

```
Use <skill-name> to ...
```

---

## Phase 0: common setup for every stack

After this phase, nobody edits main directly, every directory has an AGENTS.md, and every new requirement starts with a charter.

| Step | Skill | When | Needed | How to call it |
|---|---|---|---|---|
| 0.1 | [`worktree-isolation`](../skills/worktree-isolation/SKILL.md) | As soon as the repository exists and has a first commit (`git worktree add` fails without one) | **Required** | "Use worktree-isolation to create a feature branch worktree for this repository" |
| 0.2 | [`agents-file-coverage-gate`](../skills/agents-file-coverage-gate/SKILL.md) | Once the worktree exists | **Required** | "Use agents-file-coverage-gate to set up AGENTS.md coverage in this repository" |
| 0.3 | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) | When the first real requirement arrives | **Required** | "Use product-rd-workflow to plan this new project: list the charter, the AC and the skill routing" |

You must run 0.3 before you write the first line of business code. It decides the AC, where each work product goes, and the risk tags; every later skill uses them.

---

## Python repository (6 steps)

When you finish, you have a FastAPI (or similar) backend that runs and has pytest, and its CI can write test reports back to Feishu. Finish Phase 0 before you start.

| Step | Skill | What to do | Product | Needed |
|---|---|---|---|---|
| P1 | [`software-architecture`](../skills/software-architecture/SKILL.md) | Decide service boundaries, layers, DB and queue | Architecture Doc / `docs/architecture.md` | Recommended |
| P2 | [`python-service-dev`](../skills/python-service-dev/SKILL.md) | Build the skeleton: `pyproject.toml`, `uv` or `poetry`, the entry point, the first endpoint, the `pytest` configuration | Code in the repository | **Required** |
| P3 | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Decide test layers (unit / integration / e2e) + fixture strategy + CI gate | Test plan | **Required** |
| P4 | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | Create `test/cases/`, set up or reuse the test case Base, connect `tc()` and the report/CI templates | Case Base, `test/cases/`, report configuration | **Required** (if you manage cases) |
| P5 | `lark-wiki` / `lark-base` | Create other Wiki nodes or business tables only for a real need | The Feishu resources you asked for | Optional |
| P6 | Manual setup and a write canary | CI secrets, document app permission on the target Base, a read-only preflight, one authorized one-shot CI write-back | — | Required if CI writes back |

### Prompts (Python repository)

```bash
# Phase 0
"Use worktree-isolation to create a feature/<owner>/init branch worktree for <repo>"
"Use agents-file-coverage-gate on <repo>: --check first, then --fix what is missing"

# Phase 1
"Use software-architecture to design the service boundaries of <product>"
"Use python-service-dev to build a minimal FastAPI skeleton that runs, with pytest and uv"

# Phase 2
"Use testing-strategy to decide the test plan for this repository"
"Use test-artifact-management to connect the tc helper library in test/"

# Phase 3
"Use test-artifact-management to set up or reuse the test case Base for <repo>, and configure the Python report/CI flow"
"Only if it is really needed, use lark-wiki / lark-base to create the other Feishu resources I name"
```

Follow [`bitable-setup`](../skills/test-artifact-management/references/bitable-setup.md) for the structure of the test case table and the write-back.

---

## Node repository (6 steps)

When you finish, you have a Node client (React/Vue/mini-program/CLI) that runs and has vitest or node-test, and its CI can write test reports back to Feishu. Finish Phase 0 before you start.

### Choose the owner skill for Phase 1

Node covers a lot, so choose by what you are building:

| You are building | Phase 1 owner skill |
|---|---|
| A Node.js service / worker / command-line tool | [`nodejs-service-dev`](../skills/nodejs-service-dev/SKILL.md) |
| React Web / SSR / Next.js | [`web-react-dev`](../skills/web-react-dev/SKILL.md) |
| Vue / Svelte or another web framework | [`web-react-dev`](../skills/web-react-dev/SKILL.md) (kept with the web family for now; map the syntax differences yourself) |
| Flutter / RN / native app | [`app-cross-platform-dev`](../skills/app-cross-platform-dev/SKILL.md) |
| Taro / WeChat, Alipay or Douyin mini-program | [`miniapp-product-dev`](../skills/miniapp-product-dev/SKILL.md) |
| Terminal / TUI, or the arguments, help and output contract of a command line | [`terminal-cli-dev`](../skills/terminal-cli-dev/SKILL.md) |

With TypeScript, also load [`typescript-dev`](../skills/typescript-dev/SKILL.md) for types, tsconfig and type checking, together with the skill from the table.

### Steps

| Step | Skill | What to do | Product | Needed |
|---|---|---|---|---|
| N1 | The Phase 1 owner (above) | Decide routes, state, API/data and build | Architecture + skeleton | Recommended |
| N2 | Same | Build the skeleton: `package.json`, vitest/jest, `tsconfig` and so on | Code in the repository | **Required** |
| N3 | [`testing-strategy`](../skills/testing-strategy/SKILL.md) | Decide test layers + browser/device automation | Test plan | **Required** |
| N4 | [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) | Create `test/cases/`, set up or reuse the test case Base, connect `tc()` and the report/CI templates | Case Base, `test/cases/`, report configuration | **Required** (if you manage cases) |
| N5 | `lark-wiki` / `lark-base` | Create other Wiki nodes or business tables only for a real need | The Feishu resources you asked for | Optional |
| N6 | Manual setup and a write canary | CI secrets, document app permission on the target Base, a read-only preflight, one authorized one-shot CI write-back | — | Required if CI writes back |

### Prompts (Node repository)

```bash
# Phase 0
"Use worktree-isolation ..."
"Use agents-file-coverage-gate ..."

# Phase 1 (choose by the kind of client)
"Use web-react-dev to build a minimal skeleton that runs with Vite + React + vitest"
# or
"Use miniapp-product-dev to build a WeChat mini-program skeleton with Taro"

# Phase 2
"Use testing-strategy ..."
"Use test-artifact-management ..."

# Phase 3
"Use test-artifact-management to set up or reuse the test case Base for <repo>, and configure the Node report/CI flow"
"Only if it is really needed, use lark-wiki / lark-base to create the other Feishu resources I name"
```

---

## The Vite variant

Vite is a build chain for Node, not a separate stack. Follow the Node flow and change only the test commands to the ones Vite uses.

| Item | Plain Node (mini-programs and others) | Vite project (React/Vue Web) |
|---|---|---|
| Test command | `node --test ...` or `jest` | `npx vitest run` |
| JUnit output | `--test-reporter=junit --test-reporter-destination=test/results/junit.xml` | `--reporter=junit --outputFile=test/results/junit.xml` |
| `package.json` scripts | The target repository's real test command | A Vite project uses `npx vitest run --reporter=junit --outputFile=...` |
| `.gitlab-ci.yml` | The test step in the `test-artifact-management` CI template | Adjusted to the same vitest command |
| Install dependencies | `npm ci` | `npm ci` (or `pnpm install --frozen-lockfile`) |

`test-artifact-management` provides general report/CI templates. If the target repository uses Vite/vitest, you must check the templates against the commands that repository really uses before you merge `.gitlab-ci.yml` and `package.json`. Never copy the example commands as they are.

---

## Skills you do not need on day 1

| Skill | Why not yet | When you will use it |
|---|---|---|
| [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md) | No business code, so no bug to fix | The first real bug |
| [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) | No concrete change, so no risk to tag | The first feature that carries risk |
| [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | Nothing to release | The first test handoff |
| [`platform-observability`](../skills/platform-observability/SKILL.md) | No business traffic, so no metrics | Before launch, to add observability |
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | A single service does not need it | The first call to another service |
| [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) | Not for repositories without LLM/RAG | When you connect an LLM |
| [`tighten-doc`](../skills/tighten-doc/SKILL.md) | No document to edit | The first formal document |
| [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) | No UI to design | The first interface users can see |
| [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md) | A supporting capability that loads when triggered | When agents work on several tasks at once |
| [`code-review`](../skills/code-review/SKILL.md) | No code to review | The first review |
| [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md) | No lessons to capture yet | A retrospective, or lessons to keep |

---

## Check that each step is really done

Run these checks one after another to verify the whole setup. `$CS` is the root of a ccl-skills checkout:

```bash
# Phase 0
bash "$CS"/skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce  # counts tracked and staged files only
git worktree list | head      # should show a worktree that is not main

# Phase 1 (Python example)
uv run python -c "import <your_pkg>; print('ok')"
uv run --group dev python -m pytest tests/ -q

# Phase 1 (Node example)
npm ci && npm test

# Phase 3
python3 test/scripts/gen_report.py --config test/.report-config.json --dry-run
lark-cli auth status --json --verify
lark-cli auth check --scope "base:record:read base:record:update"
BASE_TOKEN=$(python3 -c 'import json; print(json.load(open("test/.report-config.json"))["base_token"])')
TABLE_ID=$(python3 -c 'import json; print(json.load(open("test/.report-config.json"))["table_id"])')
lark-cli base +record-list --base-token "$BASE_TOKEN" --table-id "$TABLE_ID" --limit 1 --format json --as bot
```

These commands are a read-only preflight. The dry run should generate the expected report. `auth status/check` verifies the token and scope of the current
profile and proves nothing about the bot. `record-list --as bot` shows that the CI
bot can read the resource, but still not that it can write to it.

Once the user explicitly authorizes it, run the normal write-back command (without `--dry-run`) in a one-shot CI job. Use tests that are synthetic or can be cleaned up, and that already have
their TC IDs linked:

```bash
CI=true TC_SIDECAR_STRICT=1 python3 test/scripts/gen_report.py \
  --config test/.report-config.json --run-tests --as bot
```

The write path is verified only if the command exits successfully, the status, activity log and report of the target TCs are all updated, and the output has no
`91403`. Deleting synthetic records or any other cleanup still goes to
`test-artifact-management` + `lark-base`: confirm the exact records first, then get the user's authorization to delete them.
Until this real write-back is done, Phase 3 is preflight-ready, not complete.

---

## Which skill to call

| Where you are | Call |
|---|---|
| You have an empty git repository and want to know what to do first | `worktree-isolation` |
| The repository has no AGENTS.md | `agents-file-coverage-gate --fix` |
| You do not know what this repository should do, or whether to build it | `product-rd-workflow` |
| You chose a Python backend | `software-architecture` + `python-service-dev` |
| You chose React/Vue Web | `web-react-dev` (the vitest variant) |
| You chose a mini-program | `miniapp-product-dev` (Taro / `node --test`) |
| You chose Flutter/RN | `app-cross-platform-dev` (the skill has no CI template yet) |
| You chose a CLI/TUI | `terminal-cli-dev` (the skill has no CI template yet) |
| You want to plug in pytest/vitest | `testing-strategy` + `test-artifact-management` |
| You want a test case Base, or CI that writes test results back | `test-artifact-management` (`lark-base` for the table operations) |
| You want general Feishu folders or other business tables | `lark-wiki` / `lark-base` |
| You want a release gate | `platform-release-engineering` |
| You want monitoring and alerts | `platform-observability` |

---

## Related entries

- [`test-artifact-management` SKILL](../skills/test-artifact-management/SKILL.md): test case design, Base setup, records and the report flow
- [`test-artifact-management` Bitable setup](../skills/test-artifact-management/references/bitable-setup.md): safe reuse and table creation, the contract for fields and views
- [`feishu-binding-handbook`](feishu-binding-handbook.md): where each work product goes in Feishu
- [`product-rd-workflow` SKILL](../skills/product-rd-workflow/SKILL.md): the main route for product development
- [`testing-handbook`](testing-handbook.md): the entry to testing strategy

---

## Known gaps

| Gap | Effect | For now | Long term |
|---|---|---|---|
| The Phase 1 owner skills do not guarantee a minimal skeleton | You have to name the stack and template yourself when you call one | Name them clearly in the call | Add an `init` mode to the owner skills (not part of this page) |
| There is no meta command that runs Phases 0–3 | You call several owner skills by hand | Follow the list on this page one by one | To be assessed |
