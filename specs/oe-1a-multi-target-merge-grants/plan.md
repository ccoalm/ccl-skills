# Batch 1a (`OE-1.3`): 多编号 `target-goal` 合并授权

状态：已实现并完成验证。基线：`main` `82855f45`（承接 `specs/oss-evolution-plan/plan.md` 批次 1a）。产物分类：`gate implementation`。风险标签：`shared-gate`、`permission-access`、`write-finality`、`security-review`。

## 问题

`ccl-skills` 的合并授权钩子（`hooks/merge-authorization-prompt.sh` 与 `hooks/guard-merge-authorization.sh`）默认拦截平台合并命令（`gh pr merge` / `glab mr merge`）和直推默认分支，只在用户明确发出合并指令时放行。此前提供三类授权：

1. **单次授权**（`合并` / `merge !123`）：放行一次，任何后续用户消息（含 `status` / `continue` 及后台任务通知）都会清除额度。
2. **计数批量授权**（`批量合并 N` / `batch merge N`）：不绑定仓库和 PR/MR 编号，同样会被任何后续用户消息清除。
3. **目标绑定授权 `target-goal`**（`完成并合并 PR #123` / `finish and merge PR #123`）：绑定当前 `origin` 仓库、对应平台 CLI（`gh` 或 `glab`）与闭合的立即合并参数，在 60 分钟内不受 `continue` / `status` 等中性追问影响，遇未知消息暂停、遇 `stop` / `停止` 撤销——但**一次只能绑定 1 个编号**。

当维护者在同一仓库一次审完并批准多个指定 PR/MR（例如依赖栈或拆分批次中的 2–10 个 PR）时，要么每合完一个都得人工再发一次授权，要么退回不绑定仓库与编号的 `批量合并 N`。

## 改动

将 `target-goal` 从单编号扩展到 **1–10 个互异编号**，同时支持日常短指令并取消 `PR`/`MR` 名词对 `gh`/`glab` 的死绑（原有单独 `合并` / `merge`、`merge !123` 单次授权与 `批量合并 N` 计数授权保持不变）：

- **`hooks/merge-authorization-prompt.sh`**：
  - 支持两类生成 `target-goal` 的单行指令（`PR`/`PRs`/`MR`/`MRs` 均为可选，不要求用户按 GitHub/GitLab 区分）：
    1. 短指令（2–10 个互异编号）：`合并 101 102`、`合并 #101 #102`、`合并 101、102`、`merge 101, 102`、`merge !101 !102`、`land 101 102`（1 个编号的短指令如 `合并 546` / `merge !546` 仍保持原有 `armed 546` 单次行为，不强制要求 `--repo`）；
    2. 完整指令（1–10 个互异编号）：`完成并合并 123`、`完成并合并 PR #123 #124`、`finish and merge 123, 124`。
  - 支持空白、`,`、`，`、`、`、`和`、`and` 分隔及全角数字归一化，在 `LC_ALL=C` 与 UTF-8 下行为一致；纯空白分隔要求前缀一致（全带 `[!#]` 或全为裸数字，拒绝 `#12 3` / `12 #3` 混写笔误），紧跟半角逗号 `,` 无空格时要求带 `[!#]` 前缀（拒绝 `#1,234` / `12,345` 千分位拆号）。
  - 单编号继续输出与原实现逐字节一致的 `{kind:"target-goal",state:"active",id,repo,family}`（保持 2 次 `jq` 调用）；2–10 个互异编号输出 `{kind:"target-goal",state:"active",ids:[...],repo,family}`。
  - 超过 10 个编号或含重复编号时拒绝武装，并继续向下执行既有清除/暂停逻辑（清除既有计数/单次额度、暂停既有 `target-goal`）。
- **`hooks/merge-guard-grant.sh`**：
  - 锁获取条件由锁外 `[ -f "$sentinel" ]` 改为 `[ -d "$_adir" ]`，消除一个进程处于 `mv sentinel -> used` 与 `mv rearm -> sentinel` 写回窗口时另一并发请求锁外判空误拒的竞态（1 秒锁等待预算不变，超时闭式拒绝）。
  - 在会话互斥锁内拒绝符号链接哨兵，单次 `jq -rs` 严格校验 `.id` 与 `.ids` 互斥、长度 `1..10`、元素互异且匹配 `\A[1-9][0-9]{0,5}\z`、`.repo` 匹配 `\A...\z` 字面路径。
  - `verify_goal_command` 按命令本身是 `gh pr merge` 还是 `glab mr merge` 校验对应的闭合立即合并参数及显式 `--repo`（`gh` 为 `host/owner/repo`，`glab` 为 `https://host/namespace/repo`）与编号成员关系，不再因用户在 GitLab 仓未写 `MR`（或顺手写了 `PR`）而拒绝；换仓库/换托管域名、混用参数或调其他工具/API 仍在扣减前以 `DENY_TEXT_GOAL` 拒绝，剩余编号原样保留。
  - 放行时在会话锁内原子移除当前消费的编号，`touch -r` 继承初始武装时间（不随部分消费刷新 60 分钟上限），耗尽后删除哨兵；核销前后双重校验失效纪元（`epoch_is_current`），途中到达停止或未知消息时拒绝当前命令并销毁全部剩余编号；若部分写回失败，闭式清除剩余编号并在 `systemMessage` 显式提示。
