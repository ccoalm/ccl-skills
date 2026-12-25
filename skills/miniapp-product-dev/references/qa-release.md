# QA Release

Use this reference for miniapp verification, platform review, release, and rollback.

## Local Verification

- Run repo formatter, lint/typecheck, unit/component tests, and the relevant miniapp build. For TypeScript (Taro and other TS frameworks), `typescript-dev` owns the `tsconfig`, type design, typing of host-API and backend payloads, and the type-check command; host APIs, platform branching, and build targets stay with this skill.
- Compile in the platform developer tool or framework build target.
- For visible changes, inspect the rendered page in developer tools, in a preview build, or on a real device.
- Verify at least the primary route entry, loading, success, one error/retry path, and one auth/permission state if relevant.

## Platform-Specific Evidence

For every **shipped** host platform (a platform actually included in this release), compile + developer-tool/real-device evidence is blocking. "Recorded as unverified" is only acceptable for targets that are NOT in this release's shipping set — and the release notes must say so. Do not ship a target on the strength of "another target compiled".

- WeChat: developer tool compile/preview, real-device preview or experience build for platform capabilities, app id/env sanity.
- Alipay: IDE compile/preview, capability sandbox where available, app id/env sanity.
- Douyin/TikTok/Baidu: platform IDE compile/preview and real-device checks for capabilities that differ from web/H5.
- Multi-platform frameworks (Taro / uni-app / Remax / kbone): the build matrix declares which targets ship in this release; each shipped target carries its own evidence row.

## Real-Host Flow Template

Use a real host client or real device when the behavior depends on host completion state that developer tools cannot prove, such as streaming finality, phone/login authorization, plugin permissions, native bridge callbacks, share/scene entry, payment/subscription finality, or host-rendered recovery states.

For WeChat mini-programs, keep a reusable checklist in the project repository and fill in the project-specific values:

- Entry: search the mini-program by its exact name in desktop/mobile WeChat, scan a QR code, or open a shared mini-program card.
- Minimal input: perform the smallest real user action that exercises the changed capability.
- First evidence: confirm the request/action visibly starts, such as first token/chunk, loading state, authorization prompt, or host callback.
- Final evidence: wait for the true terminal state, such as streaming closed and input restored, authorization completed/failed with readable error, payment/subscription finality, route restored, or retry path shown.
- Artifact: capture screenshot, recording, logs, preview/run id, and the filled project checklist row.
- Human-assisted host test: when the available real host is a human operator's logged-in client or device, record the observer role/source class, the sanitized account class or role used, the host client/device and version when visible, the entry path, and the exact actions. Also record the redacted artifacts captured, the state changes requested (login, logout, permission prompt, account switch, storage clear), the restoration outcome, and the privacy redactions applied. Do not write personal phone numbers, personal operator names, chat/contact handles, tokens, private account names, reviewer credentials, or raw chat/contact details into shared reports.

Human-assisted evidence is manual and scenario-scoped. Do not use it as proof that automated checks, full E2E, or other runtime paths passed. If requested logout/account-switch/storage/permission restoration is not confirmed, record `blocked: restoration pending` and do not call the host test complete until the state is restored or handed off to a named owner. Redact screenshots, recordings, and logs before sharing or committing them.

If the automation or remote-control channel sees a blank/stale page but the human operator sees the mini-program rendering in the same host client, do not conclude either "app is blank" or "test passed" from that single channel. Record `observation-channel conflict`, verify focus/window/permission state, try a second host-visible evidence path (native screenshot, mobile preview, developer-tool screenshot, screen recording, or user-provided capture when needed), and label each finding by evidence source. Only file a product "blank screen" defect when a host-visible channel reproduces the blank state; otherwise file the automation limitation or mark the automated visual check blocked.

When the mini-program entry is not already open, use this entry discovery ladder before declaring the host test blocked:

1. Use the host client's global search, not a contact-only "new chat" search. Search the exact mini-program name first; if it fails, try the official short name and known aliases.
2. Press Enter or open the full search results page when the inline dropdown is incomplete; select the mini-program result type, not a contact, article, or chat record.
3. If global search cannot find it, use a QR code, shared mini-program card, or official link from the project owner.
4. If the app was opened before, try recent mini-programs or chat history only as a fallback, because those paths are account-local and less reproducible for teammates.
5. If none of the above works, record `blocked: entry unavailable` with the searched names, sanitized account class or role used, host client, and requested owner action.

Developer tools remain useful for compile, preview, route smoke, static rendering, and deterministic non-streaming interactions. Do not treat a developer-tool request start, first chunk, simulator screenshot, or generated preview QR as proof of real-host completion when the correctness claim depends on the real host client or device.

## Release Channel Mapping

