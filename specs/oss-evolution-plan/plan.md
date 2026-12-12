# `ccl-skills` 演进提案：规则下沉、入口瘦身与跨宿主补缺

状态：提案，待拍板（不代表已发布能力）。现状基线：`main` `bc158a94`。机制编号用 `OE-*`，与已落地的 `specs/wp1-hazard-cards-and-slim` 等瘦身轮次区分。每个批次开工时另开本轮 spec，按该轮的章程、测试和评审交付。

依据与核实状态见 [evidence/external-sources.md](evidence/external-sources.md)；方案评审发现与处置见 [evidence/plan-review.md](evidence/plan-review.md)；本方案的验证记录见 [evidence/validation.md](evidence/validation.md)。执行某个批次前先读第九节。

## 一、要解决的问题

| # | 问题 | 证据 |
| --- | --- | --- |
| P1 | 10 个技能入口超过 `24,000 B`，7 个超过 `30,000 B`。`24,000 B` 是 Antigravity 技能激活上限：超过时 `agy plugin validate` 告警，内容仍能完整读取 | `skills/skill-extraction-workflow/scripts/check-size-budget.sh` 实测；`specs/wp1-hazard-cards-and-slim/plan.md:164` |
| P2 | P0/P1 评审发现中失败与异常路径占 42%，编辑期微卡没有这一类；`hooks/hazard_cards.py` 未映射 `nodejs-service-dev` | `specs/product-rd-usage-audit/proposal.md:67`；`hooks/hazard_cards.py:23-37` |
| P3 | OpenCode 2.x 的 Stop 检查拿不到当轮最终回复，续行与交接检查在 OpenCode 上不生效 | `packages/opencode-plugin/ccl-skills.ts:982`；`skills/product-rd-workflow/references/pre-final-continuation-gate.md:112` |
| P4 | 合并授权的 `target-goal` 只绑定一个编号，一次批准多个 PR 要逐个重新授权。`-h/--help` 已在扣减前拒绝且不消耗授权（保持） | `hooks/merge-authorization-prompt.sh:180`；`hooks/guard-merge-authorization.sh:217` |
| P5 | `make test \| tail` 这类管道吞掉退出码、`test ; git push` 在测试失败后照样推送 | 仅维护者本机会话记录（仓外），实现前须补仓内复现 |
| P6 | “只加强测试可免复审”靠实现者自判，没有机械检查删断言、加 `skip`、放宽容差 | `skills/code-review/references/development-completion.md:28` |
| P7 | 评审器对纯内部调用假设外部恶意输入，诱发多轮防御性包装 | 仅维护者本机会话记录（仓外），实现前须补仓内回放 |
| P8 | 本仓 `make test` 中位 22 分钟，占活跃时间 28.7% | `specs/daily-dev-review-budget/plan.md:59` |
| P9 | `review_gate` 的 `--base <分支>` 不按 merge-base 解析；评审期间主树任何改动都使结果作废 | `skills/code-review/scripts/review_diff.py:178-191` 已有该解析，`review_gate.py` 没有；维护者评审记录 |

已有先例：`go`、`python`、`web-react` 三个入口已压到 `< 15,000 B`，另 4 个压到 `< 24,000 B`。配对评测在天花板任务上没有测出差异，挪到 `references/` 的规则很少被打开（`specs/wp1-hazard-cards-and-slim/evidence/validation.md`、`specs/wp2a-client-entrypoints-slim/evidence/validation.md`）。所以瘦身的确定收益只有消除 Antigravity 校验告警，行为收益还没有证据。

## 二、机制

“仓内证据”列为“否”的机制，实现前须先补一条仓内可复现的证据（复现脚本、回放结果或测试），否则不排进批次。

