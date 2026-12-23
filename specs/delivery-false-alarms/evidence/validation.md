# 验证记录

## 本地检查

- `make test-affected`：第一次有一套失败，即 `hooks/test_skill_loading.py` 的 `test_command_directory_from_the_host_decides_relative_targets`。本机临时目录的上层多了一个空的 `.git` 目录，用例因此把临时目录当成项目；在未改动的 main 上同样失败。换临时目录后这一套 86 个用例通过，失败后没跑到的步骤逐条补跑通过。
- `npm --prefix packages/ccl-skills-npm test`：534 项通过。`npm --prefix packages/ccl-skills-npm run test:pack` 通过。

## 评审

- 第一轮评审（Kimi，`review-kimi.json`，评审提交 `7a564947`）：1 条 P3，不采纳。它指出在 `gh help pr merge` 的参数里用反引号再执行一次合并时，不会提醒清理。反引号里的合并命令本来就都不识别，`gh pr merge --help` 和 `echo` 后面也一样；后果只是少一次提醒。用分号或 `&&` 接在后面的真实合并仍能识别。
- 挑战评审（Kimi，`challenge-kimi.json`，评审提交 `7a564947`）：2 条 P2，都已修，新测试在修之前失败、修之后通过。
  - 分支和目标互相合并过时有两个分叉点，目标上别人的评审结果会被算作这个分支的，让没评审的 hook 改动通过。现在与目标分支完全相同的文件不计入。
  - `glab --hostname help mr merge 7` 是真实合并，却被当成看帮助。现在只有紧跟在命令名后的 `help` 才算。
- 增量复查（Kimi，`delta-kimi.json`，评审提交 `b65001a4`）：1 条 P2，已修。文档里的本地命令先算好分叉点再传入，在有两个分叉点的历史里仍会放行，而 CI 传目标分支的最新提交会拒绝。脚本已能自己找分叉点，`AGENTS.md` 和 `specs/oss-evolution-plan/plan.md` 的命令改为直接传目标分支。
- 文档改动的复查（Kimi，`delta-docs-kimi.json`，评审提交 `3cd9ea21`）：通过，没有发现。