Mini-program platforms ship three distinct channels with different audience, lifetime, and signing semantics. Confusing them is a recurring source of "the preview QR works but the reviewer / customer cannot open it":

- **Developer / preview build** (WeChat 开发版, or the 预览 (preview) QR code in the developer tool; Alipay 真机预览 (preview on a real device) in the developer tool; Douyin 开发版): it is tied to the developer-tool session or preview token, is short-lived, and is only accessible to whitelisted member accounts (role 开发者, developer, or 体验者, tester). It is useful for smoke tests within the team, but it is NOT a substitute for the experience build below.
- **Experience build** (WeChat 体验版; Alipay 体验版; Douyin 体验版): a fully uploaded version assigned to a named whitelist (typically internal QA + product + named external reviewers). It has the same packaging as the submitted version and lasts only until the next upload replaces it. It is the right channel for stakeholder review, real-host QA, and reviewer pre-walkthrough.
- **Production / official build** (正式版): the version that passed platform review and is live to public scene entries. It is subject to review-time policy, version-rollback rules, and gray release where supported.

The release checklist below applies to the production build; experience-build smoke is a gate before the production submission, not after. A "preview QR" produced by the developer tool belongs to the developer channel — do not equate it with an experience build for external reviewers.

## Release Checklist

- App id, env, base URL, feature flag, package version, and analytics version are correct.
- Private config, reviewer credentials, tokens, and local machine settings are not committed.
- Platform review-sensitive flows have product-approved copy and an accessible test path, with the current platform-policy doc URL + date recorded.
- Risky mini-program flows (payment, write-finality, generated content, host capability bursts, new permission requests) need a tested kill-switch path before submission. The release/backend/platform owner may own the server-side flag, but the mini-program owner must verify the client contract and handoff evidence:
  - While the flag is disabled, the risky path no-ops, and permission prompts and SDK auto-collection do not start.
  - An unreachable flag service evaluates to OFF for high-risk actions, and stale flag/config values are rejected after the declared freshness window.
  - The propagation SLO and per-region/edge verification are recorded, every flip has an audit record (who, when, from-value, to-value), and rollback verification proves the safe default is active.

  Host-platform config submitted for review and other client-only effects that a server flag cannot change still need code-path gating, SDK lazy-load gating, and config review.
