# Entry Rule Details

Full wording of rules that `SKILL.md` states briefly. Load this page when a rule there is too brief to decide a case. If the two ever differ, follow the stricter one and fix the other.

## Runtime-visible UI/UX

- For every runtime-visible UI/UX slice, load the canonical sequence in `../../product-ui-ux-design/references/delivery-contract.md` and `client-runtime-test-matrices.md` §UI/UX Delivery Contract before Phase 0 and after producer/client execution. Testing owns layer selection and sufficiency, binds and cites the complete design/test/producer/client record and candidate-binding sets, confirms every affected client wrote its canonical pre-edit `client_entry` and complete client-record member naming the producer version it exercised, fails closed on a missing/incomplete/mismatched/stale/changed-after-run/unexercised member, and never issues the holistic design verdict.
- Browser/E2E smoke must assert visible outcomes, not just click controls; UI tests and screenshots must prove design quality layers, not only DOM existence (`e2e-real-flow-testing.md`).

## Assertion Claims And Killing Mutations

- A passing test must assert the outcome. Clicking a button, calling an endpoint, or seeing status 200 is not enough. **Every property a test NAMES is a claim, and each named property owes a killing mutation: the concrete implementation change that would make this test fail.** This covers ANY name a reader or a runner sees: the function name, a docstring or comment, and equally an `it(...)`/`describe(...)` title, a Gherkin scenario name, a pytest parameter id, or a subtest/table-case label (`..._is_bijective`, `..._is_pinned`, "rejects out-of-range input").
  - Drive the walk from the **named properties in every changed test artifact, not from the changed assertions** — renaming a test or adding a docstring line introduces a new claim while touching no assertion at all. For each named property write the mutation: break what the property names → the test must go RED → restore and re-run. Mutate in a **disposable checkout or with the restore guarded** — never by hand-editing a dirty worktree.
  - **Use an actual guard rather than a resolution to be careful, and keep the guard out of version control.** `run-killing-mutation-walk.md` has the executable backup recipe, the reasons not to use git as a scratch buffer, and the limits on a mutation's side effects. Verify the tree is back to its pre-mutation state before trusting any later run, since a green result on a still-mutated tree certifies the wrong thing.
  - **When the artifact under test is DESTRUCTIVE or irreversible** (a script/recipe that deletes/overwrites/prunes worktrees, branches, files, records; bulk or `--force`-class mutation), a one-off walk is not enough to satisfy this rule: **encode the walk as a probe inside the suite**. A bare non-zero exit does not qualify; `run-killing-mutation-walk.md` covers how to attribute a failure to the right reason, how to make that attribution differential, and the probe's anchor/recursion guards.
  - **The walk proves only the pins that exist. Coverage runs in the reverse direction, artifact → pin: an unpinned obligation produces no signal in any walk and is silently deletable.** Every obligation sentence of the pinned artifact must name the pin that goes RED when the sentence is deleted; the enumeration method and structural probes live in `run-killing-mutation-walk.md`.
  - A property whose killing mutation you cannot name is not asserted. Add the assertion, or rename the test to what it checks.
  - Reading the test cannot catch two patterns. The first is a test that, under a behavioral name, asserts only that a constant equals its own literal (a change-detector per the rule in the next section). The second, the narrow case, is a reverse **expectation** computed from the same source as the forward one: both drift together and the assertion cannot disagree with itself. The round-trip nuance lives in `run-killing-mutation-walk.md`.
- Assert a security/safety **boundary positively when the contract is closed (only-X-is-allowed)**: prove the observed surface matches the allowed contract, not merely that known-bad values are absent; report which dimensions the oracle crossed and keep near-miss rows that pin precision, per `design-closed-contract-oracles.md`.
- When the same contract has two implementations or paths (migration, port, rewrite, dual-path rollout), prefer differential/equivalence tests over per-path golden snapshots; any exemption or known-difference list must carry an asserted size cap (`integration-contract-testing.md`).
- For nondeterministic output, assert structure, invariants, bounds, and required content rather than exact text.
- Never delete, skip, or weaken a failing test just to pass; route failures through `defect-diagnosis`. Removing a redundant/obsolete/duplicate test is valid maintenance; weakening or skipping a failing one is not.

