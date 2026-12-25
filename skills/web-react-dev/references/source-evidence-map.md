# Web Client Source Evidence Map

Use this reference when auditing or re-extracting web client guidance. The rules below describe *how* to classify React/Vue/Vite/Umi/Next sources; specific local repository paths and dated cross-check logs live in the private provenance archive outside this skill tree.

Users without code access can still apply the distilled patterns in this file. Do not require access to specific paths unless the task explicitly asks to audit, update, or re-extract implementation evidence.

## Source Coverage

Classify each web subproject in scope before you extract rules from it. The table below gives the categories; the entries for specific projects live in the private archive.

| Kind of source | Typical stack signature | What it is useful for | Decision |
| --- | --- | --- | --- |
| Broad web inventory | Batch scan of manifests across React/Vue/Vite/Umi/Next/admin/webapp projects | The web skill should cover rendered browser apps, build scripts, API clients, component tests, browser smoke tests, and the commands that generate clients | Keep |
| Rich React web source | Umi/React apps with a major component library, charts, DnD, canvas/paper engines, markdown, upload/storage SDKs, process tasks, and route shells | Strong evidence for route/state ownership, complex workbench UI, upload/preview/review, feedback on long-running tasks, generated API clients, browser verification | Keep the mechanics, discard the domain nouns |
| Modern React admin source | Vite React apps with TypeScript, design-system Pro Components, Vitest, Testing Library, Playwright e2e, API generation, check scripts | Strong evidence for layered tests: typecheck/lint/build, component tests, generated API, browser e2e for critical flows | Keep |
| Vue/web sources | Vite Vue apps with Pinia, Element Plus, document/PDF/media viewers, socket/streaming, Vitest, bundle analysis, oxlint/oxfmt | Useful for runtime behavior in the browser, heavy document/media rendering, streaming, analytics, and performance gates; not React-specific architecture | Merge only generic browser/client rules |
| Infra operations console | React/Umi/Ant Design Pro operations console with generated API client/types, list/detail routes, ProTable, mutations submitted from a DrawerForm, runtime status tags, service identifiers that users copy, deploy/runtime metadata display | Confirms operations-console rules for list-detail-drawer route contracts, dense runtime tables, handling of long identifiers, status severity tags, refreshing after a mutation, normalizing generated clients, browser stress checks | Merge into React architecture and UI quality; discard private service/domain labels |
| Weak/negative sources | Low-quality enterprise UI, generated/static bundles, old worktrees, local copies | Useful only for rules about what to reject: do not adopt the visual style or information architecture when the UI quality is weak | Do not use as positive design guidance |

## Source Classification Method

Before extracting rules from a subproject:

1. Confirm the stack signature from `package.json` (framework + design-system + test runner + API-client generator). A guess from the directory name alone is not evidence.
2. Read at least one entry component to confirm whether the subproject is a workbench/Pro app, a mobile web (H5) app, an admin console, a marketing site, or a legacy app.
3. Assign the subproject to one of the rows above. If it does not fit, classify it as weak/negative and explain why.
4. If the checked-out default branch is empty, inspect the remote branches before you declare the subproject empty. The active code may live on a feat or release branch, not on `main`.

## Cross-Skill Routing

- Visual/state design judgment → `product-ui-ux-design`.
- React/browser implementation ownership → stays here.
- Flutter/Android/iOS/RN implementation → `app-cross-platform-dev`.
- Mini-program implementation → `miniapp-product-dev`.
- Test-layer planning → `testing-strategy`.
- Backend service implementation → the relevant backend skill.

## Keep / Merge / Discard

