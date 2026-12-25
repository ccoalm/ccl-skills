# E2E And Real-Flow Testing

Use this for critical user journeys, cross-service flows, release smoke, browser workflows, and runtime integration that lower-level tests cannot prove.

## When E2E Is Worth It

- Login/onboarding/payment/publish/export/import or other primary user flows.
- Permission-sensitive or role-sensitive workflows.
- Cross-service state change where API, UI, worker, and persistence must align.
- Browser-specific interaction such as routing, forms, uploads, keyboard/safe-area behavior, dialogs, or responsive layout.
- Release smoke for the highest-risk changed path.

Before adding a new E2E test, create or update the scenario matrix in `scenario-testing.md`. Keep only the cross-boundary proof in E2E; push deterministic permutations down to unit, contract, component, or integration tests.

## Browser E2E Rules

- Use stable selectors or accessible labels; avoid brittle text-only or CSS-position selectors.
- Prefer accessibility-tree element references or role/name selectors when the browser tool supports them; they survive layout changes better than coordinates or CSS paths.
- Re-read visible state after every action that should change the page.
- Wait for explicit conditions: URL transition, visible text, DOM state, event, network idle, persisted state, or backend signal.
- Avoid fixed sleeps except as a last resort with a clear reason.
- Use isolated browser/session contexts for different users or roles.
- Save authenticated state only when the test is not about login.
- Capture console errors and failed network requests when tools support it, and collect screenshots/traces/video when useful.
- For frontend API pages, verify loading, success, failure, disabled/retry behavior, and absence of dangerous actions where relevant.
- Assert or visually inspect aesthetic hierarchy and density, the interaction path, behavioral recovery states, and psychology-critical cues such as disabled reasons, progress certainty, retry safety, confirmation consequences, and return context.
- Give smoke/e2e harnesses production-grade rigor, so that a green cannot be a false positive resting on stale or corrupt evidence. Tolerate benign address/format variation (normalize or match structurally instead of pinning a brittle literal), but still assert the real outcome. Validate the proof artifact itself: reject malformed, empty, duplicate, or stale evidence.
- First run the normal remediation path: launch the emulator/browser/server/container, wait for readiness, restart the client daemon if appropriate, run the repo setup script, and re-run discovery. Only after that fails may you report the layer as unavailable, with command evidence, residual risk, and the next unblock action.
- Use network interception only to control nondeterminism or assert payloads; do not mock away the contract that the E2E test is meant to prove.
- **Playwright (Microsoft)** is the recommended default browser-E2E framework for new web testing. Two sources show its community adoption; re-run the query before you cite it as current:
  - npm downloads: `curl -s https://api.npmjs.org/downloads/point/2026-07-31:2026-08-29/<pkg>` for `playwright` / `@playwright/test` / `cypress` returned 339.9M / 216.2M / 30.3M, ≈11× (fixed range, re-verified 2026-08-30).
  - The State of JS 2024 testing section (`2024.stateofjs.com/en-US/libraries/testing/`) shows Playwright leading E2E usage/retention.
- Use these Playwright features deliberately, per the `playwright.dev` docs:
  - (a) **Trace Viewer** is the main debugging surface: every CI failure should produce a `trace.zip` artifact. Set `trace: 'retain-on-failure'` (not `'on-first-retry'`) when CI runs with `retries: 0` for deterministic gating. `'on-first-retry'` produces no trace unless the test actually retries, so a team that debugs a flake from its first failure has no diagnostics. Reviewers open the artifact locally or via `trace.playwright.dev` to step through actions, screenshots, network, and console without re-running the test.
  - (b) **Soft assertions** via `const softExpect = expect.configure({ soft: true })` let one test report multiple failures rather than stopping at the first. They are useful for state-snapshot assertions where the team wants the whole-page diff in one run. They are NOT a substitute for the "one test, one behavior" discipline.
  - (c) `toMatchAriaSnapshot()` (Playwright 1.49+) is the structured accessibility-tree assertion. Call it on a locator: `expect(page.locator('main')).toMatchAriaSnapshot(...)` or `await page.locator(...).ariaSnapshot()`. Prefer it over DOM-string snapshots, because it survives non-semantic markup changes better.
  - (d) **Component testing**: the `@playwright/experimental-ct-*` packages are removed and no longer published. Do not add them. New component tests use the built-in `fixtures.mount()` against a story gallery page served by the project's own dev server. It needs Playwright 1.62 or later, so check the pinned version and upgrade first if it is older. A project still on the old packages stays on Playwright 1.62 until it has followed the [migration guide](https://playwright.dev/docs/test-components). Vitest browser mode remains a valid component-level alternative when the portfolio already standardizes on Vitest.
  - (e) **Projects** in `playwright.config.ts` define run matrices (browser × device emulation × baseURL × config variant) and produce one merged HTML report. Projects ≠ sharding. Sharding is a separate `--shard=k/n` mechanism that splits a single project's tests across multiple workers/machines. Teams often combine both: projects for the matrix, sharding for parallelism per project. Pin the worker count and the shard count for CI determinism; do not let auto-detect choose.
  - `web-react-dev/references/web-quality-release.md` owns the per-stack Playwright config implementation; this skill owns the test-layer policy.

