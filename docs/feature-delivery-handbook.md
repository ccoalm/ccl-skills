# Building a requirement, adding a feature, refactoring

> The entry is [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md). It does not write code for you: it **assigns** design, architecture, development, testing and release to the matching skills and holds the lifecycle gates. That skill is the authority on gates and templates; this handbook shows how to work with it.

## When to use it

- Adding a feature, building a new requirement, implementing a capability.
- A refactor with several stages or across modules, or starting over from scratch.
- A quality program, such as raising the engineering quality baseline (several stages, cutting across the code, not a single bug or refactor). It also starts here, and each stage is then assigned.
- You are not sure which design, development, testing, review and release skills to combine.

**Do not** grab a stack skill just to be fast (seeing React and going straight to `web-react-dev`). Let the entry decide first whether the work needs the full lifecycle; a narrow change goes straight to its owner, as the chart shows.

```mermaid
flowchart TD
  R["Something to do"] --> Q{"Narrow change? One-file fix / plain bug / plain UI / diff review"}
  Q -->|"yes"| OWN["Go straight to the owner skill, without the full lifecycle"]
  Q -->|"no"| EN["The product-rd-workflow entry"]
  EN --> C{"Classify"}
  C -->|"new requirement / feature"| LIFE["Full lifecycle (the 9 stages below)"]
  C -->|"multi-stage / cross-module refactor"| LIFE
  C -->|"start over from scratch"| SP["First recover or explicitly replace the old spec"]
  SP --> LIFE
  C -->|"project analysis"| AS["Project assessment handbook"]
```

## The flow at a glance

| Stage | What it produces | You cannot go on until |
|---|---|---|
| 1 Classify | Is this a new requirement / refactor / project analysis / high-risk change? | For a restart or starting over, the old spec is recovered or explicitly replaced; do not work from memory |
| 2 Shape the requirement | User workflow, success criteria, non-goals, constraints, acceptance checks (narrow product documents are in the table below) | Without clear acceptance criteria, nothing goes into implementation |
| 3 Risk level | Go through `feature-risk-router`: risk tags + gates that must run or can be skipped | Money / permissions / data isolation / writes to a final state / AI with high impact → a risk level comes first |
| 4 Design | Visible interface: the full record, or the light record for copy-only changes, that applies under [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) + Phase 0; across repositories, clients or contracts: a technical design review | It is a process defect when visible UI has no testable record, owner or evidence plan, or when a contract that is high-risk or has external consumers has no technical design |
| 5 Plan | Task breakdown, test case first, verification commands, stop conditions | A change with several steps and no plan must not touch code |
| 6 Implement | Routed to the stack skill (see below) | Work in a separate worktree, not on main |
| 7 Verify | The implementer first self-reviews along the owner and risk axes until it converges and reports unit / integration / E2E / manual / build evidence; then `code-review` runs an independent review | Self-review does not replace, shorten or soften independent review; no claim of completion without evidence; changed behavior must have tests |
| 8 Release | For gradual rollout, rollback and observability, see the platform infrastructure handbook; `release-coordination` runs the release; `release-doc-writer` writes the release document | Traffic does not grow before the rollback plan is set; a release goes through `release-coordination`, not around it by hand |
| 9 Close out | Decide which mechanisms from failures and stable successes can be reused, and hand them to the extraction skill | — |

Inside, the skill manages boundaries by 7 stages (requirement shaping · design readiness · architecture · implementation · review · release · learning). Every time you cross a boundary, you go through a **boundary check**. It blocks; it is not a list of suggestions:

```mermaid
flowchart LR
  A["Current stage done"] --> C{"Boundary check:<br/>is everything the next stage requires in place?"}
  C -->|"something is missing"| B["Go back and really run that gate"]
  B --> C
  C -->|"it truly does not apply"| NA["Mark N/A with a reason; do not skip silently"]
  C -->|"all in place"| N["Enter the next stage"]
  NA --> N
```

> **Only the real output of a gate counts.** A pointer to the gate does not count, "I considered it" does not count, and an `N/A` label you wrote yourself does not count. Run the gate and get its decision or evidence.

Three boundary gates that are easy to skip:

| Gate | When you meet it | What it stops |
|---|---|---|
| **Implementation entry / re-entry gate** | You are about to write code, or to continue after an interruption | Working from memory. To resume a delivery, first confirm which durable document you are continuing; do not rely on a summary of the context |
| **Completion evidence gate** | You want to say "done / fixed / passed" | Reaching that conclusion without running the verification yourself |
| **Closeout and continuation gate** | After a slice has landed or waits as an MR for review, before the final reply | Stopping halfway. Either continue explicitly with the next slice, or give a concrete reason to stop and the evidence you checked |

