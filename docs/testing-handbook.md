# Writing tests and test cases

> **When to come here**: how to test something, test plans, coverage, regressions, CI gates, writing test code, putting cases in Feishu. **Two skills share this ground**:
> - [`testing-strategy`](../skills/testing-strategy/SKILL.md): which layer a case belongs to, and how to verify it.
> - [`test-artifact-management`](../skills/test-artifact-management/SKILL.md): where cases come from, how to manage them, and how to report on them.

## Three kinds of "automation": do not mix them up

When a team says "automated testing", it can mean three different things, each with its own owner and documents:

| What people say | What it means | Owner | Documents |
|---|---|---|---|
| Automated test **cases** | The harness that generates cases from sources, stores them in a Bitable, attaches `tc()` and produces the CI report | `test-artifact-management` | [Automated testing scheme](auto-test-scheme.md) · [manual](auto-test-manual.md) |
| Automated testing (**by layer**) | Unit / contract / integration tests that run automatically and act as gates | `testing-strategy` + the stack's dev skill | This handbook + `testing-strategy` |
| Automated **e2e** | Key flows run end to end automatically on a browser, real device or mini-program | `testing-strategy` (strategy) + the client skill (execution) | [Automated e2e](#automated-e2e) below + [client development handbook](client-dev-handbook.md) |

The three are links in one chain: cases (what to write) → layers (where each belongs) → e2e (key flows verified end to end). The harness itself **does not care about layers**: any test with `tc()`, e2e included, goes into the same report.

## Who owns what (sort this out first)

| Your question | Owner |
|---|---|
| Does this test belong in unit, integration or E2E? What do I mock? How do I set the CI gate? What counts as verified? | `testing-strategy` |
| How do I generate cases from a requirement, code or a bug? How do they get into the Bitable? How do I attach `tc()`? How is the automated test report produced? | `test-artifact-management` |
| How do I write the commands and config for pytest/Jest/Espresso? | The dev skill of that stack |
| The test case Base does not exist, fields are missing, or the case records or report flow are not connected | `test-artifact-management` (`lark-base` for the table operations) |

`test-artifact-management` first uses `testing-strategy` to get the scenario/risk matrix; it does not go around it. The whole life of the test case Base (setup, fields, content, records) belongs to `test-artifact-management`. For a general Wiki or another business Base, use `lark-wiki` / `lark-base` directly.

## testing-strategy: choosing a layer and verifying

| Layer | What it tests | When it is required |
|---|---|---|
| unit | Pure logic, narrow changes | Almost always |
| Integration/contract | Across a boundary, interface contracts | When a boundary between services or modules changes |
| E2E / host smoke | The real runtime path, rendering | When you touch platform APIs / lifecycle / streaming / permissions / navigation / storage / rendered state |
| Manual/exploratory | What is hard to automate | As an addition; it does not replace automation |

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

Core discipline:

- **Reuse before you write**: first grep for tests that already cover the same function, interface or scenario. Extend one if you can; do not build a parallel copy.
- **Do not write change detectors**: a snapshot of data that is meant to change (a vendor catalog, a configuration version, a full list of enum values) is not a test. It is noise that has to be synced by hand on every change.
- **Test case first**: for a change in behavior, write the case and see it RED before you write the implementation.
- **A code change must be tested**: build, grep, typecheck, lint and review only support the evidence; they do not replace tests. Run at least one relevant layer, and run the new tests in the same round.
- **A mock does not prove runtime integration**: when UI connects to an API or shows generated content, you need evidence of the real rendered states, plus the contract and error handling.
- **Visible UI uses one shared delivery record**: following [`delivery-contract.md`](../skills/product-ui-ux-design/references/delivery-contract.md), Phase 0 first maps each criterion of the full brief, or of the light record for a low-risk copy-only change, to an assertion layer, a render layer, a case and an oracle. Each affected client or host layer writes the canonical `client_entry` before its first implementation edit and returns the complete client member after the real run. Each changed or claim-bearing producer writes its own record/binding member only once. Phase 1 references the complete set, adds the commands and artifacts the tests own, then gives the result per criterion, the combined sufficiency, the limits of coverage and the gaps. A missing `client_entry` or an incomplete client member blocks, and so does a binding that is inconsistent or stale, or a producer that the client did not really run. The testing owner does not give the design verdict for the design owner.
- **Report verification by layer**: mark a criterion that truly does not apply as `not-applicable` with a reason. Mark one that should be tested but lacks an environment, data or an owner as `blocked`, with the remediation and an owner. Do not collapse it into "the build passed".
- **A failed blocking layer means the work cannot be complete**: the contract allows these final combinations: `accepted + complete`, `rejected + design-rejected`, `pending + pre-runtime-test-ready|blocked`, `candidate + blocked`. Every other combination is invalid. `accepted + complete` also requires that the bound Phase 1 is `sufficient` with no required evidence gap; `insufficient` / `blocked` does not turn green because the design owner wrote accepted. Do not restate a missing blocking layer as "residual risk" or "ready".
- **planned and unavailable are not empty labels**: `planned` needs the exact command and must be resolved before the final verdict, before the MR is marked ready and before an ordinary MR. `unavailable-*` needs a real attempt, the failure you saw, the residual risk and what would unblock it. Only the user can accept a handoff gap, in the current thread, for this specific change, after seeing the risk; it still counts neither as a passed test nor as design acceptance.
- **Evidence comes in three grades**: strong = deterministic with assertions; medium = with assertions, but dependent on a fixed DB, cache or network state; weak = only logs, sleeps, random input, calls to a real model, or non-blocking CI. **Weak evidence can only point to a risk; it cannot prove that something is correct**.
- **Freeze the regression set and run it on every release**: every fixed bug, incident and confirmed bad case goes into a frozen set that **runs on every release** ("we tested it once" is not regression coverage). Layers keep it affordable: deterministic cases go into the blocking release gate; cases that need live infrastructure, a model or a real index go into the pre-release gate with a marker, an owner and a timeout. Do not push them into the fast gate, where they turn flaky.
- **Judge coverage by how tests run, not by how many files there are**: classify by the command that runs a test, its markers, its dependencies and its place in CI. Do not count test files or infer coverage from file names.
- **A skip is not a run**: a conditional skip (importorskip for a missing optional dependency, a platform marker) combined with splitting tests across jobs can end with no job really running a test while everything is green. That green means it did not run, not that it passed.
- **Use the repository's own test wrapper**: it often encodes the required env, code generation, fixtures, timeouts and alignment with CI. Building your own command around it means running something else.

### Eight test engineering patterns for every stack

These eight are test code methods inside `testing-strategy`, not eight kinds of relationship between skills:

| Pattern | What it does |
|---|---|
| AAA / Given-When-Then | Separates setup, behavior and assertion, so a failure points to its cause |
| Test naming conventions | The name states behavior, condition and result; every claim in the name owes a mutation that turns it red |
| Test smells | Spots tests that are fragile, obscure, duplicated, over-mocked or without a real assertion |
| Object Mother / Test Data Builder | Reuses default fixtures so that only the difference in the current scenario stands out |
| Behavior and state verification | Chooses by contract between observing the final state and observing the necessary interaction, so implementation details are not nailed down |
| Coverage: a floor, not a goal | Coverage is the lowest signal, not a substitute for correctness; first see whether the risks are really asserted |
| Test isolation | Isolates data, time, environment and side effects, so results repeat and tests can run in parallel |
| Parameterized / table-driven tests | Covers distinct inputs, boundaries and error classes with one behavior contract |

The reference also has two maintenance extensions, "porting tests across stacks" and "sweeping assertions when a behavior is corrected". They apply the methods above to porting and contract corrections and do not change these eight basic patterns.

### After the layer, choose the oracle and the strength of verification

Unit, integration and E2E answer "**at which layer do we observe the risk**". The oracle answers "**how do we decide right from wrong**". Mutation testing then asks "**can these assertions really find an error**". If you choose only the layer and design no oracle, you can still end up with tests that run stably and prove nothing.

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
| **Differential / equivalence testing** | Do two implementations or two paths keep the same contract? | Migrations, refactoring, porting between languages, gradual rollout on two paths, switching vendor or model | Both sides get the same input and dependency state, and you compare the business contract, not raw text that drifts easily. Known differences are listed explicitly and the size of the list is capped; exemptions must not grow without limit |
| **Mutation testing** | Can the existing tests catch the error they claim to protect against? | High-risk pure logic, key gates, places where "the test was green but the assertion did nothing" has happened | The unmutated control passes. The mutant still parses, builds and completes the fixture. The assertion that owns the claim fails for the right reason, and the assertions that do not own it do not fail with it. A mutant that crashes, or a whole suite that turns red together, is not valid attribution |
| **Property testing / fuzz** | Does a range of inputs always satisfy an invariant, and not just a few examples? | Parsers, serialization, state machines, combinations of boundaries, numeric and set logic | Write an independent invariant first, then generate inputs. Failing samples can shrink and can be replayed from a seed. Random input with no invariant and no reproducible sample is only noise |
| **Closed-contract oracle** | Is "only these are allowed" really enforced in full? | Permissions, security, allowlists, protocol fields, final states and output schemas | List the allowed set independently, and cover the shape, origin, number, meaning and, where needed, order of the values. Keep legal near-misses too, so that the gate does not chase recall and hurt normal input |
| **Architecture fitness function** | Do the architecture commitments drift as the system evolves? | Dependency direction, module boundaries, data access, breaking contract changes, performance or security budgets | Connect the invariants in an ADR that a machine can check to CI. This protects structural commitments; it does not replace tests of user behavior, interface results and the runtime path |

These are **verification techniques that work across layers**. They are not five new test layers, and the mutation score is not a KPI for everything. Choose by risk: differential testing strengthens the oracle for "did the implementation drift"; mutation testing checks whether the tests have teeth; property tests and fuzzing widen the input space; closed contracts complete the boundary; fitness functions hold the architecture commitments.

#### When a mutation walk is complete

1. **Start from the claims.** List the test names, descriptions, parameter IDs and subtest labels this change touches. For every behavior they claim, you must be able to name a specific mutation that makes it fail. If you work backwards from the existing assertions only, you miss what a name claims and the code never checks.
2. **Run the control first.** The unmutated version must pass. Then confirm that the mutant still parses, builds, completes the fixture and reaches the target path.
3. **Look at attribution, not only red and green.** The assertion that owns the claim must fail for the expected reason, and the assertions that do not own it should still pass. If the expected value and the implementation come from the same source, both drift together: that is only a change detector, not an independent oracle.
4. **Check backwards for gaps, then restore.** Start from the rule, script or contract being protected: does every obligation point to a test that turns red when you delete it? Then undo the mutation, run green again, and confirm that the working tree is back to its state before the mutation.

One manual walk cannot close the matter for destructive or irreversible objects. Build the mutation probes into the test suite and run them on an isolated copy or in a temporary environment. A non-zero exit code from the probe is not enough: you still have to prove that the right assertion failed for the right reason, and keep the probe from calling itself recursively or hitting the wrong target.

> **Non-functional and specialized testing** (performance, security, accessibility and so on): `testing-strategy` also decides whether it goes into a gate and what evidence it needs. The owner of each domain decides how to test it.

## Scenario/risk matrix (write it before the tests)

For a change that is high-risk or visible in the product, write a small matrix before you write a pile of tests. Cut it by **risk**; do not test every permutation. Each row is one distinct risk scenario, marked with the cheapest layer that can prove it.

| Scenario | Risk | Layer | Assertion (pass / fail) |
|---|---|---|---|
| Main success path | The feature does not work | Integration | The response contract and the stored data are correct |
| Invalid parameters | Bad data gets stored | unit | Rejected, nothing written |
| Unauthorized access | Data leak | Integration | No permission = rejected |
| Concurrent duplicate submission | Repeated side effect | Integration | Idempotent / deduplicated |
| Large data volume / failure halfway | Financial loss / truncation | E2E smoke | Can be retried; no truncated result is delivered |

> Keep the matrix small and accurate: it covers different **risks**, not every permutation. **Upstream**, it takes the coverage matrix from requirement shaping (feature points + risk points × acceptance; see the [feature delivery handbook](feature-delivery-handbook.md)): the requirement says what to cover, and this matrix decides at which layer to prove it and how. **Downstream**, it decides which test code to write.

## Automated e2e

`testing-strategy` owns the e2e strategy, and the client skills (browser / real device / mini-program) own the execution. Key points:

- **Test only the key flows**: key user and caller journeys, plus confidence to release. Do not send every branch through a browser.
- **Assert visible results, do not just click controls**: a frontend page on an API must verify loading / success / failure / disabled-retry, and catch console errors and failed network requests.
- **Cover one real success path and one real failure path**; the failure must be readable and must not crash.
- **What a smoke test looks like on each client**:
  - Web → open the real page in a browser with controlled data or a stable backend.
  - App → a device or simulator.
  - Mini-program → compile and preview in the developer tools or on a real device; verify route/scene parameters, states and host capabilities (share / pay / subscribe / scan / webview bridge).
- **A host smoke that depends on the runtime is blocking**: when you touch platform requests or chunking, the final state of a stream, background and foreground recovery, host navigation, permission or capability dialogs, bridge callbacks, storage or session recovery, or host-rendered error states, it must run if lower layers cannot prove it.
- **Try to remedy before you mark something unavailable**: start the emulator/browser/server, wait until it is ready, restart the client daemon, run the repository's setup script, rerun the discovery command. For devices, first confirm `adb devices -l` and that they are ready. Only if it still does not work, record `pre-runtime-test-ready` (a handoff with an owner, not merge-ready) or `blocked`.
- **Accept a combined flow at three levels**: module-level (the changed module itself) + chain-level (upstream and downstream contracts, end-to-end recovery and rollback) + product-level (what users see does not get worse). Local metrics of one submodule are not enough.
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
- Requirement changed or feature taken offline: mark the TC `废弃` (retired), not `跳过` (skipped), and follow the Feature Deprecation cascade in product-rd-workflow.

For how a team sets this up (helper markers, make targets, the Feishu report, CI and local differences, orphan detection), see the [automated testing manual](auto-test-manual.md) and the [automated testing scheme](auto-test-scheme.md).

## Worked example: adding tests to a new interface

1. `testing-strategy` chooses the layers: pure parameter validation → unit; storage + response contract → integration.
2. `test-artifact-management` generates TCs from the interface contract into the Bitable: normal, invalid parameters, concurrent duplicate submission.
3. Write the test code with `tc("TC-XX")` and see it RED first.
4. Implement the interface → the tests turn green.
5. The CI report is posted on the MR automatically, with a diff against the last run.

## Common pitfalls

- **Running the tests first and adding the cases afterwards**: if it has already happened, stop, add the cases and report it as it was. Do not claim TDD.
- **Deleting or skipping a failing test to get green**: fix the code or correct the invalid test; do not skip it.
- **Marking a TC as skipped instead of retired**: a feature that goes offline must go through the retirement cascade, or orphan tests rot.

## Further reading

- [`testing-strategy` skill](../skills/testing-strategy/SKILL.md) · [`test-artifact-management` skill](../skills/test-artifact-management/SKILL.md)
- [Mutation testing and attribution](../skills/testing-strategy/references/run-killing-mutation-walk.md) · [property tests and determinism](../skills/testing-strategy/references/test-data-and-determinism.md) · [closed-contract oracles](../skills/testing-strategy/references/design-closed-contract-oracles.md) · [architecture fitness functions](../skills/testing-strategy/references/fitness-functions.md)
- [Automated testing scheme](auto-test-scheme.md) · [automated testing manual](auto-test-manual.md)
- [Finding and fixing bugs](defect-diagnosis-handbook.md)
