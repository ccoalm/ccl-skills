# 技能效果优化方案

状态：执行中。S1 已合入，S2 的内容更新见 `evidence/s2-content-refresh.md`；其余切片各自开独立工作树，按顺序做，同一时间只做一片。一片合入后，做这一片的会话直接开新会话做下一片，不等人再提，直到 S5 做完。

## 目标与边界

让现有 33 个技能在真实开发里更容易被用上、内容不过时、上下文占用更小。

- **全部保留：** 不删除、不停用任何技能或插件。
- **不新增流程规则：** S4 给出对照结果之前，不加新的流程闸或必做步骤。
- **不在本方案内：** 发布 npm 版本、修改个人宿主配置、改变合并授权规则。

## 现状与证据

会话数据来自维护者本机最近 14–21 天的开发会话（约 1,370–1,670 个），用脚本统计，只能看量级。

| 问题 | 证据 | 影响 |
| --- | --- | --- |
| 带版本号的内容过时 | 已确认 11 处（见 S2 清单），例如把已弃用的 Gemini 2.5 当作可选生产模型 | 高：照着做会选错 |
| 不知道技能是否让代码写得更好 | “装/不装插件”的对照只有 worktree 和分支清理两类任务 | 高：没有依据决定删什么、留什么 |
| 入口过长 | 15 个入口超过 20,000 字节。官方文档说明，上下文压缩后每个技能只保留开头 5,000 token，所有技能合计 25,000 token | 中到高：靠后的规则在长会话里会丢 |
| hook 误拦 | 合并命令只查帮助也被拒，14 天约 325 次；语言技能已加载仍拦首次编辑，约 460 次 | 中：每次多一轮调用 |
| 部分说明在 Claude Code 里被截断 | 实测 9 条说明只剩 9–20 个字符 | 低：没有证据表明已造成漏用，属于预防 |
| 等待时仍提醒续做 | 约 1,700 次提醒后没有任何操作，但只占输出 token 约 0.3% | 低：本方案不改 |

### 说明被截断，没有证据表明造成漏用

Claude Code 给技能列表的预算约为上下文窗口的 1%，超出时会截短或去掉一部分说明。

- **没有确认到漏用：** 被截断的那些技能同期没有加载，但同期 7,800 多条用户消息里也没有对应的需求。改过 React 文件的 17 个会话中，16 个加载了移动端技能，其中 7 个能确认是 React Native；没有确认到该用网页 React 技能却没用的会话。
- **题库也分不出差别：** 用实际使用的模型跑 173 道路由题，改前完整说明和改前实际可见说明都是 516/519。
- **仍值得修：** 只剩十几个字符的说明起不到作用，以后遇到不能从名字猜出的需求时会漏。`ccl-skills` 少占的空间会留给其他插件。

## S2 清单

| 文件（省略 `skills/`） | 现在的说法 | 核对方向 |
| --- | --- | --- |
| `go-microservice-dev/references/engineering-patterns.md:119` | `encoding/json/v2` 仍是实验特性 | Go 发布说明 |
| `go-microservice-dev/references/scaffold-and-codegen.md:60` | Kitex v0.13 | Kitex 发布页 |
| `software-architecture/references/release-runtime-readiness.md:12` | Go 1.23–1.25 基线 | Go 支持策略 |
| `software-architecture/references/protobuf-contract-architecture.md:31` | Protobuf Edition 2024 | Protobuf 版本支持表 |
| `python-service-dev/references/testing-and-quality-patterns.md:70` | `ty` 是 Beta | `ty` 发布页 |
| `testing-strategy/references/integration-contract-testing.md:234` | Vitest 2 浏览器模式 | Vitest 迁移指南 |
| `testing-strategy/references/e2e-real-flow-testing.md:27` | Playwright 1.5x | Playwright 发布说明 |
| `testing-strategy/references/test-topology-and-commands.md:82` | Node 20/22 | Node.js 发布计划 |
| `platform-service-connectivity` 的 Istio 段落 | Istio 1.24 | Istio 支持版本表 |
| `llm-inference-integration/references/model-prompt-evaluation.md:17-18` | Gemini 2.5 | Gemini 模型与弃用页 |
| `llm-inference-integration/references/llm-client-gateway.md:41` | 2026-Q2 模型基线 | 各厂商模型页 |

