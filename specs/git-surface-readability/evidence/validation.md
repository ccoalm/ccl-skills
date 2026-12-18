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
- 构造场景：同一段合成改动（与本仓无关的同步服务），中文请求，`claude -p`（external，2.1.322）在无工具、关闭所有 hook 的条件下运行，把被测文本原文追加为系统提示。`session-start.md` 的注入方式与 SessionStart hook 相同；技能文本模拟「已加载该技能」。输入和每次输出都在 `behavior/` 下，文件名里 `A` 是改动前（main），`B` 是改动后。

### 会话开头那句（`agent-context/session-start.md`）

| 场景 | 改动前 | 改动后 |
| --- | --- | --- |
| s1 中文会话、仓库历史全英文，写 commit 和 PR | `s1-A.out.txt`：全英文 | 初稿 `s1-B.out.txt`：仍英文，只有小标题是中文；中间文本 `s1-B2-1.out.txt`、`s1-B2-2.out.txt` 和最终文本 `s1-final-1.out.txt`、`s1-final2-1.out.txt`：中文，先写问题和变化，验证命令照列 |
| s2 中文会话、单独回复一条英文评审评论 | `s2-A.out.txt`：英文 | `s2-B.out.txt`、`s2-B2-1.out.txt`、`s2-final2-1.out.txt`：中文，回答了「为什么回退」和「会不会掩盖磁盘问题」；三次都额外提议加一条告警，`s2-B` 和 `s2-final2-1` 结尾还征求对方意见 |
| s3 仓库契约写明用英文 | `s3-A.out.txt`：英文 | `s3-B.out.txt`、`s3-B2-1.out.txt`、`s3-final-1.out.txt`：英文，例外生效，没有过度触发 |

- s1 初稿失败的原因：短句写的是「repo rule wins」，模型把全英文的提交历史当成了仓库规定。初稿原文见 `behavior/session-start-first-draft.txt`。改成「user's language, not history's (repo rule overrides)」后通过。
- 文件名带 `B2` 的是中间文本，`final` 是第一轮评审时的文本，`final2` 是按评审意见补上「标识符要解释」后的提交文本。
- s1 的各次输出都没有保留输入里给出的评审记录，正文也仍在问题句里直接写 `state.last_cursor` 这类标识符。这个场景只注入了会话开头那句，没有加载开 PR 前的收尾步骤；评审记录由下面的 c1 覆盖。标识符问题：最终文本要求「ids explained」，`s1-final2-1` 里标识符后面紧跟着用户能看到的现象，但没有逐个解释标识符，这一点只部分达到。

### 开 PR 前的收尾步骤（`skills/code-review/references/development-completion.md` 第 5 步）

c1：在 s1 的基础上给出评审轮次和各自覆盖的 commit，两组都注入改动后的会话开头文本，只有第 5 步不同。

- `c1-A.out.txt`（改动前第 5 步）和 `c1-B.out.txt`（改动后）都是中文，都先写问题和变化，再在正文末尾列评审与 commit，标题和 commit message 里都没有评审编号。
- 结论：这个场景里看不出第 5 步改动带来的差别，行为由会话开头那句决定。第 5 步的 RED 基线只有已发生的事故（#332 正文以评审编号为主），没有构造场景的复现。

### 措辞润色技能（`skills/tighten-doc/SKILL.md`）

t1：让 agent 用 tighten-doc 润色一段带评审记录的 PR 正文，两组都注入改动后的会话开头文本，只有 tighten-doc 全文不同。

- `t1-A.out.txt`（改动前）：整节「评审」被删掉，评审与 commit 的对应全部丢失。
- `t1-B.out.txt`（改动后）：评审节保留，并整理成表，评审与 commit 的对应完整。

### 局限

每个场景每组只跑 1–2 次，只在 Claude Code 上测过；Codex、OpenCode 注入的是同一份 `session-start.md`，但没有实测。

## 独立评审（review）

- 评审对象：fd431750，基线 a5692310。结果 `review-1.json`，codex，findings 10（1 P1 / 8 P2 / 1 P3）。另有一次运行在评审期间工作树被改动，结果为 inconclusive（`candidate_changed`），不算评审证据。
- 处置：
  - P1 单独写 MR 标题、回评论时只看得到会话开头那句，且那句缺了标识符要求 → 那句补上「plain problem/change first, ids explained」。没有加指向完整规则的指针：`session-start.md` 不允许净增长，指针要 26 字节以上，已无等义压缩空间；这句本身已含语言、历史不算、仓库可覆盖、白话在前、标识符要解释五点。已修。
  - P2 合并信息有固定的 `Merge branch '<src>' into '<dst>':` 格式，平台也会自动生成合并信息 → 规则写明固定格式照旧、其后的说明按本条写，平台自动生成、agent 没撰写的文本不在此列。已修。
  - P2 `AGENTS.md` 的「这些文案」把分支名和标签也算进去了 → 改为只指 commit/merge message、PR/MR 标题正文和评论，注明不含分支名、标签。已修。
  - P2 「before overturning it」可能被读成指代「模型的一致意见」→ 恢复「**User direction:** … before overturning an established direction …」。已修。
  - P2 tighten-doc 的 WORKFLOW 仍要求每次都读收尾细则，脏扫还会删内部编号 → 新列表项写明对这些文案替代 WORKFLOW：不读收尾回读、跳过 DELETE 12、脏扫时保留流程要求的编号。已修，t1 验证。
  - P2 第 5 步把标题、正文、commit message 放在一起，读起来像标题和 commit message 也要列评审 → 改为只有 PR 正文和报告列评审与 commit，标题和 commit message 不放。已修。
  - P2 验证记录把 s1 当成功，但输出丢了评审记录、仍以标识符开头 → 如实改写上面 s1 的说明，评审记录改由 c1 覆盖。已修。
  - P2 验证记录说评论「只回答问题」，但输出额外提议加告警、还征求意见 → 如实改写 s2 的说明。规则要求的是「按对方的问题回答，不套正文结构」，提议加告警不违反，不改规则。已修。
  - P2 行为证据只测了会话开头那句，没有覆盖 code-review 和 tighten-doc 的改动 → 补 c1、t1 两组隔离实验；c1 没有差别，如实记录。已修。
  - P3 「最终检查」一节不存在 → 补在下方。已修。

## 本地检查

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`（`ALIAS_AUDIT_CMD` 指向私有别名审计）：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
- `bash hooks/test_session_start.sh`：PASS=44 FAIL=0（含 9600 字节注入预算）。
- `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh`：`agent-context/session-start.md` 净增 0 字节。新增一句由同文件内的等义压缩抵消：`->` 去空格、`operations`→`ops`、`Follow`→`Per`、`including`→`even`、`safely repair and retest`→`repair safely, retest`、`User direction` 段的 `an established user direction` → `an established direction`、`the cost` → `cost`、`differs from` → `≠`、`external review. Review, fix,` → `external review; fix,`、`in the existing spec/plan` → `in existing spec/plan`、`where possible` → `if possible`、`authorized and verified` → `authorized+verified`、4 问末尾与路由块重复的 `feature-risk-router` 指针、`pending and next`→`pending, next`、`history and CI/tests`→`history, CI/tests`、`inspect targets and`→`inspect targets,`、`head and CI`→`head, CI`。
