# iOS Dev

## Architecture

- Use SwiftUI for new UI when the repo supports it; keep UIKit work behind clear boundaries when the repo or platform feature requires UIKit.
- Compose screens from small views, but keep durable state and side effects outside leaf views.
- Use State, Binding, Observable-style objects, environment, and model ownership deliberately. The source of truth should be obvious.
- **For new code on iOS 17+, prefer the `@Observable` macro (Observation framework) over `ObservableObject` + `@Published`.** `@Observable` tracks which properties each view reads, so fewer views are invalidated and rebuilt. To migrate, drop the `@Published` wrappers and switch `@StateObject` to `@State`. Keep `ObservableObject` only where (a) targets older than iOS 17 must be supported, or (b) existing Combine pipelines on `@Published` properties are load-bearing. `@Observable` does not expose Combine publishers, so a refactor must replace those pipelines.
- Keep URLSession/API clients, persistence, permissions, notifications, and native SDK calls isolated behind services or protocols.
- Use async/await where it fits the repo; preserve cancellation and main-actor boundaries. **Swift 6 strict concurrency** (the compiler enforces `Sendable` and actor isolation) is opt-in on Swift 5 / Swift 6 compilers. Enabling it surfaces real data-race bugs, but it requires explicit `nonisolated` / `@MainActor` annotations across the codebase. Turn it on incrementally, one target at a time, not all at once.

## App And Platform Behavior

- Treat scene lifecycle, app restore, push/deep-link entry, background execution, files/media, share sheet, biometrics, and in-app purchases as platform contracts.
- Model unavailable capabilities, denied permissions, interrupted tasks, expired sessions, and offline state explicitly.
- Keep schemes, configurations, signing, entitlements, Info.plist changes, and store-sensitive capabilities reviewable.
- **Runtime permission UX (TCC) is separate from the Privacy Manifest gate**:
  - Every TCC-gated capability (Camera / Photos / Microphone / Location / Contacts / Calendars / Reminders / FaceID / Bluetooth / LocalNetwork / Tracking) MUST have a clear, specific `NS<Capability>UsageDescription` string in Info.plist that explains the user-visible purpose. Apple rejects vague / generic strings.
  - The app must also model the four states explicitly: not-yet-asked / granted / denied / restricted. When permission is denied, provide a Settings-app deep link (`UIApplication.openSettingsURLString`).
  - The Privacy Manifest declares what IS collected; usage strings and state handling are what the user sees of it at runtime.
