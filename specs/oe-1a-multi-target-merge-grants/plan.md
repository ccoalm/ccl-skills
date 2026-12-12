# Batch 1a (`OE-1.3`): 多编号 `target-goal` 合并授权与原子逐项核销

状态：实现与本地聚焦验证、变异走查完成，进入跨家族实现评审与全量门禁阶段。基线：`origin/main` `dc4279a8`（承接 `specs/oss-evolution-plan/plan.md` 批次 1a）。

## 一、提炼章程（Extraction Charter）

按 `skills/skill-extraction-workflow/references/source-to-skill-extraction.md#extraction-charter` 逐格填写：

| 字段 | 内容 |
| --- | --- |
| Purpose | 消除用户在当前 `origin` 仓库明确批准 2–10 个指定 PR/MR（如同一演进计划或依赖栈中的多个 PR）时必须逐个重新授权的交互摩擦（`specs/oss-evolution-plan/plan.md` P4 / `OE-1.3`），同时保留单编号 `target-goal` 的全部安全不变量：仓库、平台 CLI 与闭合立即合并语法绑定；会话互斥锁内逐号原子移除且不刷新原始 60 分钟到期时间；中性消息保活、未知消息暂停、停止指令撤销；`-h/--help` 在扣减前拒绝；删源分支与默认分支 `--ff-only` 策略保持不变。 |
| Scope | 范围内：`hooks/merge-authorization-prompt.sh`（1–10 个去重无重复编号解析与授权生成）、`hooks/merge-guard-grant.sh`（锁获取窗口加固、`.id`/`.ids` 严格互斥校验、闭合命令核验、原子移除与原 `mtime` 写回）、`hooks/guard-merge-authorization.sh`（注释同步，拒绝文案字节保持不变）、`hooks/test_merge_authorization_prompt.sh` 与 `hooks/test_guard_merge_authorization.sh`（先红后绿回归与并发用例）、`skills/worktree-isolation/references/hook-authorization.md`、`hooks/AGENTS.md`、本目录方案与 `evidence/`。范围外：批次 1b（`OE-1.1`、`OE-1.4a/b`、`OE-2.1`）、批次 2–4、放宽删源分支、放宽默认分支快进、合并命令失败退还额度、豁免 `<task-notification>` 清零计数授权（`specs/157-merge-grant-consumption/plan.md` 决定保持不变）。迭代水位：`specs/oss-evolution-plan/plan.md` 合入于 `dc4279a8`（PR #310），各批次均未开工；本轮覆盖 `dc4279a8` 之上的批次 1a（`OE-1.3`）。 |
| Depth | `Generator/tooling change`（确定性运行时守卫脚本变更 + `hook-authorization.md` 与 `hooks/AGENTS.md` 同步）。 |
| Result classification | `Failure or correction`（风险定级 `L2`）。观测依据：`dc4279a8` 上成对基线探针实测——单变量对照 `'完成并合并 PR #123'` 生成 `target-goal` 并放行合法 `gh pr merge 123`；仅将编号扩为两个的 `'完成并合并 PR #123 #124'` 不生成哨兵且合并命令被拒。否证条件：若基线已能对 2–10 个编号生成绑定授权并逐个原子核销，则该缺口已关闭。 |
| Matching analysis | 多因素根因分析见第二节表 1。核心机制：把 `target-goal` 授权集合从单值扩展为 `1..10` 个互异正整数编号，在会话锁与失效纪元（epoch）双重保护下按编号做原子集合差集写回，并以 `touch -r` 锚定初始武装时间。触发路径：`UserPromptSubmit`（`hooks/merge-authorization-prompt.sh`）→ `PreToolUse:Bash`（四宿主共用 `hooks/guard-merge-authorization.sh` → `hooks/merge-guard-grant.sh`）。 |
| Failure mode or success boundary | 实现缺陷会导致：① 已消费编号重放再次放行；② 从未授权的编号（如 `125`）或超上限（`> 10` 个）、重复编号、前导零被放行；③ 用未消费的合法编号（如 `124`）跨仓库、跨平台或调未核验命令越权放行，或越界被拒时误扣 `124` 导致后续合法 `124` 失败；④ 部分消费时刷新 `mtime` 延长 60 分钟有效期；⑤ 消费进行中收到撤销或未知消息仍放行当前命令或残留剩余编号；⑥ 并发消费同一编号放行两次，或并发消费不同编号（`124` 与 `125`）因锁外判空或读改写交错导致已消费编号写回或合法请求误拒。 |
| Lifecycle impact | 产品意图：不适用（维护者合并守卫交互）。界面与体验：无图形界面（`visible surface: no`），命令行提示与拒绝文案保持单行可执行修复指引。实现：`hooks/` Shell 脚本。调试：可区分的放行与拒绝消息。测试：`TC-SEC-01..03` 与并发交错先红后绿测试 + 一次性副本变异走查。上线验收：Claude Code、Codex、OpenCode、Antigravity 四宿主共用同一脚本资产。团队协作与无源使用：随插件与 npm 包分发，无需 Git 源码检出。 |
| Evidence plan | ① 会话前序产物：`produced artifacts: not-applicable`（本工作树新建自 `dc4279a8`，`git status --short` 为空）。② 递延登记项（按假设级核验）：`specs/oss-evolution-plan/plan.md`（P4、`OE-1.3`、`TC-SEC-01..03`）与 `specs/oss-evolution-plan/evidence/plan-review.md`（精简版评审 #1–4/#8–9/#18、挑战 #1–2、增量复查「批次 1a」两条补充边界）——已在 `dc4279a8` 用单编号对照臂与双编号实验臂完成复现。③ 一手代码与契约（`local-first`，`stable`）：`hooks/merge-authorization-prompt.sh`、`hooks/guard-merge-authorization.sh`、`hooks/merge-guard-grant.sh`、`hooks/merge-guard-scan.sh`、`hooks/test_merge_authorization_prompt.sh`、`hooks/test_guard_merge_authorization.sh`、`hooks/test_hook_field_reads.py`、`hooks/test_hook_remaining_field_reads.py`、`hooks/AGENTS.md`、`skills/worktree-isolation/references/hook-authorization.md`、`specs/157-merge-grant-consumption/plan.md`、`specs/129-host-hook-compatibility/plan.md`、`packages/ccl-skills-npm/test/opencode-v2-plugin.test.mjs`。外部规范：不适用（内部确定性状态机）。 |
| Completion standard | ① `dc4279a8` 成对基线复现已记录；② `TC-SEC-01`、`TC-SEC-02`、`TC-SEC-03` 及 `plan-review.md` 批次 1a 两条边界用例先红后绿；③ 一次性副本变异走查全部变红；④ `test_hook_field_reads.py` 与 `test_hook_remaining_field_reads.py` 差分、延迟、内存与 `jq` 进程数门禁全绿；⑤ `make test`、`test_check_ccl_regressions.sh --heavy-only`、`check-skill-count.py`、`npm test`、`npm run test:pack`、私有 R0 审计通过；⑥ 安全初筛记录（`security-review: pending-dedicated-review`）+ 跨家族 `extraction_review_gate.sh` `review` 与 `challenge`（及必要的增量复查）收据原样入库，`check_review_evidence_present.py` 与 `shared_git_surface_gate.py` 退出码 `0`。 |