## Reuse, Change-Detector Tests And Doubles

- Every test should pay for itself: prioritize by business risk, defect history, change frequency, and manual-verification cost.
- Do not write change-detector tests: assertions that snapshot data *expected to change* (vendor/catalog entries, config-version literals, enumeration counts, hardcoded registry lists) instead of behavior. They add no coverage and break CI on routine data updates (`test-code-authoring-patterns.md` §3 & §11).
- **Reuse before generating.** Before writing any test, grep existing test files for coverage of the same function, endpoint, class, or scenario; for fixes that correct behavior, find the assertions that pin the old behavior in every layer and rewrite them (`test-code-authoring-patterns.md` §10–§11).
- Use the right test double: stub to supply inputs, fake to emulate dependency behavior, and spy/mock to verify interaction only when the interaction is the contract. Use a double for the expensive/nondeterministic/unsafe/privileged/unavailable boundary, and keep the rest real on isolated test-owned resources (`test-code-authoring-patterns.md` §5; external-provider recovery paths: `ci-fixtures-and-flake-control.md`, Fault-Injection Layers).
- Use integration tests where mocks would hide contract, transaction, serialization, permission, data-shape, or runtime failures.

## External Contracts And Enforcement Gates

- When a CI step or review claim compares a checked-in copy of a vendored external contract/conformance artifact against a manifest, digest list, or pinned source, run `vendored-contract-drift-checklist.md` as the authoritative gate: enumerate scope → fill in the applicability ledger for each row → emit an explicit `pass`/`non-pass`/`inapplicable` verdict (never a bare scope label or a comprehensive green). Such an artifact is vendored API/schema/wire/envelope/validator/fixture content. Ambiguous upstream artifacts default to in-scope; lockfile/digest-pin checks that vendor no such content are out of scope.
- Any claim that the implementation AGREES WITH an external contract you do not own requires at least one **real sample produced by that side** to have been exercised. The claim may say pinned to, conforms to, compatible with, implements, supports, matches, or interoperates with a peer schema, published wire/file format, or vendor envelope; the trigger is the agreement claim, not one wording of it. Fixtures hand-built from the contract document prove only that the code matches your reading of it (`integration-contract-testing.md`).
- When an enforcement gate, tripwire, or guarantee is re-routed through a new indirection layer (A→B→C instead of A→C) AND that indirection can change which check runs, its execution mode, filtering/suppression, or failure mapping, re-pin the externally-observable contract, not the intermediary's internals. Prove that the gate still runs in the mode the caller actually uses (not a filtered/quick/subset mode that silently skips it) and that a violation still propagates to a non-zero/blocking outcome (`integration-contract-testing.md`).
- Loading, parsing, or config inspection does not verify a new, ported, or mirrored enforcement mechanism (pre-edit hook, permission guard, write-blocking plugin, validator). Those prove installation, not enforcement (`verify-enforcement-mechanisms.md`).
- Conditional skips (missing-optional-dependency guards such as module-level `importorskip`, platform/env markers) combined with per-job test selection can leave an entire test file executed in NO CI job while every pipeline stays green. The job that selects the file lacks the optional dependency, so the skip fires for the whole module; the job that has the dependency does not select the file (`ci-fixtures-and-flake-control.md`).

## Scenarios, Regression And Pipelines

