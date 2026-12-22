# 架构总览（速查）

> 这是维护者入口：一屏看清当前目录、路由、分发与治理边界，以及与外部技能包的关系和跨项目安装方式。

本仓是 Agent Skills 的**唯一入口层**：交付入口与生命周期 gate 永远在本仓 owner 技能。外部技能包按「条件性外部依赖」处理，不构成分层：

| 外部包 | 当前关系 |
|---|---|
| superpowers | 仅少数能力被条件 route(worktree / 写计划 / writing-skills):装了就 route,没装按本仓技能内联原则执行,不留悬空引用 |
| gstack | 对标参考源:benchmark 找 gap 时比对,不是运行时依赖 |

## 目录结构

| 路径 | 作用 |
|---|---|
| `skills/<name>/SKILL.md` | 技能入口:触发、路由、核心流程、硬规则。**首读区**,要短要可扫描 |
| `skills/<name>/references/*.md` | 深度:清单、模板、场景矩阵、案例。SKILL.md 用指针引到这里 |
| `skills/<name>/agents/openai.yaml` | Codex 端接口 overlay(display_name / short_description / default_prompt) |
| `skills/skill-extraction-workflow/` | 元技能:如何提炼/更新/评审技能(贡献规则的权威来源) |
| `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` | 仓库验证门禁(frontmatter / overlay / 泄漏 / 路由 / 引用),内含 F4 Tier-1 路由分析器 |
| `skills/skill-extraction-workflow/scripts/eval-routing*.rb` · `eval-golden-trace.rb` | F4 路由有效性 harness(静态分析器 / 廉价 grader / 真 agent 回放),见治理段 |
| `hooks/` | Claude Code 与 Codex 直接消费 plugin hooks，OpenCode 通过原生事件 adapter 调用脚本，Antigravity 经根 `hooks.json` 调用 `agy-bridge.py` 再分派到同一批脚本。`hooks.json` 定义事件绑定；`host-input.py` 归一化宿主输入，`session-context.sh` 提供恢复索引，测试覆盖允许、拒绝与降级路径 |
| `agent-context/session-start.md` | 注入每个会话的路由指引(被 SessionStart hook 加载) |
| `agent-context/session-policy.md` | 启动入口按动作引用的完整规则；安装包保留可解析路径 |
| `agent-context/subagent-start.md` | 子 agent 派活时的 owner 路由约定(被 SubagentStart hook 加载) |
| `AGENTS.md` · `opencode.json` | OpenCode / 通用 agent 开工契约、项目级技能扫描配置和高频场景 command |
| `scripts/install.sh` · `Makefile` | 安装/更新/清缓存/跑门禁与 eval(`make help` 列全部目标) |
| `scripts/control-plane/` · `scripts/owner-dispatch/` · `scripts/verify-sandbox/` | 给产品仓装的 gate backstop、owner 派发闸、沙箱校验(`make install-gates` 一键装) |
| `eval/` | F4 用的任务库和夹具:路由任务、golden trace、技能有效性、行为夹具 |
| `packages/` | 对外分发物：统一 npm 包 `ccl-skills-npm`（四端 CLI、离线资产与发布校验）加 OpenCode 插件源码 `opencode-plugin` |
| `.github/workflows/ci.yml` · `.githooks/` | GitHub Actions 门禁接线和本地 git hook |
| `docs/` | 给人读的手册和本仓 review;agent 执行用的门禁/模板仍在各技能 `references/` |
| `.claude-plugin/{marketplace,plugin}.json` · `.codex-plugin/plugin.json` · `.antigravity-plugin/plugin.json` | 三套原生 plugin manifest（OpenCode 经 `opencode.json` 与 `packages/opencode-plugin` 接入）；Antigravity 另读根目录 `hooks.json` |
| `hooks/agy-bridge.py` | Antigravity 钩子协议桥：把 camelCase protojson 载荷译成 Claude 形状交给 `hooks/` 脚本，再把 `hookSpecificOutput`/`decision:block` 译回 Antigravity 的 `decision`、`injectSteps` 与 `{}`；从 Antigravity transcript 生成结构化影子 transcript（不复制用户原文与工具输出，按会话加锁并复用固定 inode、每个事件结束截断清空），技能加载证据要求 `read_file` 覆盖整份与内置副本逐字节相同的 `SKILL.md` |
| `.agents/plugins/marketplace.json` | Codex 端 marketplace 清单；Codex 与 Claude 清单都使用本仓 GitHub HTTPS 源 |
| `opencode.json` | OpenCode 仓库本地配置:加载 `agent-context/session-start.md` 和 `skills/`,便于在源仓内直接使用/验证技能；若同时装了全局 `~/.agents/skills`,以当前 OpenCode 实际加载结果为准 |
| `packages/opencode-plugin/ccl-skills.ts` | OpenCode 原生 plugin：注入 bootstrap，把 prompt、tool、subagent 和 session-idle 事件适配到 bundled hooks，并对 `edit`、`write`、`apply_patch` 执行主检出隔离 |
| `packages/opencode-plugin/commands/` | OpenCode command 模板源:安装到 `~/.config/opencode/commands/` 或项目 `.opencode/commands/` 后提供 `/ccl-*` 入口 |

