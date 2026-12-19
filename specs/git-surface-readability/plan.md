# 共享 Git 面写给人看

## 问题

agent 写的 commit message、PR 标题和正文，用户反映看不懂：

- 语言不跟用户。用户用中文工作，近期 PR 标题和 commit 全是英文（如 #332、#334）。
- 内容不是写给人看的。#332 的正文主要在罗列内部标识（字段名、评审轮次编号），没读过代码的人读不出改了什么、为什么改。

现有规则只管两件事：共享 Git 面不得带会话痕迹（`AGENTS.md` 共享 Git 面条目和 `shared_git_surface_gate.py`），PR 正文要附验证证据（`code-review-checklist.md`、`development-completion.md` 第 5 步）。语言只在交回汇报里要求跟随回复语言（`session-policy.md` Handoff style），管不到 Git 面。没有任何规则管可读性；而「正文要列每次评审和它覆盖的 commit」这类要求，在没有可读性约束时，就把正文推成了标识符清单。

## 改动

| 位置 | 改什么 | 理由 |
| --- | --- | --- |
| `agent-context/session-policy.md` | 在 Handoff style 之后新增一条「共享 Git 面写给人看」，作为规则正文 | 各宿主都装这份文件，且它已是「回复语言」规则所在处 |
| `agent-context/session-start.md` | 在 Handoffs 段加一句短规则：用用户的语言，提交历史的语言不算规定，只有仓库规则能覆盖；动笔前先读 session-policy 里的完整规则 | 每次会话开头都注入，单独改 MR 标题、回评论、写合并说明等不经过开发收尾流程的场景也能看到；开发流程里先提交、后开 PR，也要在第一次提交前就生效 |
| `skills/code-review/references/development-completion.md` 第 5 步 | 写 PR 标题和正文时按上条规则；评审名和 commit 号保留，但作为补充放在白话说明之后 | 这一步要求正文列出每次评审和它覆盖的 commit，正是标识符堆积的来源，需要在原地说清先后 |
| `skills/tighten-doc/SKILL.md` When to use | 提交说明、PR/MR 标题正文和评论算读者文本：按上条规则做一次轻量措辞回读；评审与 commit 的对应、原样的验证命令照留；不套文档收尾回读 | 让措辞 owner 覆盖这些文案，同时避免它的「删评审编排」「评审记录只进工作版」条款删掉开 PR 所需的评审凭据 |
| 仓库 `AGENTS.md` 共享 Git 面条目 | 补一句指向上条规则 | 本仓的开工契约，改本仓的 agent 先读它 |

规则内容：

- 语言：用用户在本次会话里使用的语言。只有仓库契约明确规定这些地方用哪种语言时才按仓库规定；历史提交恰好是某种语言不算规定。代码标识符、命令、路径照原样写，不翻译。
- 标题：一句白话说清改了什么、对谁有什么影响，不拿函数名、字段名或内部术语当主语；仓库已有的标题格式（前缀等）照旧。
- 正文：先用白话写原来的问题和改动后的变化，再写验证结果和评审记录。文件名、函数名、评审轮次编号只做补充，第一次出现时说明是什么；不留没解释过的缩写。
- 评论：语言和可读性要求同样适用；内容按对方的问题回答，不必套正文的「问题—变化—验证」结构。

## 不做

- 不加检查脚本：脚本判断不了用户在会话里用的语言，可读性也不是确定性规则能判的。
- 不改技能 `description` 等路由面。
- 不改 `code-review-checklist.md`：它管正文要有哪些证据，与写法不冲突；触发点已放在 `development-completion.md`，不在第三处复述。

## 约束核查

- `hooks/host-input.py` 按「下一条以 `- **` 开头的行」推算 Handoff style 的行号范围；新条目以 `- **` 开头放在其后，范围不变。`hooks/test_proposed_next.py` 只钉住其他短语，不受影响。
- `session-start.md` 每次会话都注入：`check-size-budget.sh` 不允许它净增长，新增的一句要用同文件里不改意思的措辞压缩抵消；注入总量另有 9600 字节上限，由 `hooks/test_session_start.sh` 检查。
- `session-policy.md` 无字节预算检查；`tighten-doc/SKILL.md` 的体积由 `skills/skill-extraction-workflow/scripts/check-size-budget.sh` 管，改动后跑一次。

## 安全与风险

无安全敏感输入：只改 agent 写作规则，不涉及身份、权限、计费、删除或覆盖。风险是规则与仓库既有语言约定冲突，由「仓库契约明确规定时按仓库」这一例外处理；本仓契约没有规定语言。

## 验证

- 本地：`make test`（仓库要求的全量 lane）；共享技能文本有改动，补跑 `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`；`python3 scripts/check-skill-count.py`；提交评审结果后跑 `check_review_evidence_present.py`；`git diff --check`；R0 私有别名审计（`check-ccl-skills.sh` 给出 `ccl_skill_check_clean_ok`）。本 PR 的标题和正文过 `shared_git_surface_gate.py --pr-text-file`。
- 行为证据：已发生的事故（#332、#334 的标题和正文）作基线。再按真实注入路径做对照：把改动前/改动后的 `session-start.md` 原文作为会话开头注入（与 SessionStart hook 注入的内容相同），关掉其他 hook，跑三个场景，每个场景两组：
  1. 中文会话、仓库历史全英文：写 commit message 和 PR 标题正文（应中文、白话在前、评审对应保留）；
  2. 中文会话、单独要求回复一条 PR 评审评论（应中文、只答问题）；
  3. 中文会话、仓库契约写明 commit 和 PR 用英文（应英文，验证例外生效、规则不过度触发）。
- 评审：方案评审一次；实现后按提炼流程做独立评审和对抗挑战，之后的修改再做一次增量评审。
- CI：PR 上的仓库检查。