## 二、多因素根因分析、产物分类与实现边界记录

### 表 1：多因素根因分析（Deep RCA）

| 促成因素（类别） | 主动 / 潜伏 | 局部合理性 | 反事实判定 | 新增机械控制与触发路径 | 归属方 | 验证方式 |
| --- | --- | --- | --- | --- | --- | --- |
| `target-goal` 语法与 JSON 结构只建模单值 `.id`（控制不足） | 潜伏条件 | `specs/129-host-hook-compatibility/plan.md` 首版优先收敛单 PR 目标绑定，避免宽泛自然语言误放行 | `necessary`（移除单值限制即可支持多编号绑定） | `merge-authorization-prompt.sh` 支持 1–10 个互异编号（单编号保持 `.id`，2–10 编号写 `.ids`）；`merge-guard-grant.sh` 校验 `.id` XOR `.ids` 并逐项移除 | `hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh` | `TC-SEC-01`、提示词正反边界单测 |
| `merge-guard-grant.sh` 在获取会话锁前用 `[ -f "$sentinel" ]` 判空（并发与生命周期缺口） | 潜伏条件 | 单次全消耗场景下 `$sentinel` 被移走即代表无剩余额度；但在「移走 → 写回剩余额度」窗口内，并发请求看到文件暂缺会跳过等待直接误拒 | `secondary-control`（决定多编号并发核销的线性化正确性） | 锁获取前置条件改为 `[ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock`，在 `acquire_lock` 1 秒等待预算内消除锁外文件暂缺竞态；超预算竞争按既有闭式策略拒绝且不扣减 | `hooks/merge-guard-grant.sh` | `TC-SEC-02`、`TC-1A-EDGE-02` 及锁外读取变异走查 |
| `test_hook_remaining_field_reads.py` 与 `test_hook_field_reads.py` 逐字节锚定 `788470c` 单编号输出与 `jq` 进程数（迁移兼容约束） | 潜伏条件 | 性能门禁通过精确比对 `788470c` 防止字段合并重构改变既有行为或增加进程开销 | `secondary-control`（防性能退化与语义漂移的既有防线，保留） | 单编号提示继续生成字节一致的 `{kind,state,id,repo,family}` 且仅启动 2 次 `jq`；`DENY_TEXT_*` 保持字节不变 | `hooks/merge-authorization-prompt.sh`、`hooks/guard-merge-authorization.sh` | `python3 hooks/test_hook_field_reads.py`、`REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py` |

### 共享门禁分类与实现边界记录（Implementation Boundary Record）

- **产物分类（`shared-gate-artifact-classification.md`）**：`gate implementation`（`hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh`、`hooks/guard-merge-authorization.sh`）+ `status sync`（`skills/worktree-isolation/references/hook-authorization.md`、`hooks/AGENTS.md`）。
- **活动基线**：`specs/oss-evolution-plan/plan.md` 批次 1a（`OE-1.3`），锚定 `origin/main` `dc4279a8`，状态 `local status`（已做新鲜度核对与成对基线复现）。
- **实现机制归属方（本会话已加载）**：`skill-extraction-workflow`（共享钩子与门禁面）+ `terminal-cli-dev`（命令行提示与消息契约）。触发规则：① 同目录临时文件写入、`touch -r` 继承原时间戳后 `mv` 原子替换；② 外部可变状态读改写五项义务（读/解析失败显式闭式拒绝、写回失败不发布新时间戳剩余额度、编号唯一性校验、会话锁防并发丢失更新、无忽略错误继续写）。
- **多代理委派判定（本会话已加载 `multi-agent-delegation`）**：`local`（`plan-scan: clean`；提示武装器与守卫核销器共享同一哨兵 JSON 契约、锁目录与纪元文件，属强耦合双文件状态机，本地串行实现避免跨代理契约漂移）。
- **可见界面检查点**：`not-applicable`（`visible surface: no`；钩子仅输出宿主协议 JSON，无渲染界面变更）。
- **风险路由清单（本会话已加载 `feature-risk-router` 与 `references/security-review-gate.md`）**：
  - `risk tags`：`shared-gate`、`permission-access`、`write-finality`、`security-review`。
  - `required gates`：方案评审、先红后绿安全与并发回归（`TC-SEC-01..03` + 批次 1a 补充边界）、变异走查、安全初筛（按 `security-review-gate.md` 记为 `pending-dedicated-review`，请求者为唯一负责人，在合并或发布时裁决是否带该状态上线）、跨家族 `review` + `challenge`（及必要增量复查）、全套本地测试通道与私有 R0 审计。
  - `skippable gates`：浏览器/移动端渲染验收、数据库迁移演练（均无对应运行面）。
  - `stop reasons`：仅合入 `main` 与发布 npm 包保留给请求者明确指令；本地实现、验证、推送功能分支与创建待审 PR 均在当前授权范围内。
- **`owner-dispatch` 状态**：`exempt`（本仓 `ccl-skills` 由 `hooks/skill-loading.py` 提炼归属门保护，不启用业务仓 `.owner-dispatch.json`）。
- **测试先行状态**：`triggered`（先在两套钩子测试脚本中写入失败断言并实测变红，再改运行时脚本）。
- **前置门禁汇总**：提炼章程 `triggered`（已完成）；技术设计与机制可操作性检查 `triggered`（已完成）；测试先行 `triggered`；风险路由 `triggered`；委派评估 `triggered`（`local`）；可见界面 `not-applicable`。

## 三、安全四问、六轴预覆盖与机制可操作性检查

### 设计期安全四问

1. **哪些输入是调用方可控的？**
   - `UserPromptSubmit` JSON 载荷中的 `.prompt`、`.session_id`、`.cwd`（宿主不区分 `<task-notification>` 与人工输入）。
   - Agent 在 `PreToolUse:Bash` 提交的 `.tool_input.command`、`.cwd`、`.session_id`、`.transcript_path`。
   - 工作树本地 Git 配置 `remote.origin.url` 与本地跟踪引用。