| 编号 | 机制 | 问题 | 仓内证据 | 主要改动 | 验收 |
| --- | --- | --- | --- | --- | --- |
| OE-1.1 | OpenCode idle 读取当轮最终回复 | P3 | 是 | 先做 Spike S1：对照 OpenCode 2.4.x 源码并在隔离 `HOME` 实跑，确认 idle 时是否有有序、按会话绑定、能取当轮最终 `assistant` 文本的接口（`specs/opencode-2-plugin/plan.md:52-60` 的实测接口表里没有）。有则填入 `last_assistant_message`；没有则保持 `null` 与“未验证”表述，只修 `hooks/host-input.py` 的早停分支 | S1 记录含命令与输出；端到端用例：同会话连续两轮只取当轮回复、超长回复保留结尾的交接行、取不到时明确报未验证 |
| OE-1.3 | 合并授权多编号 | P4 | 是 | `target-goal` 支持 1–10 个编号，沿用现有仓库、平台和命令语法绑定；每放行一个编号在会话锁内原子移除，保持原到期时间。删源分支策略和默认分支快进策略不变 | 见第五节 TC-SEC-01..03 |
| OE-1.4a | 测试管道吞码守卫 | P5 | 否 | 新增 PreToolUse 守卫：命令不含 `\|` 和 `;` 时零 `jq` 直接放行；命中时提示未设 `pipefail` 的测试/Lint 命令接 `tail/head/grep/tee`，以及 `;` 直连 `git push`/合并命令。是否拒绝执行见 D5；内部异常放行；四宿主同步注册 | 正反用例覆盖每种命令形态；热路径延迟门禁通过 |
| OE-1.4b | `ccl-skills doctor` 补诊断 | 采用摩擦 | 否 | 只读：Codex 钩子全部 `untrusted` 时给出恢复指令；列出可用评审客户端及其模型家族 | 隔离 `HOME` 下各状态一条用例 |
| OE-2.1 | 微卡补第 5 类与 Node 消歧 | P2 | 是 | `hazard_cards.py` 新增“失败与超时”卡（静默吞异常、外部调用缺超时、拼接型注入汇点）；在仓库根内读就近 `package.json` 区分 Node 服务、React、移动端，读法沿用 `hooks/skill-loading.py:275-278`（`O_NONBLOCK`，只读普通文件，`<= 32 KiB`），并拒绝软链父目录；检查点之后首次碰到新语言文件时补推一行技能提示 | TC-SEC-05a；`p95 < 2 ms`（先测现基线） |
| OE-2.3 | 测试弱化检测 | P6 | 是 | 新增检测器，判断“只改测试”的增量是否删断言、加 `skip/xfail/only`、放宽容差或状态码集合、让测试脱离收集或改夹具使断言路径不执行；只有检测器能正面证明受影响测试仍运行且只增强时才适用免复审条款，判断不了按需复审；挑刺清单加“硬编码测试输入特判” | TC-SEC-05b；端到端验证检出弱化后完成流程确实要求复审 |
| OE-3.2 | 评审按外部输入可达性定级 | P7 | 否 | 只针对“假设外部恶意输入”类发现：评审器须指出不可信输入的可达路径，指不出时该类发现最高 `P2`。已确认的内部缺陷（如事务或重试契约破坏导致数据丢失）保持原严重度 | 落地前回放历史 P0/P1 抽样：被降级的发现中真实缺陷数须为 `0`，否则收窄规则后重放 |
| OE-3.4 | 评审运行摩擦 | P9 | 是 | 只对 `--cwd`、`--out` 等定位参数做 `realpath`，`--paths` 保持仓库相对写法、受保护文件读取前不展开软链；`review_gate --base <分支>` 按 merge-base 解析；`review_diff.py` 支持对已提交候选建只读快照树评审 | 各项一条回归用例。快照：冻结后、评审器启动前改动活树中的哨兵文件，断言评审器读到的是冻结版本、保存的 patch 等于冻结提交对冻结基线的 diff，活树变动后仍欠评审。`--base`：用分叉历史分别以分支名和它的 tip SHA 作基线，断言两者得到不同的预期 patch（分支取 merge-base，显式 SHA 直接比较） |
| OE-4.1 | 10 个大入口瘦身 | P1 | 是 | 零义务丢失压到 `< 24,000 B`，`name`/`description` 字节不变；精确格式、数值阈值和跟进轮红线留在入口，分步配方移入 `references/` | `governing-chain-diff.py` 100% `carrier_count == 1` 并入库义务台账；触发加载顺序检查（同 `specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py`）；`make eval-routing` 零阻断。压到 `< 15,000 B` 须另有配对评测：至少一个基线未到天花板的任务，候选无回退 |
| OE-4.2 | 低风险快速通道 | 流程开销 | 否 | 准入：机器可核三项（控制面检查退出码 `0`、微卡零命中、改动源码文件 `<= 2`）加 Agent 判定两项（无高风险标签、无公开契约变更，收尾写明依据）；命中后压缩方案与流程，评审次数见 D2 | 准入谓词单测；一次真实小改动走通 |
| OE-4.3 | 本仓纯 Markdown 快测通道 | P8 | 是 | 见 D3 | 见 D3 |
| OE-6.1 | 配对评测脚本修限流字段 | 评测可用性 | 是 | 修 `skill-behavior-eval.py` 读不到的限流字段 | `specs/163-paired-behavior-eval/plan.md:25-27` 的后续项关闭 |

