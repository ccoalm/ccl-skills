# Structured TC Input Translation

Use this reference when the input is a set of structured test cases from `test-artifact-management` or a Feishu Bitable TC list. This is a **translation guide** from structured TC fields into test strategy, layer selection, implementation routing, TC metadata, and result handoff; after translation, run the standard `testing-strategy` workflow from Step 1.

The mapping is directional — not every TC becomes one automated test, and one TC may need assertions at multiple layers.

## Source Resolution, Coverage Gap, And Scope Narrowing

- **User provided TC URL or file path** → fetch and use it directly.
- **`.report-config.json` exists in the working directory** → auto-read `base_token` + `table_id`; fetch active TCs from Bitable via `lark-cli base +record-list`; filter out `废弃` records before passing to the implementation queue. Do not ask the user — auto-read is the default.
- **No TC source found** → code analysis may define existing-behavior or refactor coverage. For product delivery, continue from the acceptance source, record the TC gap, and use code-derived scenarios only as supplemental risk coverage.
- **TC coverage vs. test code coverage — expected gap:** TCs cover functional and interaction scope (QA perspective: user journeys, acceptance criteria, error paths, permissions). Test code covers a broader surface: unit-level logic, internal invariants, boundary conditions, data validation, refactoring safety nets. These two scopes do not and need not align 1:1.
  - Test code without a TC ID is **normal and expected**. It runs as part of code quality coverage and does not sync to Bitable. Do not force-add TC IDs to tests that have no corresponding Bitable entry — that creates phantom TC links. When the underlying code is removed or deprecated, these tests should be reviewed and the user prompted to decide whether to delete them.
  - A TC entry without automated test code is also valid: manual test, deferred automation, or blocked environment.
  - The automated report (`gen_report.py`) tracks TC-mapped results (tests that register TC IDs via the `tc(...)` helper — see `test-artifact-management/references/tc-marker-conventions.md`) plus a separate "未链接 TC 的测试" section (the heading the script writes) for tests without TC links. Broader code coverage is a code quality concern tracked separately (e.g. coverage reports, CI pass/fail).
- When scope is confirmed:
  - **Global**: run the full scenario matrix from `testing-strategy` workflow; consult TC list for all active TCs.
  - **File**: narrow TC list to TCs whose `模块` or `功能点` maps to that file; run scenario matrix for that file's contracts and business rules.
  - **Function / endpoint**: narrow to TCs directly covering that function or endpoint; add negative-path and boundary cases if not already in the TC list.
- Keep these entrypoint anchors in view while translating: normalize TC status before implementation (full status table in the next section); treat `失败` as a regression candidate requiring RED-before-implementation or a named evidence gap; treat `阻塞` as blocked with owner/gap; exclude `跳过` / `废弃` from the implementation queue without deleting or overwriting Bitable records; treat P0/P1/P2 as business risk signals, not direct layer or CI-gate assignments; keep TC IDs in sidecar/helper metadata rather than test function names; let this skill choose the layer/gate, stack skills implement mechanics, and `test-artifact-management` own TC content changes and Bitable sync. After pre-check and field mapping, run the standard workflow from Step 1 (discover repository test topology).

## Pre-check before translating

| TC status (`状态`) | What to do |
|---|---|
| `未测试` | default implementation candidate; proceed with translation |
| `通过` | decide whether to automate for regression fixation or leave as manual evidence; do not assume automation is required |
| `失败` | regression candidate; add or update at least one relevant test and run it RED before implementation, unless no harness can support it after normal remediation — in that case record the evidence gap and strongest alternate check |
| `阻塞` | record as `blocked`; name the environment or product gap; do not auto-implement until unblocked. **JUnit auto-mapping**: pytest `@skip(reason="…")` with environment keywords (`requires`/`needs`/`no driver`/`no device`/`service unavailable`/`credential`/`platform`/`linux`/`windows`/`darwin`/`fixture not ready`/`environment`) maps to `阻塞`. |
| `跳过` | excluded from implementation queue; keep it in the coverage register with skip reason and source decision; do not delete or overwrite the Bitable record. **JUnit auto-mapping**: any other `<skipped>` reason (manual exclusion, deferred, deprecated feature) maps to `跳过`. Use precise reason strings so the automation routes correctly. |
| `废弃` | excluded from implementation queue; grep the sidecar (`test/results/tc-map.jsonl`) and test source for this TC ID; for each linked test, check whether the underlying business code is still valid using the per-stack import-graph commands documented in the relevant dev skill's "Deprecation cascade: is the business code still in use?" subsection (Python `grep import` / Go `go list` / Web `madge` / mini-program madge+app.json / Flutter+native `dart analyze` + grep) — single grep on the test file is the FIRST step only; the second step is verifying whether OTHER product code still depends on what the test imports. If business code is removed/feature is gone, delete the test in the same commit; if code is still active, take no action by default. If a test's `tc(...)` call covers this TC ID plus other active TC IDs, remove the deprecated ID from the `tc(...)` argument list instead of deleting the whole test; tests without `tc(...)` calls are handled separately and are not part of this check |
| empty / unrecognized | blocks translation until status is normalized; do not infer as `未测试` |

Additional pre-checks:

- TC priority (`优先级`: P0/P1/P2) is a business priority signal, not a final layer or CI gate assignment. P0 requires explicit proof of behavior or an explicit `blocked` / `gap` / `manual-only` decision with named owner, evidence artifact/location, and residual risk — it does not automatically mean automated test. Use risk, cross-boundary behavior, defect history, and assertion cost to determine the actual layer and gate.
- Verify TC ID uniqueness and field completeness before writing any test code.
- **Orphan detection (split responsibility).** `python gen_report.py --detect-orphans` covers ONLY tests that DO link to a TC ID: it surfaces (a) tests whose TC ID is marked `废弃` in Bitable, and (b) tests whose TC ID does not exist in Bitable at all. For each match, check if the underlying business code is still valid using the per-stack import-graph commands documented in the relevant dev skill; if code is removed, delete the test in the same commit; if code is still active, take no action by default. Tests WITHOUT any TC link (no `tc()` / `tc.Mark` / `@pytest.mark.tc` / `tcTest`) are NOT detected by this command — they are caught when the dev intentionally deletes business code and runs the per-stack "Deprecation cascade: is the business code still in use?" workflow on the affected modules; that workflow prompts the user to decide on each unlinked test.

## Field mapping

Directional, not 1:1:

| TC field | What it means for the test design |
|---|---|
| `前置条件` (preconditions) | test setup — fixture data, dependency state, permission context, or environment dimension; may map to multiple setup steps across layers, not a single setup call |
| `操作步骤` (steps) | test body — what to render, call, interact with, or trigger |
| `预期结果` (expected result) | assertion target — visible outcome, persisted state, emitted event, contract shape, or error |
| `优先级` (priority) | risk signal only; see pre-check above — do not map directly to a layer or gate |
| `测试层级` (test layer) | primary proof layer requested by the TC author. Treat it as the default landing target, then verify it still matches the cheapest sufficient proof. If the field and risk analysis disagree, record the discrepancy and route it back to `test-artifact-management` for TC definition update instead of silently drifting. |
| `测试类型` (test type) | execution form / owning implementation surface. Use it to route the scenario to the right stack skill and runtime harness (`ui-automation`, `api-automation`, `device-automation`, `contract-validation`, `llm-eval`, `manual-verification`). |
| `模块` (module) | test file grouping or suite name (use stack-specific naming convention) |
| `用例ID` (case ID) | passed to the per-stack `tc()` helper / `@pytest.mark.tc` / `tcTest` / `tc.Mark` at registration time, recorded in the sidecar `test/results/tc-map.jsonl` (NOT in the test function name — function names stay clean). See `test-artifact-management/references/tc-marker-conventions.md` |
| `状态` (status) | see pre-check table above |

## Layer assignment rules

- One TC may need assertions at multiple layers (e.g. unit + contract + one E2E smoke for a P0 cross-boundary behavior); do not assume 1:1.
- Multiple TCs in the same module may merge into one scenario gate when they share setup and differ only in data dimension; when merging, the test register or coverage map must list all covered TC IDs (mandatory for Bitable fan-out); test name or inline comment is auxiliary only. Merged scenario results must be fanned out per TC ID: only update a TC's status when that TC's own expected result and assertion dimension are covered by the merged test.
- Do not assign layer by priority alone. A P2 TC that is cheap, stable, and regression-prone belongs in the fast gate; a P0 TC that requires a live service belongs in the integration or E2E gate.
- Apply the client API-backed surface split and scenario dimension rules from the Workflow section as usual.

## Execution-type routing rules

- `测试层级=e2e` + `测试类型=ui-automation` + web/admin frontend → route implementation to `web-react-dev`; if an in-app browser/runtime check is needed, use the browser capability the environment provides.
- `测试层级=e2e` + `测试类型=device-automation` + mini-program → route to `miniapp-product-dev`.
- `测试层级=e2e` + `测试类型=device-automation` + app/mobile → route to `app-cross-platform-dev`.
- `测试类型=api-automation` + Go service → route to `go-microservice-dev`; `platform-service-connectivity` stays the contract/connectivity owner when wire behavior or shared transport policy matters.
- `测试类型=api-automation` + Python service → route to `python-service-dev`; `platform-service-connectivity` stays the contract/connectivity owner when wire behavior or shared transport policy matters.
- `测试类型=contract-validation` → keep the main layer at `contract`; route schema/proto/GraphQL contract execution to the owning backend/client stack skill after this skill chooses the exact gate.
- `测试类型=llm-eval` → route model/replay/eval harness implementation to `llm-inference-integration`; do not reroute visible product-surface assertions that still belong to web/app/miniapp/client skills.
- `测试层级=manual` or `测试类型=manual-verification` → do not fake automation. Produce the strongest executable lower-layer evidence you can, then keep the user-visible/runtime proof as manual or `blocked` with owner and residual risk.

## Specialized TC routing

**AI/LLM-triggered preconditions** ("triggers a research-report search", "the model decides to call a tool") cannot be reliably reproduced via live model calls; use recorded fixtures or controlled data for the product surface (UI states, fallback behavior, error paths, permission states). Route only LLM/agent/RAG eval, replay, model/provider/inference stream protocol finality, and inference-specific observability to `llm-inference-integration`; UI streaming display finality, reconnect visible state, and button recovery remain product surface tests handled here. Do not route the entire TC to `llm-inference-integration`.

**Non-functional TCs** (performance, security, accessibility, visual regression, migration): determine gate placement here using `non-functional-specialized-scenarios.md`, then route implementation detail to the relevant specialized skill.

## Handoff back to test-artifact-management

When automated test results are available, update the TC's `状态` and append a `信息流转` (change log) entry in Bitable. Status-only result updates are Bitable-only (local md does not need to sync). TC content changes (steps, expected results) or new regression cases discovered during implementation must go through `test-artifact-management` update sync to keep Bitable and local md consistent.
