# Hook 合并授权

以下执行额度规则受 [合并执行协议](../SKILL.md) 的目标授权、验证和安全边界约束。`hooks/merge-authorization-prompt.sh` 从用户指令生成额度，`hooks/guard-merge-authorization.sh` 在平台合并命令放行时消费额度。

## 指令与有效期

支持原有单独“合并/merge”和“批量合并 N”，另支持完整单行“完成并合并 PR #123 / MR !123”（英文 `finish and merge PR #123`），一次可列出 1–10 个不重复编号（如“完成并合并 PR #123 #124”、“完成并合并 PR 123, 124”、“完成并合并 PR 123，124”或“完成并合并 PR 123、124”；仅用空格或紧贴半角逗号 `,` 无空格分隔时，第 2 个编号起须带 `#` 或 `!`，避免千分位 `#1,234` 误拆）。原有单次/计数额度仍被任何新消息清除。宿主的后台任务完成通知也经由提交提示的通道送达，且没有能区分来源的字段，所以同样清除额度（但从不生成额度）。获授权后连续合并时，等 CI 用前台等待（如 `gh pr checks <编号> --watch`），别用后台任务或监视器，免得完成通知在两次合并之间清掉剩余额度。

新形式只绑定当前 `origin` 仓库和列出的编号，在原始 60 分钟内每个编号各消费一次（消费一个只移除该编号，不刷新到期时间，全部用完后清除）；单独“继续/继续吧/进度/状态/continue/status/progress”保留剩余额度和原到期时间，“停止/停一下/不要合并/撤销合并授权/stop/pause/cancel merge”撤销剩余额度，其他消息暂停机械额度，之后“继续”不能恢复。

## 执行命令

带 `-h/--help` 的 `glab mr merge` / `gh pr merge` 只打印帮助，闸会拒绝且不消费额度；查看帮助用 `glab help mr merge` 或 `gh help pr merge`。

新形式的执行命令必须是单条直接 `gh pr merge` 或 `glab mr merge`，显式编号；gh 使用 `--repo host/owner/repo` 并指定策略，glab 使用 `--repo https://host/namespace/repo` 并指定 `--auto-merge=false --yes`，可附完整 head SHA，其他参数和 API 形式保持未核验。
