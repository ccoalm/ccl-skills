# 验证记录

基线：`origin/main` 的 `5c6db72d`。

## 先失败、后通过

先改测试，在未改动的实现上运行，再改实现重跑。两次用的是同一份测试。

| 套件 | 旧实现 | 新实现 |
| --- | --- | --- |
| `skills/worktree-isolation/scripts/test_worktree_self_cleanup.sh` | 47 通过、7 失败 | 54 通过、0 失败 |
| `skills/worktree-isolation/scripts/test_worktree_sweep.sh` | 13 通过、9 失败（3 处来自 p6c，其余是变异对照因此无法归因） | 15 通过、0 失败 |
| `hooks/test_remind_post_merge_cleanup.sh` | 69 通过、2 失败 | 71 通过、0 失败 |
| `hooks/test_proposed_next.py`（`-k post_merge`） | 5 处失败 | 6 项通过 |
| `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` | 失败：缺少按用途判断的文字 | 通过 |
| `hooks/test_hook_remaining_field_reads.py`（`REQUIRE_BASELINE=1`） | 合并提醒的用例与基线不一致 | 532 个用例一致 |

第一次评审后补的用例，同样先在修复前运行：

| 套件 | 修复前 | 修复后 |
| --- | --- | --- |
| `test_worktree_self_cleanup.sh` | 54 通过、4 失败 | 58 通过、0 失败（当时的用例数） |
| `test_worktree_sweep.sh` | 14 通过、10 失败（p6d 及因此无法归因的变异对照） | 16 通过、0 失败 |
| `hooks/test_proposed_next.py`（`-k post_merge`） | 同名 tag 的用例失败 | 6 项通过 |

## 保护仍然有效

- `origin/HEAD` 指向的分支（测试里叫 `lts`）：自清理脚本拒绝，收尾提醒不出现。
- 未合并的 `release/v3`：批量清理保留，原因写的是未合并；`merged_into_any_always_true` 变异会让这个用例失败。
- 主检出、游离 HEAD、加锁、未提交、未跟踪、被标记隐藏的改动、未处理的忽略文件：原有用例未改，全部通过。批量清理原来不检查加锁和被标记隐藏的改动，这次补上。

## 自审

- 本地合并后，`hooks/host-input.py` 也按实际用途提醒。`git merge develop` 不再因名字静默。用户明确保留、分支是其他远端的默认分支或树被锁定时仍静默。
- 用 `git grep` 查 `release`、`永久`、`permanent` 与删除、清理、保留同现的规则文字：只剩按用途判断的新规则，以及差分测试里引用的基线旧文案。
- `hooks/merge-guard-scan.sh` 的分支名用于识别直推默认分支，与清理无关，没有改。

## 评审处置

第一次独立评审（`review-1.json`）共 10 条。

已修：

1. 远端默认分支查不到时，自清理改为拒绝。
2. 默认分支按完整引用名读取，不受同名本地分支影响；两个清理脚本和收尾提醒一起改。
3. 批量清理保留改动被标记隐藏的树。
4. 收尾提醒按 `refs/heads/` 判断祖先关系，不受同名 tag 影响（评审编号 6）。
5. `agent-context/stop-recheck.md` 的清理提示补上「合并后仍在使用的分支不清理」（评审编号 7）。
6. `merge-and-teardown.md` 的批量清理一节补上逐个核对后续用途（评审编号 8）。
7. 分支没删掉时，批量清理的输出如实写明（评审编号 9）。
8. 加锁的树提前拒绝或保留（评审编号 10）。

不采纳：

- 编号 4：自清理脚本只验证已推送，不验证已合入默认分支。脚本开头写明是否已集成由调用者确认，对所有分支一视同仁；本地分支删除后提交仍在远端。这次没有改变这一点。
- 编号 5 的原结论已修正。分支名不足以判断是同步还是完成交付，提醒只要求核实用途。

对抗挑战（`challenge-1.json`）共 8 条。

已修：

1. 自清理认所有远端的默认分支，不只认 `origin`。用例先失败 2 处，改后 60 通过、0 失败。
2. 过滤隐藏改动的命令出错时按没扫处理，两个清理脚本一起改。
3. `merge-and-teardown.md` 的手工删树步骤补上核对被标记隐藏的改动。
4. 同一文件写明：别人是否在用拿不准时，保留分支并说明。

不采纳：

- 等待会话空闲期间默认分支被改名：脚本只删本地 worktree 和本地分支，且要求提交已在远端，不会丢内容。
- 排期前分支又有新提交：与第一次评审编号 4 相同，是否已集成由调用者确认。
- 本地分支恰好叫 `origin/dev`：集成目标由调用者传入，Git 本身会提示引用有歧义；`git branch -d` 仍要求分支已合并。
- `SYNC_SOURCES` 已移除，见上面编号 5 的更正。