`platform-observability/references/metrics-conventions.md:97` 的 OpenTelemetry GenAI 状态也在 S2 处理。

以上是动手前的清单。每行的处置、官方来源，以及全仓扫描另外找到的 9 处，见 `evidence/s2-content-refresh.md`。

## 参考的业界做法

| 做法 | 来源 | 用在哪里 |
| --- | --- | --- |
| 说明写清“做什么、什么时候用”，关键用途放最前 | [Claude Code：Skills](https://code.claude.com/docs/en/skills) | S1 |
| 正文不放会过期的信息 | [Anthropic：Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) | S2 |
| 先在没有技能的条件下找出差距，再写刚好够用的说明 | 同上 | S4、S5 |
| 只写模型不知道的内容，最重要的放在入口开头，细节按需读取 | 以上两份文档 | S5 |
| 聚焦的技能优于大而全的技能；重流程会挤掉更简单的做法，需要写明适用边界和快速路径 | [SkillsBench](https://arxiv.org/abs/2602.12670)（任务和技能混杂，只作方向参考） | S4、S5 |

## 切片

每片一个分支、一个 PR，合入后再从最新 `main` 开下一片。

| 切片 | 做什么 | 完成标准 |
| --- | --- | --- |
| **S1 说明精简** | 重写 33 条说明，关键触发词放最前，总量从 15,833 降到约 5,400 字符；加总量检查防止涨回去 | 见“S1 设计” |
| **S2 内容更新** | 逐条处理上面的清单。能现查的改成“查哪个官方页面、据此怎么决定”；只有版本差异会改变做法时才保留版本号 | 清单每行都有处置和官方来源；全仓扫描剩余的“当前/最新”类说法并逐条处置 |
| **S3 hook 误拦** | 放行只查帮助的合并命令；语言技能已加载时不再拦首次编辑；分块读取的要求只用于会悄悄截断输出的宿主 | 每处先有能复现误拦的用例；带真实合并的复合命令、未加载技能的编辑仍被拦 |
| **S4 代码质量对照** | 从真实返工中提炼 5–8 道有难度的合成任务，比较不装插件、只装语言技能、全套三种条件 | 每道题的评分器先通过正反例校验；先报原始通过数、耗时和费用，再说能否区分 |
| **S5 入口精简** | 从最常加载的长入口开始，一次一个技能；关键规则放到开头，细节移到引用文件，并写明小改动的快速路径 | 义务对照表证明规则没丢；精简前先确认有任务会加载该技能，且去掉目标规则后成绩会变差，否则该技能记为“效果未验证”；目标是入口不超过 5,000 token |

顺序理由：S2、S3 的问题已经确认，改动不依赖评测。S5 会动规则正文，必须等 S4。

## 逐项梳理

“被截断”指改前 Claude Code 列表里说明只剩十几个字符。加载数低说明近期没有这类需求，不代表技能没用。

| 技能 | 入口字节 | 14 天加载会话数 | 说明在列表里 | 要做的切片 |
| --- | ---: | ---: | --- | --- |
| `agents-file-coverage-gate` | 7,716 | 0 | 被截断 | S1 |
| `app-cross-platform-dev` | 23,661 | 13 | 可见 | S1、S5 |
| `code-review` | 32,446 | 750 | 可见 | S1、S5 |
| `defect-diagnosis` | 34,814 | 361 | 可见 | S1、S5 |
| `feature-risk-router` | 15,430 | 125 | 可见 | S1 |
| `go-microservice-dev` | 14,993 | 69 | 可见 | S1、S2 |
| `grill-me` | 3,931 | 0 | 被截断 | S1 |
| `llm-inference-integration` | 22,850 | 137 | 可见 | S1、S2、S5 |
| `miniapp-product-dev` | 23,952 | 0 | 被截断 | S1、S5 |
| `multi-agent-delegation` | 35,745 | 135 | 可见 | S1、S5 |
| `multi-perspective-research` | 17,774 | 15 | 可见 | S1 |
| `nodejs-service-dev` | 8,684 | 576 | 可见 | S1 |
| `platform-observability` | 36,707 | 67 | 可见 | S1、S5 |
| `platform-release-engineering` | 23,987 | 13 | 可见 | S1、S5 |
| `platform-service-connectivity` | 26,497 | 0 | 可见 | S1、S2、S5 |
| `product-rd-workflow` | 27,189 | 556 | 可见 | S1、S5 |
| `product-ui-ux-design` | 17,984 | 109 | 可见 | S1 |
| `python-service-dev` | 14,642 | 55 | 可见 | S1、S2 |
| `release-coordination` | 9,038 | 1 | 可见 | S1 |
| `release-doc-writer` | 4,907 | 0 | 被截断 | S1 |
| `requirement-baseline` | 9,514 | 7 | 可见 | S1 |
| `requirement-doc-writer` | 11,087 | 0 | 被截断 | S1 |
| `requirement-intent` | 9,215 | 0 | 被截断 | S1 |
| `requirement-scope` | 8,564 | 0 | 被截断 | S1 |
| `skill-extraction-workflow` | 39,336 | 5 | 可见 | S1、S5 |
| `software-architecture` | 26,547 | 114 | 可见 | S1、S2、S5 |
| `terminal-cli-dev` | 19,430 | 165 | 可见 | S1 |
| `test-artifact-management` | 31,429 | 0 | 被截断 | S1、S5 |
| `testing-strategy` | 31,233 | 715 | 可见 | S1、S2、S5 |
| `tighten-doc` | 25,833 | 889 | 可见 | S1、S5 |
| `typescript-dev` | 7,683 | 442 | 可见 | S1 |
| `web-react-dev` | 14,965 | 0 | 被截断 | S1、S2 |
| `worktree-isolation` | 14,325 | 619 | 可见 | S1 |

## S1 设计

- **长度：** 单条约 110–270 字符。总量上限 5,500 字符，按 YAML 解析后的说明计算，不含技能名。
- **上限怎么来的：** 在维护者的宿主上（约 100 个技能），总量 5,320 时最短保留 107 个字符；5,419（定稿）时 86；5,500 和 6,000 时 85；7,000 时最短 51；改前最短 9。每档只测 1 次，且结果随其他插件变化，所以上限只是防止回涨，不是展示保证。
- **内容取舍：** 保留用户真实会说的触发词、技能负责的交付物和最容易混淆的去向。被移出的分工先确认正文已有，没有就补上。
- **兼容约束：** 说明保持单行，因为有一个宿主适配层只读取 `description:` 所在行。`test_routing_pointer_integrity.sh` 和 `check-ccl-skills.sh` 锁定的短语原样保留。
- **静态检查跟上新写法：** `eval-routing.rb` 原来只识别 `Use when` 段里的引号触发词，新写法会让撞词检查失去输入，所以增加对开头“A / B / C”列表的识别。
- **不选的做法：**
  - 只调高宿主预算：调到 2% 就能完整显示，但每个使用者都要自己配置，每个会话还会多约 8,500 token。
  - 合并或停用技能：超出边界。

### 总量检查的判定

分类：门禁实现，风险标签 `shared-gate`。沿用 `check-size-budget.sh` 对其他超标文件的规则。

| 总量 | 基线 | 结果 |
| --- | --- | --- |
| 不超过 5,500 | 任意 | 通过 |
| 超过 5,500 | 比基线大 | 拦截 |
| 超过 5,500 | 与基线相同或更小 | 通过，并标明是已有问题 |
| 超过 5,500 | 找不到基线 | 拦截，并说明缺少基线 |

### 验证

| 层级 | 做法 | 通过条件 |
| --- | --- | --- |
| 静态 | `make eval-routing`、`check-ccl-skills.sh`、上表四种情形和撞词检查的正反例 | 没有阻断项；故意改坏检查后用例必须失败 |
| 路由题库 | Claude Opus 5.6，每题 3 次，三组：改前完整说明、改前实际可见说明、改后实际可见说明；最终措辞重测。任何一题命中数下降，就给两组各补到至少 20 次再判断 | 没有确认的回退 |
| 前 100 字 | 改后说明只留前 100 个字符，每题 1 次，只用来找措辞问题 | 不作为通过条件 |
| 真实宿主 | 用候选版本启动 Claude Code，读取会话里的技能列表 | 每条至少保留 80 个字符。原定 100；恢复评审指出的触发词后，有 1 条为 86，触发词和交付物仍完整可见 |
| 仓库必跑 | `make test`、`regression-heavy`、CI 的其余步骤 | 全部通过 |

每个改动说明的技能在台账里各有一行，并引用同一份题库结果。

### 风险

- **触发词变少，路由变差：** 由题库对照发现；变差的说明逐条补回触发词，总量仍受上限约束。
- **题库只模拟选技能：** 它测的是模型看到目录后会选哪个（也可以都不选），测不出真实会话里有没有真的加载。合入后两周抽查有对应需求的会话。
- **其他插件也在争用预算：** 装得更多时，可用空间会更小，所以把关键触发词放最前。

### 质量检查

- **领域模型、性能：** 不适用，不改业务数据和运行路径。
- **用户体验：** 影响的是技能选择，由题库和真实宿主验证。
- **可观测性：** 复用会话记录统计加载数，不新增埋点。
- **安全敏感输入：** 无。

## 章程

| 字段 | 内容 |
| --- | --- |
| 目的 | 防止过时内容误导实现，防止入口过长使规则丢失，防止说明被宿主截断后失去作用 |
| 范围 | 33 个技能、列表预算检查、相关 hook。不含个人宿主配置和发布。不是多轮研究项目，没有 `covered-through` 水位 |
| 深度 | S1 为文件级更新加检查脚本改动；S2–S5 各自开工时补充 |
| 结果分类 | 失败/纠正：实测 9 条说明在宿主列表里只剩 9–20 个字符 |
| 原因分析 | 说明逐条增长，只有单条上限，没有总量上限；路由题库始终使用完整说明，看不到宿主截断。对照：同一宿主上只缩短说明，最短可见长度从 9 升到 86。最初把“没有加载”归因于截断，核对用户消息后推翻：同期没有对应需求 |
| 失败形态 | 只压缩字数却丢掉真实触发词；或总量达标但前 100 个字符没有区分度 |
| 生命周期影响 | 影响所有阶段的技能选择，需求和前端类最明显 |
| 证据计划 | 首先是产物：仓库技能文本、真实会话的技能列表、宿主对照运行；其次是官方文档和路由题库 |
| 完成标准 | 上面各切片的完成标准，加独立评审和挑战评审 |

## 目标归属

| 归属 | 方向 | 状态 | 说明 |
| --- | --- | --- | --- |
| 33 个 `skills/*/SKILL.md` 的说明 | 执行方 | updated | S1 |
| `skill-extraction-workflow` | 流程归属 | updated | S1：总量检查、撞词检查、截断说明、台账 |
| 含版本内容的技能引用文件 | 执行方 | updated | S2：11 个技能的 21 个引用文件，入口和说明不变 |
| `nodejs-service-dev`、`typescript-dev` | 同级 | unchanged | S2 核对过：前者已要求查发布计划，后者来源是 2026 年 11 月核对的 |
| `eval/paired-tasks` | 验证 | pending | S4 |
| 长入口技能 | 执行方 | pending | S5 |
| `hooks/`、`agent-context/` | 执行方 | pending | S3 |
| `product-rd-workflow`、`testing-strategy`、`code-review` 的流程规则 | 上游 | unchanged | S1 只改说明，不改规则 |
