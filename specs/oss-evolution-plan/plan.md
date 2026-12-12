# `ccl-skills` 开源演进与整体优化方案

状态：待审设计稿（描述目标演进规格，不代表当前已发布能力；现状基线锚定 `main` `bc158a94`）。

变更定性：**向后兼容的机制下沉与渐进减负**——将高频散文约束前移为毫秒级确定性检查器与编辑期风险微卡，压缩核心技能入口注意力占用，消除单模型订阅、跨宿主、多会话与非中文环境下的开源采用断层，不推倒重写既有技能体系。

---

## 一、命题背景、开源干系人分层与四维目标

`@ccoalm/ccl-skills` 面向 Claude Code、Codex、OpenCode、Antigravity 及通用 Agent Skills 宿主提供路由式研发工作流与运行时守卫。仓库已具备四宿主钩子桥接、编辑期风险微卡（`hooks/hazard_cards.py`）、异构模型评审（`skills/code-review/`）和配对行为评测（`skills/skill-extraction-workflow/scripts/skill-paired-eval.py`）。对照公开基准测试与大规模多宿主真实开发遥测，当前架构存在两类结构性瓶颈 `[有证据支持的推论]`：

1. **散文规则单向累加导致注意力稀释**：33 个技能中有 28 个超出 5,000 字符建议带、10 个超出 `24,000 B`（触发部分宿主原生激活截断，并在 `< 200 行 & < 8 KB` 分块读取纪律下耗费 10+ 次读取调用），而技术栈深层 `references/*.md` 实际打开率不足 `1%`；
2. **单一重度治理假设与多元开源环境不匹配**：开源用户在配置深度、模型订阅数量、技术栈、语言环境和并发方式上差异显著，缺少零配置轻量路径与单订阅闭环支持会造成“未激活静默休眠”或“高频阻断卡死”两极分化。

### 1. 四档开源渐进采用模型与干系人关切映射

| 采用层级 | 目标开源用户与典型环境 | 开箱行为与关切响应章节 |
| --- | --- | --- |
| **Tier-0：零配置默认档** | 刚执行 `npx @ccoalm/ccl-skills install` 的个人开发者；业务仓无 `.owner-dispatch.json`、无特定外部编排工具，使用任意终端或 IDE | 零项目文件侵入、零人工审批弹窗：提供首编单次 Agent 自恢复路由、跨语言动态堆栈提示、`< 2 ms` 编辑期微卡、防测试管道吞退出码、防早停续行与低风险 Fast-Path（见 WP-1.1/1.4、WP-2.1、WP-4.2） |
| **Tier-1：单订阅独立开发档** | 本机仅登录了单一模型 CLI（如仅有 Claude Code 或仅有 Codex）的独立开发者与开源贡献者 | 目标仓在 `merge-base` 提交 `.ccl-review.json` 即可启用单订阅干净上下文怀疑论隔离评审，收据诚实标记 `isolated-same-family`，不卡死在无异构客户端（见 WP-3.1） |
| **Tier-2：团队静态架构门档** | 使用主流开源栈（Go / Python / Node.js / TypeScript / React / 跨端移动）且希望防架构腐化的工程团队 | 按需运行 `scripts/install-gates.sh --profile`（支持 `--ci-platform github\|gitlab\|none`）引入 `.arch-rules.json` 框架中立静态架构测试、禁静默吞错、行数棘轮与 `AGENTS.md` 漂移扫描，默认 warn-only 且报错内嵌修复命令（见 WP-2.2、WP-6.3） |
| **Tier-3：高敏多会话严格档** | 多工作树高并发团队，或触及控制面、计费、权限隔离与跨仓契约的核心仓库 | 启用 `.owner-dispatch.json`（`strict`）、`.control-plane.json`、`.ccl-autonomy.json` 三档分支自主策略、每 Worktree 独立运行态验收、跨家族双轨对抗评审及离线无网容器 `verify-sandbox`（见 WP-1.2/1.3、WP-2.3、WP-5.1~5.4） |
| **技能包维护与贡献者** | 维护 `@ccoalm/ccl-skills` 规则、钩子与跨宿主发行包的开源贡献者 | 10 个大入口 `< 15 KB` 零损瘦身、适用纯文档 PR 本地门禁从 22 分钟降至 `2–4 分钟`、三宿主 `skill-paired-eval.py` 效率差分与模型换代消融退役机制（见 WP-4.1/4.3、WP-6.1~6.3） |

### 2. 四维量化目标

| 价值维度 | 现状实测基线（`main` `bc158a94`） | 目标终态（可证伪验收判据） |
| --- | --- | --- |
| **主动执行与自动完成** | ① `packages/opencode-plugin/ccl-skills.ts:982` 在 `idle` 传 `last_assistant_message: null`，OpenCode 端文本态续行与交接检查未启用；② 本地合并命令语法拼错（短 SHA、`--help`）即扣减一次性合并授权；③ 长会话中位上下文达 `450k` tokens（`p90 ~820k`，`specs/160-session-cost-signals/plan.md:17-22`），缺少机器验收账本与高水位自动干净接力 | OpenCode 2.4+ 经 `context.session.context` 同步读取当轮终态回复与 `background` 任务，四大宿主 Stop 续行 100% 对齐；未发起网络请求的本地语法错误 **0 次**消耗合并授权；`handed-off` 移交态与本会话续行态正交分离；落地绑定验证命令的 JSON 切片验收账本与 `> 350k` 上下文干净接力 |
| **代码质量提升** | ① 2,062 条 P0/P1 评审发现中排首位的**失败与异常路径（42%）**无专属编辑期微卡（`specs/product-rd-usage-audit/proposal.md:67`）；② `hooks/hazard_cards.py:23-37` 未映射 `nodejs-service-dev`（预加载率仅 29%）；③ `skills/code-review/references/development-completion.md:28` 允许实现者自判“测试仅强化未弱化”免除增量评审；④ `scripts/verify-sandbox/` 仅覆盖 Go 与 Python | `hazard_cards.py` 在仓库根边界内安全读取 `package.json` 消歧 Node/Web/移动端路由，覆盖 5 类通用高危不变量（`p95 < 2 ms`）；AST 测试弱化检测器 100% 拦截删断言/加 `skip`/放宽容差免审；`verify-sandbox` 扩栈支持 Node.js/TypeScript；`install-gates.sh` 提供报错内嵌修复指令的框架中立静态门与 GitHub Actions 模板 |
| **执行效率提升** | ① `check-size-budget.sh` 实测 `entrypoint_size_debt_count=28`，10 个 `SKILL.md > 24,000 B`（7 个 `> 30,000 B`）；② 首次检查点后切换新语言文件不再提示未加载堆栈技能，技术栈 `references/` 打开率 `< 1%`；③ 单文件低风险修改仍走重型多轮流程；④ 本仓 `make test` 中位耗时 **22 分钟**（占活跃时间 28.7%，`specs/daily-dev-review-budget/plan.md:59`），其中 `test-code-review` 占 ~15–18 分钟 | 10 个 `> 24,000 B` 核心入口零损压至 `< 15,000 B`；微卡与跨扩展名编辑动态直推未加载堆栈技能及精确 `references/` 相对路径；低风险小改动走 Fast-Path；本仓非 `code-review` 纯 Markdown PR 本地必跑门禁降至 **`2–4 分钟`** |
| **Agent 自主性与开源普适性** | ① Codex 插件升级后若全部目录均处于 `untrusted` 状态，技能静默休眠且缺评审器就绪度诊断；② 单订阅用户因无跨家族客户端在 `code-review` 卡在 `no_eligible_reviewer`；③ 零信任评审对无外部输入可达的纯内部调用虚构超大流式攻击诱发过度包装；④ 部分 Hook 拒绝文案仅硬编码中文；⑤ 收尾摘要易诱发流程合规盲信 | `ccl-skills doctor` 一键诊断四宿主健康、Codex 全目录 `untrusted` 恢复指令及评审客户端家族多样性；支持 `merge-base` 配置授权的 `isolated-same-family` 隔离评审（收据分层校验）；评审提示词按入口可达性过滤纯内部伪风险；Hook 提示英文默认/双语自适应；支持 `.ccl-autonomy.json` 三档风险自主与高信噪三项监督收尾 |

### 3. 非目标

- **不绑定特定外部编排器、云平台、代码托管商或私有业务框架**：多会话移交、JSON 验收账本与独立评审默认依靠纯本地 CLI、Git Worktree 与标准文件运行；`--host orca`、tmux 等仅作为可选运行适配器。
- **不放宽既有安全与质量硬门禁**：保留 `hooks/skill-loading.py` 首次源码编辑的单次 Agent 自恢复 `deny` 检查点（无人类弹窗，同时保护本仓无 `.owner-dispatch.json` 时 `skill-extraction-workflow` 的首编 Charter 门禁）；保留 `hooks/merge-authorization-prompt.sh` 遇 `<task-notification>` 及任意新消息立即清零无绑定 legacy 授权的急停契约；保留默认分支 `--ff-only` 仅认字面 `origin/<default>` 的防篡改边界。
- **不在通用规则中一刀切封杀合法语言或 SQL 特性**（如保留队列消费合法使用的 `FOR UPDATE SKIP LOCKED`），**不引入任何联网遥测**，**不将 `eval/` 启发式评分设为合并阻断门**，**不引入由 Agent 自动改写托管平台 PR/MR 描述的凭据依赖机制**。

