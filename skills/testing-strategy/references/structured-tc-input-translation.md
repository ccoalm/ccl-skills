# Structured TC Input Translation

Use this reference when the input is a set of structured test cases from `test-artifact-management`, normally the case file `test/cases/all.md`. This is a **translation guide** from structured TC fields into test strategy, layer selection, implementation routing, TC metadata, and result handoff; after translation, run the standard `testing-strategy` workflow from Step 1.

The mapping is a guide, not a 1:1 rule: not every TC becomes one automated test, and one TC may need assertions at multiple layers.

## Source Resolution, Coverage Gap, And Scope Narrowing

- **The user names a file or a link** → read it, and use it directly.
- **`test/cases/all.md` exists** (or the file that `cases_file` in `test/.report-config.json` names) → read it, and leave out the cases with `retired` in `Status`. Do not ask the user first; reading it is the default.
- **No TC source found** → code analysis may define existing-behavior or refactor coverage. For product delivery, continue from the acceptance source, record the TC gap, and use code-derived scenarios only as supplemental risk coverage.
- **TC coverage vs. test code coverage — expected gap:** TCs cover functional and interaction scope (QA perspective: user journeys, acceptance criteria, error paths, permissions). Test code covers a broader surface: unit-level logic, internal invariants, boundary conditions, data validation, refactoring safety nets. These two scopes do not and need not align 1:1.
  - Test code without a TC ID is **normal and expected**. It runs as part of code quality coverage. Do not add TC IDs to tests that have no case: the report would list a link to an unknown case. When the underlying code is removed or deprecated, these tests should be reviewed and the user prompted to decide whether to delete them.
  - A TC entry without automated test code is also valid: manual test, deferred automation, or blocked environment.
  - The test report (`gen_report.py`) shows the result of each case from the tests that are linked to it (see `test-artifact-management/references/tc-marker-conventions.md`), and also lists every test, linked or not. Broader code coverage is a code quality concern tracked separately (e.g. coverage reports, CI pass/fail).
- When scope is confirmed:
  - **Global**: run the full scenario matrix from `testing-strategy` workflow; consult TC list for all active TCs.
  - **File**: narrow TC list to TCs whose `Module` or `Feature` maps to that file; run scenario matrix for that file's contracts and business rules.
  - **Function / endpoint**: narrow to TCs directly covering that function or endpoint; add negative-path and boundary cases if not already in the TC list.
- Keep these points from the entrypoint in view while translating:
  - Look at the status before implementation (full table in the next section). Treat `failed` as a regression candidate that needs RED before implementation or a named evidence gap. Treat `blocked` as blocked, and name the owner/gap. Exclude `skipped` / `retired` from the implementation queue without changing or deleting their rows.
  - Treat P0/P1/P2 as business risk signals, not direct layer or CI-gate assignments. Keep TC IDs in sidecar/helper metadata rather than test function names.
  - This skill chooses the layer/gate, stack skills implement the mechanics, and `test-artifact-management` owns changes to the cases.
- After pre-check and field mapping, run the standard workflow from Step 1 (discover repository test topology).

## Pre-check before translating

`Status` holds only what a person decided. The result of an automated case is in the test report (`test/results/report.html`), so look there too, if there is one.

| TC status, in the case file or in the report | What to do |
|---|---|
| empty, or `not tested` in the report | default implementation candidate; check that no test is linked to it yet, and proceed with translation |
| `passed` | decide whether to automate it as a regression test or leave as manual evidence; do not assume automation is required |
| `failed` | regression candidate; add or update at least one relevant test and run it RED before implementation, unless no harness can support it after normal remediation. In that case record the evidence gap and strongest alternate check |
| `blocked` | record as `blocked`; name the environment or product gap; do not auto-implement until unblocked. **In the report**, a skipped test counts as `blocked` if its reason has one of these words (`requires `/`needs ` with the space, `ci only`/`no driver`/`no device`/`service unavailable`/`credential`/`platform`/`linux`/`windows`/`darwin`/`fixture not ready`/`environment`). |
| `skipped` | excluded from implementation queue; keep it in the coverage register with skip reason and source decision; do not delete its row. **In the report**, every other skipped test counts as `skipped`. Write precise reasons, so that the report can tell the two apart. |
| `retired` | excluded from implementation queue. Grep the sidecar (`test/results/tc-map.jsonl`) and test source for this TC ID. For each linked test, check whether the underlying business code is still in use, using the per-stack import-graph commands documented in the relevant dev skill's "Deprecation cascade: is the business code still in use?" subsection (Python `grep import` / Go `go list` / Web `madge` / mini-program madge+app.json / Flutter+native `dart analyze` + grep). A single grep on the test file is the FIRST step only; the second step is verifying whether OTHER product code still depends on what the test imports. If business code is removed/feature is gone, delete the test in the same commit. If code is still active, keep the test, and remove the retired ID from its link. The same holds for a test that also covers other, active TC IDs. Tests without `tc(...)` calls are handled separately and are not part of this check |
| anything else | the case file is wrong, and `gen_report.py` stops at it. Correct it first; do not guess what was meant |

Additional pre-checks:

- TC priority (`Priority`: P0/P1/P2) is a business priority signal, not a final layer or CI gate assignment. P0 requires explicit proof of behavior or an explicit `blocked` / `gap` / `manual-only` decision with named owner, evidence artifact/location, and residual risk. It does not automatically mean an automated test. Use risk, cross-boundary behavior, defect history, and assertion cost to determine the actual layer and gate.
- Verify TC ID uniqueness and field completeness before writing any test code. `gen_report.py --next-id` stops at a duplicate ID or a broken row.
- **Orphan detection (split responsibility).** The test report covers ONLY tests that DO link to a TC ID: under "Links between tests and cases that do not work", it lists (a) tests whose case is retired, and (b) tests whose TC ID is not in the case file. For each match, check if the underlying business code is still in use, using the per-stack import-graph commands documented in the relevant dev skill. If code is removed, delete the test in the same commit; if code is still active, keep the test and correct its link. Tests WITHOUT any TC link (no `tc()` / `tc.Mark` / `@pytest.mark.tc` / `tcTest`) are not in this list. They are caught when the dev intentionally deletes business code and runs the per-stack "Deprecation cascade: is the business code still in use?" workflow on the affected modules. That workflow prompts the user to decide on each unlinked test.

## Field mapping

A guide, not 1:1:

| TC field | What it means for the test design |
|---|---|
| `Preconditions` | test setup — fixture data, dependency state, permission context, or environment dimension; may map to multiple setup steps across layers, not a single setup call |
| `Steps` | test body — what to render, call, interact with, or trigger |
| `Expected result` | assertion target — visible outcome, persisted state, emitted event, contract shape, or error |
| `Priority` | risk signal only; see pre-check above — do not map directly to a layer or gate |
| `Layer` | primary proof layer requested by the TC author. Treat it as the default target, then verify it still matches the cheapest sufficient proof. If the field and risk analysis disagree, record the discrepancy and route it back to `test-artifact-management` so that the TC definition is updated, instead of silently drifting. |
| `Type` | how the test is executed / which implementation surface owns it. Use it to route the scenario to the right stack skill and runtime harness (`ui-automation`, `api-automation`, `device-automation`, `contract-validation`, `llm-eval`, `manual-verification`). |
| `Module` | test file grouping or suite name (use stack-specific naming convention) |
| `ID` | passed to the per-stack `tc()` helper / `@pytest.mark.tc` / `tcTest` / `tc.Mark` at registration time, recorded in the sidecar `test/results/tc-map.jsonl` (NOT in the test function name — function names stay clean). See `test-artifact-management/references/tc-marker-conventions.md` |
| `Status` | see pre-check table above |

## Layer assignment rules

- One TC may need assertions at multiple layers (e.g. unit + contract + one E2E smoke for a P0 cross-boundary behavior); do not assume 1:1.
- Multiple TCs in the same module may merge into one scenario gate when they share setup and differ only in their data. When merging, the test register or coverage map must list all covered TC IDs, and the test must be linked to each of them; a TC ID in the test name or an inline comment is only auxiliary. Each linked TC gets the result of the merged test, so link a TC only if the test covers that TC's own expected result and assertion dimension.
- Do not assign layer by priority alone. A P2 TC that is cheap, stable, and regression-prone belongs in the fast gate; a P0 TC that requires a live service belongs in the integration or E2E gate.
- Apply the client API-backed surface split and scenario dimension rules from the Workflow section as usual.

## Execution-type routing rules

- `Layer=e2e` + `Type=ui-automation` + web/admin frontend → route implementation to `web-react-dev`; if an in-app browser/runtime check is needed, use the browser capability the environment provides.
- `Layer=e2e` + `Type=device-automation` + mini-program → route to `miniapp-product-dev`.
- `Layer=e2e` + `Type=device-automation` + app/mobile → route to `app-cross-platform-dev`.
- `Type=api-automation` + Go service → route to `go-microservice-dev`; `platform-service-connectivity` stays the contract/connectivity owner when wire behavior or shared transport policy matters.
- `Type=api-automation` + Python service → route to `python-service-dev`; `platform-service-connectivity` stays the contract/connectivity owner when wire behavior or shared transport policy matters.
- `Type=contract-validation` → keep the main layer at `contract`; route schema/proto/GraphQL contract execution to the owning backend/client stack skill after this skill chooses the exact gate.
- `Type=llm-eval` → route model/replay/eval harness implementation to `llm-inference-integration`; do not reroute visible product-surface assertions that still belong to web/app/miniapp/client skills.
- `Layer=manual` or `Type=manual-verification` → do not fake automation. Produce the strongest executable lower-layer evidence you can, then keep the user-visible/runtime proof as manual or `blocked` with owner and residual risk.

## Specialized TC routing

**AI/LLM-triggered preconditions** ("triggers a research-report search", "the model decides to call a tool") cannot be reliably reproduced via live model calls. Use recorded fixtures or controlled data for the product surface (UI states, fallback behavior, error paths, permission states). Route only these to `llm-inference-integration`: LLM/agent/RAG eval, replay, model/provider/inference stream protocol finality, and inference-specific observability. UI streaming display finality, reconnect visible state, and button recovery remain product surface tests handled here. Do not route the entire TC to `llm-inference-integration`.

**Non-functional TCs** (performance, security, accessibility, visual regression, migration): determine gate placement here using `non-functional-specialized-scenarios.md`, then route implementation detail to the relevant specialized skill.

## Handoff back to test-artifact-management

- Never write the result of an automated test into the case file: the test report shows it, and `Status` stays empty.
- Changes to a case (steps, expected result) and new regression cases that you find during implementation go through `test-artifact-management`, in the same pull request as the tests.
