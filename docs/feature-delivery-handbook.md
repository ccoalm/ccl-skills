# Delivering features and refactors

> Start with [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md). It does not write code. It decides which skill handles design, architecture, development, testing and release, and it sets the checks, called gates, that the work must pass along the way. The gates and their templates are defined in the skill; this handbook shows how to use them. If the two differ, follow the skill.

## When to use it

- You are adding a feature or implementing a new requirement.
- You are refactoring across modules or in several stages, or starting over from scratch.
- You are running a program to raise engineering quality. It has several stages and touches much of the code, so it starts here too, and each stage then goes to its own skill.
- You are not sure which design, development, testing, review and release skills you need.

**Do not** jump to a stack skill to save time, for example to `web-react-dev` because the code is React. Start here to find out whether the work needs the full lifecycle. If the change turns out to be narrow, you go straight to the skill that owns it, as the chart shows.

```mermaid
flowchart TD
  R["A new task"] --> Q{"Is it narrow? One-file fix, simple bug, simple UI change, diff review"}
  Q -->|"yes"| OWN["Go straight to the skill that owns it, without the full lifecycle"]
  Q -->|"no"| EN["Start with product-rd-workflow"]
  EN --> C{"What kind of work is it?"}
  C -->|"new requirement or feature"| LIFE["Full lifecycle (the 9 stages below)"]
  C -->|"refactor in several stages or across modules"| LIFE
  C -->|"starting over from scratch"| SP["First recover the old spec, or explicitly replace it"]
  SP --> LIFE
  C -->|"project analysis"| AS["Project assessment handbook"]
```

## The nine stages

| Stage | What you do | Before you go on |
|---|---|---|
| 1 Classify | Decide what this is: a new requirement, a refactor, a project analysis or a high-risk change | If you are restarting or starting over, recover the old spec or explicitly replace it. Never work from memory |
| 2 Shape the requirement | Settle the user workflow, success criteria, non-goals, constraints and acceptance checks. The section "If the requirement is still vague" names the skill for each kind of product document | The acceptance criteria are clear. Without them, nothing gets implemented |
| 3 Set the risk level | Use `feature-risk-router` to get the risk tags, the gates that must run and the ones you can skip | The risk level is set if the work touches money, permissions, data isolation, writes that set a final state, or high-impact AI |
| 4 Design | For a visible interface, write the full design record. A low-risk change that only affects wording may use the light record if [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md) allows it. Then get testing Phase 0, where `testing-strategy` plans the tests. For work across repositories, clients or contracts, get a technical design reviewed | Visible UI has a record with criteria you can test, an owner and a plan for the evidence. High-risk work, and any contract with external consumers, has a technical design. Going on without these is a process defect |
| 5 Plan | Break down the tasks, write the test cases first, and list the verification commands and the conditions for stopping | A change with several steps has a plan. Without one, do not touch the code |
| 6 Implement | Use the skill for your stack (see below) | The work is in its own worktree, not on main |
| 7 Verify | Review your own work first, going through each owner's criteria and each risk until nothing new turns up. Report the evidence from unit, integration, E2E and manual checks and from the build. Then `code-review` runs an independent review | The independent review is done. Your own review does not replace, shorten or soften it. Every claim that something is complete has evidence, and changed behavior has tests |
| 8 Release | Use the platform infrastructure handbook for gradual rollout, rollback and observability, `release-coordination` to run the release, and `release-doc-writer` for the release document | The rollback plan is in place; until then, do not increase traffic. Release through `release-coordination`; do not bypass it by hand |
| 9 Close out | Look at what failed and at what has worked reliably, pick out what is worth reusing, and hand it to `skill-extraction-workflow` | — |

The skill checks the boundaries between seven broader stages: requirement shaping, design readiness, architecture, implementation, review, release and learning. Each time you move from one to the next, you go through a **boundary check**, and it can stop you:

```mermaid
flowchart LR
  A["This stage is done"] --> C{"Boundary check:<br/>is everything the next stage needs in place?"}
  C -->|"something is missing"| B["Go back and run the gate that provides it"]
  B --> C
  C -->|"it really does not apply"| NA["The gate confirms N/A; record it with the reason. Never skip it silently"]
  C -->|"all in place"| N["Start the next stage"]
  NA --> N
```

> **A gate counts only when you have run it and have its decision or evidence.** Pointing to it, saying "I considered it" or writing `N/A` yourself does not count, even if you add a reason. Open the gate first; it decides whether something does not apply.

Three gates are easy to miss:

| Gate | When it applies | What it prevents |
|---|---|---|
| **Implementation entry / re-entry gate** | You are about to write code, or to pick up work that was interrupted | Working from memory. Before you resume, confirm which saved document you are continuing from, such as a spec, a plan or a report. A summary of the earlier context is not enough |
| **Completion evidence gate** | You are about to say "done", "fixed" or "passed" | Saying it without having run the verification yourself |
| **Closeout and continuation gate** | A slice has landed, or is in an MR waiting for review, and you are about to give your final reply | Stopping halfway. Go on to the next slice, or give a concrete reason for stopping and the evidence you checked |

