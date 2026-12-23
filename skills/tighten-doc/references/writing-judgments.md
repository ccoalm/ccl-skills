# 写作判断方法

用于落实入口的 FORM 与句子层规则。先判断读者、阅读目的和原文事实，再改表达；下面的方法不改变 KEEP、批注保护或实质 owner 的职责。

## 缩写是否值得引入

1. 先识别读者实际要操作的名称、公共协议、API、字段和标准名称，沿用入口的名称保留规则；不熟悉时首次解释。
2. 对其余陌生或自造缩写，同时检查是否明显缩短、是否在本文反复使用。两者成立才值得引入，并在首次出现时解释；只用一次通常直接写全称或白话。
3. 改完检查全篇同一概念是否仍用同一名称；缩写次数和节省字数只辅助判断，不设通用硬阈值。

例如，一页展览介绍只提一次“标本登记记录”，直接写全称即可，不必先造一个英文简称。打印操作要求选择 `PDF` 格式时，保留用户要选择的格式名。

## 列表是否表达了正确关系

1. 试着交换相邻两项。若会改变执行结果、先后关系、排名或编号引用的含义，保留有序表达；否则通常改为 bullet。编号确有稳定查找用途时可保留，并说明用途。
2. 逐项核对语法形式，也核对逻辑类别：同一层应共同回答一个问题。步骤中的条件、原因或结果放回所属步骤，必要时另组；不为排得整齐删掉条件。
3. 按信息量选呈现形式。两条短信息可以写成一句话；复杂对比仍用表，不因项目数少就压成密句。

例如，“选择展签模板 → 填写已核实的名称 → 预览展签”有执行顺序；“展签提供中文、英文、盲文”是并列选项。“填写名称、纸张尺寸、预览展签”混合了动作与属性，应把纸张尺寸移到参数说明，或在事实支持时改成选择尺寸的步骤。

## 首句是否准确引导阅读

1. 先只读首句，说出读者会预期本段回答什么；再读全段，核对主体内容是否兑现这个预期。
2. 供扫读的说明、报告和操作文档，优先把真正的主题、结论或动作前置。若一句话无法覆盖本段多个独立主题，拆段；若本段没有支持结论的证据，就写主题，不补造结论。
3. 叙事、推导或特意设置的问题可按阅读目的保留顺序。无论怎样组织，影响结论的条件仍按入口规则与结论一起呈现；不设固定句数或段长。

例如，“本柜介绍标本的保存方法”后面若只列采集地点，首句会误导。可以据实改为“本柜标本来自以下采集地点”；若保存方法和采集地点都需要讲，则分段说明。

## 说明放正文还是代码注释

1. 假设读者只复制代码块：仍需知道的占位值、使用条件或局部设计原因，在语法支持时放在对应代码旁的注释里。严格 JSON 等不支持注释的格式用随附说明，并明确只复制数据块会遗漏哪些条件；保持有效载荷合法。
2. 长篇原理和背景放正文。需要理解某项条件才能使用代码时，按上一条在注释或随附说明中保留简短提醒，再指向正文；不要复制整段原理当注释。
3. 样例本身先满足正确、安全和可运行的要求；注释不能补救错误实现。实质代码、依赖或验证方法的问题交对应开发或测试 owner，润色不自行改变行为。

下面的占位值说明应随展签示例一起复制：

```python
# “示例标本”是占位名称；打印前替换为已核实的展签名称。
specimen_name = "示例标本"
print(f"标本：{specimen_name}")
```

## 是否需要点名施动者

1. 读者要据此分工、执行或追责时，写清谁做什么；确需责任人却缺信息时才标明待确认，不推测补人名或角色。
2. 只描述对象或状态、施动者不影响理解时，保留自然表达，不额外布置追查任务。例如“标本已被移至恒温柜”无需为了主动语态改成某位工作人员完成的动作。
3. 判断遗漏主体是否妨碍下一步，而非搜索“被、由”后全部替换。

## 应用检查

检查修改后的成文，也检查不该改变的对照。这里只定义可证伪判据，不代表已经做过任务验证。

