# 方案评审发现与处置

评审方法：逐行读完 r1 全文；用脚本核对文中全部仓库路径与 `file:line` 锚点（新建文件除外均存在）；逐条打开被引用行确认语义；用 arXiv API 取回 15 篇论文的标题、作者与摘要核对引文；对照仓内已落地的同类 spec（`wp1`/`wp2a`/`wp2b`/`wp3` 瘦身、`opencode-2-plugin`、`multi-agent-delegation` 的既有决定）。

| # | 严重度 | 发现 | 证据 | 处置 |
| --- | --- | --- | --- | --- |
| F1 | P1 | OE-1.1 依赖的 `context.session.context({ sessionID })` 不在 OpenCode 2.4.4 实测接口中，方案以未验证接口为前提 | `specs/opencode-2-plugin/plan.md:52-60`；`packages/opencode-plugin/ccl-skills.ts:1258` 的 idle 回调只收 `sessionID` | 加 Spike S1 前置，给出否证时的退路 |
| F2 | P1 | OE-5.1 第六条重提已被删除的 `required_skills` 机械检查，未回应删除理由 | `skills/multi-agent-delegation/SKILL.md:24` | 撤回，列入落选备选 |
| F3 | P1 | Fast-Path 只跑 1 次评审、纯 Markdown 改动移走本地 `test-code-review`、英文默认提示，三者都改用户已定规则或现有默认，却记为“开放阻塞决策 0 项” | 用户全局规则的“review → challenge”双评审；仓库本地必跑契约；当前中文提示 | 改为开放决策 D1–D3，未拍板前按现状推进 |
| F4 | P1 | OE-3.2 让评审器整类少报发现，属于放宽判定，未设漏报度量 | `skills/skill-extraction-workflow/SKILL.md` design-time operability check（放宽须最严检查） | 补历史发现回放与“漏报 > 0 只降级不压掉”规则 |
| F5 | P2 | OE-4.1 把 `< 15,000 B` 当硬目标，未引用 4 个已落地瘦身 spec；先例显示该线无外部依据、配对评测未见收益、挪出的引用很少被读 | `specs/wp2a-client-entrypoints-slim/plan.md:12`；`specs/wp1-hazard-cards-and-slim/evidence/validation.md` | 硬目标改 `< 24,000 B`，`< 15,000 B` 以配对评测为条件 |
| F6 | P2 | 第二节统一标注 `[来源明确陈述]`，但 SkillsBench 除 `+16.6 pp` 外的细分数字、Verification Horizon 的全部数字、IFScale/AgentIF 的 OSR 与 `<30%` 都不在摘要中；Verification Horizon 研究 RL 训练期奖励，用于研发期属外推；作者“Qwen Team”应为 Wang et al. | arXiv API 摘要 | 逐行改为 `[摘要已核]`/`[正文待核]`/`[未核]`，待核数字不作验收阈值 |
| F7 | P2 | 内部实证数字（6,600 会话、9,506、27.7×、87.1%、1,422 等）在仓内无出处，标“有证据支持的推论” | 全仓 `specs/`、`eval/` 检索无命中 | 标 `[仓外私档]`，只作方向性依据 |
| F8 | P2 | 工作包名 `WP-1..6` 与已落地的 `specs/wp1-hazard-cards-and-slim`、`specs/wp2a-client-entrypoints-slim`、`specs/wp2b-doc-release-entrypoints-slim`、`specs/wp3-extraction-entrypoint-slim` 撞名，且 r1 的 WP-2.1 与已落地 wp1 同改 `hazard_cards.py` | `specs/` 目录 | 改名 `OE-*` |
| F9 | P2 | r1 的 Batch 1 把合并授权（权限类高风险）与 OpenCode、管道守卫、微卡混在一个 PR | 第七节排期 | 拆为 Batch 1a / 1b |
| F10 | P2 | 多项机制只服务假设中的开源用户，仓内无需求信号，与“不为假设需求提前搭建”冲突 | 第一节干系人表无实际使用者证据 | 加 A/B 证据分级，B 级等需求信号 |
| F11 | P2 | OE-1.2 固定 `350k` 阈值对 200k 窗口模型永不触发；自动开新会话属于新增自主动作；动作写成“升级”历史 spec | `specs/160-session-cost-signals/plan.md` | 阈值改按窗口比例；自动开会话默认关闭；改为新开 spec |
| F12 | P3 | 信任模型引用 `external-practice-controls.md:48` 讲的是 source-register 行，不是评审收据 | 该行原文 | 改引 `skills/code-review/references/staged-review-contract.md:337` |
| F13 | P3 | 缺少全局规则要求的四项质量检查适用性说明 | 用户全局规则“质量检查” | 补第六节 1b |
| F14 | P3 | “`test-code-review` 占 ~15–18 分钟”无仓内出处 | `specs/daily-dev-review-budget/plan.md:59` 只给出 `make test` 中位 22 分钟 | 标为开工前实测项 |

核对无误、保持原样的事实：33 个技能、`entrypoint_size_debt_count=28`、10 个 `> 24,000 B`（7 个 `> 30,000 B`）及各技能字节数；`ccl-skills.ts:982` 的 `last_assistant_message: null`；`hazard_cards.py` 未映射 `nodejs-service-dev`；`development-completion.md:28` 的“只加强测试可免复审”条款；P0/P1 分类占比；`make test` 中位 22 分钟与 28.7%；`450k`/`820k` 上下文；`review_gate_clients.py` 的 `P0|P1|P2` 枚举与 status/findings 一致性校验；方案引用的 Makefile 目标与 CI job 名均存在。

未覆盖：OpenAI 与 Anthropic 两篇工程博客未取原文；论文正文未逐项核对；仓外私档数字无法在仓内复核。

评审之后 `plan.md` 又压成精简提案：上表“处置”列的修订都保留了实质，但章节号已变。引文表移到 `external-sources.md`；B 级机制移到 `plan.md` 第四节“待需求信号”。