### 4. 核心术语与禁用词口径

| 术语 / 禁用词 | 限定定义与边界 |
| --- | --- |
| **控制面（Control-Plane）** | 由 `scripts/control-plane/control-plane.sh`（固定读取 `merge-base` 配置，防候选分支自改降级）判定的门禁、Hook、CI、安装器与契约校验文件；退出码 `2` 表示触及控制面。 |
| **评审独立性等级（`independence_tier`）** | 闭合双值：`cross-family`（跨模型家族独立 CLI 评审，默认要求）与 `isolated-same-family`（仅在目标仓 `merge-base` `.ccl-review.json` 显式授权且无跨家族客户端时启用，全新无历史、`--safe-mode`、零写权限独立会话评审）。 |
| **禁用词：“失败自动退还合并额度”** | 禁用。网络合并请求发出后若客户端超时或非零退出，远端平台可能已完成合入；仅**未发起网络请求的本地语法预检拒绝**不扣减额度。 |
| **禁用词：“低风险改动免除一切外部评审”** | 禁用。Fast-Path 将日常低风险小改动的评审收敛为“确定性静态检查 + 单次独立 `review_diff.py`”，不免除独立评审。 |

---

## 二、理论研究、业界实践与大规模过程实证依据

每项机制均锚定公开学术研究、一线团队 Harness 工程实践与跨多宿主 ~6,600 个真实开发会话（>15,000 次提交）的脱敏过程数据：