| 场景 | 应观察到的结果 |
| --- | --- |
| 短展览介绍中只出现一次的陌生简称 | 直接写全称或白话，不因“首次已解释”就保留无益缩写 |
| 操作菜单里的正式格式名 | 保留实际名称，必要时解释，不为中文化破坏查找 |
| 展签制作步骤与可选语言 | 前者保留顺序，后者表达并列关系 |
| 同层混入动作和纸张属性 | 归回对应步骤或参数说明，内容和条件不丢失 |
| 首句承诺介绍保存方法，正文只讲采集地点 | 据实改首句或拆段，不补造保存事实 |
| 有阅读目的的叙事或推导 | 保留合适顺序，不机械套首句结论 |
| 只复制展签示例代码 | 占位值提醒随行，代码仍可运行 |
| 严格 JSON 等无注释格式 | 保持有效语法，必要条件放随附说明，不往载荷里塞注释 |
| 已知状态与待执行分工 | 状态句不硬造主体，分工句不隐去必要责任人 |

## 隐蔽重复与表格行粒度

- **近义词斜杠堆 = 重复**：一行里 `A/B/C` 若各词同指一件事，收成 1 个代表词；各项确为不同事才留斜杠列表。**逻辑子集措辞 = 表面冗余**：并列两项中一项是另一项子集时读着冗余——删子集项，或点名两个不同失效机制让区分显式。**跨节正反复述 = 隐蔽 dup**：同一组判据被一节正面写（"满足 A+B = 通过"），另一节反面 / 否决形式重写（"反面 ¬A / ¬B 任一成立 = 不通过"）——内核同一份内容、换面孔。审查主动配对扫：每个"判定为 Y"句的 criteria 在别处是否以"否决 / 反证 / 不通过"形式重列；命中 pick 一处保留（通常留反向 / 否决列表，更直接 checkable），另处删。这类 dup 在"已清"二审里最易漏过，是 R1 review-completeness 的重点 watch。
- **图↔文字双写 = 重复**：图承载流程 / 连线 / 状态迁移，文字别逐条复述。但文字要保留图说不清或**不能丢的执行信息**——判据 / 为什么 / 例外 / owner / 硬规则 / 阈值 / 后果 / 验收 / 非渲染 fallback（即 KEEP 项一律留，别当"复述图"删掉）。
- **加图 / 表后必做配对扫**（加图时最常自引入的 dup）：是找 delete candidate **不是命中即删**——只删**纯步骤 / 节点复述**；查的范围覆盖图所在小节 + 相邻小节 + 验收 / 红线段，不只邻近 bullet。
- **Row-granularity in an index/owner/lane table**: one row per domain/lane. A row that is actually a sub-component of another row's domain (e.g. an SDK or a gateway sub-piece listed beside whole domains) → merge it into the parent row (fold its owner/progress/goal in), renumber, update the heading count. Do NOT merge two rows with distinct owners or timelines — that loses accountability; an owner-justified split stays.

## 从作者视角改成读者视角

照自己做事的经过写，是作者视角；围绕读者的问题写，是读者视角。下面是给门店经理的同一件事。

作者视角：

> 先查了打印服务日志，高峰时一张小票要等十几秒，而网关 B 的超时配的是 5 秒。改成 30 秒后试着重放，发现会带出已取消订单，加了过滤。之后用最终版本重放了 200 单，均成功。目前灰度 3 家店，还没回收数据。收银机上的补打按钮一直能用。

读者的问题是“小票还会漏打吗，我要做什么”。先搭逻辑：

- 回答：漏打的原因找到并改好了，但只在 3 家店启用，其他店今天仍可能漏打。
- 撑住它的几条：为什么会漏；改好的依据；其他店现在怎么办。

读者视角：

> 小票漏打的原因已经找到并改好，目前只在 3 家店启用，其他店仍可能漏打。
>
> - **为什么会漏：** 高峰时打印要等十几秒，系统等 5 秒就放弃了。现在会等 30 秒。
> - **改好的依据：** 用最终版本把 200 张以前的订单重新跑了一遍，全部成功。3 家店的实际效果还没有数据。
> - **其他店现在怎么办：** 记录里没写何时启用。启用前如发现漏打，可以按收银机上的补打按钮。

- “查日志、对比网关、加过滤”挂不到任何一条下面，所以不写。
- “还没有数据”“没写何时启用”是读者会追问的，必须写。素材没给启用日期，不能编一个，也不能说成“还没定”：可能已经定了，只是没记下来。
- 每个数字和做法都能在经过里找到；找不到的不写。

搭好后检查：几条是不是同类（都是理由，或都是步骤，不混着放）；有没有两条说同一件事；读者最可能反问的那一条在不在；只看这几条能不能推出那句回答。

## 交付形态与结构细则