## Shaping a requirement with several parts

When a requirement has several features, list them in a coverage matrix. For each one, say how you will know that it works and what is out of scope:

- Add a row for every feature and for every risk it brings, such as unauthorized access, data isolation, partial failure or repeated requests.
- Write an acceptance check that can **fail**. "The feature works" cannot. A row without such a check does not get implemented.
- `testing-strategy` uses the matrix to decide what to cover, at which layer and how. `feature-risk-router` decides the risk level and the gradual rollout.

> What matters is that everything is covered, not that you draw a new table each time. If a spec already covers it, **name the section that covers each row** and add only what is missing.

For example:

| Row | How you will know it works | Out of scope, or still open |
|---|---|---|
| Feature: export filtered by role | Pass: the export contains every row that matches the filter, not only the current page. Fail: it ignores the filter and exports the whole table | Custom columns, other formats |
| Risk: unauthorized access | An account without permission that calls the API directly is rejected and gets no file | Still open: reuse an existing export permission or add one |
| Risk: data isolation | A request across tenants returns only the caller's own data | N/A for a single tenant |
| Risk: partial failure | If a large export fails halfway, the task is marked failed and can be retried. Users never get a truncated file without being told | Still open: automatic or manual retry |

## From spec to implementation, in one repository or several

Write the **goal** of a feature in one place, its spec, and do not copy it into each repository. For the goal, the spec is the only authority. **A contract that several repositories share is different.** It does not belong to the feature's spec. Keep it in a neutral repository or publish it as an artifact. Each consumer depends on an explicit version and compatibility policy, and no implementation repository owns it.

Add a **technical design or ADR** only when the work spans repositories or clients, touches an external contract or carries high risk. (An ADR is a dated, traceable record of one architecture decision. The decision in it is never rewritten: you may only update its status and links, or append what was actually built.) It gets an independent review that tries to break it. High-risk paths for money, permissions or data also need human sign-off before the merge or launch.

```mermaid
flowchart TD
  R["Shaped requirement + coverage matrix"] --> S["Spec: the only authority on the goal of this feature"]
  S --> Q{"Several repositories or clients, an external contract, or high risk?"}
  Q -->|"no"| IMPL["Implement"]
  Q -->|"yes"| TD["Technical design or ADR + independent adversarial review"]
  TD --> X["Coordinate the repositories: one spec as the authority, an integration branch, central E2E tests, linked PRs"]
  X --> IMPL
  IMPL --> SYNC["If a stable boundary or contract changed, update the spec or ADR and the nearest AGENTS.md in the same slice"]
```

When several repositories change, a list of them is not enough. Also check:

- who owns each contract and data set;
- which contract versions each side produces and consumes;
- what happens when versions do not match, and how long old ones stay supported;
- who owns rollback and promotion;
- that integration was verified centrally for the versions you are about to release. An E2E run of another combination does not count.

Three mistakes are common:

1. **Assuming that everyone upgrades when you do.** Some consumers are external or cannot be upgraded, such as a public SDK, mobile apps, partners or long-running workers. They need a **compatibility window and a deprecation policy**.
2. **Calling it done when the code is merged.** There are four milestones: the code is merged, the contract is in effect, traffic is on, the feature is complete. "Merged" alone hides that the rest is still to come.
3. **Expecting to roll everything back at once.** You cannot do that with a schema change, something already published or a stateful system. Plan for forward compatibility and the order of the migration, not only a rollback checklist.

> **What works today**: the gates that keep specs, ADRs and contracts in sync, isolated worktrees, and `multi-agent-delegation` for handing out work. Detecting the repositories involved and isolating each one automatically is still a goal; no mature tool does it yet.

## Which skill does the work

| Your work | Skill |
|---|---|
| Architecture, service boundaries, contracts | `software-architecture` |
| Backend implementation | `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev` |
| TypeScript types and compilation (together with the skill for the stack) | `typescript-dev` |
| React on the web | `web-react-dev` |
| Mobile app | `app-cross-platform-dev` |
| Mini-program | `miniapp-product-dev` |
| Terminal, CLI, TUI | `terminal-cli-dev` |
| UI/UX design | `product-ui-ux-design` |
| LLMs and algorithms | `llm-inference-integration`, plus the algorithm launch handbook |
| Test layers and test cases | `testing-strategy` + `test-artifact-management` |
| Service connectivity, observability, release strategy | `platform-*` (see the platform infrastructure handbook) |
| Running a production release | `release-coordination`; `release-doc-writer` for the release document |
| Independent code review, or someone to argue against the change | `code-review` |

For details per stack, see [backend service development](backend-dev-handbook.md) and [client development](client-dev-handbook.md).

### If the requirement is still vague

Do not start the whole lifecycle yet. Use one of these skills to find out what is wanted, then bring the result back to stage 2:

