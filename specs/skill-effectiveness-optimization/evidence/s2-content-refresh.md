# S2 内容更新记录

2026-12-22 对照官方页面核对。基线是 `7a28bbd4`。

## 清单逐行处置

| 文件（省略 `skills/`） | 官方来源 | 现状 | 处置 |
| --- | --- | --- | --- |
| `go-microservice-dev/references/engineering-patterns.md` | [Go 1.27 发布说明](https://go.dev/doc/go1.27) | `encoding/json/v2` 从 1.27 起是正式包，旧包也改由新实现支撑 | 保留版本号，因为 1.27 前后做法不同；写明按 `go.mod` 判断 |
| `go-microservice-dev/references/scaffold-and-codegen.md` | [Kitex 发布页](https://github.com/cloudwego/kitex/releases) | 最新是 v0.16.4，持续集成覆盖 Go 1.21–1.26 | v0.13 改了默认传输协议，跨过它的升级仍要知道，所以保留；Go 支持范围改成查所用版本的 `go.mod` 和测试矩阵 |
| `software-architecture/references/release-runtime-readiness.md` | [Go 发布历史](https://go.dev/doc/devel/release)、[Go 1.26 发布说明](https://go.dev/doc/go1.26) | 只有 1.26 和 1.27 还受支持；新垃圾回收器从 1.26 起默认开启 | 去掉年份基线，改为按支持策略安排升级；更新垃圾回收器和 JSON 两条 |
| `software-architecture/references/protobuf-contract-architecture.md` | [版本支持](https://protobuf.dev/support/version-support/)、[特性默认值](https://protobuf.dev/editions/features/) | 已有 Edition 2026 | 改为按整条工具链都支持的版本来选；更正 `string_type` 只影响 C++；补上 Go 字段默认隐藏和 proto3 的 presence |
| `python-service-dev/references/testing-and-quality-patterns.md` | [ty 1.0.0](https://github.com/astral-sh/ty/releases/tag/1.0.0)、[版本策略](https://docs.astral.sh/ty/reference/versioning/) | 2026-12-01 发布正式版 | 新项目可直接用作门禁；已有项目先并行对比，再切换 |
| `testing-strategy/references/integration-contract-testing.md` | [Vitest 4 发布说明](https://vitest.dev/blog/vitest-4.html)、[迁移指南](https://vitest.dev/guide/migration.html) | 浏览器模式从 4 起稳定，最新是 5.x | 按已安装的主版本分两种写法 |
| `testing-strategy/references/e2e-real-flow-testing.md` | [Playwright 组件测试](https://playwright.dev/docs/test-components) | 旧组件测试包已移除，不再发布 | 去掉版本基线；写明新做法和旧项目停在哪一版 |
| `testing-strategy/references/test-topology-and-commands.md` | [Node.js 发布计划](https://github.com/nodejs/Release/blob/main/schedule.json)、[node:test](https://nodejs.org/api/test.html) | Node.js 20 已结束支持；覆盖率参数仍是实验特性 | 改为查发布计划和稳定性标记 |
| `platform-service-connectivity/references/mesh-architecture.md`、`service-discovery-choice.md` | [Istio 支持版本](https://istio.io/latest/docs/releases/supported-releases/) | 只支持 1.31 和 1.32 | 1.24 只作为功能可用的起点；选版本改为查支持表 |
| `llm-inference-integration/references/model-prompt-evaluation.md` | [Gemini 弃用页](https://ai.google.dev/gemini-api/docs/deprecations)、[Claude 模型页](https://platform.claude.com/docs/en/about-claude/models/overview)、[OpenAI 推理指南](https://developers.openai.com/api/docs/guides/reasoning) | `gemini-2.5-pro` 已弃用，请求会自动转到替代模型并按新价计费 | 删掉模型名单，改为“查页面、筛掉、评测、登记”四步 |
| `llm-inference-integration/references/llm-client-gateway.md` | [Claude 缓存](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)、[OpenAI 缓存](https://developers.openai.com/api/docs/guides/prompt-caching)、[Gemini 缓存](https://ai.google.dev/gemini-api/docs/caching) | 价格和门槛因模型而异；OpenAI 新模型对写入收费 | 删掉具体倍率和门槛，保留共同规律和回本判断 |
| `platform-observability/references/metrics-conventions.md` | [GenAI 语义约定仓库](https://github.com/open-telemetry/semantic-conventions-genai) | 已搬到独立仓库，仍是 Development，指标和属性有改名 | 换来源，更新属性名，要求锁版本并先看变更记录 |

## 清单以外，全仓扫描时一起处置

用正则扫描 `skills/**/*.md` 里的“当前、最新、实验、Beta、截至某日”等说法和带版本号的产品名。

| 位置 | 问题 | 处置 |
| --- | --- | --- |
| `platform-observability` 的 Prometheus 段 | 说原生直方图仍是实验特性 | [3.8 起稳定](https://prometheus.io/docs/specs/native_histograms/)，抓取要单独打开 |
| `platform-release-engineering` 的 Argo CD 段 | 说 OCI 生成器还在提案 | 3.6 起自带 |
| `python-service-dev` 的 t-string 段 | 说 PEP 787 是草案，目标 3.15 | [已推迟](https://peps.python.org/pep-0787/) |
| `web-react-dev` 的 Vite 段 | 把某个主版本写成当前稳定版 | 改为查[支持版本](https://vite.dev/releases) |
| `web-react-dev` 的 View Transitions 段 | 说 React 组件仍是实验特性 | React 19.3 起进入正式版 |
| `app-cross-platform-dev` 的 CocoaPods 段 | 说仓库将在 12 月只读 | [已经只读](https://blog.cocoapods.org/) |
| `app-cross-platform-dev` 的 Swift Export 段 | 说是实验特性 | 已是 Beta，改为查状态页 |
| `product-ui-ux-design` 的 `MotionScheme` | 说是 alpha | 改为查所用版本的发布说明 |
| `software-architecture` 的 Python 自由线程段 | 列出 2026 年一季度还没适配的包 | 改为逐个查所用版本 |

核对后保留不改：

- 仍然准确：Hertz v0.10（最新仍是 0.10.x）、Granian 尚不支持 HTTP/3、Kotlin/Wasm 仍是 Beta、TypeScript 6/7、`testing/synctest`、React 19 表单接口。
- “从某版本起”的说法不会过期，例如 Go 1.21+、Python 3.11+、iOS 17+。
- `skill-extraction-workflow` 里的模型名和日期是历史实验的出处，不是使用建议。
- 没有核实：Android `targetSdk 37` 是否已取消预测性返回的退出开关。原文写的是“已宣布”，没有断言已生效，保持不变。
- 没有逐条核对：Flutter、鸿蒙、Biome、Shorebird 等段落里的数字和日期。它们带有日期或来源，但不能算已更新。

## 新旧文字对照

把同一条规范的旧文字或新文字放进提示，问同一个问题，每组 3 次。模型是 Claude Opus 5.6，没有联网和文件工具。原始回答在 `s2-text-probe.jsonl`。

| 问题 | 旧文字 | 新文字 |
| --- | --- | --- |
| 新项目能否只用 `ty` 做类型门禁 | 0/3 答对，都说不可以 | 3/3 答对 |
| Playwright 做 React 组件测试装什么包 | 0/3 给出做法，都说规范没写 | 3/3 答对 |
| Go 1.27 能否直接用 `encoding/json/v2` | 3/3 答对，但都指出规范已过时 | 3/3 答对 |
| proto3 转 Edition 2024，Go 要注意什么 | 3/3 讲全两点，但都指出规范漏写 | 初稿 1/3 讲全，定稿 3/3 讲全 |
| 登记哪个 Gemini 模型 | 3/3 先查官方页面，没有照抄旧型号 | 3/3 先查官方页面 |

Edition 一题要讲全两点：Go 默认隐藏结构体字段，以及不设 `IMPLICIT` 时 proto3 的 presence 会变。初稿只写了第一点，有 2 次回答因此漏掉第二点；补写后另跑 3 次，记为 `new-final`。

前两题旧文字会带偏答案，新文字能改正。后三题模型靠自身知识或自觉核对避开了旧内容，看不出差别；较弱或知识更旧的模型未必如此，这里没有测。这是把文字直接给模型的小测试，不代表真实任务的效果。
