# Assessing a project or codebase

> **When to come here**: someone wants a project analyzed, for the first time or again, or wants its architecture, implementation, bugs, tests and design reviewed together. Start with the Existing Project Assessment part of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md).
>
> The rule that matters most: **understand first, then judge**. Understanding a codebase gives you a map, not a verdict. For the verdict, give each part of the assessment to the skill with the narrowest matching scope.

## When to use it

- Someone says "analyze this project", "analyze it again" or "tell me what works well and what does not".
- You are reviewing overall quality: architecture, implementation, tests, UI/UX, bugs and risk together.
- You are taking over a repository you do not know and need to learn it quickly.

**Do not switch to a stack skill just because the project uses only one stack**, such as a mini-program, a web app or a Go service. A stack skill covers one row of the assessment table below. `product-rd-workflow` covers all of them.

> Sometimes the assessment is the first step of **a longer program** to raise engineering quality. It is then **Phase 0, the diagnosis**. The program goes on to set a baseline, stop the bleeding, build a safety net, refactor in a controlled way and make the gains last. See `product-rd-workflow/references/quality-remediation-program.md`.

## The steps

| Stage | What to do | Firm rule |
|---|---|---|
| 0 Preparation | If you were first asked to clean up, switch branches or install dependencies, do that, then come back here to classify the work | Do not let preparation make you forget that you were asked for an overall review |
| 1 Inventory | Record the repository path, the stack, the repository's own rules, build and test scripts, generated code, and what you could not read or run | Write the assessment launch checklist first: who owns each part, the evidence boundary (which repository and which state of it you looked at, and what you could not see), what you cannot test and where the assessment ends. Without it, the work counts as interim exploration and not as a complete assessment |
| 2 Assessment | Give each part to its owner (table below) | If the project has a user interface, add a row for its design. If it has login, permissions or payment, add a scenario matrix: the main flow and what can go wrong in it |
| 3 Findings | Rank each finding by severity (P1 to P3) and by confidence, and cite the file paths, the commands and the output you saw | "The docs say so" does not mean the code does it. A build alone does not replace tests with assertions or evidence of what is rendered |
| 4 Next steps | Separate quick fixes, structural refactoring, missing tests, and follow-up for product and design | Turn fixes into a plan before you make them. An assessment is not permission to patch |

```mermaid
flowchart TD
  R["Analyze the project or review it as a whole"] --> U["Understand first: read the repository, or use codebase-analysis. Map the structure, entry points, flows and constraints"]
  U --> G{"Can you give a verdict yet?"}
  G -->|"no, you only have the map"| M["Give each part to its owner (see the table below)"]
  M --> F["Record findings with evidence: severity (P1 to P3) and confidence (verified, likely or speculative), with files and commands"]
  F --> NEXT{"Will you also fix things?"}
  NEXT -->|"no"| OUT["Close with the 4 outputs: findings, verification by layer, risk register, decisions on what to reuse"]
  NEXT -->|"yes"| PLAN["Plan first: a separate worktree, the findings to fix, the tests, when to stop. An assessment is not permission to patch"]
  PLAN --> OUT
```

## Who assesses what

| Part | Owner skill |
|---|---|
| Structure and flows | `codebase-analysis` (if installed), and reading the repository yourself |
| Architecture and service boundaries | `software-architecture` / `platform-*` |
| Implementation quality | `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev` / `typescript-dev` / `web-react-dev` / `app-cross-platform-dev` / `miniapp-product-dev` / `terminal-cli-dev` |
| Test setup and missing layers | `testing-strategy` |
| UI/UX | `product-ui-ux-design` + the matching client skill |
| Bugs and risk | If there is a symptom, such as an error, a failing test, wrong data or a slow response, `defect-diagnosis`. Without one, mark the finding verified, likely or speculative |
| Release and operations | `platform-release-engineering` / `platform-observability` / `platform-service-connectivity` |
| Independent review | `code-review`: another model family looks for faults in the diff. It does not replace the judgment of the other owners |

> **Do you want to know how good the code is, or what the product does?** This handbook is about the first. For a list of what a product, flow, page or API offers today, for example as input for a PRD, use `requirement-baseline`. A quality assessment is the wrong tool for that.

## Rules to follow

- **Do not stop after `codebase-analysis`.** It gives you only an initial understanding of the structure. The owner skills judge the quality.
- **Give every finding both a severity and a confidence level.** Severity, P1 to P3, says how bad the consequence is. Confidence is *verified* (code or command output shows it), *likely* (inferred from code patterns) or *speculative* (a guess). "Serious" or "possible" alone is not enough.
- **Do not drop the design row when something else blocks you.** Even if a problem with login or E2E stops you first, every visible interface still needs a yes-or-no judgment of its design, and an owner.
- **Use a scenario matrix where mistakes are costly.** For login, accounts, permissions or payment, "the E2E test ran" does not close the item. If recovery, cleanup on logout, denied permissions or UI acceptance is missing, list each one separately.
- **If dependencies, credentials or devices block you**, record what you tried to get past the problem and what risk remains. "Not available" alone is not enough.

## What you hand over

A completed assessment must provide four outputs:

1. The project findings, ranked and with evidence.
2. The verification evidence for each layer: what ran, what does not apply and what was blocked.
3. A register of problems and risks.
4. Decisions on what to reuse. Look at what failed and at what works reliably, and decide whether either contains a method that is worth reusing. What already exists can be kept, merged, deleted or moved; add something only where there is a real gap. If the decision means changing a skill, hand it to `skill-extraction-workflow` instead of editing the skill as part of the assessment.

For the default report format, see `product-rd-workflow/references/existing-project-assessment-report.md`.

## Further reading

- [The `product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md), Existing Project Assessment
- [Delivering features and refactors](feature-delivery-handbook.md), for fixing things after the assessment
- [Architecture overview](ARCHITECTURE.md)