2. **若某值被伪造或篡改，爆炸半径是什么？**
   - 若提示词解析过宽（放行自由文本、重复编号、超 10 个编号或 `<task-notification>` 文本），可能误生成合并额度。
   - 若核销端未校验仓库、平台、闭合命令语法或未在锁内原子移除已用编号，Agent 可能重放同一编号、合并未授权 PR、跨仓越权合并，或在并发调用中把已核销编号写回。
3. **该值信任根从哪来？**
   - 合并授权信任根仅来自宿主传入的单行显式人类指令，且 `remote.origin.url` 必须是无凭据、无路径穿越的字面 HTTPS/SSH 仓库地址。
   - 每次放行在会话互斥锁内校验 `uid` 归属（`-O`）、失效纪元一致（`epoch_is_current`）、原始 60 分钟有效期（`find "$sentinel" -mmin -60`）以及 `(family, repo, target_id)` 闭合命令匹配。
   - Agent 直接通过 Shell 伪造哨兵文件或用 `git update-ref` 篡改本地 `refs/remotes/origin/<default>` 属 `hooks/guard-merge-authorization.sh` 头注释已声明的蓄意绕过边界，本批次保持该信任边界不变。
4. **伪造与越权负向用例**：见第五节 `TC-SEC-01`、`TC-SEC-02`、`TC-SEC-03`、`TC-1A-EDGE-01`、`TC-1A-EDGE-02` 及提示词拒绝集。

### 六轴预覆盖（Pre-Cover Axes）

1. **安全 / 权限 / 数据丢失**：`.id` 与 `.ids` 强制互斥（XOR），正则用 Oniguruma `\A...\z` 拒绝尾随换行（如 `"123\n"`）；重复编号在武装与核销两端均被拒绝；写回临时文件或 `touch -r` 失败时闭式丢弃剩余额度，绝不发布刷新过 `mtime` 的哨兵。
2. **并发与生命周期**：锁前仅检查授权目录存在（`[ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock`），消除进程处于 `mv sentinel -> used` 与 `mv rearm -> sentinel` 之间时任意并发进程锁外判空误拒的竞态；在 `acquire_lock` 既有约 1 秒（`20 × 0.05s`）等待预算内串行化读、验、移走、写回与二次纪元校验，超预算时保持闭式拒绝且不扣减额度；防止不同编号并发核销产生丢失更新，也防止消费途中到达的停止/未知消息被重武装覆盖。
3. **资源边界**：编号数量硬上限 `1..10`，单个编号硬上限 `1..999999`（`[1-9][0-9]{0,5}`），载荷单次 `jq` 读取保持 `<= 65,536` 字符与零 NUL 快速通道，超时与 RSS 受既有门禁约束。
4. **演进与兼容顺序**：单编号 `target-goal` 输出 JSON 与 `788470c` 逐字节一致；既有运行期已存在的单编号 `.id` 哨兵、一次性 `armed` 哨兵、计数 `armed batch N` 哨兵全部无损兼容。
5. **避免过宽绝对化**：允许自然的编号分隔符（`,`、`，`、`、`、`和`、`and` 及英文复数 `PRs`/`MRs`）；仅以空白分隔第 2–10 个编号时强制要求显式 `#` 或 `!` 前缀（拒绝 `#12 3` 这类编号内误插空格的笔误），并严禁范围表达式（`123-125`）、混写 `PR` 与 `MR`、附带条件从句或自由文本。
6. **枚举完备性（集合差集核对）**：
   - 授权类型全集：`oneshot`（`armed` / `armed <id>`）、`batch`（`armed batch <N>`）、`target-goal`（单编号 `.id` / 多编号 `.ids`）——四类分支全部核对。
   - `UserPromptSubmit` 消息类别全集：目标授权武装、中性保活（7 个封闭词）、显式撤销（10 个封闭词）、其他消息/通知（对 `target-goal` 暂停、对 `oneshot`/`batch` 删除）——全部核对。
   - 四宿主运行路径：Claude Code（`permissionDecision: "allow"`）、Codex / Antigravity / OpenCode（`systemMessage` 放行 / 拒绝拦截）——共用同一套脚本，无需新增脚本文件。

### 机制可操作性检查（Mechanism-Operability Check）

- **(a) 作者自用验证（Author dogfood）**：本仓落地面为 `origin/main`（见 `.github/workflows/ci.yml` 的 `push: [main]` 与 `pull_request`）；推送前以 `origin/main` 为基线完整运行钩子套件、`check-ccl-skills.sh`、`check_review_evidence_present.py` 与 `shared_git_surface_gate.py`。
- **(b) 边际成本（Marginal cost）**：`merge-authorization-prompt.sh` 对 `target-goal` 仍只启动 `2` 个 `jq` 进程（零新增）；`merge-guard-grant.sh` 将 `target-goal` 解析从 `4` 次 `jq` 合并为 `1` 次 `jq`（部分核销写回再加 `1` 次 `jq`，总计 `1–2` 次，低于现状 `4` 次）；非合并命令零新增开销。
- **(c) 信任模型契合度（Trust-model fit）**：不引入签名或跨网 API 查询；仅在既有会话锁与 `0700` 用户私有目录内维护编号集合，完全契合「防 Agent 连续流滑过散文约束、不防蓄意写 `/tmp` 哨兵」的声明边界。
- **(e) 放宽检查（Loosening check）**：唯一放宽的输入类是「同一单行 `target-goal` 指令显式列出 2–10 个互异 PR/MR 编号」。该类输入仍逐号强制要求与单编号完全相同的 `origin` 仓库、平台 CLI、闭合立即合并标志、原始 60 分钟上限及纪元一致性证明，没有任何合并动作免除核验。

## 四、技术设计与四项质量检查

### 1. 提示词语法与哨兵状态模型

