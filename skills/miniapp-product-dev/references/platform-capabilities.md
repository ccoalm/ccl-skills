# Platform Capabilities

Use this reference when a miniapp task touches platform APIs, config, host compatibility, or review policy.

## Platform Selection

- Identify the exact host platform before implementation: WeChat, Alipay, Douyin/TikTok, Baidu, or a multi-platform framework target.
- Identify the framework and build target: native miniapp, Taro, uni-app, Remax, mpvue, kbone, or repo-specific abstraction.
- Check whether the repo handles platform differences through build targets, adapters, conditional compilation, runtime capability detection, or separate packages.
- For multi-platform work, list each required platform and the evidence that proves it.

## Config Files

Inspect relevant config before editing:

- WeChat native: `app.json`, `project.config.json`, `project.private.config.json`, `sitemap.json`.
- Alipay native: `app.json`, `mini.project.json`, plugin and extension config.
- Douyin/TikTok native: platform project config, `app.json`, permission and capability declarations.
- uni-app: `manifest.json`, `pages.json`, platform blocks.
- Taro: `config/index.*`, framework build config, per-platform config.
- Shared repos may also have env files, app id placeholders, CI build matrix, and generated files. Do not commit machine-local private config unless the repo already tracks it intentionally.

## Network Domain Allowlist + Regulatory Surface

Mini-program hosts enforce per-app HTTPS domain allowlists (request / socket / uploadFile / downloadFile / WebView business-domain). The underlying domains also carry regulatory obligations that often gate release more reliably than feature correctness:

- **Per-channel domain allowlist**: every domain the app calls (HTTP request, socket, file upload/download) AND every domain the embedded WebView opens MUST be pre-registered in the platform's mini-program management console; production-build calls to an unregistered domain are silently blocked at the host. Developer-tool "skip domain check" defaults mask this, so disable them in CI / pre-release smoke tests. List the allowlist in the release artifact and diff it on every config change.
- **ICP / regulatory filing (备案, registration with the regulator) — track two filings separately**: in mainland China, (1) every production **domain** serving a mini-program request typically requires its own ICP / related domain compliance filing bound to the operating entity; (2) the **mini-program / app itself** may additionally require platform APP/miniapp 备案 bound to the appid per the MIIT 2023 directive. For WeChat, new mini-program filing was required from 2023-09-01 onward; existing online mini-programs had a 2024-03-31 transition deadline. Do NOT conflate the two. Domain ICP status and appid platform-filing status are independent rows in the release artifact (filing number, bound entity, status, expiry where applicable), and either can block production traffic.
- **Privacy policy + SDK data inventory**: maintain a declared inventory of every collected field, invoked privacy-sensitive API, and third-party SDK behavior in the platform's privacy guideline / template document AND in the release artifact. For WeChat specifically, enable / check the privacy authorization config (e.g., `app.json` `__usePrivacyCheck__`) where applicable, but treat that flag as a developer-convenience switch, not the gate itself. The host activated the privacy-authorization framework platform-wide in a 2023 cutover, so a privacy-sensitive call can be gated even with the flag absent. The guideline declared in the platform management console is the source of truth: the reviewer compares the invoked privacy-sensitive APIs and SDK behavior against it. Under-declaration both fails review (a common rejection cause) AND breaks the runtime call (`scope is not declared in the privacy agreement` class error). Mirror the Review Policy Awareness matrix below for the SDK data inventory. The runtime handshake APIs and the states this skill must model live in the Capability Checklist → "Privacy authorization" below.
- **Industry-vertical resolution** (finance, medical, legal, AI/generated content, minors, payment): some categories require additional qualification documents (for example a category qualification, 类目资质, for finance or medical) on top of base ICP/备案. Resolve category and qualification needs at product-definition time, not at release time.

## CloudFunction / Cloud-Development Client Boundary

If the project uses a host's serverless backend (WeChat or Alipay 云开发, "cloud development", or cloud functions), the mini-program is only the **client** of those functions. Service shape and backend ownership stay with `software-architecture` / `platform-release-engineering` as appropriate:

- Treat the client SDK call (`wx.cloud.callFunction` / equivalent) like any other RPC endpoint. Give it a typed payload, and set timeout / retry / idempotency key per the High-Risk Finality rules in `contracts-and-state.md`. Map its error classes to the same surface as normal HTTP errors, and record the same scene / route / request-id fields for observability.
- Identity assumption: the host's automatic OpenID injection into cloud-function context is convenient but is NOT a substitute for the project's session-epoch identity tuple. Sensitive mutations still bind to the full identity tuple (`bound-account`, `tenant`, `session-incarnation`, `permission-scope-hash`), which is verified server-side, not to the host OpenID alone.
- Function permission policy, database security rules, payment callback validation, rate-limit / quota, and cron / scheduled-trigger config stay with the backend / serverless owner. Do not duplicate that logic into the client.

## Startup Performance Config

Cold-start time is a host-measured quality signal and a common reason a mini-program feels slow on low-end devices. Two low-code host-config levers are worth evaluating before hand-tuning code, but both change behavior. Do not enable either as a default without a baseline startup measurement and regression evidence for the affected flows:

- **Lazy code injection (按需注入)** (`app.json` `"lazyCodeLoading": "requiredComponents"` on WeChat; verify the host-specific equivalent on others): the host injects only the custom components and page code the current page actually uses, instead of evaluating every registered component at startup. This can materially cut startup work with no code change, but it changes *when* component code runs. Re-test pages that relied on eager evaluation: a component referenced only dynamically, or an app-launch side effect expected from an otherwise-unused component, can break.
- **Initial rendering cache (初始渲染缓存)**: the host shows the cached first render immediately on next entry while real data reloads, which trades space for time. On WeChat, the `initialRenderingCache` page config is a mode, not a boolean. `"static"` caches only the static parts of the first render. `"dynamic"` additionally caches a snapshot the page supplies via `this.setInitialRenderingCache(data)`, and clearing it requires `this.setInitialRenderingCache(null)`. Use `static` for pages with a stable, identity-agnostic first-screen skeleton. Do NOT cache (especially via `dynamic` with real data) a first screen that contains any identity-specific, tenant-specific, personalized, regulated, or otherwise sensitive visible data, even one field such as avatar, nickname, phone suffix, balance, status, or count. A cached first render of the previous account's screen is both a UX bug and a privacy leak after account switch. When such a page is cached at all, explicitly clear the cache on logout / account switch before the next account can view it. Pair this with the storage-namespacing / account-switch rules in `contracts-and-state.md`.

These config keys use WeChat's names; confirm the equivalent key and behavior before applying to Alipay / Douyin / Baidu. Set the startup-time budget + regression gate through `testing-strategy` (the gate belongs to its performance budgets). This skill still blocks mini-program completion until the target-specific build/runtime evidence and the smoke test of the affected pages are present; `testing-strategy` owns budget design and test-layer selection, but it cannot waive this skill's runtime-evidence gate. This reference owns the config recipe and its correctness caveats.

## Capability Checklist

For every capability, define success, cancel, denial, unsupported, timeout, and recovery behavior:

- Privacy authorization (WeChat privacy framework) is a precondition gate in front of the privacy-sensitive capabilities below, distinct from each capability's own permission state. The user-privacy-protection guideline governs geolocation, camera/album, profile, phone, clipboard read, and similar `scope`-gated calls, and the host enforces it independently of the `__usePrivacyCheck__` flag.
  - Runtime contract (WeChat API shape): `wx.getPrivacySetting` returns `{ needAuthorization, privacyContractName }`. This tells whether an authorization step is still needed; it is NOT a plain "user agreed" boolean. `needAuthorization: false` can mean prior agreement OR that no privacy collection is declared, so do not read `false` as proof the user consented or as proof a scope is declared. `wx.requirePrivacyAuthorize` proactively triggers the agreement ahead of a sensitive call. `wx.onNeedPrivacyAuthorization` registers a handler that fires when a sensitive API is invoked without prior agreement, and the app resolves agree / disagree. `wx.openPrivacyContract` opens the guideline page.
  - **Call placement**: invoke `wx.requirePrivacyAuthorize` only inside a user-initiated path that is about to call a declared privacy-sensitive API. Do not run it at app launch or as a blanket global entry gate; prefer handling `onNeedPrivacyAuthorization` around the actual sensitive path.
  - States to model: already-agreed (the call proceeds without a popup; do not re-prompt), needs-authorization (the handler fires, and the app must surface the agree/disagree UI before the call can proceed), user-disagrees (the sensitive call fails; render an explicit denied/recovery state, never a frozen spinner), and scope-not-declared (the call fails with a `scope is not declared in the privacy agreement` class error; the fix is declaring the scope in the console's privacy guideline, not a code change). The declaration inventory itself lives in the "Privacy policy + SDK data inventory" bullet above.
  - **Two independent gates**: passing privacy authorization does NOT grant the capability. Location / camera / album still run their own permission / denial / settings-handoff flow (see those bullets below), so model the privacy-agreement gate and the per-capability permission gate separately.
  - Multi-platform note: this is the WeChat contract. Alipay / Douyin / Baidu have their own privacy-authorization mechanisms. Do not assume the WeChat API names or flow carry over; verify each host's current API before reusing this recipe.
- Login/session: code exchange, session renewal, expired login, silent retry limits, logout cleanup.
- User profile and phone: authorization copy, bind/unbind state, declined permission, stale bound data.
- Payment: create the order with server-enforced business-key idempotency, and persist the pending state before you invoke payment. Define the payment invocation, cancel (treat as non-final until the backend confirms), failure, duplicate tap, and callback reconciliation. Require **blocking cold-start / page-show reconciliation against backend before enabling a new attempt**, and reconciliation on re-login if identity changed mid-flow.
- Share and scene entry: treat scene/share/QR params as untrusted input. Parse them against a schema, have the server authorize the referenced target against the current identity, and require backend-issued share tokens that are TTL-bounded and replay-protected for any unlock, attribution, or capability-granting flow. Client-side attribution is not the final source of truth. Track expired target, missing permission, and identity-mismatched scene as explicit states.
- Subscribe messages: template availability, user choice, denied state, repeated request policy.
- Camera/album/file/scan: permission, compression, upload, cancel, unsupported device, background interruption. Uploads that cannot be canceled mid-flight must reconcile on next entry rather than mutating UI from a stale callback.
- Location: temporary denial, permanent denial, settings handoff, stale coordinates, privacy copy.
- Treat WebView/plugin/bridge as a security boundary. The initial allowlist is not enough: once the page navigates, redirects, or executes XSS, an allowed origin can keep invoking the bridge. Contract:
  - strict HTTPS origin + path allowlist (an allowed domain with an open redirect is not safe — pin path or use signed routes);
  - nonce / handshake bound to `(webview-instance, current-route, session-epoch)` and **re-issued on every navigation**;
  - origin + path **revalidated on every inbound message**, not only at handshake; route-level opt-in alone lets a compromised allowed page reuse the opt-in across actions;
  - per-message capability invocation requires a **server-signed capability grant** scoped to the **full identity + session tuple**: `(route, action, session-incarnation, user, tenant, bound-account, permission-scope-hash, webview-instance, short-expiry)`. The `session-incarnation`, `bound-account`, and `permission-scope-hash` are mandatory. Without them, an unexpired grant survives a permission downgrade or bound-account switch, and the compromised page can keep invoking what the user no longer has rights to;
  - **offline / outage contract** for the signing dependency: pre-mint a short-lived bundle of grants for the capabilities the route's first interaction needs, and ship them with the route transition (still scoped + short-expiry). On a weak network / during a backend outage, additional grants fail closed (bridge disables those capabilities with explicit "unavailable" UX). Never cache grants on the client beyond the pre-minted short-lived window, and never bypass signing because the backend is slow;
  - payload schema validation on every message;
  - timeout per message;
  - teardown on `useDidHide` / `useUnload` revokes outstanding grants.

  Treat the embedded page as adversarial input even when it is "your own" H5.
- Clipboard/open setting/open document: explicit user intent, privacy-safe copy, unsupported or failed invocation.

## Review Policy Awareness

- Treat platform review rules as product constraints, not after-the-fact release issues.
- For every review-sensitive area touched by a release, record the **current official platform-policy doc URL + date** read. Platform-policy text (especially around payments, AI/generated content, financial advice, medical/legal, minors, privacy collection) changes faster than skill rules; "I remember the rule was X" is not evidence.
- Per-platform review matrix that every release passes:

  | Dimension | What the matrix records |
  |---|---|
  | Permission timing | Each permission (location, camera, album, phone, profile, file, scan) is requested only at the user action that needs it; nothing collected on app launch. |
  | Privacy disclosure | Privacy policy URL, last-reviewed date, mapping from each collected field to a policy clause, account-deletion path declared. |
  | Account deletion | Reachable from a route that is not buried, second-confirmation copy, server + storage purge tested, post-deletion landing state. |
  | Minors / sensitive demographic | Age gate or compliance carve-out, restricted-feature handling, parental consent if required. |
  | SDK data inventory | Every third-party SDK named with what data it collects, purpose, opt-in or opt-out state, and whether the SDK auto-collects on load. |
  | Sensitive copy | Payment, financial, medical, legal, AI/generated-content wording reviewed against current policy; forbidden claims removed. |
  | Generated content | UGC moderation path, AI-output disclaimer, takedown route, audit trail. |
  | Reviewer evidence | Test data, accounts, capability sandbox path stored in the **release artifact**, not in this skill or shared references. |

- Keep reviewer-visible test data, feature flags, and account instructions outside shared skills; store them only in the owning repo or release artifact.

## Framework Config, Subpackages, Route-API Match, And `setData` Budget

- For Taro: locate `app.config.ts` / `app.config.js` (route + tab + subpackage + permission registration), per-page `*.config.ts`, `config/index.ts` (build config), `project.config.json` / `project.private.config.json` (WeChat target), `project.alipay.json` (Alipay target), `project.tt.json` (Douyin target) and similar per-target project config files, and the Taro plugin pipeline. `mini.project.json` is the native-Alipay project config, not the Taro Alipay project config.
- For native miniapp: WeChat uses `app.json` + `project.config.json` + `sitemap.json` + `ext.json` (plugin/extension); Alipay uses `app.json` + `mini.project.json`; Douyin/Baidu use their own platform project files. `manifest.json` + `pages.json` is the uni-app layout, not the native one; only include it when the repo is uni-app. Also inspect package config, build scripts, and CI jobs as applicable.
- For Taro: do not import `react-dom` or call real browser-only APIs (`document.*` mutation, `window.*` mutation, `requestAnimationFrame`, `IntersectionObserver`/`ResizeObserver`/`MutationObserver`, browser layout APIs) in code that compiles to a mini-program target. Use Taro's cross-platform equivalents (`Taro.createSelectorQuery`, `Taro.nextTick`, lifecycle hooks). Taro 3 ships an emulated DOM that tolerates some neutral usage, but treat real-browser-only APIs as H5-only and isolate them behind the `h5` target (`*.h5.tsx`, capability adapter, or `process.env.TARO_ENV === 'h5'` in adapter code).
- Respect miniapp package limits, subpackage loading, preloading, image/font budgets, cold-start performance, and first-screen loading. For Taro, every subpackage page must be declared in `app.config.ts` `subPackages`; otherwise `Taro.navigateTo` / `Taro.switchTab` to it fails at runtime. Subpackage preload (`preloadRule` / `Taro.preloadSubpackage`) is a performance optimization, not a navigation prerequisite. Verify routing works without preload and that the loading/transition state is acceptable, then add preload as needed.
- Using the right API for each route is a static rule, not something to hope for at runtime. `tabBar.list` pages must live in the main package, and only `Taro.switchTab` may target them. Subpackage pages are reached via `Taro.navigateTo` / `redirectTo` / `reLaunch`. Calling `switchTab` on a non-tab page or `navigateTo` on a tab page fails silently or at runtime. Wrap routing in a typed helper that knows each page's route class. Model the cold subpackage-download path (network slow / failed): show loading, handle the `fail` callback, and allow retry and going back as a fallback. Do not leave the user with a tap that does nothing.
- Do not push large or high-frequency `setData` payloads across the logic↔render bridge. `setData` serializes its payload from the logic thread to the render thread on every call, so a multi-hundred-KB payload or a per-scroll-tick / per-keystroke call janks rendering, and the host drops an oversized call (WeChat documents a per-`setData` size limit on the order of 1 MB — confirm the exact current value in the platform docs). Send only the changed fields via data-path keys (e.g. `this.setData({'list[3].done': true})`), not the whole list; throttle/debounce high-frequency updates; and page or virtualize long lists rather than re-pushing the full array. (Source: WeChat's mini-program performance guide on `setData` size and call frequency; the current official documentation decides. Taro `setState` compiles to `setData`, so the same limit applies.)
