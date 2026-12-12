# `ccl-skills` 演进提案：规则下沉、入口瘦身与跨宿主补缺

状态：提案，待拍板（不代表已发布能力）。现状基线：`main` `bc158a94`。机制编号用 `OE-*`，与已落地的 `specs/wp1-hazard-cards-and-slim` 等瘦身轮次区分。每个批次开工时另开本轮 spec，按该轮的章程、测试和评审交付；本文只定范围、顺序和待拍板项。

依据与核实状态见 [evidence/external-sources.md](evidence/external-sources.md)；对上一版方案的评审发现见 [evidence/plan-review.md](evidence/plan-review.md)。

## 一、要解决的问题（仓内有证据）

| # | 问题 | 证据 |
| --- | --- | --- |
| P1 | 10 个技能入口超过 `24,000 B`（Antigravity 激活上限），7 个超过 `30,000 B` | `skills/skill-extraction-workflow/scripts/check-size-budget.sh` 实测；上限出处 `specs/wp1-hazard-cards-and-slim/plan.md` |
| P2 | P0/P1 评审发现中失败与异常路径占 42%，编辑期微卡没有这一类；`hooks/hazard_cards.py` 未映射 `nodejs-service-dev` | `specs/product-rd-usage-audit/proposal.md:67`；`hooks/hazard_cards.py:23-37` |
| P3 | OpenCode 2.x 的 Stop 检查拿不到当轮最终回复，续行与交接检查在 OpenCode 上不生效 | `packages/opencode-plugin/ccl-skills.ts:982`；`skills/product-rd-workflow/references/pre-final-continuation-gate.md:112` |
| P4 | 合并命令写错（`--help`、短 SHA）也会消耗一次性合并授权；授权只能绑定单个 PR 编号 | `hooks/merge-authorization-prompt.sh`、`hooks/guard-merge-authorization.sh` 现状 |
| P5 | `make test \| tail` 这类管道吞掉退出码、`test ; git push` 在测试失败后照样推送，在多个仓库反复出现 | 维护者本机会话记录（仓外） |
| P6 | “只加强测试可免复审”靠实现者自判，没有机械检查删断言、加 `skip`、放宽容差 | `skills/code-review/references/development-completion.md:28` |
| P7 | 评审器对纯内部调用假设外部恶意输入，诱发多轮防御性包装 | 维护者本机会话记录（仓外），待 OE-3.2 回放量化 |
| P8 | 本仓 `make test` 中位 22 分钟，占活跃时间 28.7% | `specs/daily-dev-review-budget/plan.md:59` |
| P9 | `review_gate` 的 `--base <分支>` 不按 merge-base 解析；评审期间主树任何改动都使结果作废 | `skills/code-review/scripts/review_diff.py:178-191` 已有该解析，`review_gate.py` 没有；维护者评审记录 |

已有先例：`go`、`python`、`web-react` 三个入口已压到 `< 15,000 B`，另 4 个压到 `< 24,000 B`。配对评测在天花板任务上没有测出差异，挪到 `references/` 的规则很少被打开（`specs/wp1-hazard-cards-and-slim/evidence/validation.md`、`specs/wp2a-client-entrypoints-slim/evidence/validation.md`）。所以瘦身的确定收益是消除宿主截断，行为收益还没有证据。

## 二、机制（A 级：对应上表问题）

