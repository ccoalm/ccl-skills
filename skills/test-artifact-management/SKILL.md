---
name: test-artifact-management
description: "Write and manage test-case documents. Triggers: TC, 写测试用例文档, 结构化测试用例, 根据需求或代码生成用例, 测试用例多维表格, 飞书 Bitable. Executable tests → testing-strategy."
---

# Test Artifact Management

This skill owns the workflow from **source** (requirements doc or code) to **structured test case design** to **Feishu Bitable delivery**. It routes test layer selection to `testing-strategy` and Bitable operations to `references/bitable-setup.md`.

Bitable ownership:
- This skill owns testcase design **and** testcase-table delivery: initialize or reuse the Base/table, add missing canonical fields, and create, import, update, sync, or deprecate testcase records.
- Use `lark-base` for concrete Base operations and `references/bitable-setup.md` as the canonical schema and safe write path. An existing `.feishu/project.yaml` may provide reusable identifiers, but it is optional and must not trigger creation of unrelated Wiki/Base infrastructure.

## Field names stay in Chinese

The testcase table lives in users' Feishu Bitables, and `gen_report.py` matches its field names and status values as exact strings. People and agents search for the marks `[回归]` and `[废弃]`. Keep all of them exactly as written here and never translate them in a table, md mirror or script; "Field Schema" below explains each one in English. What you write **into** a field follows the user's language. The examples here are in English because these pages are; that is not a rule for the content of a field.

## Skill Routing

- Ambiguous "写测试用例" / "write test cases" requests mean `testing-strategy` first when the user wants test code, E2E/browser/device tests, CI coverage, mocks, or verification evidence. Use this skill only when the deliverable is a structured TC artifact, Feishu/Bitable sync, or source-to-TC generation workflow.
- Use `testing-strategy` to decide which test layers (unit / integration / E2E / scenario) are needed *after* the use cases are written.
- Test-code implementation, once test cases are approved, must go to the owning stack skill: `go-microservice-dev` / `python-service-dev` / `nodejs-service-dev` / `web-react-dev` / `miniapp-product-dev` / `app-cross-platform-dev`; TypeScript type tests and type-check gates must also load `typescript-dev`.
- Use `product-rd-workflow` when the test case work is part of a broader feature delivery plan.
- Use `llm-inference-integration` when test cases cover LLM / agent / RAG / inference behavior.
- Use `skill-extraction-workflow` to feed lessons from test case generation or Feishu Bitable setup back into this skill after each delivery cycle.

## Scope: one config per deployable unit

A **deployable unit** is anything that ships with its own release cadence and
owner: a web frontend, a mini-program, an app, an admin (运营后台) frontend,
one backend service. TC management is scoped per unit — **not per repo**.

| Wrong | Right |
|---|---|
| Monorepo → one `.report-config.json` at root, one giant Bitable | One `<unit>/test/.report-config.json` per unit, one Bitable per unit |
| TC IDs globally unique across all units | TC IDs unique **within one Bitable**; reuse `TC-SY-001` across `web` and `app` is fine because the tables are different |
| One report doc covering everything | One report doc per unit, linked from a project-level README if cross-unit overview is needed |
| A merged report across units | Not provided — each unit reports independently |

In a monorepo each unit runs itself. It has its own Bitable, config, helper and report, so splitting a unit leaves no coupling to undo, and merging units takes only a one-time data migration. For the layout, the per-unit checklist, the root Makefile that delegates, CI path filters and how units evolve, see the Monorepo section of `references/makefile-template.md`.

## Source Types

Five sources may exist alone or in combination. Use the **fusion rules** below
when more than one is present.

**Industry workflows for deriving TCs from each source** (Specification by Example / Example Mapping for A; Variant matrix / Prototype links for B; Mutation testing / Property-based for C; Schemathesis / Pact / Dredd / Prism for D): see `references/source-to-case-workflows.md`. It covers 10 derivation workflows (published methods, tools and the Figma mapping), each with when to use it, when not to, how to apply it in this scheme, and an example.