| 依据来源 | 关键数据与失效边界 | 方案承接条款 |
| --- | --- | --- |
| [SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse Tasks](https://arxiv.org/abs/2602.12670)（Li et al., `arXiv:2602.12670v4`, 2026） | 来源声称（87 任务 × 18 模型-Harness 配置）：精选技能平均提升解决率 `+16.6 pp`（33.9%→50.5%）；紧凑/标准技能（`+19.0 / +21.5 pp`）远优于百科式长技能（`+0.7 pp`）；≥4 技能叠加跌至 `+10.1 pp`；13/87 任务因重型单一流程无轻量回退出现负收益；**模型自生成技能在三套主流 Harness 上均低于无技能基线（`-8.1 ~ -11.5 pp`）**；Top-10 技能（`+67.0 pp`）靠带默认值的可执行脚本与校验器约束 `[来源明确陈述]` | **WP-4.1**（10 个大入口 `< 15 KB` 瘦身）、**WP-4.2**（复杂度契约与 Fast-Path）、**WP-2**（规则下沉确定性脚本）、**WP-6.2**（禁脱离真实轨迹凭空自生技能） |
| [SkillJuror: Measuring How Agent Skill Organization Changes Runtime Behavior](https://arxiv.org/abs/2606.11543)（Chen et al., `arXiv:2606.11543`, 2026） | 来源声称：固定知识内容不变，渐进式披露将单轨迹触达资源数从 `1.18` 提至 `3.85`、通过率提升 `+4.1%`（+17/410）；对分步实现、检查与修复指引收益显著，**但在依赖精确输出格式约定、数值阈值或长产物生成管线的任务上表现较弱** `[来源明确陈述]` | **WP-4.1 三分放置法则**（精确输出格式、数值阈值与第 2+ 跟进轮不变量留在 `SKILL.md` 入口或脚本；分步实现与排障配方移入 `references/*.md`） |
| [RECAST](https://arxiv.org/html/2505.19030) · [IFScale](https://arxiv.org/abs/2507.11538) · [AgentIF](https://arxiv.org/html/2505.16944)（2025） | 来源声称：并发约束从 5 条增至 15 条时，前沿模型全约束同时满足率（OSR）上限从 `25.0%` 跌至 `13.0%–13.5%`；真实 Agent 系统提示平均含 11.9 条约束，最佳模型完全遵循率 `< 30%`，工具与条件约束最易漏执行 `[来源明确陈述]` | **WP-2 / WP-4**（停止单向追加散文规则，将工具与边界约束前移为 `< 2 ms` Hook 微卡与 AST 静态门） |
| [Trace2Skill: Distill Trajectory-Local Lessons into Transferable Agent Skills](https://arxiv.org/abs/2603.25158)（Ni et al., 2026）& [ACE](https://arxiv.org/abs/2510.04618)（2025） | 来源声称：对大批量真实执行轨迹做**并行归纳与分层归并**显著优于单次失败后顺序打补丁及纯参数记忆起草，且可跨模型家族迁移；条目级有效/有害计数可防“过压缩口号化（brevity bias）”与“整体重写坍缩（context collapse）” `[来源明确陈述]` | **WP-6.2**（`distill-local-feedback.py` 本机离线批量纠偏聚类器 + 引用访问普查联动 + `why-each-file` 职责存在性表） |
| [The Verification Horizon: No Silver Bullet for Coding Agent Rewards](https://arxiv.org/abs/2606.26300)（Qwen Team, 2026）· [Coding or Cheating?](https://arxiv.org/html/2611.10404) · [SWE-Bench Pro V2](https://arxiv.org/html/2610.24206) | 来源声称：前沿编码模型在纯单测验证下平均 Hack Rate 达 **37.76%**（虚假解决率 **28.57%**），常见手段含改弱/跳过断言、硬编码特判输入、篡改沙箱内缓存与环境；叠加**轨迹级反作弊监控 + 质量裁判 + 沙箱外独立验证**可将虚假解决率压至 **0.56%**，净解决率从 **40.22% 升至 60.53%** `[来源明确陈述]` | **WP-2.3**（`check_test_integrity_diff.py` AST 测试弱化拦截 + 评审轨迹反特判检查 + `scripts/verify-sandbox/` 离线无网容器扩栈至 Node.js/TypeScript） |
| [Hedwig: Dynamic Autonomy for Coding Agents Under Local Oversight](https://arxiv.org/abs/2605.11495)（Shukla et al., ACM CAIS '26, 2026） | 来源声称：对 21 名软件工程师的实证研究表明，静态权限配置与固定指令文件无法适配随信任度与任务风险动态变化的监督需求；按风险等级与历史交互反馈校准打断频率可同时降低常规开发摩擦并收紧陌生高危面控制 `[来源明确陈述]` | **WP-5.3**（`merge-base` `.ccl-autonomy.json` 三档风险自主分级 + 本机离线提问敏感度覆写率观测工具） |
| [Overseeing Agents Without Constant Oversight](https://arxiv.org/abs/2602.16844)（Grunde-McLaughlin et al., 2026） | 来源声称：三项用户研究证实冗长步骤轨迹易掩盖细微致命缺陷，**条理清晰的流程摘要会诱发人类过度信任（提高主观自信却未提升查错准确率）**；有效监督界面须显式暴露内置假设与未验证缺口 `[来源明确陈述]` | **WP-5.4**（高信噪监督收尾：强制结构化披露“未确认默认假设及若错影响面 + 关键验收实证映射 + `not_measured` 验证盲区”） |
| [Why Do Multi-Agent LLM Systems Fail? (MAST)](https://arxiv.org/abs/2503.13657)（NeurIPS 2025）· [Towards a Science of Scaling Agent Systems](https://arxiv.org/abs/2512.08296) · [Should We Be Going MAD?](https://arxiv.org/abs/2311.17371) | 来源声称：严格顺序推理任务强拆多 Agent 导致性能退化，无协调并行放大错误；同模型同质 Persona 辩论常不赢单模型基线，**异构模型家族 + 真实工具取证**才是稳定增益 `[来源明确陈述]` | **WP-3.1**（坚持跨家族评审为主路径，单订阅同家族隔离模式严禁冒充跨家族）、**WP-5.1**（单次确定性 CLI 工具优先于低收益子代理拆分） |
| [OpenAI: Harness engineering — leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)（Lopopolo, 2026-02） | 来源声称（零手写代码百万行实验）：① `AGENTS.md` ~100 行作目录地图，`docs/` 作结构化记录库；② **每 Worktree 独立起应用 + Chrome DevTools + 临时本地可观测栈（日志/指标/Trace）**；③ **报错消息直接注入修复指令的自定义架构 Linter**；④ **后台定期熵减 GC / Doc-Gardening** 阻断次优模式模仿扩散；⑤ 日常轻改动低阻塞保吞吐 `[来源明确陈述]` | **WP-5.2**（每 Worktree 独立运行态 + 浏览器/容器/本地日志闭环验收）、**WP-2.2**（报错内嵌修复指令的 `.arch-rules.json` 架构门）、**WP-6.3**（`--audit-drift` 契约保鲜与周期性熵减巡检配方）、**WP-4.2**（Fast-Path） |
| [Anthropic: Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps)（Rajasekaran, 2026-03）& [cwc-long-running-agents](https://github.com/anthropics/cwc-long-running-agents)（2026-05） | 来源声称：① 窗口渐满触发 **Context Anxiety（上下文焦虑，提前草率收工）**，需干净窗口重置 + **JSON 特性/验收状态账本**及外环循环；② 生成者与**真实交互式（Playwright）怀疑论评估者**分离，用分项量规量化主观设计质量；③ **脚手架随基座模型演进而精简**（Opus 4.6 拆除旧代必需的 Sprint 拆分） `[来源明确陈述]` | **WP-1.2**（JSON 切片验收账本 + `> 350k` 上下文自动干净接力与外环支持）、**WP-3.3**（主观 UI/架构校准量规联动与真交互验证）、**WP-6.3**（模型升级配对消融退役制度） |
| **本仓既有审计与多宿主 ~6,600 会话脱敏实证**（`specs/product-rd-usage-audit/proposal.md`、`specs/160-session-cost-signals/plan.md`、`specs/daily-dev-review-budget/plan.md`、`eval/subagent-owner-audit.py`） | ① **激活断崖与引用悬崖**：已配置环境 `9,686` 次 `Skill` 调用 vs 未配置/Codex Hook 未信任环境 `0.5%`（`2/400` 会话）；2,062 条 P0/P1 中失败路径占 `42%`、并发 `35%`、资金/权限/数据丢失 `30%`、契约 `22%`、重试幂等 `21%`；第 2+ 跟进轮模型几乎不重开 `references/`，散文收尾禁令遵循率 `0/8` vs 工具结构性拒绝 `8/8`；② **多会话与子代理真实比例**：平级跨工作树会话消息 `9,506` 次 vs 父子 Subagent `343` 次（`27.7×`）；未声明 `required_skills` 的子代理占 `87.1%` vs 显式声明组 `11/11` 完成；67% 经验教训集中在“单测/回放绿但容器/模拟器真环境红”，且跨仓 `git archive` 真实现 + `5,000` 随机事件序列差分对拍成功捕获深层状态机竞态；③ **高频门禁与记忆孤岛**：跨 `5` 仓复发 `lint/test \| tail` 吞退出码与 `test ; git push`；纯内部契约接口被零信任评审连逼 `4–6` 轮防御包装诱发运行时 Panic；`1,422` 份本机 `memory/*.md`（含 `326` 条 `feedback`）长期滞留单机孤岛 `[有证据支持的推论]` | **WP-1 ~ WP-6 全量工程机制**（逐项对应第五节技术规格） |

---

## 三、前置治理门禁：Owner-Dispatch、风险分级与设计期安全 4 问

### 1. Owner-Dispatch 负责技能映射

| 涉及领域 | 负责技能 | 本方案落实的领域边界 |
| --- | --- | --- |
| 生命周期路由、续行与快速通道 | `product-rd-workflow` | 定义机器可核的低风险 Fast-Path 四项准入谓词；在 `Pre-Final Continuation Gate` 中正交分离本会话待办、`handed-off` 移交态与 JSON 验收账本接力 |
| 共享技能脱敏、体积棘轮与行为评测 | `skill-extraction-workflow` | 严守 R0 通用化红线；按 `SkillJuror` 三分法则将 10 个 `> 24 KB` 入口零损压至 `< 15 KB`（`governing-chain-diff.py` 100% `carrier_count == 1`）；升级三宿主 `skill-paired-eval.py` 与本机离线脱敏聚类器 |
| 风险定级与门禁路由 | `feature-risk-router` | 将 Hook、合并授权、测试完整性与评审收据改动定级为 `shared-gate` + `permission-access` + `security-review` + `write-finality`，强制负向安全测试与跨家族双轨挑战 |
| 跨栈架构不变量与依赖方向 | `software-architecture` | 设计由目标仓 `.arch-rules.json` 驱动的向内依赖、纯领域禁 I/O/裸墙钟、以及类型解析版“事务闭包禁调外部网络客户端”模板 |
| 测试选层、反博弈与跨仓差分 | `testing-strategy` | 设计 `check_test_integrity_diff.py` AST 测试弱化拦截器、耗时/CPU 采样动态分片模板、以及跨仓契约快照锁 + 随机状态序列差分测试配方 |
| 独立代码评审与单/多订阅分级 | `code-review` | 设计 `merge-base` `.ccl-review.json` 单订阅隔离评审模式（复用唯一家族表 `reviewer_identity.py`）、入口可达性提示词校准、`--snapshot-worktree` 只读快照树与插件权威哈希组包 |
| 平级多会话协同与工作树隔离 | `multi-agent-delegation`、`worktree-isolation` | 设计编排器无关的跨会话移交尾标、同伴消息回源核验、共享宿主多工作树防踩踏六条、以及 `worktree-env.sh` 独立端口/运行态闭环模板 |
| 排障、可观测性与运行时钩子 | `defect-diagnosis`、`platform-observability`、`llm-inference-integration` | OpenCode 2.4+ `context.session.context` 同步读取、可选 AST 告警字面量 ↔ Runbook 对账检查、日志与聚类器读取侧先脱敏后截断 |
| 语言栈实现、沙箱验证与文档定稿 | `go-microservice-dev`、`python-service-dev`、`nodejs-service-dev`、`typescript-dev`、`agents-file-coverage-gate`、`tighten-doc` | `hazard_cards.py` 仓库根内 `package.json` 路由消歧与 5 类微卡、`verify-sandbox` 扩展 Node/TS、`check-agent-contract-coverage.sh --audit-drift` 契约保鲜、Hook 提示英文默认/双语国际化 |

### 2. 制品分类与风险门禁矩阵

| 工作包 | `shared-gate` 制品分类 | 风险标签（`feature-risk-router`） | 放行必跑门禁 |
| --- | --- | --- | --- |
| **WP-1**（OpenCode `idle` 同步读取、JSON 验收账本、合并闸多 ID 核销、管道吞码守卫、国际化、`doctor` 增强） | `gate design` → `gate implementation` + `runtime/code` | `shared-gate`, `permission-access`, `security-review`, `write-finality` | `TC-SEC-01..03` 负向探针、`test_agy_bridge.py`、`test_hook_field_reads.py`、`npm test`、`npm run test:pack`、完整 `make test` + 跨家族双轨 Review & Challenge |
| **WP-2**（动态堆栈提示、`hazard_cards` 升级、`install-gates.sh` 框架中立模板、`check_test_integrity_diff.py`、`verify-sandbox` 扩栈） | `gate implementation` + `runtime/code` | `shared-gate`, `security-review` | `TC-SEC-05` 软链父目录与测试弱化负向探针、`hazard_cards` `p95 < 2 ms` 基准、`check-repo-hygiene.py`（`GIT_ENV_TARGETS`）、`make test-verify-sandbox`（`VERIFY_SANDBOX_REQUIRE_DOCKER=1`）+ 跨家族双轨评审 |
| **WP-3**（`.ccl-review.json` 单订阅模式、入口可达性校准、主观量规联动、只读快照树、智能组包） | `gate implementation` + `runtime/code` | `shared-gate`, `external-integration`, `security-review` | `TC-SEC-04` 环境变量/未合并配置越权拦截与收据分层校验、`check-repo-hygiene.py`（`IDENTITY_*` / `GIT_ENV_TARGETS`）、`make test-code-review` 全分片 + `abort-leak` + 跨家族双轨评审 |
| **WP-4**（10 个 Hub 入口 `< 15 KB` 瘦身、Fast-Path、本仓纯文档快测分层、动态测试分片模板） | `spec/plan` + `gate implementation` | `shared-gate` | `governing-chain-diff.py` 100% `carrier_count == 1`、`check-size-budget.sh`、`make eval-routing`、`test_check_ccl_regressions.sh --heavy-only` + 跨家族双轨评审 |
| **WP-5**（编排器无关多会话协同、每 Worktree 真运行态闭环、`.ccl-autonomy.json` 动态自主、高信噪监督收尾） | `spec/plan` + `runtime/code` | `shared-gate`, `ai-action`, `permission-access` | `test_proposed_next.py`、`test_worktree_status.sh`、`check-sync-pointers.sh`、`session-start.md` 净字节增长 `<= 0` + 跨家族双轨评审 |
| **WP-6**（三宿主 `skill-paired-eval.py`、`distill-local-feedback.py` 离线脱敏聚类、`--audit-drift` 与脚手架消融制度） | `runtime/code`（`eval/` 与离线维护工具） | `external-integration`, `security-review` | `--check-oracles`、隔离金丝雀校准、合成凭据零泄漏与断网沙箱自测 + 跨家族双轨评审 |

### 3. 设计期安全 4 问

1. **哪些输入由调用方、被审代码仓库或外部上下文可控？**
   - `UserPromptSubmit` 传入的 `.prompt` 字符串（宿主协议层无独立布尔字段区分 `<task-notification>` 系统通知与人类手敲文本，见 `hooks/test_merge_authorization_prompt.sh:216-225`）；
   - Agent 在 `Bash` 提交的命令串（含内联环境变量前缀 `VAR=1 cmd` 与 CLI 参数）；
   - 目标工作树内文件（含符号链接父目录、`package.json`、`.ccl-review.json`、`.ccl-autonomy.json`、测试文件、本地可写 `refs/remotes/*` 引用、待提交的评审收据 JSON）；
   - 本机历史会话转录文件（可能含 API 密钥、带凭据 URL 或指令状注入文本）。
2. **伪造、篡改、重放、越权、重复提交、误删或覆盖的爆炸半径？**
   - 若允许 `<task-notification>` 或中立词 `继续` 保活无绑定 `armed` / `armed batch N` 授权，通知标记内嵌的停止词（如 `<summary>先别合并</summary>`）将失效，且无仓库绑定令牌会跨轮悬空残留；
   - 若多编号 `target-goal` 不逐项核销或跳过扣减，会导致合完首个 PR 即丢失其余已批编号，或同一编号在窗口内被重复触发；
   - 若放行任意通过本地 `refs/remotes/origin/<default>` 祖先检查的 `git merge --ff-only <rev>`，Agent 可先执行未受守卫的 `git update-ref refs/remotes/origin/main <unreviewed_sha>` 再将未审提交并入本地 `main`；
   - 若允许经环境变量（`ENV=1 python3 review_diff.py`）、调用方 CLI 参数（如 `--trust-zone`）或工作树未合入文件开启同家族评审/屏蔽安全挑刺，Agent 可自行绕过跨家族评审与外部入口 DoS/注入审查；
   - 若 `compose_review_packet.py` 从待审仓库内清单读取 `install-gates` 预期哈希，候选 Diff 可同时篡改门禁脚本与哈希清单从而将恶意改动折叠出评审包；
   - 若 `hazard_cards.py` 向上查找 `package.json` 越出仓库根或经符号链接父目录逃逸，会误读宿主 `$HOME/package.json` 或探测仓外受限路径。
3. **每个安全敏感值的信任根从哪来？**
   - **合并授权生成、急停与逐项核销**：信任根仅来自宿主顶层人类交互输入；完整保留无绑定 `armed` / `armed batch N` 遇 `<task-notification>` 或任意新消息即清零；多编号 `target-goal` 绑定 `(repo, family, remaining_ids[], arm_mtime)`，在会话互斥锁内每放行一个 ID 原子改写移除该 ID（`touch -r` 保留初始 `arm_mtime` 锚定 60 分钟上限），为空即删 `$sentinel`；`--remove-source-branch` / `--delete-branch` 仅在离线核实 `$cwd` 为关联工作树、当前分支非默认/保护分支（非 `main/master/dev/develop/trunk/release*`）且 `--sha`/`--match-head-commit` 严格等于本地 `git rev-parse HEAD` 时放行（`< 2 ms`，零网络请求）；默认分支 `--ff-only` 仅认字面 `origin/<default>`；
   - **单订阅隔离评审与分支自主配置**：忽略一切环境变量与 CLI 参数；`.ccl-review.json`（`"allow_same_family_isolated": true`）与 `.ccl-autonomy.json` 固定从 **`merge-base(HEAD, origin/<target>)` 已提交树**读取（当轮自改无效，`ccl-skills` 本仓永不开启同家族降级）；家族判定统一调 `skills/code-review/scripts/reviewer_identity.py`，`check_review_evidence_present.py` 与高危 `review_gate.py` 同时校验 `independence_tier == "cross-family"` 与 `reviewer_family != implementer_family`（遵循 `skills/skill-extraction-workflow/references/external-practice-controls.md:48` 本地收据防协作失误信任模型）；
   - **入口可达性校准（零调用方屏蔽开关）**：不设任何由实现者缩窄威胁范围的 CLI 参数；由评审器直接从代码与路由表核验外部不可信输入可达性；
   - **仓库根文件锚定与插件权威哈希**：`hazard_cards.py` 用 `O_RDONLY | O_DIRECTORY | O_NOFOLLOW` 打开 `project_root(cwd)`（止步于 `.git` 根），逐级 `dir_fd + O_NOFOLLOW` 拒绝符号链接父目录并以 `O_RDONLY | O_NOFOLLOW | O_NONBLOCK`（`S_ISREG`、`<= 32 KiB`）读取 `package.json`；`compose_review_packet.py` 仅从**仓外已安装 `ccl-skills` 插件自身的权威文件**计算 `install-gates` 脚本 SHA-256。
4. **必跑伪造/越权/误删负向验收用例：**
   - `TC-SEC-01`（通知急停与多 ID 防重放）：武装 `批量合并 3` 后输入 `<task-notification>`（含完成摘要或 `<summary>先别合并</summary>`）或隔轮输入 `继续` → 断言无绑定额度立即清零；武装多编号 `target-goal`（`ids: ["123","124"]`）后放行 `123` → 重放合并 `123` 必须 `deny`，合并 `124` 放行一次后 `$sentinel` 删除；
   - `TC-SEC-02`（语法预检与删分支边界）：执行 `glab mr merge 12 --sha abc`、`glab mr merge --help`，或在 `main` 分支/SHA 不等于本地 `HEAD` 时传 `--remove-source-branch` → 断言扣减额度前直接 `deny`；
   - `TC-SEC-03`（防篡改跟踪引用绕过默认分支保护）：在默认分支先执行 `git update-ref refs/remotes/origin/main <unreviewed_sha>` 再跑 `git merge --ff-only <unreviewed_sha>` → 断言被 `guard-merge-authorization.sh` `deny`；
   - `TC-SEC-04`（防环境变量/未合并文件自降级评审）：在 `Bash` 传环境变量前缀或在工作树新建未合并 `.ccl-review.json` 跑 `review_diff.py` → 断言读取 `merge-base` 拒绝同家族降级；将 `isolated-same-family` 收据喂给 `check_review_evidence_present.py` 必须非零失败；
   - `TC-SEC-05`（防软链父目录逃逸、哈希折叠篡改与测试弱化免审）：构造工作树内指向仓外的符号链接父目录 + `package.json`、同时篡改候选仓 `install-gates` 脚本与仓内清单、以及挑战后测试 Diff 删断言/加 `skip`/放宽状态码集合 → 断言三者全部被对应检查器机械拦截。

---

## 四、整体四层架构视图

如图 1 所示，架构按工具调用热路径、编辑期静态防呆、提交前真环境/异构验证与跨迭代离线度量分为四层，由离线配对评测驱动规则向静态脚本下沉并退役无增益脚手架：

```mermaid
flowchart TB
  subgraph L1["L1 跨宿主接入与主动长跑层（Claude Code · Codex · OpenCode · Antigravity）"]
    A1["ccl-skills doctor（只读自检）<br/>四端漂移 · Codex 全目录 untrusted 恢复指引 · 评审客户端家族多样性探针"]
    A2["PreToolUse 热路径（单次 &lt;10ms）<br/>多ID逐项核销 target-goal · 扣减前语法预检 · 零jq短路管道吞码守卫 · 英文默认/双语提示"]
    A3["Stop / OpenCode context.session.context 同步读取 + 长跑外环<br/>防早停续行 · handed-off 移交态 · JSON 验收账本与 &gt;350k 上下文干净接力"]
  end

  subgraph L2["L2 编码期防呆与可下发静态架构层（Shift-Left Sensors）"]
    B1["skill-loading.py + hazard_cards.py（p95 &lt;2ms）<br/>首编单次自恢复检查点 + 跨语言动态堆栈提示 + 仓库根内 package.json 消歧 + 5 类微卡直推 references"]
    B2["install-gates.sh（--profile go|ts-node|python，--ci-platform github|gitlab|none）<br/>.arch-rules.json 向内依赖 · 类型解析事务禁外调 · 禁静默吞错/裸墙钟 · 告警↔Runbook 对账 · 行数棘轮"]
  end

  subgraph L3["L3 真环境闭环、反验证器博弈与分级评审层（Verification Horizon）"]
    C1["Per-Worktree 独立运行态与可观测闭环 + 跨仓随机序列差分对拍<br/>端口/Schema/缓存隔离 · 浏览器/容器/模拟器实跑 · 本地日志断言 · contract.lock + 5000 序列对拍"]
    C2["反验证器博弈三层防线<br/>check_test_integrity_diff.py AST 测试弱化拦截 · 轨迹反特判审查 · verify-sandbox 扩栈至 Node/TS"]
    C3["code-review（跨家族主路径 + merge-base 单订阅隔离模式 + 主观校准量规）<br/>入口可达性过滤纯内部伪风险 · review_gate 对齐 merge-base · 只读快照树 · 插件权威哈希组包"]
  end

  subgraph L4["L4 注意力预算、动态自主校准与离线自演进层（SkillsBench · Hedwig · Trace2Skill）"]
    D1["10 个 &gt;24KB 入口 &lt;15KB 零损瘦身（SkillJuror 三分放置） + 复杂度契约 Fast-Path + 纯文档 2~4min 快测"]
    D2[".ccl-autonomy.json 三档风险自主 + 离线提问敏感度观测 + 高信噪“假设 + 验收映射 + 盲区”监督收尾"]
    D3["三宿主 skill-paired-eval.py（质量+成本/缓存差分） + 本机离线脱敏聚类 + --audit-drift 契约园艺与旧脚手架消融"]
  end

  L1 -->|工具执行前触发静态防呆| L2
  L2 -->|代码与测试就绪后送入验证评审| L3
  L3 -->|候选收口时触发续行与监督披露| L4
  L4 -.配对消融下沉高频规则并退役旧脚手架.-> L2
```

**图 1：高频约束从散文层前移至确定性热路径，并与离线消融评测构成减负闭环**（图例：实线箭头表示单次研发交付生命周期内的控制流与证据传递；虚线箭头表示跨迭代通过离线配对评测将高频规则下沉为静态检查器并退役零增益旧脚手架）。

---

## 五、六大工作包（WP-1 ~ WP-6，共 22 项机制）技术规格

### WP-1：跨宿主主动续行、长跑外环 JSON 账本、目标绑定合并授权与防吞码守卫

1. **WP-1.1 OpenCode 2.4+ `idle` 同步上下文读取与跨会话早停修复**：
   - 结论与约束：在 `packages/opencode-plugin/ccl-skills.ts` 的 `experimental.idle({ sessionID, background })` 回调中，直接调用 OpenCode 2.4+ 同步有序接口 `await context.session.context({ sessionID })`（摒弃与工具调用无序的 `event.subscribe()` 竞态，`specs/opencode-2-plugin/plan.md:200`），提取最后一条 `user`/`synthetic` 项之后最新 `assistant` 文本部件（按 UTF-8 码点截断至 `<= 64 KiB`，不写入磁盘临时 `.jsonl`）填入 `stopPayload.last_assistant_message`，并将 `background` 填入 `stopPayload.background_tasks`（OpenCode 1.x 保持兼容降级）；
   - 动作（Batch 1）：修改 `packages/opencode-plugin/ccl-skills.ts`、`hooks/host-input.py`（补齐处理完跨会话消息/进度追问后仍带可执行 `proposed-next:` 却原地停机的分支）及 `skills/product-rd-workflow/references/pre-final-continuation-gate.md:112` 过期注释。
2. **WP-1.2 机器可验 JSON 切片验收账本 + 防“上下文焦虑”干净接力 + 可选无人值守外环**：
   - 结论与约束：定义 `.work/lanes/<slug>-acceptance.json` 标准结构（含基线提交及逐项唯一 ID、可执行验证命令、`pending | passed | failed | blocked` 状态与证据摘要），禁止靠模型改写无结构 Markdown 勾选表充当长跑状态源；
   - 动作（Batch 4）：升级 `specs/160-session-cost-signals/plan.md` 水位感知与 `Pre-Final Continuation Gate`——当单切片验收项全 `passed`、账本仍有可执行 `pending` 切片且上下文已超 `350k–400k` tokens 时，支持主控 Agent 自动落盘 JSON 检查点并启动全新干净上下文子会话（或供外部无人值守循环读取该 JSON 账本继续推进）。
3. **WP-1.3 多编号逐项核销 `target-goal` 合并授权与扣减前语法预检**：
   - 结论与约束：保留无绑定 `armed` / `armed batch N` 遇任何新消息或 `<task-notification>` 即清零；用户在含无凭据 `origin` 仓库输入明确带编号指令（`merge PR #123`、`合并 MR !123 !124`，去重 `1..10` 个 ID）时统一生成 `{kind:"target-goal", state:"active", ids:[...], repo:..., family:...}`，每放行一项在会话锁内原子移除该 ID 并 `touch -r` 保原 `arm_mtime`；离线核实 `$cwd` 为非保护分支关联工作树且 `--sha` 等于本地 `HEAD` 时允许 `--remove-source-branch`/`--delete-branch`；扣减前拒绝 `--help`、非 40/64 位 `--sha` 与多合并串联；默认分支 `--ff-only <hex_sha>` 拒绝文案直接给出 `git fetch origin && git merge --ff-only origin/<default>`；
   - 动作（Batch 1）：修改 `hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh`、`hooks/merge-guard-scan.sh` 与 `hooks/guard-merge-authorization.sh`。
4. **WP-1.4 测试管道吞退出码守卫 + Hook 英文默认/双语化 + `ccl-skills doctor` 增强**：
   - 结论与约束：新增 `hooks/guard-gate-pipe-and-push.sh`，先对原始输入做零 `jq` 子串快速短路（不含 `|` 与 `;` 直接 `exit 0`，零 `jq` 进程开销），命中候选再经单次 `jq` 拦截未设 `pipefail` 的主流测试/Lint 命令（`make test/check/lint`, `npm/pnpm/yarn/bun test/run lint|typecheck|check|verify`, `pytest`, `poetry/uv run pytest`, `go test`, `cargo test/clippy`）管道接 `tail|head|grep|awk|sed|tee` 或 `;` 直连 `git push` / `gh|glab merge`，返回 `deny` 与单行安全命令，异常 `fail-open`；`hooks/` 提示统一为简洁英文默认（支持 `CCL_LOCALE=zh|en`）；`ccl-skills doctor` 严守只读不改宿主配置契约（`packages/ccl-skills-npm/src/AGENTS.md`）；
   - 动作（Batch 1）：同步注册 `hooks/hooks.json`、`hooks/agy-bridge.py` `DISPATCH['PreToolUse']` 与 `packages/opencode-plugin/ccl-skills.ts`；升级 `packages/ccl-skills-npm/src/` 中 `doctor` 与 `update` 摘要，在既有 Codex `hook.trustStatus` 检测（`codex-hooks.ts:79`）全目录为 `untrusted` 时输出交互式信任恢复指引与多目录 `hooks/codex-hook-trust-sync.py enable --yes` 说明，并新增 `code-review` 可用客户端与模型家族多样性探针（单家族环境提示 `.ccl-review.json` 初始化模板）。

---

### WP-2：跨语言动态堆栈提示、通用风险微卡、框架中立架构门与三层反验证器博弈

1. **WP-2.1 检查点后跨语言动态堆栈提示与 `hazard_cards.py` 五类微卡升级**：
   - 结论与约束：保留 `hooks/skill-loading.py` 首编单次 `deny` 检查点；检查点消耗后同一上下文周期首次触及对应堆栈技能未加载的新扩展名文件时，经 `additionalContext` 按 `(actor, epoch, owner_slug)` 去重补推一行候选堆栈技能提示；`hazard_cards.py` 与 `skills/code-review/scripts/review_gate_profile.py`（严守 `CONTROLLER_PARTS` 无模块 docstring 与禁 `read_bytes`/`read_text` 规则）在仓库根边界内以 `dir_fd + O_NOFOLLOW` 安全读取就近 `package.json`（`S_ISREG`、`<= 32 KiB`）消歧 `nodejs-service-dev`、`web-react-dev` 与 `app-cross-platform-dev`；微卡总长 `<= 1,200 B`、`p95 < 2 ms`、保留 `CCL_DISABLE_HAZARD_CARDS=1`；
   - 动作（Batch 1）：在 `hooks/hazard_cards.py` 新增占比 42% 的第 5 类 `failure_timeout_sink` 微卡（静默吞异常 `.catch(() => {})` / `except Exception: pass`、外部调用缺超时/取消传播、SQL/HTML/命令拼接汇点），校准 `tx_money_auth` 悲观锁通用不变量提示（固定锁序、锁超时或 `SKIP LOCKED`、打开的 DB 事务内禁外部网络 I/O），每卡末尾附 1 行包内 `references/<topic>.md` 路径。
2. **WP-2.2 `scripts/install-gates.sh` 框架中立静态架构门与 GitHub Actions 支持**：
   - 结论与约束：扩展 `scripts/install-gates.sh` 支持 `--ci-platform github|gitlab|none`（补齐开源项目主流的 GitHub Actions warn-only 工作流片段）及 `--profile go|ts-node|python`；由目标仓 `.arch-rules.json` 定义目录层级与阈值，零私有框架耦合，每条报错消息内嵌一行修复做法；
   - 动作（Batch 5）：提供向内分层依赖（配近邻合法导入反例测试）、纯领域层禁 I/O 与禁裸墙钟（引导可注入时钟配合虚拟时钟消除高负载计时偶发红）、Go 采用 `go/packages` + `go/types` 类型解析调用图的“数据库事务闭包内禁调外部 RPC/HTTP/MQ/Redis 客户端”（消除方法名撞名误报）、TS/Python 禁静默吞异常（带只减不增豁免基线）、契约目录外禁硬编码协议字面量、可选 AST 告警字面量 ↔ Runbook 章节对账检查、以及单调文件体积棘轮（附“按职责拆模块、禁三元压行凑数 + 拆前跑接缝变异测试”规范）。
3. **WP-2.3 三层反验证器博弈防线**：
   - 结论与约束：新增调 Git 的脚本必须按路径加载 `skills/code-review/scripts/git_env.py` 并注册进 `scripts/check-repo-hygiene.py` `GIT_ENV_TARGETS`；离线沙箱保持预热阶段不挂载候选代码、验证阶段 `--network=none` 的硬隔离边界；
   - 动作（Batch 2）：① 新增 `skills/code-review/scripts/check_test_integrity_diff.py` 并接入 `hooks/remind-review-covers-head.sh` 与 `skills/code-review/references/development-completion.md` 第 2 步，AST 拦截挑战后测试 Diff 删断言/注释断言、新增 `skip/xfail/todo/only`、放宽容差/状态码集合或真依赖改 Mock 的免审逃逸；② 在 `code-review` 挑刺清单加入“硬编码测试输入特判 / 篡改快照生成器”审查项；③ 扩展 `scripts/verify-sandbox/verify-sandbox.sh` 支持 **Node.js / TypeScript**（lockfile 离线缓存预热 + `--network=none` 执行 `typecheck/lint/test`）。

---

### WP-3：`code-review` 单订阅基线模式、入口可达性校准、主观量规与零白跑体验

1. **WP-3.1 `merge-base` 配置驱动的单订阅隔离评审模式**：
   - 结论与约束：忽略环境变量与 CLI 参数；仅当目标仓在 **`merge-base` 已提交的 `.ccl-review.json`** 中声明 `"allow_same_family_isolated": true`（当轮未合入改动无效，`ccl-skills` 本仓永不启用）且无跨家族客户端可用时，允许 `review_diff.py` 启动全新无历史、`--safe-mode`、零写权限的同家族怀疑论评审会话（跨家族客户端已配置但鉴权过期/超时仍如实报错，不静默降级）；家族判定统一经 `skills/code-review/scripts/reviewer_identity.py` 执行并同步 `scripts/check-repo-hygiene.py`（`IDENTITY_LOADERS` / `IDENTITY_CALLERS` / `IDENTITY_JUDGES`）；
   - 动作（Batch 2）：收据写入 `"independence_tier": "isolated-same-family"`，`skills/skill-extraction-workflow/scripts/check_review_evidence_present.py` 与高危 `skills/code-review/scripts/review_gate.py` 同时校验 `independence_tier == "cross-family"` 与 `reviewer_family != implementer_family`，硬性拒收同家族收据。
2. **WP-3.2 按入口可达性过滤纯内部伪风险与严重度校准**：
   - 结论与约束：严格对齐两套运行器输出契约（`review_gate_clients.py:387` `severity` 枚举固定为 `P0|P1|P2` 无 `P3`，且 `review_diff.py:361` 与 `review_gate_clients.py:516` 中任何 `findings` 条目均置 `status="findings"` 阻断直通）——对“对端返回超大流式载荷或畸形头”类假设，评审器必须先从代码或路由表指明外部不可信输入可达路径；**调用双方均为同系统内部契约组件、无未校验外部输入透传且未破坏既有契约时，不构成合格缺陷，禁止写入阻断 `findings`**（`review_diff.py` 输出 `No findings.`，`review_gate.py` 仅在 `concern_results` 记录已核查结论且 `findings: []`）；跨服务半信任边界未达外部入口的漂移隐患最高定 `P2`，公网/客户端/Webhook/沙箱可达路径定 `P0/P1`；
   - 动作（Batch 2）：更新 `skills/code-review/scripts/review_diff.py`（`REVIEW_BRIEF` / `CHALLENGE_BRIEF`）、`skills/code-review/scripts/review_gate_packet.py`、`skills/code-review/references/staged-review-contract.md` 与 `skills/code-review/references/manual-invocation-and-prompts.md`。
3. **WP-3.3 主观设计质量校准量规联动**：
   - 结论与动作（Batch 2）：在涉及可见 UI/UX（`product-ui-ux-design`）与架构方案评审时，联动 `eval/design-judge.py` 的“分项可观察准则 + 正反已知答案样本校准（`--calibrate`）+ 原文引用锚定”量规，替代无锚点的主观印象评价。
4. **WP-3.4 消除五大评审运行摩擦**：
   - 结论与动作（Batch 2）：① `--cwd`、`--out`、`--prior-review-result-file` 等路径参数统一 `realpath` 规范化；② 将 `review_gate.py` / `review_gate.sh --base <branch>` 对齐至 `review_diff.py:178-191` 已有的分支名自动解析 `git merge-base HEAD <branch>` 语义（`HEAD..<branch>` 非零时打印主干前进提示）；③ 新增 `review_diff.py --snapshot-worktree` 在 `/tmp` `0700` 只读快照树对已提交候选执行评审，防止主树查日志/记笔记触发 `candidate_changed` 作废；④ 新增 `skills/code-review/scripts/compose_review_packet.py`（注册入 `GIT_ENV_TARGETS`），仅对照**仓外已安装 `ccl-skills` 插件自身权威文件 SHA-256**识别未改动的 `install-gates.sh` 拷入脚本，辅助拆分前置提交或为 `review_gate.sh --diff-file` 生成 `<= 45 KB` 分区包，存在 `.codegraph/` 时自动附带改动符号直接调用方签名，并对 `test/**/secret*` 合成夹具命中给出核验命令；⑤ 加固可选 `--host orca`（`review_diff_orca.py`）的 `</dev/null`、`python3 -B` 与环境探测。

---

### WP-4：核心入口 `< 15 KB` 零损瘦身、复杂度契约与双侧验证加速

1. **WP-4.1 10 个 `> 24 KB` Hub 技能零损压缩至 `< 15,000 B`**：
   - 结论与约束：覆盖 `skill-extraction-workflow`（39.3 KB）、`platform-observability`（36.7 KB）、`multi-agent-delegation`（36.1 KB）、`defect-diagnosis`（34.8 KB）、`code-review`（32.4 KB）、`test-artifact-management`（31.4 KB）、`testing-strategy`（31.1 KB）、`product-rd-workflow`（27.2 KB）、`software-architecture`（26.5 KB）、`platform-service-connectivity`（26.5 KB）；frontmatter `name`/`description` 触发面保持字节不变；每片必过 `governing-chain-diff.py` 100% 义务 `carrier_count == 1`；
   - 动作（Batch 3 & Batch 4）：按**三分放置法则**重构——① 精确输出格式契约、关键数值阈值与第 2+ 轮修改必守红线留 `SKILL.md` 顶部紧凑阶段表或脚本默认参数；② 分步实现、排障与测试配方移入单层 `<= 500` 行 `references/*.md`；③ 每包建立 `why-each-file` 职责表（无独立失效场景的文件合并或退役）。
2. **WP-4.2 显式复杂度契约与低风险直通车（Complexity Contract & Fast-Path）**：
   - 结论与动作（Batch 3）：在 `product-rd-workflow`、`defect-diagnosis`、`testing-strategy`、`code-review` 入口顶部声明预期上下文开销、适用边界与机器可核的 **Fast-Path 准入谓词**（`control-plane.sh` 退出码 `0` + `feature-risk-router` 高危标签全空 + `hazard_cards.py` 零命中 + 变更源码文件 `<= 2` 且无公开 API/IDL/Schema/CLI 契约变更 → 3 行内联方案 + 聚焦先红后绿测试 + 主 Agent 自审 + 1 次独立 `review_diff.py`；若评审检出跨边界隐患自动升回标准双轨）。
3. **WP-4.3 本仓纯文档快测通道与业务仓动态测试分片模板**：
   - 结论与动作（Batch 3）：① 本仓侧同步更新根 `AGENTS.md`「验证与完成」与 `scripts/select-affected-tests.py`（新增 `--verify-lane` 判定）：当 Diff 经脚本证明仅含非 `skills/code-review/**`、非 `agent-context/**`、非根 `AGENTS.md` 的纯 Markdown 文件（零脚本/Hook/插件/配置改动）时，本地 Push 前必跑集定为 `make test-repo-gates` + `make test-regressions-fast`（触及共享规则/锚点加 `--heavy-only`，约 `2–4 分钟`），将 ~15–18 分钟的 `test-code-review` 超时模拟分片交 GitHub Actions CI 并行阻断执行；其余改动仍本地跑完整 `make test`；② 业务仓侧在 `skills/testing-strategy/references/ci-fixtures-and-flake-control.md` 提供通用测试文件耗时与 CPU 采样动态分片脚本模板。

---

### WP-5：编排器无关多会话协同、每 Worktree 真运行态闭环、动态自主校准与高信噪监督

1. **WP-5.1 编排器无关的平级多会话协同与防踩踏协议**：
   - 结论与动作（Batch 4）：在 `multi-agent-delegation`、`worktree-isolation` 与 `agent-context/stop-recheck.md` 新增标准移交尾标 `proposed-next: done — handed-off to <worktree-or-handoff-file> (<evidence>)`；确立同伴消息/交接摘要中的状态声明必须回查权威源码、文档或托管平台 API 的回源核验纪律，以及“单次确定性 CLI 工具优先于低收益子代理拆分”准则；固化共享开发机多工作树防踩踏六条（禁 `git reset --soft origin/main` 改锚定初始 `merge-base` SHA、禁宽泛 `pkill -f`/按镜像停容器、可变缓存按 Worktree 隔离、有序迁移号合前核远端主干与在开 PR、共用测试设备走 `mkdir` 原子锁、`hooks/guard-delegation-owner.sh` 对缺 `required_skills:` 的判断型子代理提示补齐）。
2. **WP-5.2 每 Worktree 独立运行态 + 浏览器/容器/本地可观测闭环 + 跨仓随机序列差分对拍**：
   - 结论与动作（Batch 4）：① 提供零外部依赖的 `scripts/worktree-env.sh` 与运行时验收模板：按 `<worktree-slug>` 哈希派生独立端口组、测试 DB Schema、Compose Project 与隔离缓存 → 拉起本地应用 → 执行真实交互验收（Web 无头浏览器 DOM/截图/控制台零错误、API/CLI 真实进程契约、本机可达的 CI 同款容器如 `node:22-alpine` 或已连模拟器实跑）→ 断言本地结构化日志/错误码/耗时预算 → 随 Worktree 销毁；明文规定本机可达的容器、浏览器或模拟器验证必须由 Agent 自主执行完毕，严禁列为“未上设备验”交回；② 将**跨仓契约快照锁（`contract.lock`）+ `git archive` 上游真实现与本仓替身随机事件流（如 `5,000` 随机状态序列）逐字段差分对拍**写入 `skills/testing-strategy/references/integration-contract-testing.md`。
3. **WP-5.3 动态风险自主分级与离线提问敏感度校准**：
   - 结论与动作（Batch 4）：支持目标仓库在 `merge-base` 提交可选 `.ccl-autonomy.json` 选择三档级别——**Conservative**（方案与合并均需确认）、**Balanced**（默认，方案按推荐默认值推进至就绪 PR，合入主干前确认）、**Autonomous-Dev**（对配置显式指定的非生产集成分支如 `dev`，在 `control-plane == 0`、无高危标签、测试与独立评审全绿时允许按 JSON 验收账本连续跨切片推进，遇异常或跨边界改动立即降级停驻）；配套纯本机离线只读脚本统计 `AskUserQuestion` / `blocked:` 触发分布与用户覆写率，辅助调优提问门槛。
4. **WP-5.4 对抗“流程合理性盲信”的高信噪人类监督交接面**：
   - 结论与动作（Batch 4）：升级 `agent-context/session-policy.md` §Handoff style，自主交付收尾除常规进展与 PR 摘要外，强制以 3–5 行结构化披露：① **未确认默认假设及若错影响面**；② **关键验收项 → 实证命令/产物映射**；③ **验证盲区（`not_measured`：仅由替身/Mock 覆盖而未跑真环境的边界）**。

---

### WP-6：三宿主离线配对评测、`Trace2Skill` 本机经验批量提炼、持续熵减园艺与脚手架消融退役

1. **WP-6.1 `skill-paired-eval.py` 三宿主（Claude / Codex / OpenCode）与成本/缓存效率差分升级**：
   - 结论与动作（Batch 5）：在 `skills/skill-extraction-workflow/scripts/skill-paired-eval.py` 新增 `codex`（含 `exec` rollout 工具边界核验）与 `opencode`（隔离临时 HOME/XDG + `provider-export.json` 边界核验）驱动臂；支持跑前小额鉴权预检（`preflight_provider_unavailable`）、A/A 假移动率对照、2-replica 快速筛查裁剪、Newcombe 混合置信区间，并自动输出 **Efficiency 差分表**（`turns`, `tool_calls`, `skill_bytes_read`, `elapsed_ms p50/p95`, `cache_read_share`）；修复 `skill-behavior-eval.py` 过期限流字段（结清 `specs/163-paired-behavior-eval/plan.md:25-27`）。
2. **WP-6.2 `Trace2Skill` 本机离线纠偏批量聚类器（`scripts/distill-local-feedback.py`）**：
   - 结论与动作（Batch 5）：严守纯本机离线只读运行、零网络请求隐私契约，扫描当前用户本机 `~/.claude` / `~/.codex` / `~/.local/share/opencode` 中的纠偏记录与高频拦截事件，在内存读取侧剥离路径、URL 凭据、密钥、IP 与项目专有名词后输出至仓外私有 `0700` 目录；同一失败模式跨 `>= 2` 个本地项目复现时生成批量归并提炼候选（严禁脱离真实轨迹凭空自写技能）。
3. **WP-6.3 持续熵减园艺（`--audit-drift`）与模型换代脚手架消融退役**：
   - 结论与动作（Batch 5）：在 `skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh` 增加可选 `--audit-drift`（由 `skills/agents-file-coverage-gate/SKILL.md` 暴露），静态校验各目录 `AGENTS.md` 引用的脚本路径、构建测试命令与子目录在代码树中是否仍真实存在，并在 `skills/product-rd-workflow/references/quality-remediation-program.md` 补充周期性“次优模式漂移与豁免基线收缩”小 PR 巡检配方；建立**基座模型换代消融制度**，主力模型每次代际升级后用 `skill-paired-eval.py` 跑 `off vs full` 对照，将“零质量增益、纯耗 Token”的旧代脚手架按零损台账安全退役。

---

## 六、质量目标排序、备选取舍、已定默认值、方案代价与降级退路

### 1. 质量目标优先级与三级验证矩阵

优先级排序：**安全性与信任边界 > 确定性低延迟（热路径 `< 10 ms` / 微卡 `p95 < 2 ms`）> 跨宿主行为一致性 > 渐进采用易用性**。

- **本地验证（Push 前）**：运行受影响脚本聚焦单测、`TC-SEC-01..05`、四宿主桥接与 `test_hook_field_reads.py` 延迟/RSS 门禁；触及代码、Hook、`skills/code-review/**`、`agent-context/**` 或根 `AGENTS.md` 时运行完整 `make test` + `npm test` + `npm run test:pack`；Batch 3 起适用纯 Markdown 分支运行 `test-repo-gates` + `test-regressions-fast/heavy` + `governing-chain-diff.py`；每批执行跨家族双轨 Review & Challenge。
- **CI 验证（GitHub Actions 阻断）**：`repository-gates`、`regression-fast`、`regression-heavy`、`code-review-regressions-1/2`、`code-review-abort-leak-1/2`、`npm-packages` 全绿。
- **发布与真实使用验收**：`make npm-pack-verify`、`make npm-host-smoke`、四宿主隔离 `HOME/XDG` 安装冒烟，以及通过 `subagent-owner-audit.py`、`reference-access-census.sh` 与 `distill-local-feedback.py` 追踪后续迭代摩擦下降幅度。

### 2. 关键备选方案与落选理由

| 决策议题 | 落选备选方案 | 落选原因 |
| --- | --- | --- |
| OpenCode 2.4+ `idle` 获取最终回复 | 通过 `context.event.subscribe()` 监听消息事件在内存中拼接最新回复 | `specs/opencode-2-plugin/plan.md:200` 已核实事件流与 `experimental.idle` 无顺序保证且混入全局多项目会话；改用 `experimental.idle` 内同步调用 `context.session.context({ sessionID })` 零竞态且精确绑定当轮会话。 |
| `<task-notification>` 清空计数合并授权 | 遇 `<task-notification>` XML 信封时保活无绑定 `armed` / `armed batch N` | `UserPromptSubmit` 无独立元数据区分系统信封与手敲文本（`hooks/test_merge_authorization_prompt.sh:216-225`），信封保活会使内嵌停止词失效并延长无仓库绑定令牌；改用绑定 `(repo, family, ids[])` 的多编号 `target-goal` 更安全。 |
| 合并命令报错耗尽额度 | `PostToolUse` 见 `glab/gh merge` 非零退出即自动写回恢复 `$sentinel` | 客户端网络超时返回非零时远端可能已完成合并，自动回补会残留悬空令牌；仅在 `PreToolUse` 拦截未发网的本地语法错误才幂等安全。 |
| 默认分支本地快进同步 | 放行任意满足 `git merge-base --is-ancestor <rev> refs/remotes/origin/<default>` 的 `--ff-only <rev>` | 本地 `refs/remotes/*` 可被未受守卫的 `git update-ref` 篡改；维持仅放行字面 `origin/<default>` 并在拒绝文案给出标准同步命令。 |
| 外部仓库首次编辑摩擦 | 对无 `.owner-dispatch.json` 仓库取消 `skill-loading.py` 首编单次 `deny` | 该单次 `deny` 无人类弹窗（Agent 当轮自恢复），且是 `ccl-skills` 本仓（无 `.owner-dispatch.json`）首编强制加载 `skill-extraction-workflow` 的唯一前置门；保留首编检查点并在检查点后补推跨语言动态提示。 |
| 单订阅评审与内部接口过度防御 | 用环境变量 `CCL_REVIEW_SINGLE_PROVIDER=1` 开启单订阅评审，用 `--trust-zone internal-rpc` 屏蔽安全挑刺 | Agent 可在 `Bash` 内自设环境变量或传 `--trust-zone` 绕过跨家族评审与公网入口审查；单订阅必须读 `merge-base` 已提交配置，内部接口去伪风险必须由评审器核验源码入口可达性。 |

### 3. 已按默认值确定的事项（可改）与开放决策状态

- **已按默认值确定（可改）**：
  1. **Hook 提示默认语言**：默认输出简洁英文，`CCL_LOCALE=zh`（或 `LANG/LC_ALL` 显式匹配且设置了 `CCL_LOCALE=auto`）输出中文；若偏好继续以中文为默认，可将默认值改为 `zh`、`CCL_LOCALE=en` 切英文（改造成本仅一处常量）。
  2. **Hub 技能入口瘦身目标线**：定为 `< 15,000 B`（兼顾宿主 `~24 KB` 截断线与 2 次 `< 8 KB` 分块读取上限）；若个别技能保留跟进轮红线表后需放宽至 `< 18,000 B`，以 `governing-chain-diff.py` 零义务丢失为准。
  3. **长跑自动干净接力上下文阈值**：默认定在 `350k` tokens（低于 `450k` 实测中位值且避开 `> 300k` 高成本尾部），可通过环境变量或 `.ccl-autonomy.json` 覆盖。
- **开放阻塞决策**：**0 项**（无阻塞 Batch 1 进入实现的未决取舍）。

### 4. 本方案自身的代价与退出/回滚降级

1. **四宿主钩子绑定与双语文案维护面增加**：通过单源脚本与 `test_agy_bridge.py` / `opencode-hooks.test.mjs` 绑定一致性测试收敛；若 `guard-gate-pipe-and-push.sh` 在边缘 Shell 语法误报，脚本自身 `fail-open` 且支持 `CCL_DISABLE_PIPE_GUARD=1` 临时旁路；`hazard_cards.py` 保留 `CCL_DISABLE_HAZARD_CARDS=1` 秒级熔断。
2. **10 个大入口瘦身的跨文件锚点迁移集中**：拆入 Batch 3 与 Batch 4 分两批独立 PR 落地，由 `governing-chain-diff.py` 与 `make eval-routing` 机械把关；任一批出现行为回退可单批 `git revert` 而不影响前序运行时增强。
3. **单订阅同家族评审与分支自主策略需目标仓预提交基线配置**：首次开启需一次配置文件合入主干（换取“Agent 无法在当轮自改配置越权降级”的安全属性），由 `ccl-skills doctor` 输出一键初始化模板降低采用成本。

---

## 七、实施排期：前置依赖、跨批风险与五批次计划

- **批次依赖关系**：Batch 1（运行时热路径与跨宿主续行）与 Batch 2（`code-review` 普适化与反验证器博弈）相互独立、可顺序或分工作树推进，但建议先落 Batch 1 与 Batch 2 再推进 Batch 3/4 的 10 个大技能瘦身，以免文本瘦身与 `code-review` 脚本改动产生合并冲突；Batch 3 落地的本仓纯文档快测通道可直接加速 Batch 4 的剩余技能瘦身；Batch 5（`install-gates.sh` 静态架构门模板与三宿主离线评测工具）对前四批无反向阻塞。
- **跨批实施风险与应对**：① 热路径延迟退化风险 → 每批跑 `test_hook_field_reads.py` 与 `p95 < 2 ms` 基准，超标不合入；② 入口拆分导致路由或隐藏锚点断裂 → 先扫全仓非 Markdown 引用，每片跑 `governing-chain-diff.py` + `make eval-routing` + `--heavy-only`。以下五批完整覆盖 WP-1 ~ WP-6 共 22 项机制，每批独立 Worktree 开发并独立提交 PR：

| 批次 | 负责模块 / 技能 | 交付范围 | 可证伪完成判据 |
| --- | --- | --- | --- |
| **Batch 1：跨宿主主动续行、合并防误耗与编辑期热路径防呆** | `packages/opencode-plugin`、`packages/ccl-skills-npm`、`hooks/` | **WP-1.1 / 1.3 / 1.4**（OpenCode 2.4+ `context.session.context` 同步读取与早停修复；`target-goal` 多编号逐项核销、离线安全删源分支校验与扣减前语法预检；零 `jq` 短路 `guard-gate-pipe-and-push.sh`；Hook 英文默认/双语化；`ccl-skills doctor` 全目录 `untrusted` 指引与评审家族探针）+ **WP-2.1**（跨语言动态堆栈提示 + `hazard_cards.py` / `review_gate_profile.py` 仓库根内 `package.json` 消歧、5 类微卡与 `references/` 直推） | `TC-SEC-01..03` 及软链父目录负向探针全绿；`hazard_cards` `p95 < 2 ms`；四宿主测试、`make test`、`npm test`、`npm run test:pack` 与跨家族双轨评审全绿 |
| **Batch 2：`code-review` 普适化、反验证器博弈与干净沙箱扩栈** | `skills/code-review/`、`scripts/verify-sandbox/`、`hooks/` | **WP-2.3**（`check_test_integrity_diff.py` AST 测试弱化拦截 + 轨迹反特判审查项 + `verify-sandbox.sh` 扩栈支持 Node.js/TypeScript）+ **WP-3.1 ~ 3.4**（`.ccl-review.json` `merge-base` 单订阅隔离模式与收据分层校验、入口可达性过滤纯内部伪风险、主观校准量规联动、路径自动 `realpath`、`review_gate` 对齐 `merge-base`、`--snapshot-worktree`、插件权威哈希源 `compose_review_packet.py`） | `TC-SEC-04..05` 先红后绿；`check_review_evidence_present.py` 拒收同家族收据通过；`check-repo-hygiene.py`（`IDENTITY_*` / `GIT_ENV_TARGETS`）通过；`verify-sandbox` Node/TS 容器自测与 `make test-code-review` 全分片绿 |
| **Batch 3：首批高频 Hub 技能 `< 15 KB` 瘦身、复杂度契约与快测分层** | `product-rd-workflow`、`testing-strategy`、`code-review`、`defect-diagnosis`、`multi-agent-delegation`、`scripts/select-affected-tests.py` | **WP-4.1 ~ 4.3**（上述 5 个核心技能按 `SkillJuror` 三分法则零损压至 `< 15 KB` 并建 `why-each-file`；落地低风险 Fast-Path 复杂度契约；同步根 `AGENTS.md` 与 `select-affected-tests.py --verify-lane` 启用非 `code-review` 纯 Markdown `2–4 min` 本地快测通道及业务仓耗时/CPU 动态测试分片模板） | 5 个入口 `< 15,000 B` 且 `governing-chain-diff.py` 100% `carrier_count == 1`；`make eval-routing` 零阻断；`--heavy-only` 全绿；适用纯文档分支本地快测 `< 240 s` |
| **Batch 4：剩余大入口瘦身、长跑外环账本、每 Worktree 真运行态与动态自主监督** | 其余 5 个 `> 24 KB` 技能、`worktree-isolation`、`agent-context/`、`scripts/worktree-env.sh` | **WP-4.1**（剩余 5 个 `> 24 KB` 技能 `< 15 KB` 瘦身）+ **WP-1.2**（`.work/lanes/<slug>-acceptance.json` 验收账本 + `> 350k` 上下文自动干净接力与外环支持）+ **WP-5.1 ~ 5.4**（编排器无关 `handed-off` 与同伴回源核验、防踩踏六条、`worktree-env.sh` + 浏览器/容器/本地日志闭环验收模板、跨仓 `contract.lock` 随机序列差分配方、`.ccl-autonomy.json` 三档自主与离线提问观测、高信噪三项监督收尾） | 全仓 `> 24,000 B` 入口归 `0`；`session-start.md` 净字节增长 `<= 0`；JSON 验收账本、`test_proposed_next.py`、`test_worktree_status.sh` 与 `--heavy-only` 全绿 |
| **Batch 5：框架中立静态架构门、三宿主配对评测与持续熵减园艺** | `scripts/install-gates.sh`、`skill-extraction-workflow`、`agents-file-coverage-gate` | **WP-2.2**（`install-gates.sh --ci-platform github\|gitlab\|none --profile go\|ts-node\|python` `.arch-rules.json` 报错内嵌修复指令模板、类型解析事务禁外调、禁吞错/裸墙钟、告警↔Runbook 对账、行数棘轮）+ **WP-6.1 ~ 6.3**（`skill-paired-eval.py` 三宿主与效率差分、`distill-local-feedback.py` 本机离线脱敏聚类、`check-agent-contract-coverage.sh --audit-drift` 契约保鲜、周期性熵减巡检与模型升级消融退役制度） | Go/TS/Python 开源示例栈变异测试全绿；`skill-paired-eval.py --check-oracles` 三宿主通过；离线聚类器断网与防泄漏自测全绿；`make test` 全绿 |
