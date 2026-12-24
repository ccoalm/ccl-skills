# Writing tests and test cases

> **When to come here**: you want to know how to test something, or you are working on a test plan, coverage, regressions, a CI gate, test code or test cases in Feishu. **Two skills share this work**:
> - [`testing-strategy`](../skills/testing-strategy/SKILL.md): which layer a case belongs to, and how to verify it.
> - [`test-artifact-management`](../skills/test-artifact-management/SKILL.md): where cases come from, how to manage them, and how to report on them.

## Three kinds of "automation": do not mix them up

When a team says "automated testing", it can mean three different things, each with its own owner and documents:

| What people say | What it means | Owner | Documents |
|---|---|---|---|
| Automated test **cases** | The harness: cases are generated from sources, stored in a Bitable, linked to tests with `tc()` and reported in CI | `test-artifact-management` | [Automated testing scheme](auto-test-scheme.md) · [manual](auto-test-manual.md) |
| Automated testing (**by layer**) | Unit / contract / integration tests that run automatically and block bad changes as gates | `testing-strategy` + the stack's dev skill | This handbook + `testing-strategy` |
| Automated **e2e** | Key flows run end to end automatically on a browser, real device or mini-program | `testing-strategy` (strategy) + the client skill (execution) | [Automated e2e](#automated-e2e) below + [client development handbook](client-dev-handbook.md) |

The three form one chain: cases (what to write) → layers (where each belongs) → e2e (key flows verified end to end). The harness itself **does not care about layers**: any test with `tc()`, e2e included, goes into the same report.

## Who owns what (sort this out first)

| Your question | Owner |
|---|---|
| Does this test belong in unit, integration or E2E? What do I mock? How do I set the CI gate? What counts as verified? | `testing-strategy` |
| How do I generate cases from a requirement, code or a bug? How do they get into the Bitable? How do I attach `tc()`? How is the automated test report produced? | `test-artifact-management` |
| How do I write the commands and config for pytest/Jest/Espresso? | The dev skill of that stack |
| The test case Base does not exist, fields are missing, or the case records or report flow are not connected | `test-artifact-management` (`lark-base` for the table operations) |

`test-artifact-management` first gets the scenario/risk matrix from `testing-strategy`; it does not skip that step. It also owns the test case Base for its whole life: setup, fields, content and records. For a general Wiki or another business Base, use `lark-wiki` / `lark-base` directly.

## testing-strategy: choosing a layer and verifying

| Layer | What it tests | When it is required |
|---|---|---|
| unit | Pure logic, narrow changes | Almost always required |
| Integration/contract | Across a boundary, interface contracts | When a boundary between services or modules changes |
| E2E / host smoke | The real runtime path, rendering | When you touch platform APIs / lifecycle / streaming / permissions / navigation / storage / rendered state |
| Manual/exploratory | What is hard to automate | In addition to automation, never instead of it |

```mermaid
flowchart TD
  C["A change to test"] --> U["unit: pure logic (almost always)"]
  U --> Q1{"Crosses a service or module boundary, or an interface contract?"}
  Q1 -->|"yes"| I["Add the integration / contract layer"]
  Q1 -->|"no"| Q2
  I --> Q2{"Touches platform APIs / lifecycle / streaming / permissions / navigation / storage / rendered state?"}
  Q2 -->|"yes"| E["Add E2E / host smoke (blocking: must run when lower layers cannot prove it)"]
  Q2 -->|"no"| OK["Enough"]
```

Core rules:

- **Reuse before you write**: before you start, grep for tests that already cover the same function, interface or scenario. Extend one if you can; do not build a parallel copy.
- **Do not write change detectors**: if you snapshot data that is meant to change (a vendor catalog, a configuration version, a full list of enum values), you have not written a test. You have made noise that someone must sync by hand on every change.
- **Test case first**: for a change in behavior, write the case, run it and see it RED before you write the implementation.
- **You must test every code change**: build, grep, typecheck, lint and review only add supporting evidence; they do not replace tests. Run at least one relevant layer, and run the new tests in the same round.
- **A mock does not prove runtime integration**: when UI connects to an API or shows generated content, you must have evidence of the real rendered states, and evidence for the contract and error handling.
- **Visible UI uses one shared delivery record**: following [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md), Phase 0 first takes the full brief, or the light record for a low-risk copy-only change, and maps each criterion in it to an assertion layer, a render layer, a case and an oracle. Each affected client or host layer writes the canonical `client_entry` before its first implementation edit and returns the complete client member after the real run. Each changed or claim-bearing producer writes its own record/binding member only once. Phase 1 references the complete set and adds the commands and artifacts that belong to the tests. It then gives the result for each criterion, says whether the evidence as a whole is sufficient, and lists the limits of coverage and the gaps. A missing `client_entry` or an incomplete client member blocks, and so does a binding that is inconsistent or stale, or a producer that the client did not really run. The testing owner does not give the design verdict for the design owner.
- **Report verification by layer**: mark a criterion that truly does not apply as `not-applicable` with a reason. If a criterion should be tested but the environment, the data or an owner is missing, mark it as `blocked`, with the remediation and an owner. Do not reduce the report to "the build passed".
- **If a blocking layer fails, the work cannot be complete**: the contract allows these final combinations: `accepted + complete`, `rejected + design-rejected`, `pending + pre-runtime-test-ready|blocked`, `candidate + blocked`. Every other combination is invalid. `accepted + complete` also requires that the bound Phase 1 is `sufficient` with no required evidence gap; `insufficient` / `blocked` does not turn green because the design owner wrote accepted. If a blocking layer is missing, never call it "residual risk" or "ready".
- **`planned` and `unavailable` are not empty labels**: `planned` must come with the exact command, and you must resolve it before the final verdict, before you mark the MR ready and before an ordinary MR. `unavailable-*` must come with a real attempt, the failure you saw, the residual risk and what would unblock it. Only the user can accept a handoff gap, in the current thread, for this specific change, after seeing the risk. Even then, it counts neither as a passed test nor as design acceptance.
- **Evidence comes in three grades**: strong = deterministic, with assertions; medium = has assertions, but depends on a fixed DB, cache or network state; weak = only logs, sleeps, random input, calls to a real model, or non-blocking CI. **Weak evidence can only point to a risk; it cannot prove that something is correct**.
- **Freeze the regression set and run it on every release**: put every fixed bug, incident and confirmed bad case into a frozen set that **runs on every release** ("we tested it once" is not regression coverage). Split the set so that you can afford to run it. Deterministic cases go into the blocking release gate. Cases that need live infrastructure, a model or a real index go into the pre-release gate, with a marker, an owner and a timeout. Do not push those into the fast gate, where they turn flaky.
- **Judge coverage by how tests run, not by how many files there are**: classify by the command that runs a test, its markers, its dependencies and its place in CI. Do not count test files or infer coverage from file names.
- **A skipped test has not run**: tests may be skipped on a condition (importorskip for a missing optional dependency, a platform marker) and also split across jobs. Together, these can leave a test that no job really runs while everything is green. That green means that the test did not run, not that it passed.
- **Use the repository's own test wrapper**: it often sets up the required env, code generation, fixtures and timeouts, and keeps your run in line with CI. If you go around it with a command of your own, you are running something else.

### Eight test engineering patterns for every stack

These eight are ways to write test code. They all belong to `testing-strategy`; they do not describe how skills relate to each other:

| Pattern | What it does |
|---|---|
| AAA / Given-When-Then | Separates setup, behavior and assertion, so a failure points to its cause |
| Test naming conventions | The name states behavior, condition and result; for every claim in the name, there must be a mutation that turns the test red |
| Test smells | Spots tests that are fragile, obscure, duplicated, over-mocked or without a real assertion |
| Object Mother / Test Data Builder | Reuses default fixtures so that only the difference in the current scenario stands out |
| Behavior and state verification | Uses the contract to choose what to observe, the final state or the necessary interaction, so that the test does not fix implementation details in place |
| Coverage: a floor, not a goal | Coverage is a minimum bar and never stands in for correctness; first check whether assertions really cover the risks |
| Test isolation | Isolates data, time, environment and side effects, so results repeat and tests can run in parallel |
| Parameterized / table-driven tests | Covers distinct inputs, boundaries and error classes with one behavior contract |

The reference also has two sections on maintenance: "porting tests across stacks" and "sweeping assertions when a behavior is corrected". They apply the methods above to porting and contract corrections and do not change these eight basic patterns.

### After the layer, choose the oracle and the strength of verification

Unit, integration and E2E answer "**at which layer do we observe the risk**". The oracle answers "**how do we decide right from wrong**". Mutation testing then asks "**can these assertions really find an error**". If you choose a layer but do not design an oracle, you can still end up with tests that pass every time and prove nothing.

```mermaid
flowchart LR
  R["Scenario / risk"] --> L["Choose the lowest sufficient test layer"]
  L --> O{"Choose the oracle"}
  O --> EX["Example assertion"]
  O --> PF["Property / fuzz"]
  O --> DF["Differential / equivalence"]
  O --> CC["Closed contract"]
  EX --> M["Mutation testing: challenge how sensitive the suite is"]
  PF --> M
  DF --> M
  CC --> M
  A["ADR / architecture commitment"] --> F["Architecture fitness function"]
  F --> G["CI gate"]
  M --> G
```

| Technique | What it answers | When it fits | Valid evidence and common false greens |
|---|---|---|---|
| **Differential / equivalence testing** | Do two implementations or two paths keep the same contract? | Migrations, refactoring, porting between languages, gradual rollout on two paths, switching vendor or model | Both sides get the same input and dependency state, and you compare the business contract, not raw text that drifts easily. You must list known differences explicitly and cap the size of the list, so that exemptions cannot grow without limit |
| **Mutation testing** | Can the existing tests catch the error they claim to protect against? | High-risk pure logic, key gates, places where "the test was green but the assertion did nothing" has happened | The unmutated control passes. The mutant still parses, builds and completes the fixture. The assertion responsible for the claim fails for the right reason, and the other assertions do not fail with it. If the mutant crashes, or the whole suite turns red together, the attribution is not valid |
| **Property testing / fuzz** | Does a range of inputs always satisfy an invariant, and not just a few examples? | Parsers, serialization, state machines, combinations of boundaries, numeric and set logic | Write an independent invariant first, then generate inputs. You must be able to shrink a failing sample and replay it from a seed. Random input with no invariant and no reproducible sample is only noise |
| **Closed-contract oracle** | Is "only these are allowed" really enforced in full? | Permissions, security, allowlists, protocol fields, final states and output schemas | List the allowed set independently, and cover the shape, origin, number, meaning and, where needed, order of the values. Also keep valid inputs that look almost invalid (near-misses), so that a gate built to catch everything does not reject normal input |
| **Architecture fitness function** | Does the system drift away from its architecture commitments as it evolves? | Dependency direction, module boundaries, data access, breaking contract changes, performance or security budgets | Take the invariants in an ADR that a machine can check, and check them in CI. This protects structural commitments; it does not replace tests of user behavior, interface results and the runtime path |

These are **verification techniques that work across layers**. They are not five new test layers, and you should not turn the mutation score into one KPI for everything. Choose by risk. Differential testing gives you a stronger oracle for "did the implementation drift". Mutation testing checks whether the tests have teeth. Property tests and fuzzing cover more of the input space. Closed contracts fill in the boundary. Fitness functions protect the architecture commitments.

#### When a mutation walk is complete

1. **Start from the claims.** List the test names, descriptions, parameter IDs and subtest labels this change touches. For every behavior they claim, you must be able to name a specific mutation that makes it fail. If you only work backwards from the existing assertions, you miss the things that a name claims and the code never checks.
2. **Run the control first.** The unmutated version must pass. Then confirm that the mutant still parses, builds, completes the fixture and reaches the target path.
3. **Look at attribution, not only red and green.** The assertion responsible for the claim must fail for the expected reason, and the other assertions should still pass. If the expected value and the implementation are computed from the same source, both drift together: that is only a change detector, not an independent oracle.
4. **Check backwards for gaps, then restore.** Start from the rule, script or contract being protected: does every obligation point to a test that turns red when you delete it? Then undo the mutation, run green again, and confirm that the working tree is back to its state before the mutation.

If the thing you are testing is destructive or irreversible, one manual walk is not enough. Build the mutation probes into the test suite and run them on an isolated copy or in a temporary environment. A non-zero exit code from the probe is not enough either: you must still prove that the right assertion failed for the right reason, and you must stop the probe from calling itself recursively or hitting the wrong target.

> **Non-functional and specialized testing** (performance, security, accessibility and so on): `testing-strategy` also decides whether such tests go into a gate and what evidence they need. The owner of each domain decides how to run them.

## Scenario/risk matrix (write it before the tests)

For a change that is high-risk or visible in the product, write a small matrix before you write a pile of tests. Choose the rows by **risk**; do not test every permutation. Each row is one distinct risk scenario, marked with the cheapest layer that is enough to prove it.

| Scenario | Risk | Layer | Assertion (pass / fail) |
|---|---|---|---|
| Main success path | The feature does not work | Integration | The response contract and the stored data are correct |
| Invalid parameters | Bad data gets stored | unit | Rejected, nothing written |
| Unauthorized access | Data leak | Integration | No permission = rejected |
| Concurrent duplicate submission | Repeated side effect | Integration | Idempotent / deduplicated |
| Large data volume / failure halfway | Financial loss / truncation | E2E smoke | Can be retried; no truncated result is delivered |

> Keep the matrix small and accurate: it covers different **risks**, not every permutation. **Upstream**, it starts from the coverage matrix that comes out of requirement shaping (feature points + risk points × acceptance; see the [feature delivery handbook](feature-delivery-handbook.md)). The requirement says what to cover; this matrix decides at which layer to prove it and how. **Downstream**, it decides which test code to write.

## Automated e2e

`testing-strategy` owns the e2e strategy, and the client skills (browser / real device / mini-program) run the tests. Key points:

- **Test only the key flows**: the user and caller journeys that matter most, and what you need to release with confidence. Do not send every branch through a browser.
- **Assert visible results, do not just click controls**: for a frontend page that calls an API, you must verify loading / success / failure / disabled-retry, and catch console errors and failed network requests.
- **Cover one real success path and one real failure path**; the failure must be readable and must not crash.
- **What a smoke test looks like on each client**:
  - Web → open the real page in a browser with controlled data or a stable backend.
  - App → a device or simulator.
  - Mini-program → compile and preview in the developer tools or on a real device; verify route/scene parameters, states and host capabilities (share / pay / subscribe / scan / webview bridge).
- **A host smoke that depends on the runtime is blocking**: this applies when you touch platform requests or chunking, the final state of a stream, background and foreground recovery, host navigation, permission or capability dialogs, bridge callbacks, storage or session recovery, or host-rendered error states. If lower layers cannot prove the change, you must run the host smoke.
- **Try to fix the environment before you mark something unavailable**: start the emulator/browser/server, wait until it is ready, restart the client daemon, run the repository's setup script, rerun the discovery command. For devices, first check `adb devices -l` and that the device is ready. Only if it still does not work, record `pre-runtime-test-ready` (a handoff with an owner, not merge-ready) or `blocked`.
- **Test a combined flow at three levels before you accept it**: module-level (the changed module itself) + chain-level (upstream and downstream contracts, end-to-end recovery and rollback) + product-level (what users see does not get worse). Checking only the local metrics of one submodule is not enough.
- e2e tests also carry `tc()` and go into the same report.

## test-artifact-management: source → TC → code → report

The chain:

```mermaid
flowchart LR
  SRC["Requirement / Figma / code / API contract / bug"] --> TC["Structured TCs (Bitable, grouped views + activity log)"]
  TC --> HOOK["Test code attaches tc('TC-XX') (helpers for 4 stacks)"]
  HOOK --> RPT["CI automated test report (residual risk + diff against the last run + MR comment)"]
```

Helpers for 4 stacks: pytest marker / Go `tc.Mark` / Vitest `tcTest` / Dart `tcTest`.

- TCs live in the Bitable. Test code attaches `tc("TC-XX")` with a marker or wrapper, and the sidecar `test/results/tc-map.jsonl` keeps the mapping.
- Bug → regression TC: `defect-diagnosis` produces the RCA → `test-artifact-management` generates a P0 `[回归]` (regression) TC → the stack skill writes the test and links it.
- If a requirement changes or a feature is taken offline, mark the TC `废弃` (retired), not `跳过` (skipped), and follow the Feature Deprecation cascade in product-rd-workflow.

For how a team sets this up (helper markers, make targets, the Feishu report, CI and local differences, orphan detection), see the [automated testing manual](auto-test-manual.md) and the [automated testing scheme](auto-test-scheme.md).

## Worked example: adding tests to a new interface

1. `testing-strategy` chooses the layers: pure parameter validation → unit; storage + response contract → integration.
2. `test-artifact-management` generates TCs from the interface contract into the Bitable: normal, invalid parameters, concurrent duplicate submission.
3. Write the test code with `tc("TC-XX")` and see it RED first.
4. Implement the interface → the tests turn green.
5. The CI report is posted on the MR automatically, with a diff against the last run.

## Common pitfalls

- **Running the tests first and adding the cases afterwards**: if this has already happened, stop, add the cases and report honestly what you did. Do not claim TDD.
- **Deleting or skipping a failing test to get green**: fix the code or correct the invalid test; do not skip it.
- **Marking a TC as skipped instead of retired**: when a feature goes offline, you must follow the retirement cascade, or orphan tests are left to rot.

## Further reading

- [`testing-strategy` skill](../skills/testing-strategy/SKILL.md) · [`test-artifact-management` skill](../skills/test-artifact-management/SKILL.md)
- [Mutation testing and attribution](../skills/testing-strategy/references/run-killing-mutation-walk.md) · [property tests and determinism](../skills/testing-strategy/references/test-data-and-determinism.md) · [closed-contract oracles](../skills/testing-strategy/references/design-closed-contract-oracles.md) · [architecture fitness functions](../skills/testing-strategy/references/fitness-functions.md)
- [Automated testing scheme](auto-test-scheme.md) · [automated testing manual](auto-test-manual.md)
- [Finding and fixing bugs](defect-diagnosis-handbook.md)