- One name per concept. Also catch **intra-doc term drift**: the same concept written two different ways in one doc → align to that doc's prevailing term. Drift includes **unit drift in a sequenced ladder** (a milestone list mixing 第N周 and N天 — align the lone odd unit to the ladder's prevailing one). Drift 还包括**语域漂移**：改写时新句用词不得高出原文水位、抬高读者门槛。 陌生或自造缩写仅在明显缩短且反复使用时引入。
- “死”的用法：("死" only stays in its non-consequence senses: 死线=deadline, 死约束=hard constraint, 死信=dead-letter, 钉死/封死=lock, 生死=critical-emphasis.)
- Generic process docs should carry rules, gates, owners, and acceptance logic; project evidence should live in launch notes, evaluation reports, appendices, or linked child docs. Do not make a general SOP unreadable by embedding code paths, source evidence tables, or full implementation proof unless the doc is explicitly an audit/report.
- Collaborative docs that support rich structure (Feishu/Lark Docx/wiki, Confluence-like pages) should use the platform's rich-text structure when creating or materially rewriting a document: headings, tables, bullets, and named hyperlinks should be real document nodes, not plain Markdown pasted as body text. Use Markdown only when the target surface is Markdown-native or the user explicitly asks for it.
- In Feishu/Lark standards families, document references must be named hyperlinks, not quoted plain titles such as `《测试规范》`. If a sibling doc is referenced more than once, verify the title once and reuse the same named link across the family.
- **断言写到证据等级为止（三态细则）。** 交付文档里的结论按主张状态分「来源明确陈述 / 有证据支持的推论 / 作者判断」三态，不得混写成同一种口气；「来源明确陈述」是归因不是真实性——写成「来源 X 声称」，不得因有出处就用事实定论口气；作者判断句显式带「判断 / 预计 / 我认为」类标记，证据只到推论级就用分级句式写（如「机制可证、参数不可证」）。三态管**解释性/推断性主张**；直接观测豁免只限原始计数/测量值（如「本次查询返回 N 行」按本来面目写，不强套归因句式）——工具生成的分类/评分/裁决仍须标状态并写明工具权威边界。**状态沿用实质 owner 或证据表已定的等级**：润色时不得自行升降格；owner 未定状态的断言不改文、按既有通道标 discrepancy 交还 owner——已生效的决定、门槛、验收标准不因缺状态标签而被标「待确认」降级（调研类交付物的状态产出由 `multi-perspective-research` 合成简报持有，本条管所有交付文档的表达面）。
- **表达形式匹配内容（载体分流）**：分支关系 / 状态迁移复杂到文字难扫时优先**图**（mermaid 等）；字段对比、分桶属性、owner/gate/证据矩阵优先**表**；顺序有意义的列表用编号，否则用 bullet，逐项核对语法平行与逻辑同类；一两点判断可写一句话。别为单个判断加**装饰性**多桶图，但桶间有不同 owner / 阈值 / 例外 / 后果时**必须结构化**（该结构别压成一句）。**目标环境不稳定渲染图时**，文字版流程为准、图只作辅助。**callout / 图内文字 = 概览形态，只承一个要点**：callout 塞成多点密块（"一坨"）就拆开或降到正文 / 表。余下见 `figure-and-table-craft.md`。
- **代码进代码块，不进段落**：**多行 / 独立执行步骤 / 长 flag 串命令 / 多命令序列**放带 lang 的代码块。**随文的短 one-liner / 表达式、表格单元格、`func()` 式符号引用可留 inline**，以不妨碍扫读为限。多语言对照两端形态对齐；随复制必需的说明：支持注释则放块内，否则随附；长篇原理放正文。
- **Enumeration sections (依赖/兜底/分工/里程碑 子项) = multi-line sub-bullets, NOT a `；`-collapsed single line.** Readability beats compactness here; a `- 依赖：A；B；C；D` run is hard to scan — split to `- 依赖：` + one `- A` sub-bullet per item. Do not collapse to one `；` line just for parity with another card; parity is not a reason to reduce scanability. Single-line `；` is only for a true 2-item short pointer where sub-bullets would be heavier than the content.
- Table cells that list multiple skills, owners, checks, environments, or evidence items should be split into multiple lines or shorter rows. A readable table beats a compressed cell when the cell is used as an execution checklist.
- A column/section header must match what its cells actually hold (a "文档化进度" header over cells that hold 现状 is a defect — rename the header to the truth). An editorial paren in a header/heading that restates an intro rule is the same 编辑性括号 as DELETE #9 — cut it.
- **Reader-facing published docs: the problem is unexplained or non-navigable internal references, not the names themselves**. Fix three recurring reader-blockers: ① internal repo paths used as navigation (`see README.md`) a non-author can't follow → name the human destination or link the published doc; ② opaque internal gate/code labels (`R0` / `F4`-style) → plain-name or drop the code; ③ unglossed in-house English / abbreviations (`mTLS` / `PTY` / `SLO`) → 中文化 or gloss at first use. **Keep** anything the reader actually operates on or that is a public convention / protocol / API / field / contract / standard name (`AGENTS.md`, `CODEOWNERS`, `package.json`, well-known abbrevs) — gloss if unfamiliar, don't delete.
- **A cell must fit its column's semantic role.** A 负责人/owner column entry must be a who (person/role), a 事项/规则 column a what (a parseable clause). Over-terse text — including a value the user dictated in an earlier pass — that no longer parses as that column's type ("业务真值+ 误差" in a 负责人 column; "…必需的指标建立" as a 规则 clause) is a 病句 (DELETE #7). On re-review, read each dictated/compressed value back **in its column context**, not in isolation; flag it with the rule even if the user set it (don't silently override, but don't pass it as clean either).
- **Title altitude + doc-family prefix.** A doc / section / reference title names the capability at goal-altitude — drop words the doc type already implies and any scope-enumeration that isn't doing distinguishing work (an SOP titled with its own gate-cases is usually over-long).
  - Keep the capability plus whatever distinguisher(s) actually separate it from its siblings — a scope enumeration can itself be the load-bearing distinguisher, so cut by the test "does removing this still uniquely name the doc?", not by a fixed word budget.
  - Same altitude rule as a 目标 cell, applied to titles.
  - When docs genuinely form a set, align their titles to the family's shared prefix so they scan as a group; do not force a prefix onto a title that does not belong.
  - Renaming then propagates per the family-wide label sweep in WORKFLOW: update every inbound reference label to the one canonical title and residual-scan the old title = 0; leftover ad-hoc short variants are cross-doc term drift.
- **Doc-family structure before wording.** When drafting or tightening a standards/guideline family with several stack, service, or repo docs, first identify the family shape: overview/index, product Spec authority, stack/service child docs, and repo-local execution docs. Tighten the overview/index for authority, ownership, links, and sync gates before polishing child docs; otherwise the leaf docs may read well while the system lacks a source of truth. If the family shape is missing, add or request the overview/index and authority rules before claiming the child docs are optimized.

## 句子层精简细则

> 英文文档：用完整 Strunk 规则（含被本节剔除的语法/标点条），本节只是中文交付子集。

- 主动语态优先；责任或动作取决于谁执行时点名施动者。对象或状态是重点、施动者无关时可用被动表达；不为改语态编造主体。
- 肯定式陈述：直接说"必须 X"，不绕"不是不 X / 并非没有"。
- 具体优于空泛：用 数字/对象/阈值，删"全面提升/大力推进/高度重视/至关重要"这类空话（呼应 KEEP 的数值阈值）。
- 删冗词的定式：把"是否…的问题/在…的情况下/做出…的决定/关于…方面"压成 "是否…/…时/决定…/…"。
- 相关词靠拢、少套从句：修饰语紧挨被修饰对象，长定语拆短句，避免一句里多层"的…的…"。
- 强调位放句首或句尾：最该被记住的词别埋在句子中间。
- 防分词歧义：中文动宾或多义连写串可能被切成另一个意思——「门禁止血」会读成「门 / 禁止 / 血」。加分隔、连接词或重排消歧（「门禁来止血」）。只改**真实会误读、误切后动作/对象/责任会变**的词组；通行术语、项目内已定义术语、读者熟悉的短词不为消歧而重写，避免 churn。

## 中文自然表达细则

目标不是"更像人"，而是去掉 AI 腔/广告腔/假深度，让读者一眼看清事实、动作、边界。

- 删宏大意义词：彰显、标志着、里程碑、树立标杆、重新定义、开启新篇章。改成实际变化、对象、结果。
- 删动词堆砌：致力于、旨在、聚焦于、依托于、围绕、基于、着眼于。改成"谁为谁做什么"。
- 删广告口吻：精心打造、匠心、领先、一站式、全链路、赋能、助力。保留能力、边界、验收条件。
- 删模糊归因：业内认为、专家表示、相关人士透露、多方消息显示。要么给真实来源，要么改成"未验证"。
- 删套路结尾：未来可期、任重道远、砥砺前行、让我们拭目以待。结尾只留下一步动作、风险或决定。
- 不强行书面化：保留用户认可的短句、白话、紧凑 `/` 和 `+` 枚举；只修元语、重复、空泛、病句。
- 不引入创作向技巧：不要为了"有人味"加入第一人称、幽默、情绪、跑题插入语；交付文档以清楚、可执行为准。