### Source A: Feishu Requirements Doc

```bash
lark-cli docs +fetch --doc "<feishu_url>"
```

Read the output, extract: feature list, acceptance criteria, edge cases,
roles/permissions, error states, data constraints, and UI/interaction states.

**Strength**: captures business intent, stakeholder decisions, and out-of-scope
boundaries that code alone can't reveal.

### Source B: Figma design

Use the Figma MCP integration (`mcp__claude_ai_Figma__*` tools). Inspect:
frame/component hierarchy, state families (empty / loading / success / failure / disabled / recovery / error),
interaction paths and transitions, design tokens (color/spacing/typography
roles), psychology cues (disabled reasons, confirmation consequences, retry
safety, return context), and responsive/density variants.

Map to TC fields:

| Figma observable | → TC field |
|---|---|
| Top-level frame or page | 模块 |
| Child frame / component | 功能点 |
| One state (empty / loading / error / disabled) | One TC of its own, with the state in 前置条件 |
| Interaction path (A→B→C) | 操作步骤, one numbered step each |
| State change + copy + token | 预期结果, with the details that can be observed |
| Copy for disabled, confirmation or recovery states | 预期结果 must contain the psychology cue in its original wording |

**Strength**: captures the visible contract — what users actually see and
recover from — which neither requirement doc nor code reliably encode.

### Source C: Repository Code

Read the relevant files (service handlers, router, models, business logic).
Extract: API contracts, data models, business rules, error paths, permission
checks, and state transitions. For large codebases, focus on: entry points,
domain logic, and recently changed files.

**Strength**: ground truth for current behavior; the contract that already ships.

### Source D: API Contract (OpenAPI / proto / gRPC IDL)

For backend services / cross-service integrations, the contract file is often
the most authoritative source — it's what consumers code against. Read the
`.openapi.yaml` / `*.proto` / `*.graphql` file and extract:

| Contract artifact | → TC mapping |
|---|---|
| Each `paths` / RPC method | One 模块 + one or more 功能点 (success, validation, auth, rate limit) |
| Each request schema field with `required: true` | A negative-path TC: missing → 400 / VALIDATION_ERROR |
| Each enum field | One "enum boundary TC" with a value table in the steps; do NOT explode 1 TC per value (a 50-value enum becomes 50 noisy TCs). EXCEPT: known/unknown default value, deprecated values, security-sensitive values (admin/root, sandbox/prod) — each gets its own dedicated TC because their business behavior differs |
| Each response status code (200/4xx/5xx) | A separate 预期结果 (success path + each error envelope) |
| Each `security:` scope / auth method | A permission TC matrix (authenticated / unauthenticated / wrong scope) |
| Rate-limit / quota annotations (`x-rate-limit`, custom extensions) | A `阻塞`-prone TC: rate-limit exceeded → 429 |
| `deprecated: true` paths | A 废弃 TC (functionality permanently retired) |
| Backwards-compatibility constraints (additive only?) | Contract-test layer (testing-strategy will route this to integration/contract tier) |

For versioned paths, discriminators (`oneOf` / `anyOf`), vendor extensions (`x-*`), gRPC streaming, and GraphQL subscriptions or nullability, use the mapping rules in `references/source-to-case-workflows.md` D.5.

**Strength**: machine-readable, version-controlled, language-agnostic. The
only source that doesn't lie about field types or required-ness. Combine with
Source C (code) to spot drift: if proto says `required` but server reads as
optional, that's a TC for missing-field behavior + a follow-up with the owning team.

### Source E: Bug Report (regression TC)

When a bug is filed and reproduced (route through `defect-diagnosis` first
for root cause), generate a P0 `[回归]` TC to lock in the fix:

| Bug-report field | → TC mapping |
|---|---|
| Title / summary | 功能点 prefixed with `[回归]` |
| Affected component / surface | 模块 |
| Reproduction steps | 操作步骤 (verbatim, no editorialising) |
| Expected vs actual | 预期结果 = "expected" wording; the "actual" is the bug, captured in 信息流转 |
| Environment / version | 前置条件 (note: include the exact version where the bug was first reproduced) |
| Severity → P0 always | 优先级 = P0 (regression of any severity must not silently re-ship) |
| Linked commit / MR that fixed it | 信息流转: `[<author> <date>] fixed in <MR url>` |

A race or heisenbug that does not reproduce reliably does not fit the standard "steps + expected result" form. Use an invariant assertion instead of a single expected output, plus stress parameters and a flake budget (the acceptable rerun rate). For the field table and how to write the stress or property test, see `references/source-to-case-workflows.md` E.1; `testing-strategy` decides the layer.

**Strength**: the only source guaranteed to surface a real user-visible
failure. Every shipped bug fix should leave a regression TC behind, otherwise
the same bug ships again next quarter. `defect-diagnosis` owns the root-cause
narrative; `test-artifact-management` owns the durable test that catches it next time.

### Multi-source fusion

| Source pair | Conflict resolution |
|---|---|
| Doc says X, code does Y | Code wins for **current behavior**; doc wins for **intended behavior**. Write the TC against code; open a follow-up task for product to confirm whether the gap is a bug or stale doc. Do **not** silently align doc to code. |
| Figma says X, code does Y | Figma wins for **visible state / interaction**; code wins for **data/contract**. The TC's 预期结果 follows Figma; backend contract assertions follow code. If the visible state has no corresponding state in code (e.g. Figma shows a recovery button that the code never renders), open a follow-up task. |
| Doc says X, Figma says Y | Figma wins for **user-visible behavior**; doc wins for **business rules and constraints**. Most "doc vs Figma" diffs are: doc lists features without states; Figma adds the state families. Keep both — they're complementary. |
| All three present | Use code for the contract, Figma for the visible surface, doc for the priority/scope/business rule. Conflicts: log them; do not paper over. |
| Only one source available | Note the missing dimensions explicitly in the TC register so the user knows what wasn't verified (e.g. "no Figma → state families derived from code; visual review pending"). |
| API contract vs code | Contract wins as the published behavior; code wins as the current behavior. Drift = a follow-up task (is the server bug or the contract stale?). The TC tests against the contract; in-flight implementation work tracks closing the gap. |
| Bug report vs any other source | Bug report wins for the regression TC content (steps + expected) — it captures the field-witnessed failure. Other sources fold into 信息流转 for context. |

A TC is **not complete** until the most-authoritative source for each field has
been consulted: 优先级 from doc, 模块/功能点 from doc or Figma or contract,
前置条件 + 操作步骤 from Figma (when UI) or code/contract (when API) or bug
report (when regression), 预期结果 from Figma + code + contract combined.

## Test Case Design

Before writing test cases, consult `testing-strategy` for the scenario matrix. For each scenario, capture:

| ID | 模块 | 功能点 | 优先级 | 测试层级 | 测试类型 | 前置条件 | 操作步骤 | 预期结果 |
|---|---|---|---|---|---|---|---|---|

**Canonical semantics for the two new fields:**
- `测试层级` answers **where the main proof lives**: `unit` / `contract` / `integration` / `e2e` / `manual`
- `测试类型` answers **how the scenario is exercised**: `ui-automation` / `api-automation` / `device-automation` / `contract-validation` / `llm-eval` / `manual-verification`
- Do not collapse the two axes into one enum. `e2e` is a layer; `ui-automation` is an execution form. A web admin flow may legitimately be `e2e + ui-automation`; an OpenAPI drift case may be `contract + contract-validation`.
- v1 rule: one TC carries **one primary `测试层级` + one primary `测试类型`**. If the same business scenario must track separate statuses at multiple layers, split it into multiple TCs or add a separate execution record system — do not overload one row with multi-status semantics.
- The two fields are definition fields, so they belong to both the local md mirror and Feishu Bitable and participate in md ↔ Bitable drift checks.