- **文档同步**：更新 `skills/worktree-isolation/references/hook-authorization.md`、`hooks/guard-merge-authorization.sh` 头注释与 `hooks/AGENTS.md`。

## 不变的部分

- 任何新消息仍清除传统单次与 `批量合并 N` 计数额度；`<task-notification>` 仍按普通消息处理（`specs/157-merge-grant-consumption/plan.md`）。
- 不放宽 `--delete-branch` / `--remove-source-branch` 删源分支限制，合并命令失败不退还已消费编号，默认分支 `--ff-only` 仍只放行字面 `origin/<default>`，`-h/--help` 仍在扣减前拒绝（`specs/oss-evolution-plan/plan.md` 第五、八节）。
- 同 UID 下直接写临时哨兵文件或用 `git update-ref` 改写本地跟踪引用，仍属 `hooks/guard-merge-authorization.sh` 声明的蓄意绕过边界。

## 落选方案

- **单编号也统一存为 `ids: ["42"]`**：破坏 `hooks/test_hook_remaining_field_reads.py` 对基线单编号哨兵字节一致性的差分校验，且不兼容升级瞬间已存在的单编号哨兵。
- **锁外读取编号列表、仅写回时加锁**：并发核销不同编号（如 `124` 与 `125`）时后写回者会把已放行的编号重新写回（丢失更新）。
- **重复编号静默去重（如 `#123 #123`）**：重复输入常源于把 `#123 #124` 误输为 `#123 #123`，闭式拒绝更能暴露笔误。

## 验收用例

| 用例 | 输入与场景 | 期望结果 | 覆盖套件 |
| --- | --- | --- | --- |
| `TC-PROMPT-MULTI` | 2–10 个互异编号短写法（`合并 123 124`、`merge !123 !124`）与完整写法（`PR`/`MR` 可选、`LC_ALL=C`）；对照保留 `合并`/`merge`/`merge !546`/`批量合并 N`，拒绝 11 个编号、重复编号、`#12 3`/`12 #3`、`#1,234` 千分位、前导零、范围、自由文本 | 合法多编号生成 `.ids`；原有单次/批量保持原格式；非法输入不武装且清除/暂停前序授权 | `hooks/test_merge_authorization_prompt.sh` |
| `TC-SEC-01` | `批量合并 3` 后收到含 `<summary>先别合并</summary>` 的通知；授权 `123`、`124` 后放行 `123` 再重放 `123`，再请求未授权 `125`，最后合法请求 `124` | 计数授权清零；重放 `123` 与未授权 `125` 被拒且 `124` 保留；`124` 放行一次后哨兵删除 | `hooks/test_merge_authorization_prompt.sh`、`hooks/test_guard_merge_authorization.sh` |
| `TC-1A-EDGE-01` | 授权 `123`、`124` 并消费 `123` 后，用未消费的 `124` 测换仓库、换托管域名、跨 CLI 混用参数、`gh api`、`curl -X PUT`、`--delete-branch`、`;` 串联；另验证未写 `MR`（或写了 `PR`）在匹配 `origin` 时可正常跑 `glab mr merge` | 越界全部被拒且不消耗 `124`，随后合法 `124` 放行一次并删除哨兵；同 `origin` 下 `gh`/`glab` 闭合命令均支持 | `hooks/test_guard_merge_authorization.sh` |
| `TC-SEC-02` | 部分消耗后：校验 `mtime` 未刷新且超 60 分钟失效；在 `124` 核销 `mv` 窗口交错注入 `停止` 或未知消息；两个请求并发核销同一编号 `124` | 到期后剩余编号被拒；交错撤销拒绝当前命令并销毁剩余 `125`；同号并发只放行一次且保留 `125` | `hooks/test_guard_merge_authorization.sh` |
| `TC-1A-EDGE-02` | 授权 `123`、`124`、`125` 后，用 `touch`/`find` 双握手在 1 秒锁等待预算内（`<= 500 ms`）让请求 2 精确落入请求 1 的写回临界区，并发核销不同编号 `124` 与 `125` | 两者均放行且两次移除均保留（仅剩 `123`，`124`/`125` 重放均被拒） | `hooks/test_guard_merge_authorization.sh` |
| `TC-SEC-03` | 多编号授权激活期间：默认分支 `git merge --ff-only <40位SHA>`；合并命令带 `-h`/`--help` | 扣减前拒绝，原多编号授权完整保留 | `hooks/test_guard_merge_authorization.sh` |