## Shaping a requirement: the coverage matrix

For a requirement with several feature points, shape it with a coverage matrix of "point × observable acceptance × non-goal":

- Rows = every feature point + the risk points it touches (unauthorized access / data isolation / partial failure / idempotence and so on).
- Every point needs **falsifiable** acceptance ("the feature works" does not count). A point without acceptance does not go into implementation.
- It feeds the scenario/risk matrix of `testing-strategy` (what to cover → at which layer and how to test it). Gradual rollout and risk level belong to `feature-risk-router`.

> The gate is "coverage exists", not "make a new table every time". When an existing spec covers it, **reference it point by point** (name the section that covers each point) and add only what is missing.

| Point | Observable acceptance (pass / fail) | Non-goal |
|---|---|---|
| Feature: export filtered by role | Exported rows = everything that matches the filter (not the current page); fail = ignores the filter and exports the whole table | No custom columns / other formats |
| Risk: unauthorized access | An account without permission calling the interface directly = rejected, no file | Reusing or adding an export permission is undecided |
| Risk: data isolation | A cross-tenant request returns only its own domain's data | Mark N/A for a single tenant |
| Risk: partial failure | A large export that fails halfway = the task is marked failed and can be retried; no silently truncated file is delivered | Automatic or manual retry is undecided |

(The table is an example.)

## From spec to implementation: the design chain and coordination across repositories

The **goal** of a feature has one authoritative place: the per-feature spec. Do not write a copy in each repository. **A contract shared across repositories is another matter**: it is independent of the feature spec, lives in a neutral repository or a published artifact, and each consumer uses it by explicit version and compatibility policy; no implementation repository "owns" it. Only work that spans repositories or clients, touches an external contract or carries high risk adds a **technical design / ADR** (ADR = a dated, immutable, traceable record of an architecture decision), which goes through an independent adversarial review. High-risk paths for money, permissions or data need a person's sign-off.

```mermaid
flowchart TD
  R["Shaped requirement + coverage matrix"] --> S["spec: the only authority for this feature (per-feature)"]
  S --> Q{"Across repositories / clients, an external contract, or high risk?"}
  Q -->|"no"| IMPL["Implement"]
  Q -->|"yes"| TD["Technical design / ADR + independent adversarial review"]
  TD --> X["Coordinate repositories: one spec as authority + integration branch + central E2E + linked PRs"]
  X --> IMPL
  IMPL --> SYNC["A stable boundary or contract changed → update the spec / ADR + nearest AGENTS.md in the same slice"]
```

> **What to look at when coordinating repositories**: not "which repositories changed", but the owner of each contract and data set, the contract versions consumed and produced, the policy for compatibility and version mismatch, the owner of rollback and promotion, and central integration verification (bound to the current combination of versions; an old E2E run of another combination does not count).
> **Three places people go wrong**:
> ① Consumers that are external or cannot be upgraded (a public SDK, mobile apps, partners, long-lived workers) need a **compatibility window and a deprecation policy**; do not assume that they upgrade at your pace.
> ② "Done" comes **in stages**: code merged → contract in effect → traffic opened → feature complete. "Merged" alone hides that only half of it is out.
> ③ For changes to a schema, to something already published, or to stateful systems, **rollback is not atomic**: you need forward compatibility and a migration order, not just a rollback checklist.
> **What exists and what is a goal**: today this works through the sync gates for spec / ADR / contracts, worktree isolation, and `multi-agent-delegation` to hand out work. "Recognize repositories automatically, isolate each one automatically" is a goal without mature tooling yet.

## How the entry assigns work

| Your work | Route to |
|---|---|
| Architecture / service boundaries / contracts | `software-architecture` |
| Backend implementation | `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev` |
| TypeScript types and compilation (together with the skill of the stack) | `typescript-dev` |
| React Web | `web-react-dev` |
| App | `app-cross-platform-dev` |
| Mini-program | `miniapp-product-dev` |
| Terminal/CLI/TUI | `terminal-cli-dev` |
| UI/UX design | `product-ui-ux-design` |
| LLM/algorithms | `llm-inference-integration` (+ the algorithm launch handbook) |
| Test layers / cases | `testing-strategy` + `test-artifact-management` |
| Platform connectivity / observability / release strategy | `platform-*` (see the platform infrastructure handbook) |
| Running a production release | `release-coordination`; the release document is `release-doc-writer` |
| Independent code review / playing devil's advocate | `code-review` |