OE-1.2（长会话 JSON 验收账本与接力）、OE-5.1（多会话交接尾标与防踩踏约定）、OE-5.4（收尾披露未确认假设、验收映射与未实测边界）属于流程文本调整，证据只有仓外会话记录，同样先补仓内证据再排期。OE-1.2 的接力阈值按窗口比例（默认 `35%`），自动开新会话默认关闭；OE-5.4 不覆盖用户个人 `handoff-style.md`。

## 三、开放决策

以下各项会改变已定规则或现有默认行为，需维护者拍板。未拍板时按“默认”列执行。

| 编号 | 决策 | 默认（未拍板时） | 备选 | 影响 |
| --- | --- | --- | --- | --- |
| D1 | Hook 提示默认语言 | 保持当前语言，新增 `CCL_LOCALE=en` | 英文默认，`CCL_LOCALE=zh` 切回 | 现有用户看到的全部拒绝和提醒文案；断言中文文案的 hook 测试 |
| D2 | 快速通道的外部评审次数 | 保持 review 后对修复版跑 challenge，共两次 | 只跑一次 `review_diff.py` | 现行“每个改动先 review 再 challenge”规则 |
| D3 | 纯 Markdown 改动把 `test-code-review` 移出本地必跑、交 CI | 不移；先实测该分片占时 | 移到 CI 阻断执行 | 根 `AGENTS.md`「验证与完成」契约 |
| D4 | 降低评审独立性或扩大自主范围的配置 | 不引入，等需求信号 | 引入第四节 B-1、B-2 | 评审独立性下限；无人确认时 Agent 的推进范围 |
| D5 | 管道守卫是否拒绝执行 | 只提示，不拒绝 | 默认拒绝，`CCL_DISABLE_PIPE_GUARD=1` 临时关闭 | 四宿主所有 Agent 的 Bash 调用 |

其余机制不改既有契约：OE-1.3 只把单编号扩为多编号，绑定与撤销规则沿用现状；OE-3.4 的 merge-base 解析与 `review_diff.py` 现有语义对齐。

## 四、待需求信号的机制

以下机制面向假设中的外部用户，仓内没有需求信号。出现 issue、外部使用者请求或本仓自用缺口前不实现：

- B-1 单订阅同家族隔离评审：配置只从候选与实际合并目标分支（PR 的目标分支，不取调用方给的 `--base`）的 merge-base 上已提交的仓库文件读取，收据标 `isolated-same-family`。所有正式收据消费方（跨家族门禁、PR 前评审覆盖提醒等）都须拒收，独立性元数据缺失或不一致按未覆盖处理；它只解除“无评审器”卡死，不等价于跨家族评审。
- B-2 分支自主档位：`Conservative` / `Balanced`（与现行为一致）/ `Autonomous-Dev`（仅对显式配置的非生产集成分支），任何档位都不授予合并或推送默认分支的权限。
- B-3 `scripts/install-gates.sh` 的 GitHub Actions 模板与框架中立架构门（依赖方向、事务内禁外部调用、禁静默吞错、行数棘轮）。
- B-4 `scripts/verify-sandbox/` 扩展到 Node.js / TypeScript。
- B-5 每 Worktree 独立运行环境脚本与跨仓随机序列差分测试配方。
- B-6 本机离线会话纠偏聚类器、三宿主配对评测、`AGENTS.md` 漂移扫描与模型换代消融。

## 五、安全约束与负向用例

OE-1.3 改变合并授权语义，OE-3.4 改变评审证据与候选的绑定，两者按 `feature-risk-router` 定级 `shared-gate` + `permission-access` + `security-review`（OE-1.3 另加 `write-finality`），批次须过专门的安全评审。OE-2.1、OE-2.3 定级 `shared-gate`。

可被调用方控制的输入：

- `UserPromptSubmit` 的提示文本：宿主不区分 `<task-notification>` 与人工输入，见 `hooks/test_merge_authorization_prompt.sh:216-225`。
- Agent 提交的命令串，含 `VAR=1 cmd` 前缀与参数。
- 工作树内文件：软链父目录、FIFO 等非普通文件、`package.json`、测试文件、本地可写的 `refs/remotes/*`。

信任根：

- 合并授权只来自人工输入，新消息按现规则撤销。
- 默认分支快进只放行字面 `origin/<default>`。它解析的是本地跟踪引用，Agent 用 `git update-ref` 篡改该引用不在守卫防护范围内，与伪造授权文件同属 `hooks/guard-merge-authorization.sh` 头注释声明的蓄意绕过类；本提案不改变这一边界。
- 仓库文件读取止于仓库根，只读普通文件，拒绝软链父目录。