| 编号 | 机制 | 对应问题 | 主要改动 | 验收 |
| --- | --- | --- | --- | --- |
| OE-1.1 | OpenCode idle 读取当轮最终回复 | P3 | 先做 Spike S1：对照 OpenCode 2.4.x 源码并在隔离 `HOME` 实跑，确认 idle 时是否有有序、按会话绑定、能取最终 `assistant` 文本的接口（仓内实测接口表 `specs/opencode-2-plugin/plan.md:52-60` 里没有）。有则填入 `last_assistant_message`（UTF-8 安全截断 `<= 64 KiB`，不落盘）；没有则保持 `null` 与“未验证”表述，只修 `hooks/host-input.py` 的早停分支 | S1 记录含命令与输出；四宿主 Stop 测试全绿 |
| OE-1.3 | 合并授权多编号核销与扣减前语法预检 | P4 | `target-goal` 支持 1–10 个编号，每放行一个在会话锁内原子移除；扣减前拒绝 `--help`、非 40/64 位 `--sha`、多个合并串联；删源分支仅在当前分支非保护分支且 `--sha` 等于本地 `HEAD` 时放行；默认分支 `--ff-only <sha>` 的拒绝文案给出 `git fetch origin && git merge --ff-only origin/<default>` | `TC-SEC-01..03` 先红后绿 |
| OE-1.4a | 测试管道吞码守卫 | P5 | 新增 PreToolUse 守卫：命令不含 `\|` 和 `;` 时零 `jq` 直接放行；命中时拦截未设 `pipefail` 的测试/Lint 命令接 `tail/head/grep/tee`，以及 `;` 直连 `git push`/合并命令，拒绝文案给一行安全写法；内部异常放行；`CCL_DISABLE_PIPE_GUARD=1` 可临时关闭；四宿主同步注册 | 正反用例各覆盖每种命令形态；热路径延迟门禁通过 |
| OE-1.4b | `ccl-skills doctor` 补诊断 | P3、P8 外的采用摩擦 | 只读：Codex 钩子全部 `untrusted` 时给出恢复指令；列出可用评审客户端及其模型家族 | 隔离 `HOME` 下各状态一条用例 |
| OE-2.1 | 微卡补第 5 类与 Node 消歧 | P2 | `hazard_cards.py` 新增“失败与超时”卡（静默吞异常、外部调用缺超时、拼接型注入汇点）；在仓库根内用 `dir_fd + O_NOFOLLOW` 读就近 `package.json`（`<= 32 KiB`）区分 Node 服务、React、移动端；检查点之后首次碰到新语言文件时补推一行技能提示 | `TC-SEC-05` 软链逃逸用例；`p95 < 2 ms`（先测现基线） |
| OE-2.3 | 测试弱化检测 | P6 | 新增检测器，比较“只改测试”的增量是否删断言、加 `skip/xfail/only`、放宽容差或状态码集合；命中即不适用免复审条款；挑刺清单加“硬编码测试输入特判” | 每种弱化形态一条命中用例、一条“只加强”放行用例 |
| OE-3.2 | 评审按外部输入可达性定级 | P7 | 评审器认定安全类发现前须指出外部不可信输入的可达路径；纯内部契约调用的同类发现最高 `P2`，不整类压掉 | 落地前回放历史 P0/P1 发现抽样，统计被降级数与其中真实缺陷数；真实缺陷数 > 0 时只降级、不删除 |
| OE-3.4 | 评审运行摩擦 | P9 | 路径参数统一 `realpath`；`review_gate --base <分支>` 按 merge-base 解析；`review_diff.py` 支持对已提交候选建只读快照树评审 | 各项一条回归用例 |
| OE-4.1 | 10 个大入口瘦身 | P1 | 零义务丢失压到 `< 24,000 B`，`name`/`description` 字节不变；精确格式、数值阈值和跟进轮红线留在入口，分步配方移入 `references/` | `governing-chain-diff.py` 100% `carrier_count == 1`；`make eval-routing` 零阻断。压到 `< 15,000 B` 须另有配对评测：至少一个基线未到天花板的任务，候选无回退 |
| OE-4.2 | 低风险快速通道 | 流程开销 | 准入：机器可核三项（控制面检查退出码 `0`、微卡零命中、改动源码文件 `<= 2`）加 Agent 判定两项（无高风险标签、无公开契约变更，收尾写明依据）；命中后压缩方案与流程，评审次数见 D2 | 准入谓词单测；一次真实小改动走通 |
| OE-4.3 | 本仓纯 Markdown 快测通道 | P8 | 见 D3 | 见 D3 |
| OE-6.1 | 配对评测脚本修限流字段 | 评测可用性 | 修 `skill-behavior-eval.py` 读不到的限流字段 | `specs/163-paired-behavior-eval/plan.md:25-27` 的后续项关闭 |