- Treat scenario testing as a planning layer, not automatically as E2E: start from user/caller journey, risk, persona/role, data state, environment, and expected evidence, then place assertions at the unit/contract/integration/E2E/exploratory/release-smoke layer.
- Every critical scenario needs at least one automated assertion at the lowest layer that can prove the risk, plus real-flow smoke only when cross-boundary behavior matters. Built/installed deliverables need one smoke via the published entry path (`e2e-real-flow-testing.md`, Published Entry Path).
- Composite / multi-stage pipelines (a capability built from several modules, services, or model stages chained together) need acceptance at three layers, not just one: **module-level** (the changed stage's own correctness, errors, latency, fallback), **chain-level** (upstream/downstream input-output contracts, version pass-through, end-to-end recovery and rollback), and **product-level** (the user-visible outcome / acceptance baseline holds); see `scenario-testing.md`.
- Maintain a frozen regression set of real past failures (every fixed bug / incident / confirmed bad case becomes a case) and run it on **every release**, not ad hoc (`ci-fixtures-and-flake-control.md`).
- A test can pass while the real default/unset path is broken if it pins an input the production default leaves unset, or supplies a controlled value for a condition that normally takes its default. For helpers that retain mutable state, caches, or shared resources, add a repeat-call check whenever reuse can change observable behavior, failure mode, or resource lifetime (`test-code-authoring-patterns.md` §11).

## Evidence, Skips And Completion Labels

- Keep default tests fast, deterministic, and offline. Select local evidence by touched surface; a lane the repository requires locally runs once per candidate, at the moment its contract names, not again after each fix, rebase or flake. Leave the matrix to CI only if verified blocking jobs cover it; otherwise run the missing gate or mark the work incomplete. Report commands run; reuse a green result only on the same recorded tree (`ci-fixtures-and-flake-control.md`, Local Evidence Selection).
- Do not infer coverage from test file count or names. Classify tests by the command that runs them, marker/tag, required dependencies, CI placement, assertion strength, and whether failures block delivery. An uncovered line is first a delete candidate, then a test candidate (`test-code-authoring-patterns.md` §6).
- Classify test evidence quality before using it in a completion claim. Strong tests are deterministic and assertion-based. Medium tests assert behavior but depend on fixed DB/cache/network state. Weak tests only log/print, sleep, use random/live data, call live model services, or sit behind non-blocking CI. Weak tests can inform risk but cannot prove correctness. Evidence about an agent's own output must come from observing the world, not from its self-report (`e2e-real-flow-testing.md`, Verify The World).
- Benchmarks, smoke scripts, and manual click-throughs never replace assertion-based unit, contract, integration, or E2E tests. Neither do structure scripts, scaffold checks, grep checks, or compile-only gates when a change adds real UI interaction, routing, API clients, permission behavior, failure handling, or user-visible state. If that is the repository's only test layer, add a small deterministic test framework and focused tests in the same delivery slice instead of treating the scaffold check as enough.
- Test cases come before implementation and broad execution for behavior-changing work. Write a compact test-case register first: scenario, layer, assertion, data/dependency, command, expected current result (`fail`, `pass-existing`, `blocked`, `infra-error`, or `gap`), and owner. For bug fixes and user-visible or contract-visible behavior, at least one relevant case must be added or updated and run RED before implementation unless no harness can support it after normal remediation; then record the evidence gap and strongest alternate check. The same RED-first discipline applies to defect records: a reported defect (issue, QA finding) carries the repro command plus the actual failing output, and the change that fixes it references that failing test. A bug "fixed" from its description alone, without a RED reproduction, is unverified.
- For report-only QA, baseline comparison, or "testing only" branches with no product-code changes, failing tests can be the intended deliverable (`ci-fixtures-and-flake-control.md`).
- Generated starter tests are not regression evidence: replace scaffold placeholders in the same delivery slice with assertions for the actual app shell, route, state, or user-visible contract.
- Do not automatically treat verification warnings as follow-up work. For a contract-visible change, do not open or merge an MR, or describe it as ready, until the test matrix is written and executed, or each unavailable layer is explicitly marked unavailable with reason and residual risk (`ci-fixtures-and-flake-control.md`).
- A family of development standards for more than one stack is incomplete without a testing standard. The testing standard must define test deliverables, layer policy, harness expectations, CI gates, high-risk coverage, evidence format, and stack handoff rules; stack docs may specialize commands but must not redefine the layer policy.
- If a browser/device/E2E or host-smoke layer is classified as blocking, unavailable means the delivery is not complete. Use `pre-runtime-test-ready` only when code, lower-layer tests, and build checks are done and a named human/device owner must finish the runtime gate; it is a handoff-only label and does not mean merge-ready/release-ready. Otherwise use `blocked`. Do not describe such work as done, fixed, merge-ready, or release-ready.

## Acceptance Source And Scope

**For behavior-changing product delivery, always resolve the acceptance source first.** Record `acceptance-source lookup: found <artifact/section>` or `acceptance-source lookup: absent <locations checked>`. When found, preserve the complete point-ID set and source decisions; TCs may refine but not silently narrow it. When absent, functional completeness is blocked: route to `product-rd-workflow` to establish the acceptance inventory. `test-artifact-management` may only run after an authoritative inventory exists, because it can generate cases from existing code and would reproduce the blind spot for whatever that code omits. Code analysis remains supplemental.

A delivery is outside this step when it carries a functional-axis exemption claim classified at entry: documentation-only, pure refactor, or mechanical maintenance per `product-rd-workflow`. The reviewer confirms or rejects the claim at closeout. Cover such a delivery as existing-behavior/refactor coverage per the no-TC fallback in `structured-tc-input-translation.md`.

A current acceptance source or reviewable task artifact may already confirm scope. In particular, a UI/UX Design brief with a stable slice/surface, authoritative consumer inventory, affected owner(s), and criterion IDs is the confirmed bounded scope for its Phase 0/Phase 1 work; consume it instead of asking the user to restate global/file/function scope.

If neither the request nor a current authoritative artifact bounds the work, inspect the current task, repository contract, diff/target, and available acceptance sources first. Ask only when two or more plausible scopes remain and choosing among them would materially change the test plan. Then ask the smallest concrete question, in the user's language, for example:

> Please confirm the test scope:
> 1. Global: the whole repository / every file of the current feature
> 2. File: specific files (please give the paths)
> 3. Function / endpoint: a specific function or API endpoint (please give the name)

Do not infer scope from stale conversation or an unverified guess. A current, resolvable Design brief or accepted scope artifact is evidence, not inference. If the inspection leaves one material scope, proceed and record its source; if ambiguity remains, wait for the user's answer before layer assignment. After confirming scope, apply global/file/function narrowing per `structured-tc-input-translation.md`, then translate the TCs as that file says (if TCs available) and continue with **Workflow Step 1** of `SKILL.md`.

## Workflow Steps 2 To 6

2. Identify the behavior to prove.
   - User/caller outcome.
   - Contract, state, side effect, emitted event, rendered UI, permission behavior, or operational signal.
   - Risk if wrong.
   - Scenario dimensions when relevant: persona/role, entry path, data state, permission, dependency health, device/browser/platform, locale/timezone, network quality, and recovery path.
   - For API, protobuf-backed HTTP, RPC/base, and boundary-exposure contract changes, record the contract definition first and apply `integration-contract-testing.md` (missing or unverified owner/boundary evidence is an `open coverage gap`, not a pass).

3. Choose the lowest sufficient test layer.
   - Unit: pure logic, validation, mapping, config, retry decision, state transition, key builder, error translation.
   - Component/API/contract: handler, generated client/server contract, serialization, auth envelope, route mapping, public API compatibility.
   - Architecture/static: dependency direction, module boundary, generated code cleanliness, forbidden import, schema drift, or migration shape.
   - Integration: DB, Redis, MQ, filesystem/object storage, service client, transaction, migration, real parser/generator, dependency adapter.
   - E2E/real flow: critical user journey, cross-service workflow, browser-visible behavior, release smoke, or runtime integration that lower layers cannot prove.
   - Scenario matrix: select a small set of representative happy, negative, edge, recovery, permission, and regression scenarios; map each scenario to the cheapest layer that proves it, then add one real-flow check for the highest-risk cross-boundary journey.
   - **A property about what is NOT emitted can only be proven where the emission happens** (`integration-contract-testing.md`).
   - High-risk resilience matrix: for each triggered class, choose the lowest layer that can prove the invariant, then add one release drill or real-flow smoke for the most expensive failure (`scenario-testing.md`).

   Load `client-runtime-test-matrices.md` before assigning layers, and again before declaring any runtime/device/browser evidence unavailable, for:
   - client API-backed surfaces and mini-program/mobile/device runtime smoke;
   - runtime-client mechanisms (route guards, permission trees, request interceptors, generated clients, upload wrappers, long-task polling, safe-area/keyboard/orientation handling, foreground/background restore, native bridges, app-hosted H5);
   - terminal/CLI/TUI runtime tests;
   - streaming/async-finality changes (model streams, queued jobs, MQ consumers, scheduled prompt tasks, cron tasks, persisted tool-output artifacts, long-running exports, long-lived connections).

4. Define data and dependency strategy.
   - Use small fixtures named by scenario. For repeated/complex fixture construction, pick §4 (factory/builder) from the decision table in `test-code-authoring-patterns.md`.
   - Use fakes for domain behavior and integration tests for external contracts.
   - Keep real credentials, live services, long sleeps, and network-only dependencies out of default fast tests.
   - Tests that hit live DB, Redis, MQ, RPC, model service, object storage, or real external APIs must have an integration/e2e/drill marker or command. They are release evidence, not the default fast gate, and they must not replace lower-layer assertions.
   - Before a scripted live runtime turn, invoke the repository's input preflight; reject invalid prepared input before dispatch. If it is absent or unsupported by the send path, record `preflight: unavailable(<reason>)` and implement/connect a supported preflight before dispatch. Load `e2e-real-flow-testing.md` (Runtime input preflight).
   - Before tests or verification that write files or seed/mutate tracked files, load `test-data-and-determinism.md` (Test-owned files) for temporary evidence and cleanup boundaries.

5. Define assertions and evidence.
   - Assert final user/caller-visible result. Write the test code according to the decision table in `test-code-authoring-patterns.md` (§8: parameterize same-logic inputs instead of copy-pasting). The closeout checklist walk of that file is required before review.
   - Assert persisted state, emitted event, dependency call, trace/log id, or browser-visible state where relevant.
   - For E2E, capture console errors and failed network requests when tools support it, and collect screenshots/video/traces when useful, but do not rely on artifacts without assertions (`e2e-real-flow-testing.md`).

6. Place in CI intentionally.
   - Fast gate: format, compile/typecheck, lint/static checks, focused unit tests, a deterministic check that regenerating code changes nothing.
   - Integration gate: runs only when stable infra or containers exist.
   - Scenario gate: small acceptance/risk matrix mapped to unit, contract, integration, component, or E2E commands with clear owners for failures.
   - E2E/release gate: critical smoke and regression flows, isolated environment, explicit owners for failures.

## Routing Between Testing Skills

- Use `python-service-dev` for pytest, async, fixture, fake-client, ruff, mypy/pyright, packaging, or migration-test details.
- Node runner, mock/fixture, fake-timer, stream/cancellation assertion, child-process lifecycle, and packaged-artifact verification must use `nodejs-service-dev`.
- Use `llm-inference-integration` for LLM/agent/RAG evals, replay sets, prompt/model regression checks, shadow runs, and inference-specific observability.
- Use `app-cross-platform-dev` for Flutter unit/widget/integration, Android unit/Compose/instrumented, and iOS unit/UI tests, device smoke, and app release verification.
- Use `miniapp-product-dev` for WeChat/Alipay/Douyin/Baidu mini-program build, developer-tool preview, real-device smoke, host capability verification, review submission, and release checks.
- Use `web-react-dev` for React unit/component/API-client/browser/E2E tests, accessibility checks, and build/deploy smoke.
- Use `test-artifact-management` when the ask is about writing structured test cases from a requirements document or the code, or about the test report; use this skill for scenario selection and risk matrix before `test-artifact-management` writes the cases.
- For ambiguous "写测试用例" / "write test cases" requests, use this skill first when the user is asking to add, modify, run, or verify test code, E2E/browser/device tests, CI coverage, mocks, or regression evidence. Route to `test-artifact-management` only when the deliverable is a structured TC artifact, the test report, or source-to-TC generation workflow.
- For team testing standards, QA norms, CI/harness requirements, or a missing "测试规范" in a product/R&D standards family, use `rd-testing-standard-template.md` as the source-neutral template, then route stack-specific command mechanics to the relevant dev skill.
