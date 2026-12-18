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
| `skills/code-review/references/development-completion.md` 第 5 步 | 写 PR 标题、正文和 commit message 时按上条规则；评审名和 commit 号做补充 | agent 开 PR 前一定读这一步，这是规则真正触发的时刻 |
| `skills/tighten-doc/SKILL.md` When to use | 把 commit/merge message、PR/MR 标题、正文和评论算作读者文档，提交、开 PR 或发评论前按 Tighten 过一遍 | 让措辞 owner 的回读覆盖这些文案 |
| 仓库 `AGENTS.md` 共享 Git 面条目 | 补一句指向上条规则 | 本仓的开工契约，改本仓的 agent 先读它 |

规则内容：

- 语言：用用户在本次会话里使用的语言。只有仓库契约明确规定这些地方用哪种语言时才按仓库规定；历史提交恰好是某种语言不算规定。代码标识符、命令、路径照原样写，不翻译。
- 标题：一句白话说清改了什么、对谁有什么影响，不拿函数名、字段名或内部术语当主语；仓库已有的标题格式（前缀等）照旧。
- 正文：先用白话写原来的问题和改动后的变化，再写验证结果和评审记录。文件名、函数名、评审轮次编号只做补充，第一次出现时说明是什么；不留没解释过的缩写。
- 评论同样适用。

## 不做

- 不加检查脚本：脚本判断不了用户在会话里用的语言，可读性也不是确定性规则能判的。
- 不改技能 `description` 等路由面，不改 `session-start.md`（字节预算紧，已链接 session-policy）。
- 不改 `code-review-checklist.md`：它管正文要有哪些证据，与写法不冲突；触发点已放在 `development-completion.md`，不在第三处复述。

## 约束核查

- `hooks/host-input.py` 按「下一条以 `- **` 开头的行」推算 Handoff style 的行号范围；新条目以 `- **` 开头放在其后，范围不变。`hooks/test_proposed_next.py` 只钉住其他短语，不受影响。
- `session-policy.md` 无字节预算检查；`tighten-doc/SKILL.md` 的体积由 `scripts/check-size-budget.sh` 管，改动后跑一次。

## 安全与风险

无安全敏感输入：只改 agent 写作规则，不涉及身份、权限、计费、删除或覆盖。风险是规则与仓库既有语言约定冲突，由「仓库契约明确规定时按仓库」这一例外处理；本仓契约没有规定语言。

## 验证

- 本地：`scripts/check-ccl-skills.sh`、`hooks/test_proposed_next.py`、`scripts/check-size-budget.sh`、`git diff --check`；本 PR 的标题和正文过 `shared_git_surface_gate.py --pr-text-file`。
- 行为证据：已发生的事故（#332、#334 的标题和正文）作基线；再用同一段合成改动和中文请求，分别在不含/含新规则的条件下让 agent 写 commit 和 PR 文案，对比语言和可读性。
- 评审：方案评审一次；实现后按提炼流程做独立评审和对抗挑战，之后的修改再做一次增量评审。
- CI：PR 上的仓库检查。