## 路由模型

- **描述驱动**:每个技能的 `description` 是路由面,AI 客户端据此自动加载。写法纪律见 `skills/skill-extraction-workflow/references/description-authoring.md`。
- **入口路由器**:跨阶段交付先走 `product-rd-workflow`,它再分派设计/架构/dev/测试/发布。
- **会话注入**:`agent-context/session-start.md` 经 SessionStart hook 注入 Claude Code 与 Codex；OpenCode 在源仓内通过 `opencode.json` 加载，在安装场景由原生 plugin 的 system transform 调用 bundled `session-start.sh`。
- **任务入口**:`task-entry.sh` 从同一启动文件提取有界路由段，在 Claude Code/Codex 的 `UserPromptSubmit` 和 OpenCode 的 system transform 中提示先加载 owner，再探索或分析任务；实现和修复遇到未测、失败或结论不明时继续查证、修复、复测，报告本身不算完成。它不读取用户 prompt、不按关键词选 owner、不产生权限决定；当前上下文已加载的技能可复用。注入成功只证明提示送达，不证明模型遵循。
- **Antigravity 原生路径**:`.antigravity-plugin/plugin.json` 让 `agy plugin install` 原生加载，不走有损的 Claude 扩展转换。`SessionStart` 注入启动路由；每个用户回合首次 `PreInvocation` 注入任务入口并记录用户原话；`PreToolUse` 覆盖编辑类工具、`run_command` 和 `invoke_subagent`（子 agent 上下文经 `overwrite.Prompt` 前置）；`PostToolUse` 记录弹窗回答，它产生的提醒与其他非阻断提醒在下一次 `PreInvocation` 送达；`Stop` 在 `continuationActive` 或非 `NO_TOOL_CALL` 时放行。编辑、委派与 owner 派发守卫跑不起来时拒绝（与 OpenCode adapter 一致）；合并守卫跑不起来时拒绝全部命令，比 OpenCode 只拒落地类命令更严，因为命令文本无法可靠判定是否落地。没有压缩与子 agent 结束事件，相应 backstop 在该宿主不运行。
- **OpenCode 原生路径**:`scripts/install-opencode.sh` 默认同步 skills、commands、plugin、bootstrap 和 `ccl-skills/runtime`，并兼容刷新 `~/.agents/skills`；`--project` 把同一闭包同步到当前仓 `.opencode/`。
- **运行时检查**:编辑隔离与授权检查保持各自策略。首次明确的源码编辑（所改文件对应的语言技能都已加载时除外）、当前上下文未核实 owner 加载的委派，各退回 Agent 一次，让它按已有路由补读技能后重试；不请求用户批准读技能。重试和并行的其它调用仍可能执行，因此这个检查点不保证 owner 选择正确，也不替代项目自选的 owner-dispatch 检查。
- **压缩恢复**:`PreCompact` 记录旧边界，`PostCompact` 按 actor 作废旧状态；确认新原生边界后才接受重新加载的证据，避免延迟日志把旧读取算成新读取。恢复提示在下一次源码编辑或委派前送达。只读技能名称、失败或截断的结果不算完整加载；分段读取须覆盖完整正文。标记只限制提醒次数，不表示已加载或已授权。
- **交接与继续执行提醒**:Claude Code、Codex 与 Antigravity 的 Stop hook 在最终回复声明非状态类 `proposed-next:` 时退回一次，要求执行已授权且可运行的动作，或遵守当前范围并说明真实阻塞；已有改动或研发交付证据时，最后几行宣布自己的下一步（“接下来我会…”“先推进…”“Next, I'll…”）或把一步挂在无人要求的决定上（“还需要确定费用上限”）也退回一次，要求现在执行可运行的步骤；以“如需/if you want”开头的条件性提议不触发。缺少标记且已有研发交付证据时保留格式提醒。状态类标记、引用示例、纯机器产物和宿主重试标记不会触发新的继续执行提醒。它不生成目标或授权，也不保证模型继续。OpenCode idle 事件未提供当前最终回复，因此该 Stop 行为保持未验证。