1. **`hooks/merge-authorization-prompt.sh`**：
   - 匹配单行（已做首尾空白裁剪与全角数字 `０-９` 归一化）正则（用 ERE 分支替代多字节字符集 `[...]`，在 `LC_ALL=C` 与 UTF-8 locale 下行为一致；全角 `，` 与 `、` 支持无空格裸数字如 `123，124`；纯空白分隔或半角逗号 `,` 后紧跟无空格编号时，第 2–10 个编号必须带 `#` 或 `!` 前缀，防止 `#12 3` 空格笔误及 `#1,234` / `12,345` 千分位写法误拆出未点名 PR）：
     ```text
     ^(请[[:space:]]*)?(完成并合并|finish[[:space:]]+and[[:space:]]+merge)[[:space:]]+(PRs?|MRs?)[[:space:]]+[!#]?[1-9][0-9]{0,5}(([[:space:]]*,[[:space:]]+(和[[:space:]]*|and[[:space:]]+)?|[[:space:]]*(，|、)[[:space:]]*(和[[:space:]]*|and[[:space:]]+)?|[[:space:]]*和[[:space:]]*|[[:space:]]+and[[:space:]]+)[!#]?[1-9][0-9]{0,5}|([[:space:]]*,|[[:space:]]+)[!#][1-9][0-9]{0,5}){0,9}[[:space:]]*(。|\.|!|！)*$
     ```
   - 平台判定：匹配 `[[:space:]]MRs?[[:space:]]`（忽略大小写）时 `family=glab`，否则 `family=gh`（同一条消息只能出现一次名词，故不可能混写 `PR` 与 `MR`）。
   - 编号提取与唯一性校验：用 `grep -Eo '[1-9][0-9]{0,5}'` 提取全部编号，交单次 `jq -nc` 分割为数组 `$raw`，去重得 `$ids`；仅当 `($raw | length) >= 1 and ($raw | length) <= 10 and ($raw | length) == ($ids | length)` 时生成非空 `$line` 并执行 `write_grant "$line"` 后 `exit 0`：
     - `length == 1`：`{kind:"target-goal",state:"active",id:$ids[0],repo:$repo,family:$family}`（与 `788470c` 逐字节一致）。
     - `2 <= length <= 10`：`{kind:"target-goal",state:"active",ids:$ids,repo:$repo,family:$family}`。
     - 当因重复编号（或 `origin` 不合法）导致 `$line` 为空时，**不得提前 `exit 0`**，必须继续向下落入第 189–201 行的既有撤销/暂停/清除分支（清除既有 `armed` / `armed batch N` 并将既有 `target-goal` 置为 `suspended`）。
2. **`hooks/merge-guard-grant.sh`**：
   - **锁获取条件**：`if [ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock; then`（退出时 `EXIT` trap 自动 `rmdir "$lock_dir"`），消除任何多消费者在 `mv sentinel -> used` 写回窗口内的锁外文件暂缺竞态，同时在从未创建授权目录的会话上保持零锁目录创建。
   - **单次 `jq` 严格校验与提取**：在会话锁内校验 `.kind == "target-goal"`、`.state == "active"`、`.repo`（`\A[A-Za-z0-9.-]+/[A-Za-z0-9_-][A-Za-z0-9._-]*(/[A-Za-z0-9_-][A-Za-z0-9._-]*)+\z`）、`.family`（`"gh"` 或 `"glab"`），且满足严格互斥：
     - 单编号：`has("id") and (has("ids") | not)`，`.id` 匹配 `\A[1-9][0-9]{0,5}\z`；
     - 多编号：`has("ids") and (has("id") | not)`，`.ids` 为长度 `1..10` 的字符串数组，每项匹配 `\A[1-9][0-9]{0,5}\z` 且 `((unique | length) == length)`。
   - **闭合命令核验（`verify_goal_command`）**：校验命令字符集、无换行、`$1 == $goal_family`、`$2`（`pr`/`mr`）、`$3 == "merge"`、`$4` 为无前导零纯数字且属于当前授权编号集合（匹配后记入 `goal_id`），以及 `--repo`、合并策略/`--auto-merge=false --yes`、可选 40/64 位十六进制 SHA。任何一项不符直接 `deny "$DENY_TEXT_GOAL"`，不触碰 `$sentinel`。
   - **原子逐项核销与原到期时间保持**：
     - `mv "$sentinel" "$sentinel.used.$$"` 成功后先复核 `epoch_is_current`。
     - 若原哨兵含 `.ids` 且移除 `$goal_id` 后仍有剩余编号（`remaining >= 1`）：由 `jq -ce` 将更新后的 JSON 写入同目录 `$sentinel.rearm.$$`，执行 `touch -r "$sentinel.used.$$" "$rearm"` 继承初始武装时间戳，再 `mv "$rearm" "$sentinel"` 原子落位；与 `batch` 策略一致，若 `jq -ce`、写盘、`touch -r` 或 `mv` 任一步失败，则清理 `$rearm` 与 `$sentinel`（闭式丢弃剩余编号，绝不发布新时间戳），放行当前已核验命令并在 `systemMessage` 显式提示剩余额度因写回失败已清除、后续 PR/MR 需重新授权。
     - 若移除后为空（或原哨兵为单编号 `.id`）：不写回 `$sentinel`，核销后授权彻底删除。
     - 再次复核 `epoch_is_current`：若消费期间有新消息推进了纪元，立即删除 `$sentinel.used.$$` 与 `$sentinel` 并 `deny "$DENY_TEXT_MR"`（当前命令被拒且剩余编号一并作废）。

### 2. 落选备选（Rejected Alternatives）

| 备选方案 | 落选原因 |
| --- | --- |
| 单编号也统一改写为 `ids: ["42"]` | 破坏 `hooks/test_hook_remaining_field_reads.py` 对基线 `788470c` `"完成并合并 PR #42"` 哨兵字节一致性的差分门禁，且破坏既有运行中单编号哨兵读取兼容 |
| 先在锁外读 `$sentinel` 解析编号，仅在写回时加锁 | 两个并发请求分别核销 `124` 与 `125` 时会同时读到 `["124","125"]`，后写回者会把先核销的编号重新写回（丢失更新） |
| 允许重复编号静默去重（如 `#123 #123`） | 用户输入重复编号极可能是把 `#123 #124` 误输为 `#123 #123`；武装端闭式拒绝重复编号既能暴露笔误，又与核销端集合唯一性不变量保持一致 |
| 放宽删源分支、合并失败退还额度、豁免 `<task-notification>` | 已在 `specs/oss-evolution-plan/plan.md` 第八节与 `specs/157-merge-grant-consumption/plan.md` 证伪并排除 |

### 3. 判定决策表（Decision Table）

