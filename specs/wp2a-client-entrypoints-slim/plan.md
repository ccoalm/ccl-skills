# WP-2a Plan: Client & Web Entrypoint Zero-Loss Consolidation (`app-cross-platform-dev`, `miniapp-product-dev`, `web-react-dev`)

## Extraction Charter

- **Slug**: `wp2a-client-entrypoints-slim`
- **Branch / Worktree**: `feat/wp2a-client-entrypoints-slim` in `.work/worktrees/wp2a-client-entrypoints-slim` (base `origin/main` `719610031763eb4ff1d442a723eb874f75d477eb`)
- **Primary Target Skills**:
  - `app-cross-platform-dev` (`skills/app-cross-platform-dev/SKILL.md` + existing `skills/app-cross-platform-dev/references/*.md`)
  - `miniapp-product-dev` (`skills/miniapp-product-dev/SKILL.md` + existing `skills/miniapp-product-dev/references/*.md`)
  - `web-react-dev` (`skills/web-react-dev/SKILL.md` + existing `skills/web-react-dev/references/*.md`)
- **Trigger & Goal**:
  1. Retire two of the five repository-wide `> 5,000`-word `SKILL.md` debt items (`entrypoint_word_budget_over_limit_count_head`: `5 -> 3`, `delta=-2`) and clear Antigravity's `24,000B` skill activation cap across all three client/frontend entrypoints while keeping every `--paths` review packet strictly `< 200,000B` (`MAX_PACKET_BYTES = 200_000` in `skills/code-review/scripts/review_gate.py`):
     - `skills/app-cross-platform-dev/SKILL.md`: `47,981B` / `6,463` gate words -> **`23,931B`** (`delta=-24,050B`) / **`3,125`** gate words (`delta=-3,338w`), `118L`.
     - `skills/miniapp-product-dev/SKILL.md`: `47,688B` / `6,294` gate words -> **`23,804B`** (`delta=-23,884B`) / **`3,000`** gate words (`delta=-3,294w`), `142L`.
     - `skills/web-react-dev/SKILL.md`: `28,291B` / `3,675` gate words -> **`14,852B`** (`delta=-13,439B`) / **`1,813`** gate words (`delta=-1,862w`), `96L`.
  2. Preserve `100%` of normative obligations at `carrier_count == 1` (`governing-chain-diff.py` across each skill's `SKILL.md` + `references/*.md` domain: `183/183` + `162/162` + `108/108` = `453/453` rows), keep `0` new `references/*.md` files and `reference_line_over_limit_count_head=0` (`<= 500` physical lines per reference; max touched reference is `246L`), preserve `100%` byte-identical YAML frontmatter (`name` + `description`), synchronize `20` relocated historical carrier bindings in `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` and `specs/065-uiux-evidence-delivery/obligation-preservation.md`, and preserve every external locator/script/cross-skill anchor surfaced by the 3-source preservation walk.
- **Non-Goals**:
  - Do not modify any `SKILL.md` YAML frontmatter `name` or `description`, `eval/routing-tasks.jsonl`, or `agents/openai.yaml` overlays.
  - Do not create new `references/*.md` files or multi-hop `references -> references` chains.
  - Do not touch `platform-release-engineering`, `tighten-doc` (`WP-2b`), `skill-extraction-workflow/SKILL.md` (`WP-3`), or npm pack pruning (`WP-4`).
- **Acceptance Criteria**:
  1. `check-size-budget.sh .` exits `0` with `entrypoint_size_blocking_ok`, `entrypoint_word_budget_blocking_ok`, `reference_line_budget_blocking_ok`, `entrypoint_word_budget_over_limit_count_head=3` (`delta=-2`), and `reference_line_over_limit_count_head=0`; `app-cross-platform-dev/SKILL.md` (`23,931B`, `3,125w`) and `miniapp-product-dev/SKILL.md` (`23,804B`, `3,000w`) each measure `< 24,000B` and `<= 4,800` gate words, and `web-react-dev/SKILL.md` (`14,852B`, `1,813w`) measures `< 15,000B`.
  2. Every derived row emitted by `governing-chain-diff.py` against `origin/main` (`71961003`) for `app-cross-platform-dev/SKILL.md` (`183`), `miniapp-product-dev/SKILL.md` (`162`), and `web-react-dev/SKILL.md` (`108`) is accounted for at `carrier_count == 1` in `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-app.md`, `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-miniapp.md`, and `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-web.md`, with `0` dropped or duplicated obligations across `references/*.md` and all relocated cross-skill relative paths normalized from `../` to `../../` and verified on disk.
  3. `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` and `specs/065-uiux-evidence-delivery/obligation-preservation.md` re-render cleanly and pass `test_obligation_ledger_repo_audit.sh` (`audit_ok domain=60 rows=1240 unresolved=0`).
  4. All 3-source pinned anchors and repository gates pass (`register-firing-path-resolution.rb`, `test_uiux_delivery_contract.sh`, `test_routing_pointer_integrity.sh`, `check-ccl-skills.sh .`, `make test-repo-gates`, `make test-regressions-fast`, `test_check_ccl_regressions.sh --heavy-only`, and `ccl-skills-npm` test/pack suites).
  5. Every `--paths` review packet (`p1`..`p4b`) stays strictly `<= 200,000` bytes (`review_gate.py` `MAX_PACKET_BYTES`) and their union covers `100%` of changed files.
- **Stop Conditions**:
  - Stop and fix before commit if any `references/*.md` exceeds `500` physical lines, if any `governing-chain-diff.py` obligation row has `carrier_count != 1`, if any review packet exceeds `200,000B`, or if any UI/UX delivery-contract, obligation-ledger, or firing-path anchor breaks.

## Root-Cause Analysis & Consolidation Design

- **Mechanism**:
  - `app-cross-platform-dev/SKILL.md` (`47,981B`, `6,463` words) embedded `39.2 KB` in `## Core Workflow` (variant-specific bullets for hybrid WebView startup/auth/profile shells, camera/microphone/AI media pipelines, mobile insight/report shells, precision pan/zoom workspaces, `tcTest`/import-graph deprecation commands, and `adb` screencap recipes), while `references/{mobile-platform-boundaries,flutter-dev,android-dev,ios-dev,mobile-quality-release}.md` were all `< 95` lines.
  - `miniapp-product-dev/SKILL.md` (`47,688B`, `6,294` words) duplicated maturity-upgrade notes already structured in `references/source-evidence-map.md`, embedded a `5.6 KB` multi-skill lifecycle stage table plus HTTP wire-envelope sub-procedures, per-framework config inventories, WebView bridge grant details (including one sentence already verbatim in `references/platform-capabilities.md:71`), and `6.8 KB` of Step 5 TC/deprecation/human-assisted-host/release-checklist procedures, while all `8` `references/*.md` files sat below `95` lines.
  - `web-react-dev/SKILL.md` (`28,291B`, `3,675` words) exceeded both the `< 15,000B` backend-aligned entrypoint budget and Antigravity's `24,000B` skill activation cap because Taro adapter merge-record details, backend HTTP wire-envelope sub-bullets, lockfile component-library version checks, complex-workbench/shortcut/embedded-shell rules, and Step 6 TC/`madge` deprecation/redesign-evidence rules sat inline in `SKILL.md` despite dedicated `< 225`-line `references/*.md` carriers.
- **Single-Carrier Fix & `< 200KB` Ledger-Fanout Control**:
  - Keep YAML frontmatter (`name` + `description`), universal workflow skeletons, core `Non-Negotiable Rules`, `## Sibling Boundary With web-react-dev` in `miniapp-product-dev/SKILL.md`, all pinned `delivery-contract.md` `client_entry`/return-member/missing-verdict anchors, high-fanout `065`-bound accessibility/codegen/redesign-evidence bullets in `app-cross-platform-dev/SKILL.md` (keeping `obligation-mapping.jsonl`'s U3 diff at `170,408B < 200,000B` while holding `app-cross-platform-dev/SKILL.md` at `23,931B < 24,000B`), and explicit 1-hop load triggers in `SKILL.md`.
  - Relocate domain/variant-specific procedural bullets verbatim into their single canonical existing `references/*.md` carrier (`c=1`), deduplicating the `1` pre-existing exact overlap in `miniapp-product-dev` (`Treat the embedded page as adversarial input even when it is "your own" H5.` -> `subsumed` onto `references/platform-capabilities.md`) and normalizing relocated cross-skill relative paths from `../` to `../../`.

## Pre-Draft 3-Source Preservation Walk

1. **Source `(a)` — `source-register.md` `firing-path:` locators** (`4` existing anchors walked, `4/4` preserved verbatim in `SKILL.md` + `3` new consolidation pointer anchors added in `WP-2a` ledger row):
   - `source-register.md:377`: `file:skills/web-react-dev/SKILL.md#For every visible UI change, load`
   - `source-register.md:378`: `file:skills/app-cross-platform-dev/SKILL.md#For every visible UI change, load`
   - `source-register.md:379`: `file:skills/miniapp-product-dev/SKILL.md#For every visible UI change, load`
   - `source-register.md:601`: `file:skills/miniapp-product-dev/SKILL.md#description`
2. **Source `(b)` — Validator & regression script pins** (`walked` across `skills/*/scripts/*`, `scripts/*`, `hooks/*`):
   - `test_routing_pointer_integrity.sh`: `miniapp-product-dev/SKILL.md` frontmatter `"重构这个小程序页面/组件(局部)"` (`L187`); `app-cross-platform-dev/agents/openai.yaml` `"React Native"` (`L239`).
   - `test_uiux_delivery_contract.sh`:
     - All three `SKILL.md` entrypoints retain `../product-ui-ux-design/references/delivery-contract.md`, `"valid low-risk copy-only record + lightweight Phase 0"`, the exact single-line `Before the first implementation edit, add the canonical client_entry defined there:` bullet, and the exact single-line `Return the complete canonical client-record member defined in ../product-ui-ux-design/references/delivery-contract.md for testing Phase 1 and the design verdict.` bullet; unhyphenated `'pre-runtime-test ready'` remains absent across all checked files.
     - `skills/app-cross-platform-dev/SKILL.md` (`$APP_OWNER`) retains the exact single-line `A missing or absent design verdict remains` bullet (`remains pending`, `blocks the canonical contract`, `complete, MR-ready, merge-ready`, `a mobile screenshot proves only that the app rendered and is never design acceptance`, `the design owner applies delivery-contract.md's rejected-candidate path and requires fresh runtime evidence for the revised candidate`).
   - `test_obligation_ledger_repo_audit.sh`: `20` relocated historical carrier paths/chains in `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` updated and re-rendered to `specs/065-uiux-evidence-delivery/obligation-preservation.md` (`audit_ok domain=60 rows=1240 unresolved=0`).
3. **Source `(c)` — Cross-package couplings & `#fragment` pointers**:
   - `miniapp-product-dev/SKILL.md` retains `## Sibling Boundary With web-react-dev` and the `Shared runtime adapters consumed by mini-program targets` row carrying `gate: miniapp-product-dev SKILL.md Sibling Boundary → shared runtime adapters row`.
   - All incoming cross-skill and intra-package headings in `app-cross-platform-dev/references/*`, `miniapp-product-dev/references/*`, and `web-react-dev/references/*` remain intact.

## Consolidation & Carrier Map (Verified Post-Edit)

| Skill Package | Relocated / Retained Surface | Canonical Carrier | Post-Edit Metric |
| --- | --- | --- | --- |
| `app-cross-platform-dev` | Frontmatter, `## Routing`, Core Workflow Steps 1–4/6, core Step 5/7 (`codegen`, `accessibility`, `UI/UX redesign evidence`, `delivery-contract.md` anchors), `Non-Negotiable Rules`, `## Reference Loading` (`8` refs) | **Keep in `SKILL.md`** | `23,931B` (`118L`, `3,125w`) |
| `app-cross-platform-dev` | Finite-value boundary detail, hybrid/WebView startup/auth/profile shells, keyboard/orientation/WebView forms, microphone/speech & camera/AI media capture pipelines, mobile report/resource shells, precision workspaces, interrupted restore, landscape tables, high-consequence account flows, DPR safe-area rule | `references/mobile-platform-boundaries.md` | `135L` (`<= 500L`) |
| `app-cross-platform-dev` | `flutter create` scaffold hygiene & completion guard | `references/flutter-dev.md` | `85L` (`<= 500L`) |
| `app-cross-platform-dev` | `xcrun simctl` / `ibtool` iOS simulator registration & duplicate-runtime cleanup | `references/ios-dev.md` | `76L` (`<= 500L`) |
| `app-cross-platform-dev` | Conformance split (`fitness-functions.md` §4.1.3), API observability, upload config coordinator, native app update flows, `tcTest` TC traceability & 4-step 废弃级联, smoke-harness reuse, Android `adb` 3-command capture, emulator serial readiness check, CI structural-vs-functional proof | `references/mobile-quality-release.md` | `102L` (`<= 500L`) |
| `miniapp-product-dev` | Frontmatter, `## Framework Scope`, `## Runtime Compatibility`, core `## Routing`, `## Sibling Boundary With web-react-dev` (full table), Core Workflow skeleton + `delivery-contract.md` & runtime smoke anchors, `Non-Negotiable Rules`, `## Reference Loading` (`8` refs + token links) | **Keep in `SKILL.md`** | `23,804B` (`142L`, `3,000w`) |
| `miniapp-product-dev` | `## Maturity Baseline` prose + `skill-extraction-workflow` maturity upgrade-path criteria | `references/source-evidence-map.md` | `90L` (`<= 500L`) |
| `miniapp-product-dev` | Multi-stack brand alignment routing detail (`../../product-ui-ux-design/references/...`) | `references/cross-stack-alignment.md` | `98L` (`<= 500L`) |
| `miniapp-product-dev` | Backend HTTP wire-behavior/envelope sub-bullets (`../../platform-service-connectivity/references/...`), scene/auth/finite-value/finality contract details, `Taro.eventCenter` store boundary, per-page async controller epoch rules | `references/contracts-and-state.md` | `82L` (`<= 500L`) |
| `miniapp-product-dev` | Per-framework config file inventories, `react-dom`/browser-API H5 isolation detail, subpackage/preload & static route-API (`switchTab` vs `navigateTo`) rules, WebView bridge grant contract (`1` duplicate sentence `subsumed` onto pre-existing bullet), `setData` payload/frequency discipline | `references/platform-capabilities.md` | `103L` (`<= 500L`) |
| `miniapp-product-dev` | `## Lifecycle and Neighboring Skills` table + conformance split (`fitness-functions.md` §4.1.3), `createTcSuite` TC traceability & 5-step 废弃级联, systemic target diffing, UI/UX redesign `N/A` rules, observation-channel conflict, human-assisted host tests, appid/dev-tool runtime surface, cold-entry `device-state gap`, sandbox/happy-path & release kill-switch/policy URL rules | `references/qa-release.md` | `111L` (`<= 500L`) |
| `web-react-dev` | Frontmatter, core `## Routing`, Core Workflow Steps 1–3/5 + core Step 4/6 & `delivery-contract.md` anchors, `Non-Negotiable Rules`, `## Reference Loading` (`6` refs + `two-source-extraction-pattern.md`) | **Keep in `SKILL.md`** | `14,852B` (`96L`, `1,813w`) |
| `web-react-dev` | Taro co-owned runtime adapter merge-record mechanics, form/navigation/table/long-task surface contracts, finite-value boundary & test-literal migration rules, workspace lockfile component-library version authority + codemod/migration closure | `references/react-architecture.md` | `210L` (`<= 500L`) |
| `web-react-dev` | Workbench shell geometry, complex workspace state-owner declaration, mature workspace shell contracts, responsiveness thresholds, variant-catalog boundary | `references/complex-workspace-patterns.md` | `56L` (`<= 500L`) |
| `web-react-dev` | Embedded/hosted/app-container web shell code-level ownership + detailed embedded-H5 topic enumeration | `references/embedded-h5-in-host.md` | `92L` (`<= 500L`) |
| `web-react-dev` | Token provenance in theme/CSS, configurable shortcuts/command-palette registry & IME/modal isolation, chart/canvas/PDF/cross-tab lifecycle cleanup, UI/UX redesign stress-viewport & `N/A` evidence rules | `references/web-ui-quality.md` | `99L` (`<= 500L`) |
| `web-react-dev` | Backend HTTP wire-behavior/envelope sub-bullets (`../../platform-service-connectivity/references/...`), conformance split (`fitness-functions.md` §4.1.3), API observability, debug classification, test-code authoring + `createTcSuite` TC traceability & 4-step `madge` 废弃级联 | `references/web-quality-release.md` | `246L` (`<= 500L`) |

## `< 200,000B` Partitioned Review Packet Plan (`dual-track-review-gate.md`)

Per `skills/skill-extraction-workflow/references/dual-track-review-gate.md` (`Partitioned packet coverage`), each `--paths` packet stays strictly `<= 200,000B` (`freeze_packet` candidate + quoted `AGENTS.md`), and the union of `p1..p4b` covers `25/25` (`100%`) of candidate paths:

| Packet | `--paths` Scope | Candidate Bytes | Frozen Packet Bytes (`<= 200,000B`) |
| --- | --- | ---: | ---: |
| `p1-app` | `skills/app-cross-platform-dev` `skills/skill-extraction-workflow/references/source-register.md` `specs/wp2a-client-entrypoints-slim/plan.md` `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-app.md` `specs/wp2a-client-entrypoints-slim/evidence/validation.md` | `147,125B` | `155,960B` |
| `p2-miniapp` | `skills/miniapp-product-dev` `skills/skill-extraction-workflow/references/source-register.md` `specs/wp2a-client-entrypoints-slim/plan.md` `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-miniapp.md` `specs/wp2a-client-entrypoints-slim/evidence/validation.md` | `138,404B` | `147,239B` |
| `p3-web` | `skills/web-react-dev` `skills/skill-extraction-workflow/references/source-register.md` `specs/wp2a-client-entrypoints-slim/plan.md` `specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-web.md` `specs/wp2a-client-entrypoints-slim/evidence/validation.md` | `106,951B` | `115,786B` |
| `p4a-065-mapping` | `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` | `170,408B` | `179,243B` |
| `p4b-065-ledger` | `specs/065-uiux-evidence-delivery/obligation-preservation.md` | `56,903B` | `65,738B` |

## Out-of-Scope Known Work Disposition

- Remaining `3` repository-wide `> 5,000`-word entrypoints (`platform-release-engineering/SKILL.md`, `tighten-doc/SKILL.md`, `skill-extraction-workflow/SKILL.md`) are already owned by existing roadmap record `specs/ci-gate-npm-slimming/plan.md` (`WP-2b` and `WP-3`, accepted by maintainer in `specs/ci-gate-npm-slimming/plan.md`). No new out-of-scope defects were surfaced during `WP-2a`.
