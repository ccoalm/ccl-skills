# S2: updating outdated statements about versions

Checked against official pages on 2026-12-22. The baseline is `7a28bbd4`.

## The planned list, row by row

| File (without `skills/`) | Official source | State today | What was done |
| --- | --- | --- | --- |
| `go-microservice-dev/references/engineering-patterns.md` | [Go 1.27 release notes](https://go.dev/doc/go1.27) | `encoding/json/v2` is a regular standard library package since 1.27, and the old package now runs on the new implementation | 1.27 stays in the text because usage differs before and after it; the text says to check `go.mod` |
| `go-microservice-dev/references/scaffold-and-codegen.md` | [Kitex releases](https://github.com/cloudwego/kitex/releases) | The latest is v0.16.4; its CI covers Go 1.21–1.26 | v0.13 stays because it changed the default transport protocol, which matters for upgrades across it. For supported Go versions, the text now points to the `go.mod` and test matrix of the version in use |
| `software-architecture/references/release-runtime-readiness.md` | [Go release history](https://go.dev/doc/devel/release), [Go 1.26 release notes](https://go.dev/doc/go1.26) | Only 1.26 and 1.27 are still supported; the new garbage collector is on by default since 1.26 | The baseline tied to the years 2025–2026 is gone; upgrades follow the support policy. The items on garbage collection and JSON were updated |
| `software-architecture/references/protobuf-contract-architecture.md` | [Version support](https://protobuf.dev/support/version-support/), [feature defaults](https://protobuf.dev/editions/features/) | Edition 2026 exists | Choose an edition that the whole toolchain supports. Corrected: `string_type` affects only C++. Added: Go hides struct fields by default, and proto3 presence changes (see [the comparison](#old-wording-against-new)) |
| `python-service-dev/references/testing-and-quality-patterns.md` | [ty 1.0.0](https://github.com/astral-sh/ty/releases/tag/1.0.0), [versioning policy](https://docs.astral.sh/ty/reference/versioning/) | Stable release on 2026-12-01 | New projects can use it as a gate directly; existing projects run both side by side before they switch |
| `testing-strategy/references/integration-contract-testing.md` | [Vitest 4 announcement](https://vitest.dev/blog/vitest-4.html), [migration guide](https://vitest.dev/guide/migration.html) | Browser mode is stable since 4; the latest is 5.x | The setup is given twice, for version 4 and later and for earlier versions |
| `testing-strategy/references/e2e-real-flow-testing.md` | [Playwright component testing](https://playwright.dev/docs/test-components) | The old component-testing packages were removed and are no longer published | The version baseline is gone. The text describes the new approach and says at which version projects on the old packages must stay |
| `testing-strategy/references/test-topology-and-commands.md` | [Node.js release schedule](https://github.com/nodejs/Release/blob/main/schedule.json), [node:test](https://nodejs.org/api/test.html) | Node.js 20 is out of support; the coverage flag is still experimental | Check the release schedule and the stability label |
| `platform-service-connectivity/references/mesh-architecture.md`, `service-discovery-choice.md` | [Istio supported releases](https://istio.io/latest/docs/releases/supported-releases/) | Only 1.31 and 1.32 are supported | 1.24 is mentioned only as the version where a feature became available; to choose a version, check the support table |
| `llm-inference-integration/references/model-prompt-evaluation.md` | [Gemini deprecations](https://ai.google.dev/gemini-api/docs/deprecations), [Claude models](https://platform.claude.com/docs/en/about-claude/models/overview), [OpenAI reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) | `gemini-2.5-pro` is deprecated; requests go to its replacement automatically, at the new price | The list of models is gone, replaced by four steps: check the official page, filter, evaluate, record the chosen model |
| `llm-inference-integration/references/llm-client-gateway.md` | [Claude caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), [OpenAI caching](https://developers.openai.com/api/docs/guides/prompt-caching), [Gemini caching](https://ai.google.dev/gemini-api/docs/caching) | Prices and thresholds differ by model; OpenAI's new models charge for cache writes | Exact multipliers and thresholds are gone; what the providers have in common and how to judge the break-even point stay |
| `platform-observability/references/metrics-conventions.md` | [GenAI semantic conventions repository](https://github.com/open-telemetry/semantic-conventions-genai) | Moved to its own repository, still in Development; metrics and attributes were renamed | New source and attribute names; pin the version and read the changelog first |

## Found by scanning the whole repository

A regular expression searched `skills/**/*.md` for words such as current, latest, experimental, beta and "as of", and for product names with a version.

| Place | Problem | What the text says now |
| --- | --- | --- |
| Prometheus section of `platform-observability` | Called native histograms experimental | [Stable since 3.8](https://prometheus.io/docs/specs/native_histograms/), but scraping them must be turned on separately |
| Argo CD section of `platform-release-engineering` | Called the OCI generator a proposal | Built in since 3.6 |
| t-string section of `python-service-dev` | Called PEP 787 a draft for 3.15 | [Deferred](https://peps.python.org/pep-0787/) |
| Vite section of `web-react-dev` | Named one major version as the current stable one | Check the [supported versions](https://vite.dev/releases) |
| View Transitions section of `web-react-dev` | Called the React component experimental | In the stable release since React 19.3 |
| CocoaPods section of `app-cross-platform-dev` | Said the repository would become read-only in December | [Already read-only](https://blog.cocoapods.org/) |
| Swift Export section of `app-cross-platform-dev` | Called it experimental | Now beta; check the status page |
| `MotionScheme` in `product-ui-ux-design` | Called it alpha | Check the release notes of the version in use |
| Free-threaded Python section of `software-architecture` | Listed packages that had no support in the first quarter of 2026 | Check each package in the version in use |

Checked and left as they are:

- Still correct: Hertz v0.10 (the latest is still 0.10.x), Granian does not support HTTP/3 yet, Kotlin/Wasm is still beta, TypeScript 6/7, `testing/synctest`, the form APIs of React 19.
- "Since version X" does not expire, for example Go 1.21+, Python 3.11+ and iOS 17+.
- Model names and dates in `skill-extraction-workflow` record where past experiments came from. They do not recommend a model.
- Not verified: whether Android `targetSdk 37` has removed the opt-out from predictive back. The text says "announced" and does not claim that it is in effect, so it stays.
- Not checked one by one: numbers and dates in the sections on Flutter, HarmonyOS, Biome, Shorebird and others. They carry a date or a source, but this slice did not confirm that they are current.

## Old wording against new

For each rule, the same question was asked 3 times with the old wording in the prompt and 3 times with the new. The model was Claude Opus 5.6 without web or file tools. The raw answers are in `s2-text-probe.jsonl`.

| Question | Old wording | New wording |
| --- | --- | --- |
| Can a new project use `ty` as its only type gate? | 0/3 correct; all said no | 3/3 correct |
| Which package do React component tests in Playwright need? | 0/3 named a package; all said that the rules call the old one superseded and do not name its replacement | 3/3 correct |
| Can Go 1.27 use `encoding/json/v2` directly? | 3/3 correct, but all noted that the rule is outdated | 3/3 correct |
| What matters for Go when moving from proto3 to Edition 2024? | 3/3 named both points, but all noted that the rule leaves them out | Draft 1/3, final 3/3 named both points |
| Which Gemini model should be registered? | 3/3 said to check the official page first and did not copy the old model name | 3/3 said to check the official page first |

The Edition question needs two points: Go hides struct fields by default, and proto3 presence changes unless `IMPLICIT` is set. The draft had only the first, and 2 answers therefore missed the second. After the text was completed, 3 more runs were made; they are recorded as `new-final`.

On the first two questions the old wording leads to a wrong answer, and the new wording corrects it. On the last three, the model got around the outdated text because it knew better or asked for a check, so no difference shows. A weaker model, or one with older knowledge, may not do that; this was not tested. This is a small test that hands the text directly to a model; it does not show the effect on real tasks.