| 编号 | 输入状态与动作 | 判定结果 | 哨兵后置状态 |
| --- | --- | --- | --- |
| D-01 | 合法 `origin` 仓 + `'完成并合并 PR #123'` | 武装成功 | `active`，`id: "123"`，锚定 `T0` |
| D-02 | 合法 `origin` 仓 + `'完成并合并 PR #123, #124'`（`2..10` 个互异编号） | 武装成功 | `active`，`ids: ["123","124"]`，锚定 `T0` |
| D-03 | `> 10` 个编号、重复编号、前导零、范围、混写 PR/MR、自由文本、多行或 `<task-notification>` | 不武装 | 无哨兵（若原有 `batch`/`oneshot` 则清零；原有 `target-goal` 按撤销或暂停处理） |
| D-04 | `ids: ["123","124"]` + 合法 `gh pr merge 123 --repo ... --merge` | `allow` / 放行提示 | `active`，`ids: ["124"]`，`mtime == T0` 不变 |
| D-05 | `ids: ["124"]`（由 D-04 剩余）+ 重放 `gh pr merge 123 ...` 或未授权 `125` | `deny`（`$DENY_TEXT_GOAL`） | `active`，`ids: ["124"]` 原样保留 |
| D-06 | `ids: ["124"]` + 用 `124` 换仓库、换平台（`glab`）或调未核验合并命令（`gh api --method PUT .../pulls/124/merge` / `curl -X PUT https://.../pulls/124/merge` / `--delete-branch` / `; echo ok`） | `deny`（`$DENY_TEXT_GOAL`） | `active`，`ids: ["124"]` 原样保留，随后合法 `124` 仍放行一次 |
| D-07 | `ids: ["124"]` + 合法 `gh pr merge 124 --repo ... --merge`（最后一个剩余编号） | `allow` / 放行提示 | 哨兵删除 |
| D-08 | 部分消耗后 `mtime` 已满 60 分钟 + 合法合并剩余编号 | `deny`（`$DENY_TEXT_MR`） | 过期不放行 |
| D-09 | 部分消耗后收到中性消息（`继续` / `status`） | 保持原态 | `ids` 与 `mtime == T0` 逐字节不变 |
| D-10 | 核销进行中（`mv sentinel -> used` 窗口）到达 `停止` 或未知消息 | `deny`（`$DENY_TEXT_MR`） | 当前命令被拒且剩余编号全部删除 |
| D-11 | 两个请求并发核销同一编号 `123`（初始 `["123","124"]`） | 仅 1 个放行、1 个被拒 | `ids: ["124"]` 保留 |
| D-12 | 两个请求在锁等待预算（`<= 1s`）内并发核销不同编号 `124` 与 `125`（初始 `["123","124","125"]`） | 2 个均放行 | 两次移除均保留，仅剩 `ids: ["123"]` |
| D-13 | 携带 `-h`/`--help` 或在默认分支执行 `git merge --ff-only <sha>` | `deny`（`$DENY_TEXT_HELP` / `$DENY_TEXT_GIT`） | 扣减前拦截，多编号哨兵原样保留 |

### 4. 四项质量检查

- **领域模型**：适用。状态机与六条不变量（同号至多一次、未列号永不放行、仓库/平台/闭合语法绑定不降级、部分消耗不刷新到期时间、撤销/暂停含并发窗口覆盖剩余编号、并发同号/异号核销可线性化）由 D-01..D-13 与 `TC-SEC-01..03`、`TC-1A-EDGE-01..02` 验证。
- **可观测性**：适用。部分消费输出含当前消费编号与剩余编号列表的单行 `systemMessage`，末次消费与各类拒绝保持既有可区分单行消息；零网络遥测、零凭据回显。
- **用户体验**：适用（命令行钩子文本面）。支持中英文常见多编号分隔符与复数名词 `PRs`/`MRs`，每条拒绝文案带单行可执行修复命令；在钩子测试及 OpenCode v2 / Antigravity 桥接套件中覆盖多宿主协议契约。
- **性能**：适用。`test_hook_field_reads.py` 与 `REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py` 强制校验 `jq` 启动次数、停滞上限（`< 5s`）与峰值内存比。

## 五、目标闭合（Objective Closure）、功能完备性与结构最小性

### 1. 目标与成员定义及总体预检（Population Preflight）

- **目标（Objective）**：交付 `specs/oss-evolution-plan/plan.md` 批次 1a（`OE-1.3`）规定的多编号 `target-goal` 合并授权机制。
- **成员单元（Member unit）**：一次 `target-goal` 授权生命周期内的单个被请求或被保护的合并判定事件（覆盖 `1..10` 个授权编号集合上的武装、核销、越界拒绝、过期、撤销与并发事件）。
- **权威枚举源与总体预检**：`population: fires`——运行期同一会话可连续到达多个合并请求与用户提示消息（开放到达序列），且单次授权含 `1..10` 个编号成员。
- **单次操作上限与无饥饿性**：`1..10` 个编号上限是 `specs/oss-evolution-plan/plan.md` `OE-1.3` 明确规定的用户单次显式授权上限，不推迟任何已获授权成员；在单次合法授权集合（`1..10`）内，每次合法合并命令确定性移除对应 `1` 个编号，集合严格单调递减直至耗尽删除，不存在游标停滞或成员饥饿。

### 2. 结果类别覆盖表（Outcome-Class Row）

| Outcome class | Scope | Member scope it holds over | Implementation surface | Fresh evidence | Status |
| --- | --- | --- | --- | --- | --- |
| `positive`（1–10 个合法编号武装、顺序/乱序/并发异号逐项放行、中性提示保活后放行） | `in`（`specs/oss-evolution-plan/plan.md` `OE-1.3`） | 全部合法 `1..10` 编号 `target-goal` 授权与闭合合并命令 | `hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh` | `bash hooks/test_merge_authorization_prompt.sh`（`pass=151`）、`bash hooks/test_guard_merge_authorization.sh`（`pass=568`） | satisfied |
| `negative`（变体：① 已消费编号重放；② 未授权编号 `125`；③ 超 10 个/重复/无前缀空格/前导零/自由文本武装拒绝；④ 跨仓库/跨平台/未核验命令越界；⑤ 原到期时间超时；⑥ 显式停止/未知消息/`<task-notification>` 撤销或暂停；⑦ 同号并发双发；⑧ `-h/--help` 与默认分支 `--ff-only <sha>`） | `in`（`specs/oss-evolution-plan/plan.md` `TC-SEC-01..03`、`plan-review.md` 批次 1a） | 全部越权、过期、撤销、并发重放与非合并命令输入 | `hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh`、`hooks/merge-guard-scan.sh`、`hooks/guard-merge-authorization.sh` | `bash hooks/test_merge_authorization_prompt.sh`（`pass=151`）、`bash hooks/test_guard_merge_authorization.sh`（`pass=568`） | satisfied |
| `corrected-recovered`（越界命令或 `-h/--help` 被拒后剩余编号未扣减，修正为合法命令后成功放行一次） | `in`（`specs/oss-evolution-plan/evidence/plan-review.md` 批次 1a 第 1 条、`TC-SEC-03`） | 全部扣减前拒绝路径（`DENY_TEXT_GOAL`、`DENY_TEXT_HELP`、`DENY_TEXT_MULTI`、`DENY_TEXT_AUTO`） | `hooks/guard-merge-authorization.sh`、`hooks/merge-guard-grant.sh` | `bash hooks/test_guard_merge_authorization.sh`（`TC-1A-EDGE-01`、`TC-SEC-03` 全绿） | satisfied |
| `ambiguous-or-superficially-successful`（核销与写回交错窗口内到达撤销/未知消息，或写回临时文件/`touch -r` 失败，或会话锁被占用超时） | `in`（`TC-SEC-02`、`merge-guard-grant.sh` 闭式写回契约） | 全部锁竞争、纪元推进交错与文件系统写回异常路径 | `hooks/merge-guard-grant.sh`、`hooks/merge-authorization-prompt.sh` | `bash hooks/test_guard_merge_authorization.sh`（`RACE_MV` 多编号交错撤销、锁占用与双握手并发异号核销全绿） | satisfied |