负向用例是各批次的最低要求（每条从一个合法命令或输入出发只改一个字段，并断言授权或收据的剩余状态）。批次开工时在本轮 spec 里从第六节的不变量推出完整负向用例，并覆盖 [evidence/plan-review.md](evidence/plan-review.md)「增量复查」节列出的已知边界：

| 编号 | 场景 | 期望 |
| --- | --- | --- |
| TC-SEC-01 | 武装 `批量合并 3` 后收到含 `<summary>先别合并</summary>` 的通知；授权 `123`、`124` 后：放行 `123` 再重放 `123`；对从未授权的 `125` 发合法命令；同编号换仓库、换平台、换不支持的命令 | 计数授权立即清零；重放、`125` 与三种越界均被拒，剩余编号不受影响；合法的 `124` 放行一次后授权删除 |
| TC-SEC-02 | 多编号授权部分消耗后：到原到期时间；撤销消息在一次消耗进行中到达（沿用现有单编号回归的交错方式）；两个并发请求同一编号 | 剩余编号在原到期时间失效；进行中的命令被拒且剩余编号不可用；并发只放行一次 |
| TC-SEC-03 | `--ff-only <未审提交>` 合入默认分支；`-h/--help` | 被拒；帮助参数被拒且授权保留（现有行为的保持性用例） |
| TC-SEC-04 | 仅 B-1 落地时适用：环境变量、未合入配置、只提交在主题分支上的配置配合调用方自选 `--base` 开启同家族评审；同家族收据、缺独立性标记的收据、标记与记录家族矛盾的收据分别送每个正式收据消费方，另附一份合法跨家族收据作对照 | 均不开启；前三类收据各消费方均不认，对照收据照常通过 |
| TC-SEC-05a（批次 1b） | 工作树内软链父目录指向仓外 `package.json`；`package.json` 本身是指向仓外普通文件的软链；检查后、打开前把父目录换成软链；仓库内名为 `package.json` 的 FIFO | 仓外文件始终不被读取；FIFO 不阻塞、不读取 |
| TC-SEC-05b（批次 2） | 挑战后测试增量删断言、加 `skip`、让测试脱离收集、改夹具使测试仍被收集但断言路径不执行；另加一个只增强断言的对照 | 前四种检测器命中、完成流程要求复审；对照不命中、免复审适用 |

## 六、质量检查

| 检查项 | 适用 | 目标与验证 |
| --- | --- | --- |
| 领域模型 | 适用：`target-goal` 授权状态 | `active` → 逐个移除 → 删除；不变量“同一编号只放行一次、到期时间不随消耗刷新、撤销对剩余编号生效”；TC-SEC-01、02 覆盖 |
| 可观测性 | 适用：新增守卫 | 提示、拒绝与异常放行各输出可区分的一行信息；`doctor` 报告守卫是否注册；不引入联网遥测 |
| 用户体验 | 适用：提示文案、`doctor` 输出 | 每条拒绝或提示文案带一行可执行修复命令；在 Claude Code 与 Codex 各实际触发一次 |
| 性能 | 适用：PreToolUse 热路径 | 沿用 `hooks/test_hook_field_reads.py` 延迟与内存门禁；微卡先测现基线再定是否收紧 `p95 < 2 ms` |

## 七、批次与验证

每批都须满足根 `AGENTS.md`「验证与完成」的本地要求：`make test`；改共享技能文本或校验器时加跑 `test_check_ccl_regressions.sh --heavy-only`；改 `packages/` 时跑 `npm --prefix packages/ccl-skills-npm test` 与 `run test:pack`；改 `skills/` 或 `hooks/` 时把评审结果提交进本轮 `evidence/`，推送前先 `git fetch origin <target>`，再以 `--base "$(git merge-base origin/<target> HEAD)"` 跑 `check_review_evidence_present.py`。D3 若被采纳，只在它批准的纯 Markdown 范围内例外。下表只列各批额外的完成判据。

| 批次 | 内容 | 额外完成判据 |
| --- | --- | --- |
| 1a | OE-1.3 | TC-SEC-01..03 先红后绿；安全评审；跨家族 review + challenge |
| 1b | Spike S1 → OE-1.1；OE-1.4a/b（补齐仓内证据后）；OE-2.1 | S1 记录；OE-1.1 端到端用例；TC-SEC-05a；四宿主测试；跨家族 review + challenge |
| 2 | OE-2.3、OE-3.4、OE-6.1 | TC-SEC-05b；OE-3.4 安全评审；跨家族 review + challenge |
| 2r | OE-3.2（只能在有维护者会话记录访问权的主机上执行，见第九节） | 回放统计结果入 evidence；跨家族 review + challenge |
| 3 | OE-4.1 前 5 个入口、OE-4.2，以及 D3 拍板结果 | 5 个入口 `< 24,000 B`；义务台账与加载顺序检查 |
| 4 | OE-4.1 其余 5 个入口；OE-1.2、OE-5.1、OE-5.4（补齐仓内证据后） | 全仓入口 `> 24,000 B` 计数归 `0`；`agent-context/session-start.md` 净增长 `<= 0` |

