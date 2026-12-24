# Analyzing a project / assessing a codebase

> **When to come here**: you are analyzing or re-analyzing a project, or reviewing all of it at once (architecture, implementation, bugs, tests and design). Start with the Existing Project Assessment route of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md).
>
> The rule that matters most: **understand first, then judge**. Understanding gives you a map, not a conclusion. For the judgment, send each dimension of the assessment to its smallest owner skill.

## When to use it

- Someone asks you to "analyze this project", "re-analyze the project" or "see what is done well and what is not".
- You are reviewing overall quality: architecture, implementation, tests, UI/UX, bugs and risk together.
- You are taking over an unfamiliar repository and need to get to know it quickly.

**Do not switch straight to a stack skill because the project has a single stack (a mini-program, Web or a Go service)**. A stack skill owns only one row of the matrix; `product-rd-workflow` owns the whole matrix.

> If this is not a one-off review but **a quality program in several stages** (continuous work on the engineering quality baseline), this assessment is only its **Phase 0 diagnosis**. After that, follow the steps of the program (baseline → stop the bleeding → safety net → controlled refactoring → make it stick); see `product-rd-workflow/references/quality-remediation-program.md`.

## The flow at a glance

| Stage | What to do | Hard line |
|---|---|---|
| 0 Come back here | If you were first asked to clean up, switch the branch or install the dependencies, do that, then come back here to classify the work | Preparation must not make you forget that an overall review was asked for |
| 1 Evidence boundary | Record the repository path, stack, local rules, build and test scripts, generated areas, and what you could not read or run | Write a startup list first: the owner of each dimension + the evidence boundary + what cannot be tested or closed. Without it, the work is only interim exploration, not complete |
| 2 Assessment matrix | Route each dimension to its owner (see the table below) | If the work touches visible interfaces, add a design row; if it touches login, permissions or payment, add a scenario matrix |
| 3 Findings with evidence | Rank on two axes, severity (P0–P3) × confidence, and cite file paths, commands and the output you saw | Do not turn "the docs say" into "the code does". A build alone does not replace tests with assertions or rendering evidence |
| 4 Next steps | Separate quick fixes / structural refactoring / test debt / product and design follow-up | Before you fix anything, turn the fixes into a plan; an assessment is not permission to patch |

```mermaid
flowchart TD
  R["Analyze the project / overall review"] --> U["Understand first: read the repository / codebase-analysis. Draw structure / entries / flows / constraints"]
  U --> G{"Is understanding the conclusion?"}
  G -->|"no: understanding is only the map"| M["Route each dimension to its smallest owner (see the table below)"]
  M --> F["Findings with evidence: rank by severity (P0–P3) × confidence (verified / likely / speculative), cite files / commands"]
  F --> NEXT{"Will you carry out fixes?"}
  NEXT -->|"no"| OUT["Close with 4 outputs: findings / verification by layer / risk register / process decisions"]
  NEXT -->|"yes"| PLAN["Turn them into a plan first (worktree / chosen findings / tests / stop conditions). An assessment is not permission to patch"]
  PLAN --> OUT
```

## The assessment matrix: dimension → owner

| Dimension | Owner skill |
|---|---|
| Understanding structure and flows | `codebase-analysis` (if installed) + reading the repository directly |
| Architecture / service boundaries | `software-architecture` / `platform-*` |
| Implementation quality | `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev` / `typescript-dev` / `web-react-dev` / `app-cross-platform-dev` / `miniapp-product-dev` / `terminal-cli-dev` |
| Test topology / missing layers | `testing-strategy` |
| UI/UX | `product-ui-ux-design` + the matching client skill |
| Bugs / risk | With a symptom → `defect-diagnosis`; without one → mark as verified/likely/speculative |
| Release / operations | `platform-release-engineering` / `platform-observability` / `platform-service-connectivity` |
| Independent review / playing devil's advocate | `code-review` (another model family looks for faults in the diff; it does not replace the judgment of the owners in the other rows) |

> **Are you taking stock of the code or the product?** This handbook assesses the quality of a codebase. If you want a list of what a product, flow, page or API offers today, for example as input for a PRD, use `requirement-baseline`. A quality assessment is the wrong tool for that.

## Key discipline

- **Do not finish a quality assessment with `codebase-analysis`**: it only gives you a first understanding of the structure. The owner skills make the quality judgments.
- **Rank findings on two axes**: severity (P0–P3, how bad the consequence is) × confidence (verified, with code or command evidence · likely, inferred from code patterns · speculative, a guess). Give both; "serious" or "possible" alone is not enough.
- **A runtime blocker must not push out the design row**: even if login or E2E blocks you first, visible interfaces still need a yes/no design judgment and an owner.
- **High-consequence flows need a scenario matrix**: for login, account, permissions or payment, "the E2E ran" is not enough to close the item. If recovery, cleanup on logout, denied permissions or UI acceptance is missing, list each one separately.
- **If dependencies, credentials or devices block you**: record what you tried to get past it and the residual risk; do not just mark it "not available".

## The four closing outputs

A completed assessment must provide:

1. Project findings (ranked, with evidence).
2. Verification evidence by layer (what ran, and what is not-applicable or blocked).
3. A register of problems and risks.
4. Decisions on what to reuse: for failures and stable successes alike, judge whether there is a reusable mechanism. Existing content can be kept, merged, deleted or moved; add something only for a real gap.

For the default form of the report, see `product-rd-workflow/references/existing-project-assessment-report.md`.

## Further reading

- [`product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md), the Existing Project Assessment part
- [Building a requirement, adding a feature, refactoring](feature-delivery-handbook.md) (go here to fix things after the assessment)
- [Architecture overview](ARCHITECTURE.md)
