# Analyzing a project / assessing a codebase

> **When to come here**: analyzing or re-analyzing a project, or an overall review (architecture, implementation, bugs, tests and design together). The entry is the Existing Project Assessment route of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md).
>
> The core discipline: **understand first, then judge**. Understanding is only the map, not the conclusion; each dimension of the assessment routes to its smallest owner skill.

## When to use it

- "Analyze this project / re-analyze the project / see what is done well and what is not".
- An overall quality review: architecture, implementation, tests, UI/UX, bugs and risk together.
- Taking over an unfamiliar repository and getting to know it quickly.

**Do not switch straight to a stack skill because the project has a single stack (a mini-program, Web or a Go service)**. A stack skill owns only one row of the matrix; the entry owns the whole matrix.

> If this is not a one-off review but **a quality program in several stages** (continuous work on the engineering quality baseline), this assessment is only its **Phase 0 diagnosis**. The rest follows the program (baseline → stop the bleeding → safety net → controlled refactoring → make it stick); see `product-rd-workflow/references/quality-remediation-program.md`.

## The flow at a glance

| Stage | What to do | Hard line |
|---|---|---|
| 0 Keep the entry | Even after "clean up first / switch the branch / install the dependencies", come back to this entry to classify once that is done | Preparation must not hide the "overall review" trigger |
| 1 Evidence boundary | Record the repository path, stack, local rules, build and test scripts, generated areas, and what you could not read or run | Without a startup list first (the owner named for each dimension + the evidence boundary + what cannot be tested or closed), it is only interim exploration, not complete |
| 2 Assessment matrix | Route each dimension to its owner (see the table below) | Visible interfaces add a design row; login, permissions or payment add a scenario matrix |
| 3 Findings with evidence | Rank on two axes, severity (P0–P3) × confidence, and cite file paths, commands and the output you saw | Do not turn "the docs say" into "the code does"; a build alone does not replace asserting tests or rendering evidence |
| 4 Next steps | Separate quick fixes / structural refactoring / test debt / product and design follow-up | Before carrying out fixes, turn them into a plan; an assessment is not permission to patch |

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
| Independent review / playing the opposition | `code-review` (another model family looks for faults in the diff; it does not replace the judgment of the owners in the other rows) |

> **Are you taking stock of the code or the product?** This handbook assesses the quality of a codebase. If you want a list of what exists today, such as "what does this product / flow / page / API offer now" (as input for a PRD), use `requirement-baseline`; do not make a quality assessment do that job.

## Key discipline

- **Do not close a quality assessment with `codebase-analysis`**: it owns only the first understanding of the structure. Quality judgments go to each owner skill.
- **Rank findings on two axes**: severity (P0–P3, how bad the consequence is) × confidence (verified, with code or command evidence · likely, inferred from code patterns · speculative, a guess). Mark both; do not say only "serious" or only "possible".
- **A runtime blocker must not push out the design row**: even if the first blockers are login or E2E, visible interfaces still get a yes/no design judgment and an owner.
- **High-consequence entries need a scenario matrix**: "the E2E ran" cannot close login, account, permissions or payment. List missing recovery, cleanup on logout, denied permissions and UI acceptance separately.
- **Blocked by dependencies, credentials or devices**: record what you tried to get past it and the residual risk; do not just mark it "not available".

## The four closing outputs

A completed assessment must provide:

1. Project findings (ranked, with evidence).
2. Verification evidence by layer (what ran, and what is not-applicable or blocked).
3. A register of problems and risks.
4. Decisions on reusable process: for failures and stable successes alike, judge whether there is a reusable mechanism. Existing content can be kept, merged, deleted or moved; add something only for a real gap.

The default form of the report is in `product-rd-workflow/references/existing-project-assessment-report.md`.

## Further reading

- [`product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md), the Existing Project Assessment part
- [Building a requirement, adding a feature, refactoring](feature-delivery-handbook.md) (go here to fix things after the assessment)
- [Architecture overview](ARCHITECTURE.md)