1a、1b、2、2r 互不依赖；建议在瘦身批次（3、4）之前落地，避免与 `code-review` 文本改动冲突。每批独立 worktree、独立 PR，任一批可单独 revert。

## 八、落选备选

| 议题 | 落选方案 | 原因 |
| --- | --- | --- |
| OpenCode 取最终回复 | 订阅事件流拼接 | 事件流与工具调用无序，且混入所有项目的会话（`specs/opencode-2-plugin/plan.md:200`） |
| 合并命令失败退还授权 | 命令非零退出后恢复授权 | 客户端超时时远端可能已合并 |
| 放宽删源分支 | 本地分支非保护且 `--sha` 等于本地 `HEAD` 时放行删源分支 | 本地分支名与平台上 MR 源分支可以不同名、受不同保护规则，本地检查证明不了被删的是哪个远端分支 |
| 默认分支快进 | 放行任何是 `origin/<default>` 祖先的提交 | 扩大放行面；本地跟踪引用可被改写 |
| 首次编辑摩擦 | 无 `.owner-dispatch.json` 的仓库取消首编检查点 | 该检查点无人工弹窗，且是本仓首编加载 `skill-extraction-workflow` 的唯一前置门 |
| 子代理缺 `required_skills` | 在派发钩子加机械提示 | 该检查建过又删掉：提示档失效、拒绝档诱发空列表（`skills/multi-agent-delegation/SKILL.md:24`） |
| 单订阅评审开关 | 环境变量或命令行参数开启 | Agent 可自行设置，绕过跨家族评审 |

## 九、交给执行者

### 认领批次

一个批次同一时间只由一个执行者负责。每个批次固定一个认领分支，名字就是批次号：`oe-1a`、`oe-1b`、`oe-2`、`oe-2r`、`oe-3`、`oe-4`。只有本仓库 `origin` 上的这个分支算认领，fork 或其他分支名都不算。

1. 认领：从最新 `main` 新建分支，加一个只含本轮章程（`specs/` 下以批次号开头的目录，如 `oe-1a-multi-target-merge-grants/`）的提交，推送到 `origin` 的批次分支。分支已存在时推送会被拒，说明别人已认领。推送失败或结果不明，都不开工。
2. 开工前确认：`git ls-remote --heads origin oe-<批次>` 指向的正是自己的提交。
3. 放弃或转交：原执行者或维护者删除远端批次分支后，新执行者再按第 1 步认领。批次分支存在期间，其他人一律不开工。

### 材料可得性

| 材料 | 在哪 | 其他执行者能否取得 |
| --- | --- | --- |
| P1–P4、P6、P8 的证据，以及 P9 的 `--base` 解析差异 | 第一节所列仓库文件与行号 | 能 |
| P9 中“评审期间改动使结果作废”的部分 | 维护者评审记录（仓外） | 不能，开工时先在仓内复现 |
| 外部论文与文章 | [evidence/external-sources.md](evidence/external-sources.md) 中的链接 | 能，需联网重新获取 |
| 已有瘦身轮次的工具与先例 | `specs/wp1-hazard-cards-and-slim`、`specs/wp2b-doc-release-entrypoints-slim` 等 | 能 |
| OE-3.2 回放用的历史 P0/P1 发现 | 由维护者本机会话记录统计（`specs/product-rd-usage-audit/plan.md` 的证据计划），仓库内只有汇总数字 | 只有对维护者会话记录有访问权的执行者能取得；认领 `oe-2r` 前先确认这一点。重建时每条发现保留发现原文、对应 diff 片段与人工判定，足以单独复核其降级是否正确。这份数据集可能含专有代码，只存放在维护者主机上的受控位置；仓库 `evidence/` 只放统计脚本、汇总结果和数据集的摘要哈希 |
| P5、P7 及 OE-1.2、OE-5.1、OE-5.4 的依据 | 只有初稿引用的会话统计，统计脚本与结果没有留存 | 不能。按第二节规则先补仓内可复现的证据 |
| [evidence/external-sources.md](evidence/external-sources.md) 中标 `[仓外私档]` 的数字 | 未留存 | 不能，不作为任何验收依据 |
