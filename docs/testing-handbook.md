# Writing tests and test cases

Use this page to decide how to test a change, what to automate, and what counts as proof. Your coding agent does most of the work by loading one of two skills:

- [`testing-strategy`](../skills/testing-strategy/SKILL.md) decides which layer a test belongs in and what counts as proof.
- [`test-artifact-management`](../skills/test-artifact-management/SKILL.md) creates test cases, keeps them in a Feishu Bitable (also called a Base), and reports on them.

## What people mean by "automated testing"

Teams use the phrase for three different things. Each has its own owner and its own documentation.

| What they mean | What it involves | Owner | Read |
|---|---|---|---|
| Managing test **cases** automatically | Cases are generated from requirements or code, stored in a Bitable, linked to tests with `tc()`, and reported in CI | `test-artifact-management` | [Automated testing scheme](auto-test-scheme.md) and [manual](auto-test-manual.md) |
| Running tests automatically, **layer by layer** | Unit, contract and integration tests run on every change and block it when they fail | `testing-strategy` and the skill for your stack | This page |
| Running **end-to-end** tests automatically | Key user flows run in a real browser or mini-program, or on a device | `testing-strategy` for the plan, the client skill for running it | [Automated e2e](#automated-e2e) below and the [client development handbook](client-dev-handbook.md) |

They build on each other. The cases say what to test, the layers say where to test it, and e2e proves the most important flows from start to finish. The reporting tool does not care which layer a test is in: any test marked with `tc()` appears in the same report.

## Which skill to use

| You want to | Use |
|---|---|
| Choose between unit, integration and e2e, decide what to mock, set up a CI gate, or know when something is verified | `testing-strategy` |
| Turn a requirement, code or a bug into test cases, store them in a Bitable, attach `tc()`, or produce the test report | `test-artifact-management` |
| Write commands or config for pytest, Jest or Espresso | The skill for that stack |
| Create the Base for test cases, add missing fields, or connect its records and reports | `test-artifact-management`, with `lark-base` for the table operations |

`test-artifact-management` always gets the list of scenarios and risks from `testing-strategy` before it writes cases. It also owns the test case Base from start to finish: setup, fields, content and records. For a Wiki, or a Base that holds something else, use `lark-wiki` or `lark-base` directly.

## Choose the test layer

| Layer | What it tests | When it is required |
|---|---|---|
| Unit | Pure logic and small changes | Almost always |
| Integration / contract | Behavior across a boundary, and interface contracts | When a boundary between services or modules changes |
| E2E / host smoke | The real runtime path and what it renders | When you touch platform APIs, lifecycle, streaming, permissions, navigation, storage or rendered state |
| Manual / exploratory | What is hard to automate | On top of automated tests, never in place of them |

The *host* is whatever your code runs inside: a browser, a phone's operating system, or the app that runs a mini-program. A host smoke test starts the real thing there and checks that the basics work.

```mermaid
flowchart TD
  C["A change to test"] --> U["Unit tests for pure logic (almost always)"]
  U --> Q1{"Does it cross a service or module boundary, or change an interface contract?"}
  Q1 -->|"yes"| I["Add integration or contract tests"]
  Q1 -->|"no"| Q2
  I --> Q2{"Does it touch platform APIs, lifecycle, streaming, permissions, navigation, storage or rendered state?"}
  Q2 -->|"yes"| E["Add an e2e or host smoke test (it must run if lower layers cannot prove the change)"]
  Q2 -->|"no"| OK["No further layer needed"]
```

## Rules for every change

### Writing tests

- **Test every code change.** Run at least one relevant layer, and run any new tests before you hand over the change that adds them. A build, a code search, a type check, lint or a review adds evidence but does not replace a test.
- **Write the test case first.** When behavior changes, write down the case and its test, run the test, and watch it fail before you write the implementation.
- **Look for an existing test first.** Search for tests that already cover the function, interface or scenario. Extend one if you can instead of writing a second copy.
- **Do not snapshot data that is supposed to change**, such as a vendor's catalog, a config version or a full list of enum values. Such a test catches nothing. It just makes someone update it after every change.
- **Mocks do not prove that the real parts work together.** When a UI calls an API or shows generated content, also verify what it really renders in each state, that the API contract holds, and how it handles errors.
- **Use the repository's own test command.** It often sets environment variables and timeouts, generates code and loads fixtures, so your run matches CI. A command you make up yourself may test something else.

### Judging the evidence

- **Know how strong your evidence is.** Strong evidence is deterministic and has assertions. Medium evidence has assertions but needs a database, cache or network to be in a particular state. Weak evidence is no more than logs, sleeps, random input, calls to a live model, or a CI job that cannot block a change. **Weak evidence can point to a risk, but it cannot prove that something works.**
- **Measure coverage by what actually runs.** Look at the command that runs a test, its markers, its dependencies and its place in CI. The number of test files and their names tell you nothing.
- **A skipped test did not run.** Tests can be skipped when an optional dependency is missing or the platform does not match, and they can be split across CI jobs. Together, those two can leave a test that no job ever runs while everything stays green.
- **Keep a permanent regression set and run it on every release.** Add a case for every bug you fix, every incident and every confirmed bad result. Testing something once does not protect the next release. Split the set in two so that you can afford to run all of it. Deterministic cases go in the fast gate that blocks a release. Cases that need live infrastructure, a live model or a real search index go in a separate pre-release gate, each with a marker, an owner and a timeout. In the fast gate they would fail at random.

### Reporting the result

- **Report each layer separately.** "The build passed" is not a test report. If a criterion really does not apply, mark it `not-applicable` and say why. If it should be tested but the environment, the data or an owner is missing, mark it `blocked`, and say what will fix that and who will do it.
- **If you mark a check `planned`, give its exact command.** Run it before the final verdict, before you mark the MR ready, and before you open a normal MR (anything but a draft that is labeled as a handoff).
- **Try a check before you mark it `unavailable-with-owner` or `unavailable-no-owner`.** Record what you tried, how it failed, the remaining risk, and what would make it possible. Only the user, the person the agent is working for, can accept that gap. They must do it in the current conversation, for this specific change, after seeing the risk. Even then, it counts neither as a passed test nor as design approval.
- **Work is not complete while a blocking layer is failing or missing.** Do not call a missing one "residual risk" or "ready".

### When the change is visible in the UI

Design, testing and development share one delivery record, defined in [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md). It uses these terms:

- **Producer:** whatever supplies what the UI shows, such as a backend, a configuration or a model.
- **`client_entry`:** a short note that a client skill writes before its first edit. It quotes the rule that applies here and says what the rule led it to decide. It also names the target it will run on, the commands for the run and the capture, and the behavior that must not change.
- **Client member:** the client's part of the record: what it ran, on what, and what it saw.
- **Binding:** the exact version that a result belongs to, such as a commit or the hash of a file.

The work goes in this order:

1. **Phase 0, before implementation.** Testing takes the full design brief, or the short record for a low-risk change to wording. For each criterion it chooses the test layer that checks it, where it has to be seen on screen (browser, device or terminal), a test case, and an oracle (how you tell right from wrong).
2. **During implementation.** Each affected client or host layer writes its `client_entry` before its first edit, and fills in its complete client member after the real run. The owner of each producer that changed, or that a claim relies on, writes its record and binding once.
3. **Phase 1, after implementation.** Testing refers to all of these records, adds the test commands and artifacts, and gives a result for each criterion. It then says whether the evidence is enough overall, and lists the gaps and the limits of what was covered.

A missing `client_entry` or an incomplete client member blocks the work. So does a binding that is inconsistent or out of date, or a producer that the client never actually used in its run.

The final state pairs the design verdict with what happens next. Only these pairs are valid:

| Final state | When it applies |
|---|---|
| `accepted + complete` | The design is accepted, and the bound Phase 1 is `sufficient` with no required evidence gap |
| `rejected + design-rejected` | The design failed a blocking criterion or the design owner's judgment |
| `pending + pre-runtime-test-ready` | Only the run on the real client is missing, and a named person has the command to do it |
| `pending + blocked` | Something else is missing, such as an owner, a decision, a permission or an environment |
| `candidate + blocked` | The evidence is ready, but the design verdict has not been given yet |

If the design owner writes `accepted` while Phase 1 is `insufficient` or `blocked`, the change still does not pass. In the same way, the testing owner does not give the design verdict.

## Eight patterns for writing test code

These come from `testing-strategy` and apply to every stack.

| Pattern | What it gives you |
|---|---|
| AAA / Given-When-Then | Setup, behavior and assertion are separate, so a failure points to its cause |
| Test naming | The name says what happens, when, and with what result. For everything the name claims, some change to the code must make the test fail |
| Test smells | You can spot tests that are fragile, obscure, duplicated, over-mocked or missing a real assertion |
| Object Mother / Test Data Builder | Defaults are shared, so each test shows only what is different about its scenario |
| State or behavior verification | The contract tells you whether to check the final state or a necessary interaction, so tests do not lock in implementation details |
| Coverage as a minimum | Coverage is a floor and never proves correctness. First ask whether the assertions cover the risks |
| Test isolation | Data, time, environment and side effects are isolated, so tests give the same result every time and can run in parallel |
| Parameterized / table-driven tests | One behavior contract covers different inputs, boundaries and kinds of error |

The [reference on writing test code](../skills/testing-strategy/references/test-code-authoring-patterns.md) also covers three maintenance jobs: moving tests to another stack, updating assertions after a behavior is corrected, and testing defaults, unset values and stateful helpers.

## Make sure the test can fail

Choosing a layer settles where you look for a problem. You still need an oracle, which tells you whether the result is right, and a way to check that the test would notice an error. Without them, a test can pass every time and prove nothing.

```mermaid
flowchart LR
  R["Scenario or risk"] --> L["Choose the lowest layer that can prove it"]
  L --> O{"Choose an oracle"}
  O --> EX["Example assertion"]
  O --> PF["Property test / fuzzing"]
  O --> DF["Differential / equivalence test"]
  O --> CC["Closed contract"]
  EX --> M["Mutation testing: would the tests notice an error?"]
  PF --> M
  DF --> M
  CC --> M
  A["Architecture decision"] --> F["Architecture fitness function"]
  F --> G["CI gate"]
  M --> G
```

| Technique | Question it answers | Good for | How to do it properly |
|---|---|---|---|
| **Differential / equivalence testing** | Do two implementations or paths keep the same contract? | Migrations, refactoring, ports to another language, rollouts that run two paths, changing vendor or model | Give both sides the same input and the same dependency state. Compare what the contract promises, not raw text that changes easily. List known differences and cap the length of that list, so exemptions cannot keep growing |
| **Mutation testing** | Would these tests catch the error they are meant to catch? | High-risk pure logic, important gates, and places where a green test turned out to check nothing | Run the unchanged code first; it must pass. The changed code must still parse, build and get through the test setup. Then the assertion responsible for the claim must fail for the right reason while the others pass. If the changed code crashes, or the whole suite fails at once, you have learned nothing about that assertion |
| **Property testing / fuzzing** | Does something hold for a whole range of inputs, not just a few examples? | Parsers, serialization, state machines, combinations of limits, numeric and set logic | Write down what must always be true before you generate input. You must be able to shrink a failing input and replay it from a seed. Random input that checks no rule, or that you cannot reproduce, is only noise |
| **Closed-contract oracle** | Is "only these are allowed" fully enforced? | Permissions, security, allowlists, protocol fields, final states, output schemas | List the allowed values independently. Check their shape, origin, number, meaning and, where it matters, order. Include valid input that looks almost invalid, so the check does not reject normal use |
| **Architecture fitness function** | Is the system drifting away from its architecture decisions? | Dependency direction, module boundaries, data access, breaking contract changes, performance or security budgets | Take the rules in an ADR that a machine can check, and check them in CI. This protects the structure; you still need tests for user behavior, interface results and the runtime path |

These techniques work at any layer; they are not five more layers. Pick them by risk, and do not turn the mutation score into a target for everything.

### Checking a test by breaking the code

1. **Start from what the tests claim.** List the test names, descriptions, parameter IDs and subtest labels your change touches. For each behavior a test claims to check, name a specific code change that would make it fail. If you start from the assertions instead, you will miss claims that nothing checks.
2. **Run the original code.** It must pass. Then make the change, and confirm that the code still parses and builds, that the test setup finishes, and that the run reaches the code you changed.
3. **Look at why it failed.** The assertion responsible for the claim must fail for the reason you expected, and the others should still pass. If the expected value and the implementation come from the same source, they change together, and the test cannot tell right from wrong.
4. **Then work back from the requirements.** Go through the rule, script or contract you are protecting. If you deleted any one of its requirements, would a test fail?
5. **Undo the change.** Run the tests again, see them pass, and confirm that the working tree is as it was before.

If the thing you are testing destroys data or cannot be undone, doing this once by hand is not enough. Build these checks into the test suite and run them on an isolated copy or in a temporary environment. A non-zero exit code is not proof either: show that the right assertion failed for the right reason. Also make sure the check cannot trigger itself or run against the wrong target.

`testing-strategy` also decides whether performance, security, accessibility and other specialized tests belong in a gate, and what evidence they need. The owner of each area decides how to run them.

## List the risks before you write the tests

For a change that is high-risk or that users will see, first write a small table. Give each distinct risk one row, and pick the cheapest layer that can prove it.

| Scenario | Risk | Layer | Passes when |
|---|---|---|---|
| Main success path | The feature does not work | Integration | The response contract and the stored data are correct |
| Invalid parameters | Bad data gets stored | Unit | The request is rejected and nothing is written |
| Unauthorized access | Data leaks | Integration | A caller without permission is rejected |
| The same request sent twice at once | The side effect happens twice | Integration | The operation is idempotent, or the duplicate is dropped |
| A large amount of data, or a failure partway through | Financial loss or an incomplete result | E2E smoke | The operation can be retried, and no incomplete result is delivered |

Keep the table short: cover different risks, not every combination. It starts from the features and risks agreed on when the requirement was worked out (see the [feature delivery handbook](feature-delivery-handbook.md)). The requirement says what to cover, and this table says where and how to prove it. It then tells you which tests to write.

## Automated e2e

`testing-strategy` plans the e2e tests, and the client skills run them in a browser, on a device or in a mini-program.

- **Test only the flows that matter most** to users and callers, and those you need before you can release with confidence. Do not run every branch through a browser.
- **Check what the user sees.** Clicking through controls is not a test. If a page calls an API, check the loading, success and failure states, that controls are disabled when they should be, and that retry works. Also catch console errors and failed network requests.
- **Cover one real success and one real failure.** The failure must show a readable message and must not crash.
- **Use the real thing for each client:**
  - Web: open the real page in a browser, with controlled data or a stable backend.
  - App: use a device or simulator.
  - Mini-program: compile and preview it in the developer tools or on a real device. Check route and scene parameters, states, and host features such as sharing, payment, subscriptions, scanning and the webview bridge.
- **Run a host smoke test when lower layers cannot prove the change.** The work is then not complete until it passes. This applies to platform requests, chunked responses, the final state of a stream, going to the background and coming back, host navigation, permission or capability dialogs, bridge callbacks, storage or session recovery, and error states that the host renders.
- **Try to fix the environment before you call it unavailable.** Start the emulator, browser or server and wait until it is ready. Restart the client tool's daemon, run the repository's setup script, and list the available devices or targets again. For Android, run `adb devices -l` first and confirm that the device is ready. If it still does not work, record `pre-runtime-test-ready` (a named person will finish the test; the change is not ready to merge) or `blocked`.
- **When a flow spans several modules, check three levels before you accept it.** First the module that changed. Then the whole flow: the contracts upstream and downstream, and recovery and rollback from end to end. Then the product: what users see is no worse than before. Good metrics for one module are not enough.

## From a requirement to a test report

```mermaid
flowchart LR
  SRC["Requirement, Figma, code, API contract or bug"] --> TC["Test cases in a Bitable (grouped views and an activity log)"]
  TC --> HOOK["Tests marked with tc('TC-XX')"]
  HOOK --> RPT["CI report (remaining risk, changes since the last run, MR comment)"]
```

- Test cases live in the Bitable. Each test names its case with `tc("TC-XX")`, and `test/results/tc-map.jsonl` stores the link. There are helpers for four stacks: a pytest marker, `tc.Mark` in Go, and `tcTest` in Vitest and in Dart. A Playwright test names its case with an annotation.
- After a bug, `defect-diagnosis` finds the cause, `test-artifact-management` creates a P0 case labeled `[回归]` (regression), and the skill for your stack writes the test and links it.
- When a requirement changes or a feature is removed, mark its cases `废弃` (retired), not `跳过` (skipped), and follow the feature deprecation steps in `product-rd-workflow`.

The [manual](auto-test-manual.md) and the [scheme](auto-test-scheme.md) explain how a team sets this up: helpers, make targets, the Feishu report, how CI differs from a local run, and how to find tests whose case no longer exists.

## Example: testing a new API endpoint

1. `testing-strategy` chooses the layers. Checking parameters is pure logic, so it gets unit tests. Storage and the response contract get integration tests.
2. `test-artifact-management` creates cases in the Bitable from the API contract: a normal request, invalid parameters, and the same request sent twice at once.
3. You write the tests with `tc("TC-XX")`, run them, and see them fail.
4. You implement the endpoint, and the tests pass.
5. CI posts the report on the MR, with the changes since the last run.

## Common mistakes

- **Writing the test cases after the tests have already run.** If this has happened, stop, add the cases, and say what you did. Do not call it TDD.
- **Deleting or skipping a failing test to get a green run.** Fix the code, or correct the test if the test is wrong.
- **Marking a case as skipped when its feature is gone.** Retire it and follow the deprecation steps. Otherwise its tests stay behind with nothing to test.

## Further reading

- Skills: [`testing-strategy`](../skills/testing-strategy/SKILL.md), [`test-artifact-management`](../skills/test-artifact-management/SKILL.md)
- Techniques: [mutation testing](../skills/testing-strategy/references/run-killing-mutation-walk.md), [property tests and determinism](../skills/testing-strategy/references/test-data-and-determinism.md), [closed-contract oracles](../skills/testing-strategy/references/design-closed-contract-oracles.md), [architecture fitness functions](../skills/testing-strategy/references/fitness-functions.md)
- Guides: [automated testing scheme](auto-test-scheme.md), [automated testing manual](auto-test-manual.md), [finding and fixing bugs](defect-diagnosis-handbook.md)