- **Sign in with Apple (`ASAuthorization`) for App Store Review Guideline 4.8**: apps that offer third-party social login (Google / Facebook / etc.) must also offer an equivalent login option that respects privacy. Sign in with Apple satisfies the requirement, but the rule asks for "another login service with these features", not literally for the Apple SDK. When using `ASAuthorization`, handle the credential-revoked state on app launch (`getCredentialState`) and the relay-email path (Apple proxies the user's real email), and provide an explicit account-deletion path that the user can find without contacting support.
- **Privacy Manifest (`PrivacyInfo.xcprivacy`) — App Store Connect gate since 2024-05-01**:
  - The app bundle MUST ship a privacy manifest that declares (a) the collected data types per Apple's taxonomy, (b) required-reason API usage (file timestamp / system boot time / disk space / active keyboards / `UserDefaults`), and (c) tracking domains, if any.
  - Every third-party SDK on Apple's named "commonly used SDKs" list MUST ship its own privacy manifest. When the SDK is delivered as a binary dependency, the binary must also be code-signed.
  - Apple enforces this at App Store Connect submission, not at local `xcodebuild archive`: a missing manifest fails the submission, not the local build. The check therefore belongs in the pre-submission CI / dependency-upgrade checklist; do not leave it until submission time.

## Theme And Brand Color

Shared design discipline lives in `product-ui-ux-design/references/multi-project-token-consistency.md`; consult it before applying the iOS-specific implementation rules below.

- **The color asset in the Xcode scaffold is empty by default**: a freshly generated iOS project ships `Assets.xcassets/AccentColor.colorset/Contents.json` with `colors: [{ idiom: "universal" }]`. There is no `color.components` field, so the asset resolves to the system default. An app that leaves `AccentColor` empty AND has no other brand-color asset / theme module renders system blue throughout. Audit signal: an empty `AccentColor.colorset` and no other named brand color asset mean that the app has no native brand theme.
- **Brand color must live in the asset catalog or a typed token module, not in scattered hex literals**: define brand colors as named entries in `Assets.xcassets` (color sets with light + dark variants and per-display-gamut variants where relevant) OR as a Swift constant module (`enum BrandColor { static let primary = Color(hex: ...) }`). Per-view `Color(red:..., green:..., blue:...)` literals duplicate the brand color and silently diverge.
- **Vendor-default literal leak in custom theme** (cross-stack rule): system-default colors that were typed deliberately into the brand layer (`UIColor.systemBlue` / `Color.blue` as a brand color, Material defaults copied from cross-platform code, Apple HIG sample palette values) fall under the shared anti-pattern in `multi-project-token-consistency.md`. To detect them, look for any literal in the brand-color asset or token module that matches a known system / vendor default. The shared rule puts each hit in one of three classes. Replace a **leak** with the brand token. Keep **deliberate documented reuse** with a rationale comment. Where the brand role independently resolves to the same hex (**legitimate convergence**), keep the color but reference the brand token, not the literal.

### WebView-wrapper iOS shells

An iOS app is a **hybrid WebView shell** if its main product flows are hosted in a `WKWebView` inside a thin shell of native helper screens (`AppDelegate`, network, photo upload, image picker, network-error fallback, splash, settings). The audit verdict is per-surface, not per-app. For WebView-hosted product flows, the brand audit goes to the loaded web app. Native-owned shell screens (splash, login, settings, offline / network-error fallback, permission prompts, photo upload modal chrome, status-bar / safe-area chrome, deep-link landing) are audited as native surfaces with normal three-layer evidence.

- Detection signals: the app has very little Swift source for its feature scope, loads its primary content into `WKWebView`, and depends on a JS bridge (`WebViewJavascriptBridge`, `WKScriptMessageHandler`-based bridge). It has no SwiftUI / UIKit screen classes for product features, only infra: `AppDelegate`, `Network`, `PhotoUpload`, `ImagePicker`, `NetworkErrorView`.
- Audit verdict is **per-surface, not per-app**. WebView-hosted product flows → `native-theme: not-applicable (webview-hosted, brand audited via loaded URL)`. Native-owned iOS surfaces in the SAME app (splash, login, settings, offline / network-error fallback, permission prompts, photo upload modal chrome, status-bar / safe-area styling, deep-link landing) → `audit native brand tokens normally`. A whole-app `not-applicable` verdict is wrong whenever the iOS shell ships ANY native screen with brand-relevant chrome.
- Wrapper-specific native concerns: JS-bridge auth and the URL allowlist, WebView file/camera permission plumbing (`UIImagePickerController` integration, `Photos` permission), safe-area and status-bar styling under the WebView, and deep-link handoff into the loaded URL. They also include the branding of the native error / offline fallback view, which the user sees when the WebView fails, and any native modal flows (photo upload, login bridge) whose chrome belongs to the iOS app, not the web. All of these still need native brand attention even when the main visual brand lives in the web app.

## Data Persistence

- **SwiftData (iOS 17+) is the default for a niche, not for every app**: SwiftData is appropriate for new SwiftUI-native modules with a light schema, simple migrations, and no need to sync the schema across platforms. For apps with complex migrations, server-synced schemas, audit / history requirements, or large legacy Core Data models, Core Data (or a hand-rolled SQLite layer behind a service) remains the safer choice; SwiftData is still adding history / custom store / inheritance capabilities. When mixing both, the Core Data and SwiftData schemas must stay in lockstep (`NSManagedObjectModel` materialization is required for new SwiftData fields).
- **Keychain for credentials and secrets**; `UserDefaults` for non-sensitive preferences only. Cross-process sharing requires explicit entitlements. To share credentials across sibling apps / extensions, use `keychain-access-groups` (Keychain access groups). For a shared container / shared `UserDefaults(suiteName:)` for widgets / extensions / sibling apps, use `com.apple.security.application-groups` (App Group identifiers). Use sparingly and clear on logout. Storing tokens in `UserDefaults` / file is a security finding regardless of obfuscation.

## Capability Contracts

For each platform capability the app uses, model success / cancel / denial / unsupported / timeout / recovery explicitly. The mini-program skill enforces the same axes, but Apple has a separate contract for each capability:

- **APNs / UserNotifications (`UNUserNotificationCenter`)**: cover registration, device token retrieval and token rotation; the authorization status (provisional / authorized / denied / ephemeral); foreground presentation options; and the deep-link payload schema. Also cover silent push (`content-available`) for background refresh, `UNNotificationServiceExtension` for payload mutation, and the boundary between APNs and a third-party push provider.
- **WidgetKit** (iOS 14+): use it when there is a clear glanceable use case (calendar / status / metric snapshot). `TimelineProvider` returns entries; keep the timeline budget realistic. Widgets read from the App Group / shared container, not from the main app's `UserDefaults`.
- **Live Activities / ActivityKit (iOS 16.1+)**: use them only for genuinely ongoing real-time state (delivery / live game / call / countdown). **Dynamic Island is hardware-specific**: iPhone 14 Pro / 14 Pro Max and later supported models, Pro or not. Never hardcode a model list. `ActivityAuthorizationInfo` tells whether the person allows Live Activities, not whether the device has a Dynamic Island, so design the Lock Screen presentation first; it is what every other device shows. Apple enforces limits on duration and data-update frequency, and 4KB payload caps.
- **App Intents (iOS 16+, evolving 17+/18+)**: in new apps, use them instead of SiriKit + manual Shortcuts donation. Expose discrete, user-meaningful actions for Spotlight / Shortcuts / Siri / Focus / Controls / widgets. Do NOT model complex transactional flows here.
- **AVFoundation / AVPlayer / AVCaptureSession**: required for video / audio / capture. Handle the `AVAudioSession` category and interruptions (call / Siri / other audio), and the failure / stall / preroll states of `AVPlayerItem`. For background playback, enable the Background Modes capability with `UIBackgroundModes=audio` in Info.plist AND set the matching `AVAudioSession.Category` (e.g., `.playback`).
- **MapKit / CoreLocation**: bind to TCC (precise vs reduced accuracy, when-in-use vs always); explain background-location usage in the usage string; respect battery — request the lowest accuracy that works.

## Dependencies

- **Swift Package Manager is the default for new Apple-platform dependencies**: `Package.swift` is integrated into Xcode, and every recent Apple-shipped framework / WWDC sample uses SPM. CocoaPods entered maintenance mode in 2024; the public CocoaPods Trunk / Specs repository has been read-only since December 2026 ([announcement](https://blog.cocoapods.org/CocoaPods-Specs-Repo/)): existing pods still install, but no new versions, including security fixes, arrive through it. For each remaining pod, find where its maintainer now publishes updates and move the ones that matter for security first. New code should not introduce CocoaPods; existing CocoaPods projects migrate at their own pace, backed by test evidence.
- **Binary SDKs (XCFramework) need three checks** before adoption: (1) the signature: Xcode 15+ verifies the signing identity of a signed SDK. Fail fast if the signature is missing or untrusted; (2) the Privacy Manifest is present if the SDK is on Apple's "commonly used SDKs" list (App Store Connect submission gate); (3) the per-architecture slices match the app's deployment matrix (arm64 / arm64e / x86_64 simulator).

## Tests And Verification

- Unit test models, reducers/view models, API clients with fakes, persistence boundaries, validation, mapping, and error handling.
- UI tests should assert expected elements and outcomes for critical flows.
- Use previews for fast inspection, but do not treat a preview as proof of runtime integration.
- Verify dynamic type, VoiceOver labels/order, contrast, safe areas, keyboard behavior, and localization-sensitive layout when a change touches them.
- **Swift Testing (Xcode 16+) vs XCTest**: Swift Testing is the right default for new test code in Xcode targets that support it, with its `#expect` / `#require` macros, parameterized tests, parallel execution by default, and cross-platform support. XCTest remains valid for UI tests (`XCUITest`) and legacy suites. The two coexist in the same target, so migrate incrementally; do not rewrite.
- **Mocking discipline**: prefer a protocol plus a hand-written fake for adapter / network / persistence boundaries; the dependency graph is clearer and no codegen is needed. Code-generated mocks (`Mockingbird` / `Cuckoo` / `Sourcery` / `MockoLo`) are appropriate only when the protocol surface is large (10+ methods) AND the test suite already depends on codegen. Do not introduce a mock framework for small new surfaces.

## Performance

- Keep launch initialization fast; defer noncritical work until after the initial UI.
- Watch main-thread work, large view recomputation, image decoding, memory pressure, and list scrolling.
- Use Instruments or Xcode diagnostics for suspected performance defects.
- **MetricKit (`MXMetricPayload`) for production observability**: Apple aggregates metrics daily (crash diagnostics, hang diagnostics, app launch / responsiveness / disk / memory / energy / animation / network metrics) and delivers the payload to the app via `MXMetricManagerSubscriber`. Subscribe early in the app lifecycle, and forward the payload to the crash backend (per the `mobile-quality-release.md` symbolication gate). MetricKit fills the gap between user-reported issues and crash reports for perf regressions that do not crash the app (hang / slow launch / energy).

## Simulator Runtime Verification

- iOS simulator setup: do not treat a successful platform download as proof that Xcode can build.
  - Verify runtime registration and destination discovery with `xcrun simctl list runtimes -j`, `xcrun simctl runtime list`, and `xcodebuild -showBuildSettings -destination ...`. When storyboard or asset compilation fails, also use a minimal `xcrun ibtool` reproduction.
  - If Xcode reports that the iOS platform is not installed while `simctl runtime list` shows duplicate or unusable runtime images, remove only the unusable duplicates with `xcrun simctl runtime delete`. Then run `xcrun simctl runtime scan-and-mount` and recheck before changing app code.
