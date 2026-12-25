# Complex Workspace Patterns

Use this reference after `web-react-dev/SKILL.md` identifies a React surface as a dense workspace rather than a normal page/form/list. Keep that entry file small; apply only the relevant pattern family below.

## Pattern Families

### Review / evaluation workspaces

- Each of these needs a state owner: queue/task identity, the selected record, the selected sub-unit, the header for the current item, queue switching, batch selection, submit mode, confirmation of incomplete items, and recovery at the end of the queue.
- Keep the artifact layout readable: calculate the number of splits from the container width and a declared minimum card width. Persist user display preferences with scope and expiry, then validate restored settings against route, permission, task type, and item count.
- In media/document previews, retry transient failures automatically and also offer a manual retry. Give per-item annotation, disabled reasons, local/global success feedback, quality/timing gates, and history/statistics drawers separate state owners.

### Insight / report / analytics workspaces

- Treat list filters, detail route params, selected report/module, menu state, local section anchors, scope filters, exports/downloads, module config changes, and the context for returning to the parent as one route contract.
- Validate cached filters against the current option set; clear stale dependent filters deliberately and refetch authoritative data after create/edit/delete/default mutations.
- Chart, canvas, image, PDF, or annotation components need cleanup, resize handling, device-pixel-ratio correctness, zoom/pan/reset where relevant, and evidence from a browser for overflow, long labels, and linked drill-downs.

### Assignment / roster / resource management workspaces

- Model structure edits, owner edits, permission edits, quota edits, import/export jobs, save/autosave/finalize, and the variants for read-only and already started work as separate state transitions.
- Selection drawers need search, cascading filters, role/qualification filters, all/partial selection, a panel with the selected count, disabled existing owners, max-count handling, bulk clear, removal, and no-result states.
- In resource and taxonomy flows, give each of these its own state owner: route scope, resource type, hierarchy mode, selected tree node, filters, pagination, selected resource, preview/detail, share/publish/download settings, upload/import jobs, and restoration of cached filters.

### Assistant / AI workspaces

- Composer state should separate prompt text, attachments, options that change the assistant's capabilities, model indicator, send/cancel, generated-output actions, IME composition, and scroll/history recovery.
- Streaming needs explicit states, including the terminal ones: waiting for the first response, appending, timeout abort, auth/session expiry, quota/content refusal/model unavailable, network failure or failure to send the user's message, user cancel, server interrupt, done, regenerate, copy, and timer/controller cleanup.
- AI-generated structured output needs validation, a fallback for when the renderer fails, save/retry/remove semantics, an already-saved state, and a way to review the path from the generated output to the saved object.

### Media / capture / import workspaces

- Capture/import flows should model file identity, metadata form state, parent/child cascades, consistency checks, parse/enrichment polling, continuing in the background, retry/reupload, partial failure, and navigation to the next editor/detail step.
- In native-assisted or app-hosted capture, treat the bridge payload as an API contract: normalize success/cancel/failure, parse payloads safely, validate object key/URL/file type/name, and keep the cleanup of callbacks scoped.
- Do not clear loading or host overlay state immediately after native success if a route handoff is still pending; hold it until the destination route mounts and signals readiness.

### Auth / account / app-hosted foundations

- Auth/onboarding surfaces need explicit owners for their modes: handoff from the splash screen, consent, password login, login with a phone code, opening or linking an account, setting the first password, reset, guest/public mode, privacy/legal links, and deterministic back paths.
- App-hosted React surfaces need lifecycle ownership in React code: save/restore foreground/background state, expire stale state, omit or protect sensitive fields, validate restored route/context, and recover when browser storage, host storage, or injected app info is unavailable.
- Account/profile/privacy/about routes should share logout, account deletion, legal document loading, version/about, cache cleanup, and post-action navigation contracts.

## Acceptance Checks

- Every selected pattern family has a map that names its state owners.
- Long content, empty/no-data, error/retry, slow/weak network, permission/disabled, narrow/responsive, accessibility text scaling, interruption/return recovery, and repeated-use/cache-hit behavior are either tested or explicitly out of scope.
- Browser or host-container evidence captures the declared stress widths and the primary pending/final/error states. If rendered evidence cannot run after normal remediation, status is `pre-runtime-test-ready` or `blocked`, not complete.

## Workbench Shell Geometry And State-Owner Contracts

- Workbench pages need explicit route/layout ownership, strips that show the current context, entries for active jobs/tasks, permission-gated actions, and drawer/detail inspection that preserves parent context.
- Workbench layout needs code-level geometry: bounded shell/header/control/work regions, sticky or preserved context, named collapse rules, stable empty/loading/error geometry, and secondary panels that collapse before primary content becomes unreadable.
- In complex workspaces, declare state owners for route/context, selection, filters, permissions, async jobs, restored preferences, media readiness, submission and finality, and child drawers/panels before coding. Validate restored state against the current route, identity, permission, task type, and available item count.
- Mature workspace shells should implement code-level contracts, not only CSS: token-to-theme binding, startup context, route/permission-derived navigation, durable jobs, measured overflow, secondary-panel collapse, upload/parse state machines, and browser screenshot acceptance at declared stress widths.
- Workbench shell responsiveness needs explicit thresholds in code: minimum widths, fallback layout, scroll owner, when sticky positioning applies, and collapse order.
- Keep source-specific lists of states for the auth, account, assistant, report, assignment, resource, media/capture, and AI-recognition variants in the pattern-family sections above rather than in `web-react-dev/SKILL.md`.