OE-1.2（长会话 JSON 验收账本与接力）、OE-5.1（多会话交接尾标与防踩踏约定）、OE-5.4（收尾披露未确认假设、验收映射与未实测边界）属于流程文本调整，证据来自仓外会话记录。它们排在最后一批，开工时各自先补仓内证据。OE-1.2 的接力阈值按窗口比例（默认 `35%`），自动开新会话默认关闭；OE-5.4 不覆盖用户个人 `handoff-style.md`。

## 三、开放决策

以下 4 项都会改变已定规则或现有默认行为，需维护者拍板。未拍板时按“默认”列执行，不阻塞其余机制。

| 编号 | 决策 | 默认（未拍板时） | 备选 | 影响 |
| --- | --- | --- | --- | --- |
| D1 | Hook 提示默认语言 | 保持当前语言，新增 `CCL_LOCALE=en` | 英文默认，`CCL_LOCALE=zh` 切回 | 现有用户看到的全部拒绝和提醒文案；断言中文文案的 hook 测试 |
| D2 | 快速通道的外部评审次数 | 保持 review 后对修复版跑 challenge，共两次 | 只跑一次 `review_diff.py` | 现行“每个改动先 review 再 challenge”规则 |
| D3 | 纯 Markdown 改动把 `test-code-review` 移出本地必跑、交 CI | 不移；先实测该分片占时 | 移到 CI 阻断执行 | 根 `AGENTS.md`「验证与完成」契约 |
| D4 | 降低评审独立性或扩大自主范围的配置 | 不引入，等需求信号 | 引入下节 B-1、B-2 | 评审独立性下限；无人确认时 Agent 的推进范围 |

## 四、待需求信号（B 级）

以下机制面向假设中的外部用户，仓内没有需求信号。出现 issue、外部使用者请求或本仓自用缺口前不实现：

- B-1 单订阅同家族隔离评审：配置只从 merge-base 已提交的仓库文件读取，收据标 `isolated-same-family`，跨家族门禁一律拒收；它只解除“无评审器”卡死，不等价于跨家族评审。
- B-2 分支自主档位：`Conservative` / `Balanced`（与现行为一致）/ `Autonomous-Dev`（仅对显式配置的非生产集成分支），任何档位都不授予合并或推送默认分支的权限。
- B-3 `scripts/install-gates.sh` 的 GitHub Actions 模板与框架中立架构门（依赖方向、事务内禁外部调用、禁静默吞错、行数棘轮）。
- B-4 `scripts/verify-sandbox/` 扩展到 Node.js / TypeScript。
- B-5 每 Worktree 独立运行环境脚本与跨仓随机序列差分测试配方。
- B-6 本机离线会话纠偏聚类器、三宿主配对评测、`AGENTS.md` 漂移扫描与模型换代消融。

## 五、安全约束与负向用例

涉及权限、合并授权和评审证据的机制（OE-1.3、OE-2.1、OE-2.3、B-1）按 `feature-risk-router` 定级 `shared-gate` + `permission-access` + `write-finality`。

可被调用方控制的输入：

- `UserPromptSubmit` 的提示文本：宿主不区分 `<task-notification>` 与人工输入，见 `hooks/test_merge_authorization_prompt.sh:216-225`。
- Agent 提交的命令串，含 `VAR=1 cmd` 前缀与参数。
- 工作树内文件：软链父目录、`package.json`、测试文件、本地可写的 `refs/remotes/*`。

信任根：

- 合并授权只来自人工输入，新消息按现规则撤销。
- 默认分支快进只认字面 `origin/<default>`，不认本地可篡改的跟踪引用。
- 仓库文件读取止于仓库根，拒绝软链父目录。

负向用例：