- **Keep**: inspect the package scripts, route owner, state owner, API client, generated clients, and the rendered surface in the browser before claiming completion.
- **Keep**: API-backed UI needs component states, parsing of API-client/contract failures, and a browser smoke test for a visible path.
- **Keep**: for workbench surfaces and mobile web (H5) surfaces, explicitly check startup context, route guard, permission-based visibility, request interception, long-running job status, upload failure/retry, text overflow, and foreground/background recovery where relevant.
- **Keep**: for complex workspace shells, implement navigation from route/permission metadata, persist only valid active task/download entries, clear route selection versus process-task selection consistently, measure overflow before showing tooltips, and verify that secondary panels collapse before the primary content is compressed.
- **Keep**: for workbenches in complex workspaces, encode these browser-visible contracts: startup context before shell render, component states driven by the token-to-theme mapping, a sidebar derived from the routes, durable entries for processes/downloads, validation of restored state, measured overflow, sticky/stacked layout fallback, AI panel collapse/fullscreen/floating behavior, upload/parse polling states, and screenshot checks at baseline plus narrow/wide desktop widths.
- **Keep**: for high-throughput evaluation workbenches, encode all of the following as explicit runtime state: queue/task ownership, the selected record, the selected sub-unit, queue switcher density, how header actions are grouped, task-type variants, how the split layout is calculated, a header that stays in sync with the current unit, selected-card boundary state, card default/hover/selected/completed states, the artifact shell while the artifact is empty/delayed, persisted settings, submit modes, precision/table row states, inline numeric edit state, aligned comparison across multiple actors, the batch/default/common-value configuration of each mode, confirmation of incomplete items, batch state, media retry, per-item annotation state, fitting/stitching of long artifacts, rules for disabling options, inline micro-action states, tooltips that say why something is disabled, quality/timing blockers, sticky issue tags, the menu state of the shape subtools, icon-only/labeled/compact/expanded toolbar variants, settings/history/statistics drawers, and popups that stay inside the full-screen area. The same applies to the AI enable/configuration/strategy state of each item, the state of the hierarchical AI item list, the metadata state of the selected AI item, the AI panel when nothing is configured, the required-context/reference/rationale fields for AI, the mode in which AI results are used, bounded panels for long references/outputs, inline AI-reviewed tags, the states for an AI review that is unsupported or rerun, and recovery at the end of the queue.
- **Keep**: for device capture and heavy upload flows, encode all of the following as explicit runtime state: readiness, caching and re-checking the device config, fallback source, active batch/session id, capture/upload counters, speed, preview mode, pause/continue/finish state, leaving a stale session, before-unload/offline handling, polling for exceptions, and the entry point to result management.
- **Keep**: for progress/quality monitoring workbenches, encode all of the following as explicit runtime state: how a mode is entered, permission-gated tabs, which fetches belong to which dimension, numerator/denominator calculation, refresh/export jobs, scope-filter resets, expanded detail state, preserved deep-link filters, table resizing, the disabled reasons for empty details, and rework/reset permission.
- **Keep**: for structured assignment workbenches, encode all of the following as explicit runtime state: unit tree data, row identity, batch-selection state, disabled reasons, split/merge operation state, method/strategy drawers, role-owner drawers, quota/rate validation, permission summary, import/export jobs, save/autosave/finalize state, confirmation of the risk when work has already started, soft-deletion or historical preservation of owners, and scroll/focus after an action.
- **Keep**: assignment validation should be a state machine, not a list of toasts: compute invalid units, scroll/focus the first invalid unit, show row/field-level visual state, clear that state when the problem is repaired, and keep finalization summaries tied to the exact optional rules and permissions being committed.
- **Keep**: for structured creation/import workspaces, encode all of the following as explicit state machines: source selection, upload validation, polling while processing runs, the split between autosave and the final save, canvas/editor modes, validation blockers, drag and drop in the structure, repair of duplicates, cleanup of dependent derived data, and downstream lock state.
- **Keep**: for app-hosted auth/profile surfaces, encode all of the following as explicit state machines: handoff from the splash screen, consent modal, login modes, opening or linking an account when that is needed, verification-code mechanics, password setup at the first login, the groups of account/privacy/about routes, logout/delete cleanup, and post-session navigation.
- **Merge**: design/layout acceptance belongs in the design skill; the web skill owns the implementation and the proof that it works in a running browser.
- **Route**: mobile/app work to `app-cross-platform-dev`; broad test-layer planning to `testing-strategy`.
- **Discard**: the business vocabulary of the sources, old worktree manifests, the visual taste of sources with a weak UI, and component-library names used as a substitute for UX.

Coverage label: a broad inventory of manifests plus a file-level refresh of representative sources, not a node-by-node inventory of every web component.

## Where The Specific Provenance Lives

Specific subproject paths, the names of real branches, package.json signatures, and dated cross-check logs live in the maintainer's private archive. This file does not include them, so other organizations can use this skill without seeing them.