## Runtime QA Sweep

Use this only as bounded runtime acceptance / release-smoke evidence for the scenario-matrix paths whose risk needs runtime proof. It is not exploratory QA and cannot close coverage on its own; push deterministic permutations down to unit/contract/component/integration tests.

When smoke-testing a running web surface, sweep these bug categories, not only the one happy path. Several are invisible in the rendered UI unless you look:

- **Functional:** dead controls (click does nothing), broken or wrong-destination links, form validation that is missing or bypassable, state not persisting across refresh / back-button, and double-submit or stale-data races.
- **Console / network:** check the console *and* the network panel after interactions, not only on load.
  - Watch for uncaught JS exceptions and failed 4xx/5xx user-path requests.
  - Also watch for the classes that often stay silent in the UI: CORS failures, mixed content (an HTTP resource on an HTTPS page), CSP violations, and deprecation warnings. They surface in the console and frequently as blocked/failed network entries.
  - **Classify before calling any of them a defect** (per the skill's verification-warning rule):
    - Defects: product-owned exceptions, failed supported-user-path requests, enforced CSP violations, blocked mixed content, and unexpected CORS failures in a supported environment.
    - Observations: CSP report-only entries, expected negative/preflight denials, dev-only proxy noise, and third-party deprecations outside the team's control, unless they block a supported user path or the current slice caused them. Record owner + residual risk rather than failing the sweep blindly.
- **Performance:** look for two things:
  - Cumulative unexpected layout shift (CLS) across the page lifecycle, not only after first paint: e.g. content that jumps after a late-loading image or ad.
  - Request-pattern smells: unexpected growth versus baseline, duplicate requests, N+1 fan-out, unbounded polling, or unbatched fetches. A high request count alone is not a smell: dashboards, feeds, maps, and streaming surfaces legitimately make many requests with documented pagination or parallel panels.
- **Auth boundary:** check what the surface does when logged out and across the relevant user roles, not only the authenticated happy path.
  - **Run these only against staging, synthetic tenants, or read-only / dry-run paths.**
  - Verify privileged or destructive actions by their guardrails (visibility, disabled state, confirmation copy, permission denial, and audit metadata) or via a dry-run / mocked request.
  - Do NOT execute the privileged/destructive action itself against real data as part of a sweep. This covers irreversible writes, account/session changes, money/quota mutations, deletes, and admin repairs.
  - A genuine end-to-end test of such an action is a separately authorized E2E case against synthetic data, never a sweep step.

Capture evidence per the `Browser E2E Rules` above (console/network/screenshot/trace). Preserve every runtime failure or ambiguous red signal as evidence and route it through `defect-diagnosis`. Use the label "confirmed defect" only after triage, and never drop an unconfirmed failure or present it as green. Proven categories belong in the `scenario-testing.md` matrix and lower-layer tests; do not re-verify them by hand every release.

A sweep is **report-and-route, not fix-in-place**:

- Document each finding (severity, category, expected-vs-actual, repro evidence) and route it through `defect-diagnosis` for triage.
- Only confirmed defects proceed to cause + fix + regression evidence. Observations (CSP report-only, expected denials, third-party deprecations, ambiguous reds) stay recorded with owner, residual risk, and follow-up path; do not treat them as defects before triage.
- During the sweep, treat product/runtime code as read-only, so that a read-only QA / acceptance pass cannot silently become unrequested code changes. You may write evidence artifacts and scoped QA/test files when they are part of the requested deliverable, but do not make a finding green by patching product code.
- The auth-boundary rule above still governs changes to external state. Controlled synthetic/dry-run submits for the functional checks are fine; destructive mutation that is unrequested or touches real data is not.
- If the current-turn request explicitly asks for QA *and* fixing, close the sweep evidence first, then start a separate `defect-diagnosis` phase before any product-code edit.

## Runtime input preflight

- Run input preflight at the existing request builder's dispatch boundary before a scripted live turn. If the preflight is absent or that path cannot invoke it, record `preflight: unavailable(<reason>)`, then implement/connect it or choose a supported path before dispatch.
- Derive the required source bindings from the scenario and normal receipts; do not assume that files mentioned in prose are attached.
- Reuse the owning schema/state validator.
- For each attempt, read the evidence that a prescribed tool or action is registered/admitted from the owning runtime's normal authoritative source, never from a driver constant or cached list. When that evidence is unknown, leave the capability goal open or reject the prescribed input. If a narrower operation rejects a tool, do not infer that the tool is unavailable globally.
- Verify the durable request record when required by the existing runner, then dispatch its validated immutable snapshot once. Do not add a second runner, copied tool catalog, widened grant or retry loop.
- Prove that invalid inputs emit no request and that a valid control emits the checked payload through the normal entry. This validates driver input, not arbitrary model output; runtime guards and independent durable-effect acceptance remain mandatory.

## Backend/API Real Flows

- Assert response envelope, canonical error code, trace/log id, persisted state, emitted event, and dependency outcome.
- Include setup and teardown or use isolated test tenants/namespaces.
- Make idempotency, retry, and compensation behavior visible.
- Treat live-data scripts, production-like IDs, replay tools, and tests that only log or panic on error as diagnostic until they are isolated, repeatable, and assertion-based.

## Verify The World, Not The Self-Report

When the subject under test is an agent's or automation's own output (a file it says it wrote, a command it says it ran, a state it reports), the assertion re-observes the world independently through **read-only inspection of durable effects**: re-read the file from disk, query the authoritative persisted state, and assert that files the run should not have touched are byte-identical.

- **Records.** An audit/log record counts only when an authoritative subsystem **outside the subject's own write/control boundary** emitted it and it is correlated to the operation and the resulting state. A success record that the subject wrote itself is a durable self-report, not evidence. When no independent durable-state observation is safely available, classify the check as incomplete rather than passing it on the strength of the record.
- **Re-running a command.** Re-run a reported command only when it is known to be read-only or idempotent and is confined to a test-owned resource. Re-running a deployment, migration, payment, or retry mutates state a second time and still cannot show that the original run happened.
- **Keyword probes.** A keyword probe over the agent's own transcript or summary is not evidence: it lets a cheating or mistaken agent pass.
- **Cleanup.** Such tests own their resources. Create the harness inside the test and dispose of it in a teardown hook that runs on cooperative failure, retry, and in-process timeout. A hard-killed runner never reaches teardown, so back durable or external resources with an out-of-process cleanup: tag them with the run id and a TTL, and run a bounded janitor/finalizer keyed to that run. Repeated CI runs then cannot leak state or retain sensitive test data.
- **Shared fixtures.** Put them in a plain helper module rather than importing another spec: importing a spec registers its cases again and duplicates real runs.

`multi-agent-delegation` owns the delegation-side rule: do not accept a sub-agent's report as proof.

## Published Entry Path

When the deliverable ships as a built or installed artifact (a package `bin`, a bundled worker or non-index runtime entry, a plugin loaded by a real loader, a container image), at least one smoke must enter through that published path: the built artifact under the plain runtime, the real loader boot, the installed command.

Dev/source-path runners, hot loaders, and hand-mounted test compositions mask module-resolution failures, settle races, and swallowed load errors that only the shipped path exposes. This is the "green unit tests, broken product on start" class.

In that smoke, mock only external services or nondeterministic inputs, and assert model-visible request/log, durable state, or user-visible output. A genuinely missing config must exit non-zero.

## E2E Scope Control

- Do not reproduce every unit branch through E2E.
- Keep E2E flows few, stable, and tied to user/business risk.
- Prefer one happy path plus high-risk negative paths over many shallow click-throughs.
- A click-through without assertions is not E2E evidence, and weak proxy signals are not business assertions. None of these alone proves the business outcome: page loaded, URL changed, non-empty body text, a generic button/canvas/heading visible, or a success toast.
- Anchor the pass condition on objective effects:
  - API response fields, persisted records, or balance/count deltas;
  - generated artifact URLs. A URL is sufficient alone only when issuing the URL is the claimed contract. A request can issue a valid URL and fail before it stores the artifact, so a generation-success case dereferences the URL and validates the artifact's status/metadata/content;
  - a stable user-visible terminal state. It is sufficient alone only when the visible terminal presentation IS the claimed contract. A rendered "completed" can outrun persistence, billing, or artifact creation, so business-outcome cases pair it with the durable effect.
- Match assertion strength to what the test title and scenario row claim. A shallow signal is acceptable only when the case explicitly tests just that shallow signal.
- If a scenario can be proven with a stable API/contract/integration test and only needs one browser smoke for confidence, do not duplicate all permutations in the browser.
- External-provider fault/recovery permutations (disconnects, malformed streams, rate limits) belong at the protocol-real fault-server and recorded-replay layers (`ci-fixtures-and-flake-control.md`, Fault-Injection Layers); the live credentialed e2e keeps one wiring sanity path, not the fault matrix.

## Failure Handling

If E2E fails:

- Treat it as a real signal until proven invalid.
- Preserve trace, screenshot, console/network errors, payload, and environment.
- Route through `defect-diagnosis`.
- Do not replace the scenario with a thinner mock-only test unless the E2E scenario was invalid or redundant.