技能协同要同时看三种结构，不能把它们压成一张平铺清单或一条固定链：

| 结构 | 回答的问题 | 运行方式 |
|---|---|---|
| owner 路由矩阵 | 这个交付物由谁负责？ | 窄请求直达唯一窄 owner；边界争议由相邻技能的 `Use when` / `Skip` 互指消解 |
| 生命周期链 | 跨阶段任务何时交给谁？ | `product-rd-workflow` 依次分派需求、架构、实现、测试、评审和发布 owner |
| 横切约束 | 每个阶段都必须满足什么？ | 风险、worktree、权限、评审、可观测与验证门禁横切各阶段，不成为新的交付物 owner |

owner 之间的关系边按作用分四组：路由与边界（入口分派、Skip 互指）、执行与交接（主+子步骤、回调产底稿）、复用与同步（canonical 指针、sibling 泛化）、变更与依赖（impact-chain、条件性外部依赖）。这些是协作机制，不是另一套“八大理论”。

| 事件 | hook 干什么 |
|---|---|
| `SessionStart` · `SubagentStart` | 注入 `agent-context/` 下同名文件的路由纪律 + 当前 repo/branch/head/dirty/近期提交等会话上下文 |
| `PreToolUse` | 编辑隔离、项目 owner-dispatch、合并授权、拦截不带筛选的本地测试，以及源码编辑与委派的有限技能加载检查点 |
| `PreCompact` · `PostCompact` | 前者记录旧边界，后者作废当前 actor 的旧技能状态；恢复提示由后续 `PreToolUse` 送达 |
| `UserPromptSubmit` | 任务处理前注入 owner 加载与路由提示；另把用户原话记入会话时间线，供合并授权闸核对登记 |
| `Stop` · `SubagentStop` | 收尾核 owner 是否真被调用、技能改动是否挂过提炼 |
| `PostToolUse` | 合并命令跑完注入 worktree 清理清单(非阻断提醒)；弹窗回答记入会话时间线 |

## 分发与更新

[发布手册](npm-release.md)定义各渠道的版本和恢复顺序。`packages/ccl-skills-npm/package.json` 给出正式版本，锁文件同步。`ccl-skills-vX.Y.Z` 绑定源提交，发布工作流由同一份已验证资产生成 npm 包、OpenCode 和 Antigravity 压缩包。GitHub Release 附带摘要清单。只有 npm、页面和附件核验一致，才推进已启用的正式分支。

Claude Code、Codex 和 OpenCode 共用 `stable` 上的同一份源码。OpenCode 通过根目录的私有 `package.json` 加载 `packages/opencode-plugin/git.ts`，从同一提交读取技能、命令和 hooks。npm 安装由 CLI 管理本地快照。dsh 只在用户选择后安装技能。各渠道的升级命令和迁移边界见 [安装与更新](../README.md#install-and-update)。

## 治理

共享技能需要比通用工具层更严格的 provenance 与泄漏治理。GitHub Actions 会在 push 和 pull request 上执行仓库门禁，但 workflow 文件本身不会建立分支保护或强制 review；这些属于仓库管理设置，声称已启用前必须单独核验。

- **一条命令复现 CI 判定**:

  ```bash
  CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .
  ```

  看末行:`ccl_skill_check_clean_ok` 才是干净落地;`ccl_skill_check_interim_ok` 表示私有泄漏审计没跑过——可 push、可开 MR,但不可标 clean。
- **阻断项**:R0 泄漏、结构与元数据、路由存在性与跨包引用、入口体积增量(单入口 50KB / `agent-context/session-start.md` 净增长)、语义同步、影响链登记。以门禁输出和对应 validator/reference 为准。
- **建议层(不挡合并)**:`make eval-routing-bank`(廉价模型路由回归)、`make eval-golden-trace`(真 agent hub 回放)、`make eval-health`(描述性信号仪表盘);判定边界见 [F4 技能有效性 Harness](f4-skill-effectiveness-harness.md)。
- **不在这条命令里的门**:dual-track 评审(独立 review + adversarial challenge,评审员由 `code-review` 挑)、契约同步(`check-agent-contract-coverage.sh`)。

贡献流程见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
