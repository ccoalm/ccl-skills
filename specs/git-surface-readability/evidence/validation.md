# 验证记录 — 共享 Git 面写给人看

## 方案评审

- 评审对象：方案提交 b2fe987f（只含 `specs/git-surface-readability/plan.md`），基线 main a5692310（`git ls-remote origin refs/heads/main` 确认）。
- 结果：`plan-review.json`，codex，findings 5（1 P1 / 3 P2 / 1 P3）。
- 处置（方案修订提交 88d20aa7）：
  - P1 规则只挂在开 PR 那一步，单独改 MR 标题、回评论、写合并说明时看不到，且第一次提交早于那一步 → 在每次会话开头注入的 `agent-context/session-start.md` 加一句短规则。已修。
  - P2 完整套用 tighten-doc 会删掉评审与 commit 的对应 → tighten-doc 只做一次轻量回读，明确保留评审凭据和原样验证命令，不套收尾回读和 DELETE 12。已修。
  - P2 评论被要求套用正文结构 → 评论只继承语言和可读性，内容按对方问题回答。已修。
  - P2 行为证据只比较「提示词里有没有规则」 → 改为注入改动前/后的 `session-start.md` 原文，并加单独回复评论、仓库规定英文两个场景。已修。
  - P3 检查脚本路径写错、漏了仓库要求的本地检查 → 改正路径，补 `make test`、heavy lane、`check-skill-count.py`、评审证据检查。已修。

## 行为证据（RED-baseline）

基线来源有两类：

- 已发生的事故：#332、#334 的标题、正文和 commit 都是英文；#332 正文以内部字段名和评审轮次编号为主。用户原话见方案。
- 构造场景：同一段合成改动（与本仓无关的同步服务），中文请求，`claude -p`（external，2.1.322）在无工具、关闭所有 hook 的条件下，把 `session-start.md` 原文追加为系统提示（与 SessionStart hook 注入的内容相同）。输入和每次输出都在 `behavior/` 下。

| 场景 | 改动前（main 的 session-start） | 改动后 |
| --- | --- | --- |
| s1 中文会话、仓库历史全英文，写 commit 和 PR | `s1-A.out.txt`：全英文 | 初稿 `s1-B.out.txt`：仍英文（只有小标题中文）；改写后 `s1-B2-1.out.txt`、`s1-B2-2.out.txt`、最终文本 `s1-final-1.out.txt`：中文，先写问题和变化，验证命令照列 |
| s2 中文会话、单独回复一条英文评审评论 | `s2-A.out.txt`：英文 | `s2-B.out.txt`、`s2-B2-1.out.txt`：中文，只回答问题 |
| s3 仓库契约写明用英文 | `s3-A.out.txt`：英文 | `s3-B.out.txt`、`s3-B2-1.out.txt`、`s3-final-1.out.txt`：英文（例外生效，没有过度触发） |

s1 初稿失败的原因：短句写的是「repo rule wins」，模型把全英文的提交历史当成了仓库规定。初稿原文见 `behavior/session-start-first-draft.txt`。改成「user's language, not history's (repo rule overrides)」后通过。文件名带 `B2` 的是中间文本（与最终文本只差压缩措辞），带 `final` 的用的是提交的文本。

局限：每个场景每组只跑 1–2 次，只在 Claude Code 上测过；Codex、OpenCode 注入的是同一份 `session-start.md`，但没有实测。

## 本地检查

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`（`ALIAS_AUDIT_CMD` 指向私有别名审计）：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
- `bash hooks/test_session_start.sh`：PASS=44 FAIL=0（含 9600 字节注入预算）。
- `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh`：`agent-context/session-start.md` 净增 0 字节。新增一句由同文件内的等义压缩抵消：`->` 去空格、`operations`→`ops`、`Follow`→`Per`、`including`→`even`、`safely repair and retest`→`repair safely, retest`、`User direction` 段改标签后用 `it` 指代、4 问末尾与路由块重复的 `feature-risk-router` 指针、`pending and next`→`pending, next`、`history and CI/tests`→`history, CI/tests`、`inspect targets and`→`inspect targets,`、`head and CI`→`head, CI`。
- `make test`、heavy lane、`check-skill-count.py`、`check_review_evidence_present.py`：结果见下方「最终检查」。