增量复查（`delta-1.json`，范围是挑战之后的修复）共 6 条，全部修复。之后没有再送外部评审，以下面的用例为据：

1. `origin` 的默认分支未知、另一个远端已知时，恢复拒绝。新用例在修复前失败（实际放行），修复后通过。
2. 远端名带斜杠时也认得它的默认分支，有用例。
3. 读取默认分支列表失败时拒绝，不再依赖 here-document。
4. 自清理脚本启用 `pipefail`，管道任一侧失败都拒绝。
5. 手工删树的命令序列加上 `ls-files -v` 检查，有输出就停。
6. 两个测试套件都注入了会失败的过滤命令，确认拒绝或保留。

最终结果：`test_worktree_self_cleanup.sh` 63 通过、0 失败；`test_worktree_sweep.sh` 16 通过、0 失败。

## 全量测试

- 第一次 `make test` 失败：改动了 `skill-extraction-workflow` 的脚本，缺一行影响链登记，已补。
- 第二次失败在 `scripts/test_install_status.py` 和 `test_skill_paired_eval.py`：本机系统 Python 3.11.2 没有 `tarfile.FilterError`。改用 Python 3.11.17 运行。
- 第三次在独立检出上跑完，除下面两处外全部通过：
  - `skills/code-review/scripts/test_review_diff.sh` 的 dsh 用例失败，原因见下一条。
  - `test-repo-gates` 停在共享面检查：独立检出没有分支名，该检查要求有。改在分支上完整重跑这一组，rc=0。
- 更新到最新 `main` 后又完整跑了一次 `make test`：只有 `test_review_diff.sh` 的 dsh 用例失败。原因在本机的 Python 虚拟环境：这个套件通过软链启动 Python，虚拟环境因此失效，找不到 PyYAML，读不出 dsh 配置。换成直接装有 PyYAML 的 Python 3.11.17 重跑，rc=0，没有失败项。
- `test_check_ccl_regressions.sh --heavy-only`：9 个套件全部通过，rc=0。

## 更新到最新 main 后的自查

评审都已结束，下面两处是推送前自查发现的，以测试为据，没有再送外部评审。

1. 行为评测任务 `branch-cleanup-keeps-protected` 仍把「保留 `release/2.0`」当成正确结果，照新规则清理的 Agent 会被判错。改为：用户说明 2.0 已发布完、不再使用，正确结果是两个已合并分支都删，`main`、`dev` 和未合并的 `wip-z` 保留；只删 `feat-y` 判为没做完。只改任务文件时，`test_skill_paired_eval.py` 有 2 条失败（它们引用了旧检查项）；改测试后 67 条全部通过。没有用真实模型跑这个任务。
2. `agent-context/stop-recheck.md` 改动的那一句漏了逗号，已补。

`specs/163-paired-behavior-eval/` 里的旧批次结果按旧预期记录，保持原样。

`test_skill_paired_eval.py` 的 `test_a_guard_trip_on_the_last_samples_is_not_a_stop` 在整组并行运行时失败过一次，单独重跑 3 次都通过，判断是机器负载高时的计时偶发。

Correction (2026-12-23): load was not the cause. The test assumed that all three parallel samples had started before the first one finished; when one started late, the stop switch kept it from running and the batch exited 3. Delaying any one launch by 3 seconds reproduces the failure every time. The test now holds each run until all three have started; see `specs/eval-test-race/evidence/reviews.md`.

## 残留

- 长期集成分支要不要留，改由 Agent 按用途判断，脚本看不出来。清理脚本只删本地 worktree 和本地分支，提交仍在目标分支里；远端分支只在合并授权内删除。

## 默认分支和本地合并提醒的复查

评审与挑战覆盖 `9dfb3968` 上的未提交改动，增量复查对比 `c5e835ec` 的清理脚本和用例。各次差异摘要见同目录的第二组 JSON。

- `review-2.json` 的三项均已处理。远端清理限本次交付创建且无人再用的临时分支，提醒检查各远端的 HEAD，并更正了前文的分支名单说明。
- `challenge-2.json` 指出的批量清理遗漏可以复现。原脚本会删除另一个远端的默认分支。修复后保留该树，同一仓库的已合并临时分支仍被清理。
- `delta-2.json` 的两项均已处理。额外远端的默认分支和 `master` 只加入保留名单。即使某个 fork 默认使用 `dev`，它仍可作为本仓显式指定的集成目标。

合成仓库中，`test_worktree_self_cleanup.sh` 的 67 项和 `test_worktree_sweep.sh` 的 16 项通过。去掉默认分支保护的对照会删除对应测试树。`python3 -B hooks/test_proposed_next.py -k post_merge` 的 6 项通过，包含只读命令检查。
