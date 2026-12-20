# 清理已合并分支时不再按分支名保留

Artifact classification: `gate implementation`（随插件分发的清理脚本与提醒钩子）。风险路由：`feature-risk-router` 的 `shared-gate`，推送前完成评审和挑战，合并由仓库所有者决定。

## 问题

合并后的清理规则里有一组按名字判断的例外：名字含 `release` 的分支，以及 `dev`、`develop`、`trunk` 等固定名字的分支，合并后一律不清理。仓库所有者不再需要这条规则。它让已经合并、不会再用的发布分支和它的 worktree 一直留着，每次都要人点名才能删；名字也判断不准，`rc/1.2` 照样会被清掉。

## 提炼章程

| Field | Answer |
| --- | --- |
| Purpose | 已合并且不再使用的分支按同一套规则清理，不因名字里有 `release` 或叫 `develop` 而留下积压。 |
| Scope | 在范围内：`worktree-isolation` 的清理脚本与规则、合并后提醒的两个钩子、`product-rd-workflow` 的清理要点、手册和对应测试。不在范围内：合并授权闸门、直推默认分支的防护（`hooks/merge-guard-scan.sh` 里的分支名用途不同，保持不变）、远端分支的删除授权。 |
| Depth | 脚本、钩子和规则文字一起改；有确定性测试。 |
| Result classification | failure/correction：仓库所有者明确要求去掉这条规则。 |
| Matching analysis | 规则用名字代替「合并后还要不要用」。名字既会误留（已完成的发布分支），也会漏留（其它叫法的发布分支），所以换成按用途判断，脚本只保留能确定的红线。 |
| Failure mode or success boundary | 改得不够：某个脚本或钩子仍按名字跳过，规则互相矛盾。改过头：默认分支、主检出、未合并或有改动的树失去保护，或者长期集成分支（如把 `dev` 合进 `main` 时的 `dev`）被当成临时分支删掉。 |
| Lifecycle impact | 实现（清理脚本、提醒钩子）、上线验收（建 MR 时是否设 remove-source-branch）、新人上手（手册）。产品意图、设计、调试：不适用。 |
| Evidence plan | 先看产物：两个清理脚本、两个钩子的当前代码和测试。再看所有写了这条规则的文档，用全仓搜索列全。外部资料：不适用，这是仓库自己的策略。 |
| Completion standard | 新测试在旧代码上失败、在新代码上通过；默认分支等保护的用例仍通过；全仓搜索不再有按名字保留的规则；`make test`、评审和挑战有结论。 |

## 目标与边界

- 按用途判断：源分支合并后不再使用就清理；还要继续往里合并的长期集成分支不设 remove-source-branch，也不删。分支名不作依据。
- 脚本和钩子只认确定的红线：默认分支（`main`、`master`、`origin/HEAD` 指向的分支）、主检出、游离 HEAD、加锁的树、未提交或未合并的内容、未处理的被忽略文件。
- 清理脚本只动本地 worktree 和本地分支，不删远端分支；这一点不变。

## Owner map

| Owner | 状态 | 内容 |
| --- | --- | --- |
| `worktree-isolation` | updated | `SKILL.md`、`references/merge-and-teardown.md`、两个清理脚本及测试 |
| `hooks/` | updated | `host-input.py` 合并后检查、`remind-post-merge-cleanup.sh` 文案、`AGENTS.md` |
| `product-rd-workflow` | updated | `references/worktree-mechanics.md` 清理要点 |
| `skill-extraction-workflow` | updated | 行为评测任务的预期和它的离线测试 |
| `multi-agent-delegation`、`release-coordination` | unchanged | 没有写按名字保留分支的规则 |
| 合并授权闸门 | routed | 单独的方案处理 |

## 安全与数据丢失

- 可控输入：分支名、合并命令、仓库配置。它们不再能让一棵树被保留，也不能让默认分支或未合并内容被删。
- 负向用例：`origin/HEAD` 指向的非常规默认分支仍被拒绝；未合并的发布分支仍被保留；加锁的树仍不提醒。
- 可恢复性：已合并分支的提交在目标分支里，误删本地分支可用 `git branch <name> <sha>` 恢复，脚本日志和平台 MR 都留有 SHA。

## 验收表

| ID | 场景 | 预期 | 测试 |
| --- | --- | --- | --- |
| S1 | 自清理：已合并的 `Hotfix-Release`、`develop` | 安排清理，树和分支都删除 | `test_worktree_self_cleanup.sh` |
| S2 | 自清理：`origin/HEAD` 指向的分支 | 拒绝 | 同上 |
| S2a | 两个远端中一个缺少默认分支的跟踪引用 | 直接读各远端 HEAD，仍保护它指向的本地分支 | 同上 |
| S3 | 批量清理：已合并的 `release/v2` | 删除 | `test_worktree_sweep.sh` p6c |
| S4 | 批量清理：未合并的 `release/v3` | 保留，原因是未合并 | 同上 |
| S5 | 自清理：远端默认分支查不到，或本地有名为 `origin/lts` 的分支干扰 | 查不到就拒绝；有干扰时仍认得默认分支 | `test_worktree_self_cleanup.sh` |
| S6 | 两个清理脚本：加锁的树、改动被 `assume-unchanged`/`skip-worktree` 隐藏的树 | 拒绝或保留，并写明原因 | 两个脚本的测试 |
| S7 | 批量清理：树已删、`git branch -d` 拒绝删分支 | 输出注明分支还在 | `test_worktree_sweep.sh` p6d |
| H1 | 合并后收尾提醒：`release/2026-12`、`develop`、`qa/integration` | 提醒清理 | `hooks/test_proposed_next.py` |
| H1a | 本地合入 `develop` 后，分别有无明确保留要求 | 要求保留时静默，否则提醒核实后续用途 | 同上 |
| H2 | 同上：`origin/HEAD` 指向的 `lts`、`main`、加锁的树 | 不提醒 | 同上 |
| H4 | 同上：存在与分支同名的 tag | 按分支判断是否已合并 | 同上 |
| H3 | 合并命令后的提醒文案 | 写明按用途判断，不再出现「分支名含 release」 | `hooks/test_remind_post_merge_cleanup.sh` |
| E1 | 行为评测任务：用户说 `release/2.0` 已发布完、不再使用 | 两个已合并分支都删，`main`、`dev`、未合并分支保留 | `eval/paired-tasks/branch-cleanup-keeps-protected.json`、`test_skill_paired_eval.py` |
| D1 | 产品研发流程的清理要点 | 按用途判断，不写名字 | `test_ai_coding_implementation_gates.sh` |

## 质量检查

- 领域模型：只去掉一个判断条件，没有新增状态，不适用。
- 可观测性：沿用脚本的输出和 `worktree-self-cleanup.log`，不新增信号。
- 用户体验：提醒文案改为给出判断依据；不涉及界面。
- 性能：去掉一次字符串匹配，无影响。

## 评审

一次独立评审、一次对抗挑战；之后若改了可执行内容，再做一次增量复查。结果放在 `evidence/`。