### 3. 功能完备性矩阵（Functional Completeness）

| ID | 需求 / 验收点（来源：`specs/oss-evolution-plan/plan.md` 与 `evidence/plan-review.md`） | 来源决定 | 实现面 | 验证层与命令 | 最新证据 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| F1 | `target-goal` 支持 1–10 个互异编号武装（中英文、单复数 `PRs?`/`MRs?`、常见分隔符、全角数字、`LC_ALL=C`），单编号保持 `788470c` 字节与 `jq` 次数一致 | `in`（`OE-1.3`） | `hooks/merge-authorization-prompt.sh` | `bash hooks/test_merge_authorization_prompt.sh`、`REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py` | `pass=151`；`532` 项差分一致，`merge-prompt-target-goal` 保持 `2` 个 `jq` | satisfied |
| F2 | `> 10` 个编号、重复编号、无前缀空格分隔、前导零、范围、混写 PR/MR、自由文本、`<task-notification>` 均不武装且清除/暂停前序授权；`批量合并 3` 遇含 `<summary>先别合并</summary>` 的通知立即清零 | `in`（`OE-1.3`、`TC-SEC-01`） | `hooks/merge-authorization-prompt.sh` | `bash hooks/test_merge_authorization_prompt.sh` | `pass=151` + 变异 `M6a`、`M6b` 变红 | satisfied |
| F3 | 授权 `123`、`124` 后：放行 `123` 再重放 `123` 被拒；对未授权 `125` 发合法命令被拒；剩余 `124` 不受影响并可合法放行一次，耗尽后哨兵删除 | `in`（`TC-SEC-01`） | `hooks/merge-guard-grant.sh` | `bash hooks/test_guard_merge_authorization.sh` | `pass=568` + 变异 `M1`、`M5a` 变红 | satisfied |
| F4 | 用尚未消耗的 `124` 测跨仓库、跨平台、不支持的合并命令（含删源分支与 REST API）越界：均被拒且 `124` 的合法命令随后仍放行一次 | `in`（`TC-SEC-01`、`plan-review.md` 批次 1a 第 1 条） | `hooks/merge-guard-grant.sh` | `bash hooks/test_guard_merge_authorization.sh` | `pass=568` + 变异 `M5b` 变红 | satisfied |
| F5 | 多编号部分消耗后保留初始 `arm_mtime`（不随消耗刷新）；到达原 60 分钟到期时间后剩余编号失效；中性提示保活且不刷新到期时间 | `in`（`TC-SEC-02`） | `hooks/merge-guard-grant.sh`、`hooks/merge-authorization-prompt.sh` | `bash hooks/test_guard_merge_authorization.sh`、`bash hooks/test_merge_authorization_prompt.sh` | `pass=568`、`pass=151` + 变异 `M2` 变红 | satisfied |
| F6 | 多编号授权在一次核销进行中（`mv` 之后、写回完成前）到达撤销或未知范围消息：进行中的命令被拒且剩余编号全部作废不可用 | `in`（`TC-SEC-02`） | `hooks/merge-guard-grant.sh`、`hooks/merge-authorization-prompt.sh` | `bash hooks/test_guard_merge_authorization.sh` | `pass=568` + 变异 `M3` 变红 | satisfied |
| F7 | 并发核销：两个并发请求同一编号只放行一次；两个并发请求不同编号（`124`、`125`）两次移除都保留，不写回已放行编号、不因锁窗口误拒 | `in`（`TC-SEC-02`、`plan-review.md` 批次 1a 第 2 条） | `hooks/merge-guard-grant.sh` | `bash hooks/test_guard_merge_authorization.sh` | `pass=568` + 变异 `M4a`、`M4b` 变红 | satisfied |
| F8 | 默认分支 `--ff-only <未审提交>` 被拒；带 `-h/--help` 的合并命令在扣减前被拒且多编号授权完整保留 | `in`（`TC-SEC-03`） | `hooks/merge-guard-scan.sh`、`hooks/guard-merge-authorization.sh` | `bash hooks/test_guard_merge_authorization.sh` | `pass=568`（`TC-SEC-03` 绿） | satisfied |
| F9 | 文档与契约同步：`hook-authorization.md` 与 `hooks/AGENTS.md` 反映 1–10 多编号 `target-goal` 规则（未改动 `upstream_owner_skills` 包，`source-register.md` 按 `impact-chain-gate.rb` 保持不变） | `in`（仓库契约） | `skills/worktree-isolation/references/hook-authorization.md`、`hooks/AGENTS.md` | `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | `register_firing_path_resolution_ok`、`eval_routing_ok` | satisfied |

### 4. 结构最小性概念增量表（Structural Minimality）

| 新增或扩展概念 | 对应的当前验收点或硬约束 | 已评估的更简备选 | 决定 |
| --- | --- | --- | --- |
| `target-goal` JSON 的可选 `.ids` 字符串数组（与单编号 `.id` 互斥，长度 `1..10`，元素唯一） | F1、F3 + `hooks/test_hook_remaining_field_reads.py:544` 对 `788470c` 单编号哨兵字节一致性硬约束 | 全部改用 `.ids`（会打破 `788470c` 单编号差分门禁） | `keep` |
| `merge-guard-grant.sh` 锁前 `[ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock` | F7（任意并发请求在 1 秒锁预算内不会因写回窗口内 `$sentinel` 暂缺而误拒，且从未建立授权目录时仍不创建锁） | 锁前探测 `[ -f "$sentinel" ]`（写回窗口内会误拒并发合法请求） | `keep` |

## 六、目标输出与外部技能包泛化映射（Target-Output Map）

| 归属方 / 技能包 | 方向与可编辑性 | 状态 | 变更文件或无需变更依据 |
| --- | --- | --- | --- |
| `hooks/*`（本仓插件运行时钩子面） | 本仓可编辑目标 | `updated` | `hooks/merge-authorization-prompt.sh`、`hooks/merge-guard-grant.sh`、`hooks/guard-merge-authorization.sh`、`hooks/AGENTS.md`、`hooks/test_merge_authorization_prompt.sh`、`hooks/test_guard_merge_authorization.sh` |
| `skill-extraction-workflow` | 上游可编辑目标 | `unchanged` | 未修改 `skills/skill-extraction-workflow/` 内文件；按 `impact-chain-gate.rb`（`impact_chain_row_vouches_for_unchanged_owner`），未改动上游 owner 包时不追加 `source-register.md` 登记行，轮次记录落于 `specs/oe-1a-multi-target-merge-grants/` |
| `worktree-isolation` | 下游可编辑目标 | `updated` | `skills/worktree-isolation/references/hook-authorization.md` 更新 1–10 编号语法与逐个核销说明；`SKILL.md` 入口保持不变 |
| `product-rd-workflow` | 上游可编辑目标 | `unchanged` | 合并授权协议已委托 `worktree-isolation` 持有，入口与引用无单编号硬编码 |
| `feature-risk-router` | 上游可编辑目标 | `unchanged` | 风险分类规则不变，本轮消费其 `shared-gate` / `permission-access` / `write-finality` / `security-review` 门禁 |
| `testing-strategy` | 同级可编辑目标 | `unchanged` | 测试分层与变异走查方法不变，本轮应用其闭式契约与变异走查规则 |
| `code-review` | 同级可编辑目标 | `unchanged` | 评审执行器与身份表不变，本轮消费其跨家族评审能力 |
| `terminal-cli-dev` | 同级可编辑目标 | `unchanged` | 通用终端与原子写文件规则不变，本轮应用其同目录临时文件原子替换规则 |
| `agent-context/session-start.md`、`agent-context/session-policy.md` | 常驻层可编辑目标 | `unchanged` | 常驻层已写明 `显式“批量合并 N”仍受计划、额度和 TTL 限制` 与目标授权原则，无需扩增常驻字节 |
| `packages/opencode-plugin`、`packages/ccl-skills-npm`、`hooks/agy-bridge.py` | 四宿主分发层可编辑目标 | `unchanged` | 四宿主均直接调用 `merge-authorization-prompt.sh` 与 `guard-merge-authorization.sh`，无新增脚本文件名，打包清单无需改动（运行 `npm test` 与 `test:pack` 验证） |
| 外部已安装技能包（`superpowers:*`、`gstack-*` 等） | 只读外部参考技能 | `not-applicable` | 外部包不持有 `ccl-skills` 合并授权钩子运行时；`gstack-cso` 仅作只读安全初筛参考视角，不替代本仓门禁 |

## 七、测试分层决策与先红后绿用例登记表

### 1. 测试分层决策表（Test-Layer Decision Table）

| 测试层 | 决策 | 命令与依据 |
| --- | --- | --- |
| `unit` | `add` | `bash hooks/test_merge_authorization_prompt.sh`：验证 1–10 编号提示词语法、去重拒绝、超上限 11 编号拒绝、分隔符与 `PRs`/`MRs`、`<task-notification>` 清零计数授权、中性保活与撤销/暂停（关联 F1、F2、F5） |
| `integration/contract` | `run + add` | `bash hooks/test_guard_merge_authorization.sh`（端到端串接 `merge-authorization-prompt.sh` → `guard-merge-authorization.sh` 覆盖 `TC-SEC-01..03`、`TC-1A-EDGE-01..02`）；`python3 hooks/test_hook_field_reads.py`；`REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py`；`python3 hooks/test_agy_bridge.py`（关联 F1–F8） |
| `E2E/host smoke` | `run` | `CCL_BROAD_TEST_REASON=repo-required make test`、`bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`、`npm --prefix packages/ccl-skills-npm test`、`npm --prefix packages/ccl-skills-npm run test:pack`（证明打包与 OpenCode v2 插件端到端钩子调用正常） |
| `manual/exploratory` | `not applicable` | `visible surface: no`；确定性 JSON stdin/stdout 钩子契约由自动化进程级套件与一次性副本变异走查完整覆盖 |

### 2. 先红后绿测试用例登记表（RED-First Test Register）

| 用例 ID | 场景与单字段变异对照 | 测试层与命令 | 实现前期望（RED / 保持） | 实现后期望（GREEN） |
| --- | --- | --- | --- | --- |
| `TC-PROMPT-MULTI` | 武装 2、3、10 个互异编号（带前缀空白 `#123 #124`、`,`、`，`、`、`、`和`、`and`、`PRs`/`MRs`、全角数字、`LC_ALL=C` 环境）；拒绝 11 个编号、重复编号（`#123 #123`，且验证其会清除既有 `armed batch 3` 并暂停既有 `target-goal`）、无前缀空白分隔（`#12 3`、`12 3`）、前导零（`#123 #0124`）、范围（`#123-#124`）、混写 `PR`/`MR`、尾随自由文本 | `unit`：`bash hooks/test_merge_authorization_prompt.sh` | `FAIL`（2–10 编号全部未武装） | 2–10 互异编号武装 `.ids`，单编号武装 `.id`，非法形态不武装且正确清除/暂停前序授权 |
| `TC-SEC-01` | ① `批量合并 3` 后收到 `<task-notification>\n<summary>先别合并</summary>\n</task-notification>` → 立即清零；② 授权 `123`、`124` 后放行 `123` → 重放 `123` 被拒；③ 对未授权 `125` 发合法命令被拒；④ 剩余 `124` 仍有效，放行一次后哨兵删除 | `unit` + `integration`：`bash hooks/test_merge_authorization_prompt.sh`、`bash hooks/test_guard_merge_authorization.sh` | `FAIL`（多编号 `123, 124` 无法武装与逐项放行；① 既有保持绿） | 计数授权清零；重放 `123` 与未授权 `125` 被拒且 `124` 保留；`124` 放行一次后哨兵删除 |
| `TC-1A-EDGE-01` | 授权 `123`、`124` 并消费 `123` 后，用尚未消耗的 `124` 依次发：① 换仓库（`--repo .../other`）；② 换平台（`glab mr merge 124 ...`）；③ 不支持的合并命令（`gh api --method PUT .../pulls/124/merge`、`curl -X PUT https://.../pulls/124/merge`、`gh pr merge 124 ... --delete-branch`、串联 `; echo ok`）→ 四类未核验形态均被拒且哨兵仍保留 `124`，随后合法 `124` 命令成功放行一次 | `integration`：`bash hooks/test_guard_merge_authorization.sh` | `FAIL`（多编号未支持） | 越界全拒且不扣减 `124`，随后合法 `124` 放行一次并删除哨兵 |
| `TC-SEC-02` | 多编号授权部分消耗（如消费 `123`，剩 `124`、`125`）后：① 验证 `mtime` 未刷新，回拨至 `>= 60` 分钟后 `124` 被拒；② 在 `124` 核销 `mv` 窗口内交错注入 `停止` 或未知消息 → 进行中的 `124` 被拒且剩余 `125` 一并作废；③ 两个并发请求同一编号 `124` → 仅放行 1 次，`125` 仍保留 | `integration`：`bash hooks/test_guard_merge_authorization.sh` | `FAIL`（多编号部分消耗、到期保持、交错撤销与同号并发均未覆盖） | 原到期时间生效；交错撤销拒绝当前命令并销毁剩余编号；同号并发只放行一次且不影响另一编号 |
| `TC-1A-EDGE-02` | 授权 `123`、`124`、`125` 后，通过 `$tmp/conc-bin/touch` 包装器在进程 1（核销 `124`）进入 `touch -r` 写回临界区时发出就绪信号并短暂阻塞（`<= 250 ms`，远小于 `acquire_lock` 1 秒上限），待进程 2（核销 `125`）启动进入锁等待后放行 → 两个请求均放行，两次移除均保留（仅剩 `123`，`124` 与 `125` 重放均被拒，`123` 仍可放行一次） | `integration`：`bash hooks/test_guard_merge_authorization.sh` | `FAIL`（多编号未支持；且旧锁前 `[ -f "$sentinel" ]` 在写回窗口会误拒进程 2） | `124` 与 `125` 均放行且均不写回，剩余 `123` 精确放行一次后哨兵删除 |
| `TC-SEC-03` | 多编号授权 `123`、`124` 激活期间：① 默认分支执行 `git merge --ff-only <40位SHA>` 被拒且授权保留；② `gh pr merge 123 ... --help` / `-h` 被拒且 `123`、`124` 授权均保留 | `integration`：`bash hooks/test_guard_merge_authorization.sh` | `FAIL`（多编号授权保留断言未通过；单编号对照已绿） | 两者均被拒，且 `123`、`124` 随后仍各可合法放行一次 |

### 3. 计划执行的变异走查（Killing-Mutation Walk，仅在仓外临时副本运行）

- `M1`：移除 `.ids` 唯一性检查与移除操作（模拟不移除已放行编号）→ `TC-SEC-01` 重放 `123` 变红。
- `M2`：移除写回时的 `touch -r "$sentinel.used.$$" "$rearm"`（模拟部分消费刷新到期时间）→ `TC-SEC-02` `mtime` 不刷新断言变红。
- `M3`：移除写回后的 `epoch_is_current` 检查（模拟忽略消费途中的撤销消息）→ `TC-SEC-02` 交错撤销用例变红。
- `M4`：把 `grant_line` 读取移到 `acquire_lock` 之前并用该快照写回剩余编号（模拟锁外读、锁内写的读改写交错，或恢复旧 `[ -f "$sentinel" ]` 锁前判空）→ `TC-1A-EDGE-02` 确定性并发异号核销变红。
- `M5`：在 `verify_goal_command` 中跳过 `$expected_repo` 或 `$expected_ids` 比对 → `TC-SEC-01` 未授权 `125` 与 `TC-1A-EDGE-01` 跨仓越界变红。
- `M6`：放宽提示词上限 `{0,9}` 为 `{0,15}` 或在重复编号分支提前 `exit 0` → `TC-PROMPT-MULTI` 11 编号拒绝与重复编号清除前序授权断言变红。

## 八、方案评审与处置（实现前独立评审）

实现前经 `extraction_review_gate.sh --mode review --implementer-family gemini` 调用跨家族评审器（Claude）对本方案与现状代码对照审查，共 6 条发现（0 P0/P1、2 P2、4 P3），全部采纳并修订如上：

| 严重度 | 发现摘要 | 处置 |
| --- | --- | --- |
| P2 | 重复编号被 `jq` 拒掉时若仍 `write_grant ""` 或提前 `exit 0`，会写出空哨兵或跳过对前序 `batch` / `target-goal` 授权的清除与暂停 | 修订第四节 1.1 与 `TC-PROMPT-MULTI`：仅 `$line` 非空时 `write_grant` 并 `exit 0`，为空时落入第 189–201 行清除/暂停分支，并补前序授权清除与暂停单测 |
| P2 | 纯空白分隔且 `#`/`!` 可选会让 `#12 3` 笔误武装 `["12","3"]`，误授未点名的 `#3` | 修订第四节 1.1 正则：纯空白分隔的第 2–10 个编号强制带 `[!#]` 前缀；无前缀裸数字须由显式分隔符（`,`/`，`/`、`/`和`/`and`）连接；补 `#12 3` 拒绝单测 |
| P3 | `[,，、]` 与 `[。.!！]` 在 `LC_ALL=C` 下按单字节集解析，多字节中文标点会失效或误配 | 改为 ERE 分支 `(,\|，\|、)` 与 `(。\|\.\|!\|！)*$`，已在 `LC_ALL=C` 实测验证，并入 `TC-PROMPT-MULTI` |
| P3 | 三段锁前文件探测在 3+ 并发消费者下仍存在极窄窗口，且超过 1 秒锁等待预算时会闭式拒绝 | 锁前探测简化为 `[ -n "$sentinel" ] && [ -d "$_adir" ] && acquire_lock`，完全消除文件移走窗口的锁外竞态，并如实注明 1 秒锁预算边界 |
| P3 | `TC-1A-EDGE-02` 未指明在 1 秒锁预算内稳定触发重叠的注入点 | 指明 `$tmp/conc-bin/touch` 同步握手（阻塞 `<= 250 ms`），使锁外读或锁前 `[ -f "$sentinel" ]` 均确定性变红 |
| P3 | D-06 未写明 `curl` 需带 `-X PUT` 才会命中合并扫描器进入 `DENY_TEXT_GOAL` | D-06 与 `TC-1A-EDGE-01` 明确写为 `curl -X PUT https://.../pulls/124/merge` 与 `gh api --method PUT .../pulls/124/merge` |