| 编号 | 场景 | 期望 |
| --- | --- | --- |
| TC-SEC-01 | 武装 `批量合并 3` 后收到含 `<summary>先别合并</summary>` 的通知；多编号授权放行 `123` 后重放 `123` | 计数授权立即清零；重放被拒，`124` 放行一次后授权删除 |
| TC-SEC-02 | `glab mr merge 12 --sha abc`、`--help`、在 `main` 上带删源分支 | 扣减前拒绝 |
| TC-SEC-03 | 先 `git update-ref refs/remotes/origin/main <未审提交>` 再 `git merge --ff-only <未审提交>` | 被拒 |
| TC-SEC-04 | 仅 B-1 落地时适用：环境变量或未合入配置开启同家族评审；同家族收据送跨家族门禁 | 不开启；门禁非零失败 |
| TC-SEC-05 | 工作树内软链父目录指向仓外 `package.json`；挑战后测试增量删断言 | 不读仓外文件；检测器命中 |

## 六、质量检查

| 检查项 | 适用 | 目标与验证 |
| --- | --- | --- |
| 领域模型 | 适用：`target-goal` 授权状态 | `active` → 逐个移除 → 删除；不变量“同一编号只放行一次、60 分钟上限”；TC-SEC-01 覆盖正常、重放、并发两次放行 |
| 可观测性 | 适用：新增守卫 | 拒绝与异常放行各输出可区分的一行提示；`doctor` 报告守卫是否注册；不引入联网遥测 |
| 用户体验 | 适用：提示文案、`doctor` 输出 | 每条拒绝文案带一行可执行修复命令；在 Claude Code 与 Codex 各实际触发一次 |
| 性能 | 适用：PreToolUse 热路径 | 沿用 `hooks/test_hook_field_reads.py` 延迟与内存门禁；微卡先测现基线再定是否收紧 `p95 < 2 ms` |

## 七、批次与验证

| 批次 | 内容 | 完成判据 |
| --- | --- | --- |
| 1a | OE-1.3 | TC-SEC-01..03 先红后绿；`make test`；跨家族 review + challenge |
| 1b | Spike S1 → OE-1.1；OE-1.4a/b；OE-2.1 | S1 记录；TC-SEC-05；四宿主测试、`make test`、`npm --prefix packages/ccl-skills-npm test` 与 `run test:pack`；跨家族 review + challenge |
| 2 | OE-2.3、OE-3.2、OE-3.4、OE-6.1 | OE-3.2 回放结果入 evidence；`make test-code-review` 全分片；跨家族 review + challenge |
| 3 | OE-4.1 前 5 个入口、OE-4.2，以及 D3 拍板结果 | 5 个入口 `< 24,000 B`；`governing-chain-diff.py`、`make eval-routing`、`test_check_ccl_regressions.sh --heavy-only` 全绿 |
| 4 | OE-4.1 其余 5 个入口；OE-1.2、OE-5.1、OE-5.4 | 全仓入口 `> 24,000 B` 计数归 `0`；`agent-context/session-start.md` 净增长 `<= 0` |

1a、1b、2 互不依赖；建议在瘦身批次（3、4）之前落地，避免与 `code-review` 文本改动冲突。每批独立 worktree、独立 PR，任一批可单独 revert。

## 八、落选备选

| 议题 | 落选方案 | 原因 |
| --- | --- | --- |
| OpenCode 取最终回复 | 订阅事件流拼接 | 事件流与工具调用无序，且混入所有项目的会话（`specs/opencode-2-plugin/plan.md:200`） |
| 合并命令失败退还授权 | 命令非零退出后恢复授权 | 客户端超时时远端可能已合并；只在发网前拦截本地语法错误 |
| 默认分支快进 | 放行任何是 `origin/<default>` 祖先的提交 | 本地跟踪引用可被 `git update-ref` 篡改 |
| 首次编辑摩擦 | 无 `.owner-dispatch.json` 的仓库取消首编检查点 | 该检查点无人工弹窗，且是本仓首编加载 `skill-extraction-workflow` 的唯一前置门 |
| 子代理缺 `required_skills` | 在派发钩子加机械提示 | 该检查建过又删掉：提示档失效、拒绝档诱发空列表（`skills/multi-agent-delegation/SKILL.md:24`） |
| 单订阅评审开关 | 环境变量或命令行参数开启 | Agent 可自行设置，绕过跨家族评审 |