| Where you are | Skill |
|---|---|
| All you have is meeting notes or a sentence of intent | `requirement-intent` |
| You want your direction tested, one question at a time | `grill-me` |
| You do not know what the system can do today | `requirement-baseline` |
| You need to set the scope of the change, the MVP or the version slices | `requirement-scope` |
| You want to research a topic or field before discussing a solution | `multi-perspective-research` |

A written PRD comes after this. Once the open questions are closed, `product-rd-workflow` decides whether the requirement is ready for a PRD. Only then does `requirement-doc-writer` write it.

## One agent or several

By default, one agent does the work in order. Use `multi-agent-delegation` to work in parallel only when there are **two or more slices that are truly independent**, meaning they share no state and none has to wait for another once a short shared step is done, and the skill that owns the work already has a plan and its gates. **If slices share state or depend on order, do those one after another.** Parallel work is not a goal in itself.

```mermaid
flowchart TD
  I["6 Implement, with a plan and gates in place"] --> Q{"Are there two or more slices?"}
  Q -->|"no, one continuous slice"| ONE["One agent, in order"]
  Q -->|"yes"| D{"Once a short shared step is done, do they still share state or depend on order?"}
  D -->|"yes"| ONE
  D -->|"no, truly independent"| MUL["Hand them to multi-agent-delegation"]
  MUL --> EA["Each agent works in isolation and runs the tests of its own piece"]
  EA --> MG["Combine the results, then verify them together"]
  ONE --> V["Go to 7 Verify"]
  MG --> V
```

## Rules that hold throughout

- **Test case first.** When behavior changes, the default is to write the case, see it RED, then write the code. If you notice that you changed the code first, stop, add the case and say what happened. Never claim that you did TDD.
- **Make sure the tests pass before you push.** This includes changes without UI. The required test layers must pass on the exact state you push, before you push to a shared branch or open an MR. The completion evidence gate above says what "done", "fixed" and "passed" require.
- **Accept visible UI in three steps.** They must be done before `complete`, MR-ready, merge-ready or a merge:
  1. Every producer (whatever supplies what the UI shows or decides, such as a backend, an event, a schema, a configuration, a prompt or a model) that changed, or that a claim relies on, returns its own record. So does every affected client. Each record carries an immutable binding, such as a full commit or a content hash, that identifies exactly what ran. A branch, a tag or a version number is not a binding. The client's record names the producer member and version it actually ran.
  2. In testing Phase 1, `testing-strategy` references the complete set of design, test, producer and client records, maps the results to the criteria and judges whether they are sufficient.
  3. The required design owner gives the verdict.

  Before that, you may hand over a commit or draft MR clearly labeled `pre-runtime-test-ready`, but only if the lower test layers pass and the run on the real target is the one thing missing. Name who will run it and with which command. If anything else is missing, the state is `blocked`.

  A screenshot, a build, an API test or the author's own opinion is never enough by itself.

## Worked example: adding "bulk export" to a list

1. Start with `product-rd-workflow`. This adds a feature, so it goes through the full lifecycle.
2. Shape the requirement: who uses it, in which format, how much data at most, and what users see when it fails.
3. Set the risk level with `feature-risk-router`. A bulk operation that may touch user data is medium risk, so it needs a test matrix. It does not touch money or permissions.
4. Design the button on the list and the three states: exporting, success and failure. `product-ui-ux-design` writes the design brief and `testing-strategy` fills in Phase 0.
5. Plan: a separate worktree, three test cases written first (the export succeeds, too much data is refused, a failed export can be retried), and the verification commands.
6. Implement and record: the backend `python-service-dev` records the export API's `producer_record`, immutable binding, environment, commands and output facts. The frontend `web-react-dev` records its own client member: the browser it targets, the three states, and the producer member and version it actually ran.
7. Verify: unit tests for the export logic, integration tests for the API contract, and a walk through the three states in the browser on the bound candidate, which is the exact content that the bindings in step 6 identify. Testing references what each owner recorded and does not make a second copy.
8. Testing Phase 1: `testing-strategy` references the complete design/test/producer/client record and binding set, maps the results to the criteria and calls the evidence `sufficient`, `insufficient` or `blocked`. If a required owner, record or binding is missing, or the versions do not match, the work cannot be complete.
9. Get the design verdict: the design owner gives a result for each criterion and a verdict on the same set. Only `accepted + complete` that meets the canonical contract may be written as complete; every other combination stays rejected, pending or blocked, as the contract says.
10. Close out: if "bulk operations have no limit" looks like a risk that will come up again, `feature-risk-router` and `skill-extraction-workflow` decide where the lesson belongs.

## Further reading

- [The `product-rd-workflow` skill](../skills/product-rd-workflow/SKILL.md)
- [Risk levels and platform infrastructure](platform-infra-handbook.md)
- [Writing tests and test cases](testing-handbook.md)
- [Architecture overview](ARCHITECTURE.md)
