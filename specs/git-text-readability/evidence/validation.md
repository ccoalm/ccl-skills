# 验证记录 — 共享 Git 文案的可读性

## 行为证据（RED-baseline）

- 已发生的事故：#332 的正文按文件罗列实现条件、以评审编号记过程；#334 的标题用逗号串起四件事。用户原话：「英文没问题，主要是内容乱写，看不懂」。
- 构造场景：合成素材 `behavior/r2.txt`（与本仓无关的通知摘要服务；几件改动混在一起，内部名字、lint 规则号、评审编号和测试手法都有，提交历史是英文）。`claude -p`（external，2.1.322），只开放读取工具，关闭所有 hook。会话开头文本追加为系统提示，其中 session-policy 链接换成绝对路径，与 SessionStart hook 实际注入的形式一致。
  - `old` 组注入 #336 之前的 `agent-context/session-start.md`（main 的 5c6db72d 的父提交）；`new` 组注入本次的文本。各跑 2 次。

| 输出 | 读了完整规则 | 标题 | 正文 |
| --- | --- | --- | --- |
| `r2-old-1.out.txt` | 否 | 用逗号串起三件事（第 2 类） | 改动条目以函数名开头（第 1、3 类）；E501 未解释（第 5 类） |
| `r2-old-2.out.txt` | 否 | 三个内部名字串在一起：quiet_mode flush gate、thread_key dedupe、retry_budget return（第 1、2 类） | 先写了问题，但用 quiet_mode、retry_budget 原名，没有解释（第 1、5 类） |
| `r2-new-1.out.txt` | 是 | 一件用户能感受到的变化：stop pushing every item one by one in quiet mode | 先写问题和「What users will notice」，再写实现；thread_key、retry_budget、E501、P1 第一次出现时都有解释；评审记录在末尾，说明了每一轮是什么 |
| `r2-new-2.out.txt` | 是 | 一件用户能感受到的变化：夜间静默时段不再连续推送打扰用户 | 先写问题；评审编号 M1、M2、M3 放在末尾，每个都说明是哪一轮评审 |

- `new` 组两次分别用英文和中文写，规则不再限制语言。
- 局限：每组只跑 2 次，只在 Claude Code 上测过，且只开放了读取工具；用户禁止调用工具时 agent 读不到完整规则，这一点上一版的验证记录已经说明。