**Mandatory coverage per module** (use scenario matrix from `testing-strategy`):
- Primary success path (P0)
- Key error / negative path (P0–P1)
- Edge / boundary case (P1–P2)
- Permission / role path when access control exists (P0–P1)
- Data edge (empty, partial, large list) when UI or data surface exists (P1–P2)

**Priority mapping** (same P0/P1/P2 blocking tiers as the canonical severity rubric in `../skill-extraction-workflow/references/review-finding-standards.md`; here the tier is picked by scenario centrality, not by a defect's consequence):
- P0: blocking, must pass before release
- P1: important, should pass before release
- P2: nice-to-have, can follow up post-release

## Feishu Bitable Delivery

See `references/bitable-setup.md` for exact lark-cli commands, auth scopes, and field schema.

### Field Schema (canonical)

| Field | Type | Notes |
|---|---|---|
| 用例ID | text | Case ID: TC-{module_abbr}-{seq:03d}, e.g. TC-SY-001 |
| 模块 | select | Module: one of the module names from source |
| 功能点 | text | Feature: the specific feature being tested |
| 优先级 | select | Priority: P0 / P1 / P2 |
| 测试层级 | select | Test layer, where the main proof lives: unit / contract / integration / e2e / manual |
| 测试类型 | select | Test type, how the scenario is exercised: ui-automation / api-automation / device-automation / contract-validation / llm-eval / manual-verification |
| 前置条件 | text | Preconditions: setup state before test starts |
| 操作步骤 | text | Steps: numbered steps |
| 预期结果 | text | Expected result: observable outcome |
| 状态 | select | Status: 未测试 (not tested) / 通过 (passed) / 失败 (failed) / 阻塞 (blocked) / 跳过 (skipped) / 废弃 (deprecated: the feature is permanently offline; left out of the statistics) |
| 跟进人 | user | Assignee: person currently responsible |
| 信息流转 | text | Activity log, a rolling log of the last N entries (100 by default; `TC_INFO_KEEP=0` means unlimited): `[name date] text` |

**How to assign the two fields:**
- Visible browser/admin-web user journey with rendered assertions → `测试层级=e2e`, `测试类型=ui-automation`
- Mobile/miniapp real-device or host-runtime proof → `测试层级=e2e`, `测试类型=device-automation`
- Backend or service endpoint proved by API suites → `测试层级=contract` or `integration`, `测试类型=api-automation`
- OpenAPI / proto / GraphQL compatibility and published-contract drift checks → `测试层级=contract`, `测试类型=contract-validation`
- Model / prompt / replay / eval harness behavior → `测试层级=integration` or `e2e` (pick the main proof layer), `测试类型=llm-eval`
- Human-only or currently non-automatable acceptance evidence → `测试层级=manual`, `测试类型=manual-verification`

### 信息流转 Convention

This field is a multi-person rolling log (only the most-recent N entries are
retained; N=100 by default, configurable via `TC_INFO_KEEP` env). Each entry format:

```
[Alex 2026-05-25] case created, waiting for development
[Sam 2026-05-28] development handed over, testing can start
[Alex 2026-05-29] passed, closing
```

When creating records, initialize 信息流转 with: `[creator date] case created`

## TC ID Linking (test code ↔ Bitable)

Tests link to Bitable records via a tiny per-stack helper. Each registration
appends one JSONL line to `test/results/tc-map.jsonl`; `gen_report.py` finds the
test of each link in the JUnit XML by its file and name. It lists links without
a test in the report, and with `TC_SIDECAR_STRICT=1` they fail the run. **Function names stay clean** —
TC linking is metadata, not coupling.

**Recording happens at REGISTRATION time** (not runtime) so skipped tests,
fixture failures, and conditional skips still register their TC IDs. A common
mistake in Go: `tc.Mark` must be the first line of the test function, before any
`t.Skip`.

Helper files for the four stacks live in `references/tc_helpers/`; copy the
relevant one into the project. See `references/tc-marker-conventions.md` for
install, marker and wrapper usage, multi-TC tests, CI integration, and
overriding `TC_SIDECAR`. It also covers tools without a helper: a Playwright test
must name its case in an annotation, not with `tc.ts`.

For TC IDs computed at runtime (rare — property-based tests, ID derived from
input), an in-body `tc(...)` form exists. It records only when the body runs,
so it doesn't cover skipped tests — prefer the marker / wrapper forms above
for anything that may skip.

**Tests with no TC linkage run normally.** They are silently excluded from
Bitable sync — by design, for unit/boundary/internal tests that have no
corresponding TC entry. The report surfaces their count under "未链接 TC 的测试" (tests not linked to a TC).

## CI Exit Gate

`gen_report.py` exits non-zero when tests or suites failed (so CI can gate):

- Default (`--fail-on=any`): non-zero if ANY suite command returned non-zero,
  its JUnit XML is missing or damaged, or any test ended up `失败`/`阻塞`,
  linked to a TC or not
- `--fail-on=tc-failures`: non-zero only on failed or blocked tests, linked or not
- `--fail-on=suite-only`: non-zero only on suite command failure, or missing or damaged XML
- `--fail-on=never`: always exit 0 (use only for testing the report itself)
- With `TC_SIDECAR_STRICT=1`, every policy except `never` also exits non-zero if a TC link finds no
  test. If a suite with `matrix_gate: false` has no results, links whose test has no result do not count

Without this, a red `make test` plus a successful Feishu publish would exit 0
and CI would go green. Every Makefile / CI template in `references/ci_templates/`
relies on this gate.

## Workflow Steps

### Entry Decision: Greenfield vs Iteration

Before any TC generation, check whether the project already has a Bitable
with TCs. **A requirement doc is almost never the entire feature set** —
in real iterations, the doc describes deltas (added / changed / retired) and assumes
the existing system is known. Skipping this check causes duplicate TCs,
missed updates, and orphaned 废弃 records.

```bash
# If Bitable is configured for this project:
python gen_report.py --config test/.report-config.json --inventory > /tmp/tc-inventory.md
```

Branch on the result:

| Inventory state | Workflow | Why |
|---|---|---|
| Bitable empty / not configured | **Create (first generation)** — full extraction below | No existing TCs to reconcile against |
| Bitable has TCs, new doc looks like a delta (mentions "迭代 / 新增 / 优化 / 调整 / 下线") | **Iteration (incremental update)** — see below | Most cases — extract delta, classify per existing TC |
| Bitable has TCs, new doc looks like a rewrite (full spec, no mention of prior) | **Iteration with reconciliation** — classify every doc-derived TC against inventory | Doc author may have re-described stable features; inventory tells you what already exists |

### Iteration (incremental update) — most common case

When existing TCs exist, **do not** generate from doc as if greenfield.
Classify each doc-mentioned feature against the inventory:

| Doc says about feature | Inventory has matching TC? | Action |
|---|---|---|
| 新增 / brand-new | no | **NEW TC** — create with next available ID (`--next-id`) |
| 调整 / 优化 / 变更 / changed | yes | **UPDATE** existing TC (steps/预期 fields); 信息流转 records the doc reference |
| 下线 / 废弃 / removed | yes | **DEPRECATE** existing TC → 废弃 + 信息流转 reason; trigger the test-code cascade |
| (Re-described, no change marker) | yes | **NO-OP** — verify field-level consistency via `--diff-md`; do nothing if aligned |
| (Re-described, no change marker) | no | **NEW TC or doc gap** — confirm with product owner whether truly new or doc-only description |

Workflow:

1. **Pull inventory** — `--inventory` to get current TC list grouped by 模块
2. **Read the doc** — `lark-cli docs +fetch --doc "<url>"` (or Figma / code if applicable)
3. **Extract doc-derived features** — list them as `(模块, 功能点, change_type)` tuples
4. **Classify each** against the inventory table above
5. **For NEW**: write TC rows in md, get next ID, batch-create in Bitable
6. **For UPDATE**: use the Update workflow's `+record-upsert` flow; 信息流转 append
7. **For DEPRECATE**: status → 废弃 + 信息流转 + test-code cascade (see `product-rd-workflow`)
8. **For NO-OP**: skip; verify via `--diff-md` later
9. **Sync local md** — modify md row by row matching the actions taken
10. **Verify**: `--diff-md` should report 0 added / 0 removed / 0 changed after the iteration

### Create (first generation) — greenfield only

Use this **only when Bitable is empty for the project**. Otherwise see Iteration above.

1. **Identify source** — pick the most authoritative for this task:
   - **A: Feishu requirements doc** (`<feishu_url>`) — for product intent, scope, priority
   - **B: Figma design** — for visible state families, interaction paths, UI/UX TCs
   - **C: Repository code** — for current behavior ground truth, business rules, error paths
   - **D: API contract** — `.openapi.yaml` / `*.proto` / `*.graphql` for service surfaces
   - **E: Bug report** — for regression TC; route to `defect-diagnosis` first for RCA, then back here for the durable TC
   - Most real projects have 2-3 sources; apply Multi-source fusion table when sources disagree
2. **Fetch/read source**:
   - A: `lark-cli docs +fetch --doc "<url>"`
   - B: Figma MCP tools
   - C: Read tool on repo paths
   - D: Read tool on contract file (or fetch from artifact registry)
   - E: bug tracker URL or pasted issue text
3. **Extract modules and features** — list them explicitly before writing cases. For D, this is endpoints/RPCs/types; for E, this is the failure scope
4. **Consult testing-strategy** — use scenario matrix to ensure risk coverage
5. **Write the test matrix artifact** — generate `test/cases/test-matrix.md` and check it in. Columns: `模块 | unit | contract | integration | e2e | manual | blocked`. Each cell lists the TC IDs that will be covered at that layer; `blocked` cells must include reason + owner. This matrix stays layer-centric; `测试类型` remains on the TC row and in the report, not as extra matrix columns by default. This is a planning artifact that survives across iterations and shows reviewers the coverage shape at a glance — it answers "for module X, are we relying on unit tests only? does it have any integration test?". Update on every iteration. Example:

   ```markdown
   | 模块 | unit | contract | integration | e2e | manual | blocked |
   |---|---|---|---|---|---|---|
   | Login | TC-SY-001 | — | TC-SY-002 (Redis session) | TC-SY-003 (real browser) | — | — |
   | Payment | TC-PY-001, TC-PY-002, TC-PY-003 | TC-PY-004 (OpenAPI) | TC-PY-005 (DB tx) | — | TC-PY-006 (OCR on a real device) | TC-PY-007 (waiting for sandbox cert · @alice) |
   ```

   **Validation**: the report-only check (`make report-validate-matrix` / `gen_report.py --validate-matrix`) only compares which TC IDs are present on each side, in both directions, and always exits 0. **Never use it as a merge gate.** For a blocking check use `make report-validate-matrix-gate`: `--run-tests` runs the fast-gate suites itself, backs up each `results_file` to `.pre-gate-bak-*`, and fails on drift; in fail mode it checks matrix drift first and then applies the standard result gate. For the fields and their meaning, see `references/report-config-schema.md`. List every ID in the matrix columns one by one; range shorthand is forbidden.

   **Layer enforcement is opt-in**: it becomes required blocking evidence only once a fast-gate suite sets `layer`. From then on, a TC ID in the cell of an automated layer that no fast-gate suite declares fails the blocking gate, until such a suite covers it or you move it to `manual`/`blocked` (those two are owner rows, not layer declarations). Until then, the report only lists such layers as unverified. One case blocks either way: a TC ID in the cell of a layer that only a `matrix_gate: false` suite declares. Use `matrix_gate: false` for live, device or slow suites that you deliberately keep out of the fast gate. `parse_matrix_tcs` neither rejects nor checks extension columns beyond the six canonical ones (mutation/fuzz/property/chaos); see the allowed-layers part of `references/report-config-schema.md`.

   **Picking which classical method to apply per cell** (EP / BVA / Decision Table / State Transition / Pairwise / Exploratory+SBTM / Soap Opera / CRUD / Visual Regression / Error Guessing / Checklist-Based / Syntax-Grammar): see `references/classical-test-design-techniques.md`. It covers 11 classical or common techniques, each with when to use it, when not to, how to apply it in this scheme, and an example.

6. **Write test case rows** — write TC rows in markdown table first, review with user if needed; save the md file as the local markdown mirror under `test/cases/all.md`
7. **Prepare Bitable** — follow `references/bitable-setup.md` to create app/table/fields
8. **Import records** — batch create via lark-cli or Python script; Bitable is the authoritative tracking source, local md is the human-readable mirror of the definition fields; both must stay in sync going forward
9. **Rename default view + create grouped view** — rename "Grid View" → 全部用例 (all cases), create 按模块分组 (by module) + group by 模块 field (substitute for mind map); see `references/bitable-setup.md` Step 6
10. **Share Bitable** — set org-wide sharing in Feishu UI (no API available via lark-cli)
11. **Optional: hand off to test implementation** — use `testing-strategy` (TC list input mode) + stack skill to write tests from the delivered TC list; tests link to TC IDs via the `tc(...)` helper (see TC ID Linking above); `test-artifact-management` does not implement test code
12. **Optional: set up test report** — follow the steps below:
    1. **Directory structure** — create `test/` in the project root if not present; put `.report-config.json` and `cases/` (TC markdown mirror) under `test/`; JUnit XML and `tc-map.jsonl` go to `test/results/` (add to `.gitignore`).
    2. **Vendor the report script** — copy this skill's `references/gen_report.py` into the project as `test/scripts/gen_report.py` and commit it. All later commands (local, Makefile `GEN_REPORT` default, CI templates) call this vendored copy, so CI never depends on a skill being installed on the runner. When the skill's copy gains features you need, re-copy it.
    3. **Init config**:
       - Bitable mode: `python test/scripts/gen_report.py --config test/.report-config.json --init --bitable-url "<url>"`
       - No-Bitable mode (skip TC management; report only): `python test/scripts/gen_report.py --config test/.report-config.json --init` (leaves `base_token`/`table_id` empty)
       - See `references/report-config-schema.md`.
    4. **Install TC helper** — copy `references/tc_helpers/tc.{py,go,ts,dart}` for the project's stack; follow `references/tc-marker-conventions.md`.
    5. **Makefile check** — inspect the project root and apply the smallest change. The table under "When to Apply" in `references/makefile-template.md` says what each state of the Makefile needs — never rewrite an existing Makefile, only append or surgically edit single lines.
    6. First `make report` (Bitable mode) creates the Feishu doc and writes its URL into `test/.report-config.json`; subsequent runs replace the doc in place. In no-Bitable mode, the report prints to stdout unless `report_doc_url` is set.

### Test Report

After automated tests run, generate the report:

```bash
python test/scripts/gen_report.py \
  --config test/.report-config.json
```

(`test/scripts/gen_report.py` is the project-vendored copy from setup step 2 above; equivalently `make report`.) Author, source, and version are auto-detected from git; only override with `--author`, `--source`, `--version` when needed.

**Modes (auto-detected from config):**
- **Bitable mode** (`base_token` + `table_id` set): syncs JUnit results to Bitable, generates a full TC-centric report (overview, by module, by test layer, by test type, P0 details, tests not linked to a TC, release advice), publishes to Feishu doc.
- **Minimal mode** (Bitable fields empty): no Bitable, generates a slim JUnit-summary report (overview, by suite, optionally by test type, failure details) to stdout, or to Feishu doc if `report_doc_url` is set.

**Common:**
- First run (Bitable mode): creates a new Feishu doc and writes its URL into the config file
- Subsequent runs: replaces the entire doc content in place (`replace_all`)
- CI: `test/.report-config.json` is committed (resource IDs only); inject only auth secrets (`LARK_BOT_APP_ID`, `LARK_BOT_APP_SECRET`) via CI environment; templates for GitHub Actions, GitLab CI, and Jenkins live in `references/ci_templates/` (each includes last-run snapshot caching + PR/MR comments via `--pr-summary`)
- `--dry-run`: prints the Markdown without writing to Feishu (useful for previewing locally)

See `references/gen_report.py` and `references/report-config-schema.md` ("Report Structure") for full details. The report itself is written in Chinese; that page lists its section titles.

### Update (requirement change or iteration)

Classify the update before acting:

| Type of change | What to do |
|---|---|
| Requirement detail changed (different steps or expected result) | Update 操作步骤 / 预期结果 of the record and append the change to 信息流转; make the same change in the local md row with that 用例ID |
| New feature | Create a record. Continue the 用例ID sequence and never reuse an old ID; append a row at the end of the matching module in the local md |
| Feature retired | Set 状态 to 废弃 and append the reason to 信息流转; do not delete the record. Keep the row in the local md and mark its 功能点 `[废弃]`. Tell the developers to delete the test code for that TC ID in the same commit (see the cascade rule below) |
| Test result updated (passed / failed / blocked) | Update only 状态 and 跟进人, and append the conclusion to 信息流转. The local md needs no sync, because 状态 and 跟进人 are not definition fields in md |
| Case added for a regression bug | Create a record with priority P0 and `[回归]` in 功能点; append a row at the end of the matching module in the local md |

**Retired feature → test-code cascade**: after you deprecate a TC, run the cascade **in the same commit**. Grep the sidecar and the markers for linked tests, and use the import-graph command of the stack's dev skill to decide whether the business code is still in use (deleted → delete the test; only some of the TCs deprecated → remove just their IDs; no linked TC → outside this flow). For the steps, see `references/update-lifecycle.md`.

**Recovering a mistaken mark**: `--unfreeze "<ids>" --unfreeze-reason "<reason>"`. The reason is **required**, and the command is **never run together with `--run-tests`**; if you want "no unfreezing while tests are red", run `make test` alone first. For details, see `references/update-lifecycle.md`.

**Three principles for updates**: 用例ID is the only stable key, for matching and for numbering; the local md mirrors only the definition fields (never 状态, 跟进人 or 信息流转); after several people have edited, always run the drift check `--diff-md`. For the commands and the update workflow, see `references/update-lifecycle.md`.

## Quality Checks Before Delivery

- Every module from source has at least one P0 test case
- Every identified error path has a negative test case
- 用例ID values are unique and follow naming convention
- 操作步骤 uses numbered steps (1. 2. 3.)
- 预期结果 describes observable outcome, not implementation detail
- 状态 defaults to 未测试 for all new records

**Deeper review and prioritization method** (7-element TC review checklist; Three Amigos / Power of Three lightweight review; Risk = Probability × Impact scoring; PRISMA / TMAP-inspired product-risk shortcut; the rules that raise a P0 / P1 / P2 priority): see `references/tc-review-and-prioritization.md`. It covers who reviews, what they check and how to set P0 / P1 / P2 by a method, with examples.
