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

上表 F12 的引用修正随精简一并移除：精简版不再写评审收据的信任模型，B-1 落地时再按 `skills/code-review/references/staged-review-contract.md:337` 写明。

## 精简版的独立评审（Codex，review 模式）

候选：提交 `5ad28934`，基线 `bc158a94`。结果：20 条发现（7 P1、10 P2、3 P3），全部采纳，修订落在下一提交。

| # | 严重度 | 发现 | 处置 |
| --- | --- | --- | --- |
| 1 | P1 | TC-SEC-03 用裸 SHA，测不到篡改跟踪引用后按 `origin/main` 名字快进 | 信任根改为如实陈述：字面 `origin/<default>` 解析本地跟踪引用，篡改属守卫头注释声明的蓄意绕过类，本提案不改变；TC-SEC-03 降为保持性用例 |
| 2 | P1 | 本地分支与 `HEAD` 校验证明不了平台上被删的是哪个源分支 | 删源分支放宽从 OE-1.3 移除，列入落选备选 |
| 3 | P1 | 多编号授权须保留仓库、平台、命令语法绑定 | OE-1.3 写明沿用现有绑定；TC-SEC-01 加三种越界 |
| 4 | P1 | 部分消耗的授权须测到期与撤销、并发同编号 | 新增 TC-SEC-02；领域模型不变量补“到期时间不随消耗刷新” |
| 5 | P1 | 快照评审须绑定被检查的冻结候选 | OE-3.4 验收补收据、diff、检出同指冻结提交 |
| 6 | P1 | 同家族收据须被所有正式消费方拒收 | B-1 与 TC-SEC-04 扩到所有消费方，元数据缺失按未覆盖 |
| 7 | P1 | `P2` 封顶会降级已确认的内部高影响缺陷 | OE-3.2 只作用于“假设外部恶意输入”类发现，已确认内部缺陷保持原严重度；回放要求被降级中的真实缺陷数为 0 |
| 8 | P2 | 授权语义与评审证据绑定的改动须过专门安全评审 | 第五节加 `security-review`，批次 1a、2 判据写入 |
| 9 | P2 | 语法预检用例会被现有守卫顺带拦下，测不到新行为 | 负向用例改为从合法命令只改一个字段并断言授权剩余状态；短 SHA 预检移出（现有守卫已覆盖的不再列为新机制） |
| 10 | P2 | `package.json` 可能是 FIFO；TC-SEC-05 跨两个批次 | 读法沿用 `hooks/skill-loading.py:275-278`；拆为 05a（1b）与 05b（2） |
| 11 | P2 | 测试弱化可不删断言而让测试不运行 | OE-2.3 改为须正面证明测试仍运行且只增强才免复审 |
| 12 | P2 | 全部参数 `realpath` 会破坏 `--paths` 与软链拒绝 | OE-3.4 限定只规范化定位参数 |
| 13 | P2 | 其他改行为的机制也应列为决策 | 新增 D5（管道守卫是否拒绝）；其余写明不改契约 |
| 14 | P2 | 批次判据漏掉根 `AGENTS.md` 的本地必跑项 | 第七节开头写入完整本地要求，表格只列额外判据 |
| 15 | P2 | 只有仓外证据的机制不应直接排期 | 机制表加“仓内证据”列，“否”的须先补仓内证据 |
| 16 | P2 | 静态义务映射证明不了挪走的规则仍在决策前加载 | OE-4.1 验收加义务台账与加载顺序检查 |
| 17 | P2 | OpenCode 最终回复须端到端验证当轮性与截断 | OE-1.1 验收补三条端到端用例 |
| 18 | P3 | `--help` 已在扣减前拒绝且不消耗授权 | P4 改为多编号缺口，`--help` 作保持性用例 |
| 19 | P3 | `24,000 B` 是校验告警线，不是读取截断 | P1 与先例段改为如实陈述，瘦身确定收益降为“消除校验告警” |
| 20 | P3 | evidence 记录与精简版不一致 | `external-sources.md` 补现行映射；本节记录处置 |

## 修复版的对抗挑战（Codex，challenge 模式）

候选：提交 `25d93b3e`，基线 `bc158a94`。结果：10 条发现（2 P1、7 P2、1 P3），全部采纳，修订落在下一提交。

| # | 严重度 | 发现 | 处置 |
| --- | --- | --- | --- |
| 1 | P1 | 用例测不到“从未授权的编号”被放行 | TC-SEC-01 加未授权编号 `125` |
| 2 | P1 | 撤销只在两次合并之间到达，测不到消耗进行中被撤销 | TC-SEC-02 改为撤销与消耗交错，沿用现有单编号回归的方式 |
| 3 | P2 | 快照评审只核标签，测不到评审器实际读到的字节 | OE-3.4 验收加哨兵文件与 patch 比对 |
| 4 | P2 | `--base` 用例在线性历史上区分不了分支与显式 SHA | OE-3.4 验收改用分叉历史分别断言 |
| 5 | P2 | 同家族开关的 merge-base 未指明目标分支 | B-1 限定为实际合并目标分支；TC-SEC-04 加主题分支配置用例 |
| 6 | P2 | 消费方只认字面标记时，缺标记或标记矛盾的收据仍会通过 | TC-SEC-04 加两种变体与跨家族对照 |
| 7 | P2 | 检查后再按路径打开存在替换窗口；叶子软链未覆盖 | TC-SEC-05a 加叶子软链与检查后替换父目录 |
| 8 | P2 | 弱化检测缺反向对照与“收集但不执行”夹具 | TC-SEC-05b 加两例并断言完成流程 |
| 9 | P2 | 证据检查漏写推送前 fetch 与 merge-base 参数 | 第七节补全 |
| 10 | P3 | Verification Horizon 的数字被归给包含沙箱外验证的组合 | 已对照 arXiv HTML v2 正文：数字来自“质量裁判 + 轨迹级行为监控”同时启用的训练期实验；`external-sources.md` 该行改为正文已核并写明边界 |