- The gray release / version-pinned rollout path is documented per host platform (each platform's gray-release mechanism is its own contract), and the rollback path is tested.
- Owner handoff includes version, commit, build artifact, verified commands, known risks, server-flag default + ramp plan, and rollback path.

## Review Rejection Handling

- Treat rejection as a defect: capture exact reason, affected page/capability, platform rule, and reproduction path.
- Separate policy/copy/product issue from implementation/config issue.
- Patch the smallest owning artifact: product copy, permission timing, page flow, API behavior, config, or release note.
- Re-run the relevant compile, preview, and policy-sensitive path before resubmission.

## Lifecycle Handoffs, Conformance, Traceability, And Host Evidence

This table shows how this skill sits inside the broader delivery loop for a mini-program feature. Each stage names its **owning skill** and what this skill receives from / hands off to it.

| Stage | Owner | What flows into this skill | What this skill hands back |
|---|---|---|---|
| Risk classification | `feature-risk-router` | Risk tags (money / identity / privacy / write finality / generated content / host capability), required gates | Confirmation that the gate set covers mini-program-specific risks (review policy, host capability, finality across host pay) |
| Product / cross-stage delivery | `product-rd-workflow` | Product intent, scope, service contract, release plan | Mini-program-specific delivery considerations (multi-target shipping set, host review timeline, gray release lever choice) |
| Design (visual, interaction, copy, states) | `product-ui-ux-design` | Design source (Figma), tokens, state enumeration, copy / voice, accessibility criteria; cross-stack alignment is owned in `../../product-ui-ux-design/references/multi-stack-strategy.md` + `../../product-ui-ux-design/references/multi-project-token-consistency.md` | Mini-program platform constraints on top of the design (safe-area, host gesture, capability denial states, host-native affordance), screenshot acceptance per shipped host |
| Implementation — React layer + pure shared | `web-react-dev` | Component decomposition, hooks, state ownership, effect discipline, pure shared DTOs / validators / mapping | Mini-program contract on co-owned runtime adapters (auth epoch tuple, request cancellation, storage manifest, finality / idempotency, kill-switch, trace propagation) — enforced via the named co-owned-adapter owner + miniapp-contract tests (see "Sibling Boundary With web-react-dev" → shared-runtime-adapter row for the full gate) |
| Implementation — mini-program runtime | **This skill** | Taro lifecycle, host APIs, platform branching, subpackage, capability adapters, multi-target build, review-safe copy | — |
| Implementation — backend services | Go / Python service skills + `llm-inference-integration` | API contracts, server idempotency by `(principal, tenant, action, business-key, fingerprint)`, payment reconciliation, share-token issuance, signed capability grants, server-side feature flags | This skill consumes those contracts. If the backend cannot supply a contract that a **specific** mini-program flow needs (server-business-key idempotency / bounded reconciliation / signed grants / fail-closed flag), route the **block-or-downscope** decision through `feature-risk-router` + `product-rd-workflow` with backend owner evidence. The legitimate exits are to remove the risky capability, ship a read-only or non-finality subset, record a deferred-gate row with a tracking ticket, or block. Do not strand the work without an owner. |
| Implementation — native / cross-platform app | `app-cross-platform-dev` | App-side equivalent surfaces (when the same product also ships native); used for cross-stack alignment checks | — (mini-program is a separate host) |
| Test strategy | `testing-strategy` | Layer choice (unit / component / API contract / mini-program automation / E2E / manual device / release smoke), scenario matrix | Mini-program-specific evidence requirements (compiling for one host is not a multi-host pass; developer-tool compile is structural only; per-shipped-target real-device evidence is blocking) |
| Debugging / production symptom | `defect-diagnosis` | Reproduction discipline, 5-Why root cause, regression closure | Mini-program-specific repro paths (developer tool, real device, host version matrix, share/scene param) |
| Release / review submission / rollback | **This skill** (this file) | Per-host evidence matrix, server-flag kill-switch runbook, current platform-policy doc URL + date | — |
| Post-ship learning capture | `skill-extraction-workflow` | RCA framing, source-evidence labels, dual-track review/challenge gates, sibling-skill mini-map | Updates to this skill's rules, `Do Not` list, references; upgrade-path progress toward `mature confirmed`; recurring anti-pattern entries |

Treat the loop as: **risk-route → product/design → develop (this skill + web/backend) → test → release → debug → extract back**. Skipping the extract-back step is how a team accumulates implementation hours without the skill ever maturing.

When checking a mini-program project against team standards, split the conformance evidence into deterministic checks and agent review checks. Deterministic checks cover project config, target/platform build commands, subpackage config, generated API/IDL client usage, environment/lane config, TC traceability, CI gates, and required request/trace identifiers in central request wrappers. Agent review checks cover page/component boundaries, host capability contracts, shared adapter safety, finite-value mapping, multi-target release risk, and whether tests/device evidence cover the shipped targets. For the deterministic executor list and the mini-program ESLint config enforcing the two host-boundary invariants (the `react-dom`/DOM-global ban and `TARO_ENV` adapter-layer confinement — ESLint config, not a regex source-scan), see `testing-strategy/references/fitness-functions.md` §4.1.3 (spec 006).

- **TC traceability**: link tests via the `createTcSuite(test, describe)` factory wrapper. It registers at collection time, so that `.skip` / `.skipIf` / `.todo` still count for their case. All overloads are supported: `.concurrent` / `.each` / `(name, options, fn)`. Helper from `test-artifact-management/references/tc_helpers/tc.ts`, installed under `test/tc.ts`. See `test-artifact-management/references/tc-marker-conventions.md`. Before adding tests, run `grep -rn 'tcTest\|tcDescribe' src/ __tests__/` and check the sidecar `test/results/tc-map.jsonl` for existing coverage — extend rather than duplicate. When a TC is retired, grep both source and sidecar; follow the deprecation cascade in `testing-strategy`. For tests without any TC link, prompt the user only when the underlying code is also removed.
- **Deprecation cascade: is the business code still in use?** The mini-program stack mixes several ways to reference code, so a single grep is not enough:
  1. TS/JS modules: `npx madge --extensions ts,tsx,js,jsx --ts-config tsconfig.json --depends <path> src` (write `<path>` with its extension and relative to `src`, because a path that does not match prints an empty list. Leave out `--ts-config` when the repository has no `tsconfig.json`, and pass every directory that holds product code, not only `src`; module paths are then relative to their common parent.) or `grep -rEn "from ['\"][./]*<path>"`
  2. Page registration: check the `pages` array in `app.json` / `app.config.ts`. If the page path is not in it, the whole page can be deleted.
  3. Components and templates: `grep -rn "<custom-tag>" src/` (declared under usingComponents in the parent json and used in the wxml); `grep -rn "<wxs.*src=\"<wxs-file>" src/`
  4. Static resources: for images and fonts referenced from wxml/wxss, `grep -rn "<filename>" src/`; for subpackage resources, check the `pages` list of every subpackage.
  5. Conditional compilation (Taro multi-platform builds): code under `process.env.TARO_ENV === 'weapp'`, a file with a platform suffix (`index.weapp.tsx`) and an `#ifdef weapp` block (style files and Vue templates only) do not exist on the other platforms, so run the build for each target platform and read the warnings.
- For systemic UI/UX redesign slices, diff the declared host target list against repo-configured build targets; every configured target must be classified as shipped (needs rendered evidence), product-level permanently excluded (can complete) — valid only when the authoritative build/release target source already stopped shipping that target before this slice; removing or disabling a target within the slice is a separate product/release scope change that routes through its product/risk/release owners and cannot satisfy this gate's evidence for the same slice; explanatory docs or an MR comment alone are temporary-skip authority, never permanent exclusion — or temporary slice-skip for a shipped target (leaves that host `pre-runtime-test-ready` / `blocked`), and any unclassified target blocks completion.
- For UI/UX redesign evidence, include declared host targets, host developer-tool or real-device channel, loading/empty/error/final states, long text or text-scale behavior where supported, permission/capability prompts, route/share/scene entry when relevant, and screenshot or equivalent host-rendered artifact. Mark each dimension covered or `N/A` with a one-line reason; `N/A` is valid only when the reason names a verifiable structural fact, explains why that fact makes the dimension unreachable or unchanged for this slice, and includes a checkable pointer such as a file path, config key, or commit that resolves at review time. Persist evidence artifacts where reviewers can access them using sanitized/test accounts and redacting tokens, PII, credentials, private paths, and raw personal data; remove temporary smoke files or generated preview helpers before commit unless the repo intentionally owns them.
- If an automation, remote-control, or screenshot channel reports a blank or stale mini-program surface while a human operator can see the real host page rendering, treat it as an observation-channel conflict before treating it as an app defect. Re-check focus/window/permission state, capture the human-visible state through another channel when possible, label which evidence came from the automation channel versus the human-visible host, and only mark "blank screen" as a product defect after at least one host-visible channel reproduces it.
- When a human operator's already-authenticated host client or device is used as the runtime test surface, treat it as a human-assisted host test: record observer role/source class, sanitized account class, host client/device, entry path, actions performed, redacted artifacts, state changes such as login/logout or permission prompts, and restoration outcome in the project evidence. Label it as manual, scenario-scoped evidence; it does not replace required automated assertions or other host checks. If requested logout/account-switch/storage/permission restoration is not confirmed, mark the host test blocked or incomplete until restored or handed off to a named owner. Do not record personal phone numbers, personal operator names, chat/contact handles, tokens, private account names, or reviewer credentials in shared artifacts.
- Treat appid, dev-tool login, plugin authorization, service-port availability, and host identity/configuration as part of the runtime verification surface, not as background noise. A generated preview QR or a backend login success does not prove the mini-program runtime path until the correct host/app identity and permissions are exercised in the tool or on device.
- For detail pages and deep-link/share/QR entry points, test missing or stale route params, missing local storage/cache payloads, expired auth, and direct cold entry. These states must resolve to an explicit empty/error/recovery state or safe redirect. A permanent loading spinner or blank screen under cold entry or missing-param entry is a blocking defect. Fix it, or explicitly mark it `blocked` with a real owner, resolution path, and target follow-up point, before the flow can be called complete. For stale storage/cache, include at least one real-device or emulator state test with a prior-version or manually seeded cache payload. Developer-tool-only stale-cache evidence is fallback evidence and must be labeled as a `device-state gap`; a flow with an open `device-state gap` is `blocked` or `pre-runtime-test-ready`, not complete.
- For payment, subscription, login, phone, camera/media, or write-finality changes, verify sandbox/mock plus one platform-specific happy path. If platform evidence is unavailable after remediation, stop at `pre-runtime-test-ready` or `blocked`; do not complete the work by only recording the gap.
- For release work, verify app id/env, version, build output, platform review checklist, gray release/rollback path, analytics version tag, and owner handoff. For every **shipped** host platform, compile + developer-tool/real-device evidence is blocking; "recorded as unverified" is only acceptable for targets the release is not actually shipping.
  - Mini-program rollback through host-platform re-review is slow. Do not submit a risky flow for platform review without a **server-side feature flag with safe default + tested kill-switch runbook** in place before submission.
  - The server flag alone does not stop client-only effects (permission prompts triggered at startup, SDK auto-collection on load, host-platform config already submitted), so enforce Step 4's client safeguards as part of release sign-off. The flow's **client-side code path itself must no-op when the flag is off**, and the SDK must not load until the flag is on. Any host-config change submitted at review time must be reviewed for "what if we need to disable this without a new submission" before approval.
  - Capture the current official platform-policy doc URL + date for every review-sensitive area touched (payment, privacy, AI/generated content, minors, financial/medical/legal copy), because policy text changes faster than skill rules.