**When the requirement has no shape yet**, do not dive into the whole lifecycle. First use a narrow owner to find out what is wanted; its product goes back to stage 2:

| What you have | Route to |
|---|---|
| A vague requirement, only meeting notes or one sentence of intent | `requirement-intent` |
| You want to be questioned one question at a time, to stress-test a direction | `grill-me` |
| You do not know what the system really has today | `requirement-baseline` |
| You need to set the change scope / MVP boundary / version slices | `requirement-scope` |
| You need a written PRD | `requirement-doc-writer` |
| You want to research a topic or field before talking about a solution | `multi-perspective-research` |

For details per stack, see [backend service development](backend-dev-handbook.md) / [client development](client-dev-handbook.md).

## Implementation: one agent or several

The default is one agent working in sequence. Hand work to `multi-agent-delegation` in parallel only when **2 or more truly independent** slices (no shared state, no order dependency) appear during delivery and the owner already has a plan and gates. **With shared state or an order dependency, go back to sequential work**; do not run in parallel for its own sake.

```mermaid
flowchart TD
  I["6 Implement (the owner has a plan + gates)"] --> Q{"Do 2+ slices appear during delivery?"}
  Q -->|"one continuous slice"| ONE["One agent in sequence"]
  Q -->|"2+ slices"| D{"Shared state / order dependency between slices?"}
  D -->|"yes"| ONE
  D -->|"no, truly independent"| MUL["Hand to multi-agent-delegation in parallel"]
  MUL --> EA["Each agent is isolated and carries its own gates (implement / review / test)"]
  EA --> MG["Join, then verify everything together"]
  ONE --> V["Go to 7 Verify"]
  MG --> V
```

## Key gates

- **Test case first**: for a change in behavior, the default is to write the case, see it RED, then write the implementation. If you find that the code was changed first → stop, add the case, and report it as it was; do not claim TDD.
- **Run green before you push**: a change without UI also needs its test layers green on the final state you push, before it goes to a shared branch or an MR (for what counts as "done / fixed / passed", see the completion evidence gate above).
- **Acceptance of visible UI**: you may first make a handoff commit or draft MR clearly labeled `pre-runtime-test-ready`. But before `complete`, MR-ready, merge-ready or a merge, every changed or claim-bearing producer and every affected client must each return an immutable binding member, and the client states the producer member/version it really ran. `testing-strategy` Phase 1 references the complete design/test/producer/client record set, maps the criteria and judges sufficiency; then the required design owner gives the verdict. One screenshot, a build, an interface test or the author's own opinion does not equal acceptance by itself.

## Worked example: adding "bulk export" to a list

1. The `product-rd-workflow` entry → this adds a feature, so it takes the full lifecycle.
2. Shape the requirement: who uses it, which format, the maximum data volume, what users see on failure.
3. Risk level with `feature-risk-router`: bulk + may touch user data → medium risk, needs a test matrix; no money or permissions involved.
4. Design: add an entry button to the list + exporting / success / failure states → `product-ui-ux-design` writes the design brief, `testing-strategy` fills in Phase 0.
5. Plan: worktree isolation, test case first (three cases: export succeeds / too much data is refused / retry after failure), verification commands.
6. Implement and return: the backend `python-service-dev` records the export API's `producer_record`, immutable binding, environment, commands and output facts; the frontend `web-react-dev` records its own client member, the browser target, the three states and the producer member/version it really ran.
7. Run the verification: unit (export logic) + integration (interface contract) + a browser walk through the three states on the bound candidate. Tests only reference each owner's facts; they do not make a second copy.
8. Testing Phase 1: `testing-strategy` references the complete design/test/producer/client record and binding set, maps the results to the criteria, and gives `sufficient` / `insufficient` / `blocked`. If any required member or version match is missing, the work cannot be complete.
9. Close the design: the design owner gives a result per criterion and a verdict on the same bound set. Only `accepted + complete` that meets the canonical contract may be written as complete; other combinations stay rejected/pending/blocked as the contract says.
10. Close out: if "bulk operations have no limit" turns out to be a risk pattern worth reusing, let `feature-risk-router` and the extraction skill decide where it belongs.

## Further reading

- [`product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md)
- [Risk levels and platform infrastructure](platform-infra-handbook.md)
- [Writing tests and test cases](testing-handbook.md)
- [Architecture overview](ARCHITECTURE.md)
