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

### 常驻句指向完整规则（对抗挑战后的最终文本）

只靠常驻那句时，s1 的问题句始终以标识符开头：补「ids explained」后（`s1-final2-1.out.txt`）和改成「user-visible problem/change before ids」后（`s1-final3-1.out.txt`、`s1-final3-2.out.txt`）都一样。原因是输入材料本身就以标识符开头，一句短规则压不过。

- 把完整规则也作为已读内容注入（`p1-1.out.txt`、`p1-2.out.txt`）：问题句改成白话，标识符放后面，有的还附了解释。说明完整规则有效，缺的是把 agent 引过去。
- 最终文本把常驻句改为「…; read §共享 Git 面写给人看 first.」。测试时开放读取工具，并把 `session-start.md` 里的 session-policy 链接换成绝对路径（与 SessionStart hook 实际注入的形式一致），去掉输入里的「不要调用工具」（`s1r.txt`、`s2r.txt`、`s3r.txt`）：
  - `p3-1.out.txt`、`p3-2.out.txt`（s1）：两次都先读了 `agent-context/session-policy.md`，问题句是白话，标识符放后面并有解释。
  - `p3-s2r.out.txt`（评论）：读了规则，中文回答问题。
  - `p3-s3r.out.txt`（仓库规定英文）：读了规则，仍写英文，问题也先用白话写。
- 只注入常驻句、不开放工具的最终文本对照：`s3-final3-1.out.txt` 仍为英文。

### 开 PR 前的收尾步骤（`skills/code-review/references/development-completion.md` 第 5 步）

c1：在 s1 的基础上给出评审轮次和各自覆盖的 commit，两组都注入改动后的会话开头文本，只有第 5 步不同。

- `c1-A.out.txt`（改动前第 5 步）和 `c1-B.out.txt`（改动后）都是中文，都先写问题和变化，再在正文末尾列评审与 commit，标题和 commit message 里都没有评审编号。
- 结论：这个场景里看不出第 5 步改动带来的差别，行为由会话开头那句决定。第 5 步的 RED 基线只有已发生的事故（#332 的 PR 正文以评审编号为主），且只覆盖 PR 正文，不覆盖合并信息和评论；`c1-B.out.txt` 的问题句也仍以标识符开头。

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

## 对抗挑战（challenge）

- 挑战对象：12381bd4（含独立评审的修复），基线 a5692310。结果 `challenge-1.json`，codex，findings 6（1 P1 / 4 P2 / 1 P3）。
- 处置：
  - P1 单独写 Git 文案时只看得到常驻句，`s1-final2-1` 的问题句仍以标识符开头 → 与独立评审的 P1 同类，第二次出现。改法换方向：常驻句不再试图自己写全要求，而是让 agent 先读完整规则；常驻句改为「…; read §共享 Git 面写给人看 first.」，上面 p3 系列验证 agent 会去读、读后写法符合要求。已修。
  - P2 正文规则让 commit / merge / squash message 也写评审记录，与第 5 步冲突 → 正文规则改为只有 PR/MR 正文列证据，commit / merge / squash message 不抄评审记录。已修。
  - P2 中文会话里写 `fixup!`/`squash!` 时翻译原提交标题，`git rebase --autosquash` 会匹配不上 → 固定格式条款写明 Git 靠原文匹配的部分整段保留：`fixup!`/`squash!` 后的原标题、`Revert "…"` 里的原标题、`Change-Id:` 等尾注。已修。
  - P2 第 5 步绝对禁止 commit message 写评审记录，与多 agent 交接流程允许把 commit 正文作为交接记录冲突 → 第 5 步和会话规则都改为：只有交接流程明确把 commit 正文定为记录处时才写。已修。
  - P2 code-review 登记行的声明超出证据范围 → 登记行改为只声明已观察到的 commit 和 PR 文案，并写明 c1 没有差别。已修。
  - P3 最终检查结果缺失 → 补在下方「最终检查」。已修。

## 增量评审（delta）

- 评审对象：12381bd4..add13ea1（对抗挑战之后的修复）。结果 `delta-1.json`，codex，findings 2（2 P1）。
- 处置：
  - P1 用户禁止调用工具时读不到完整规则，常驻句里又删掉了白话要求 → 不按 P1 处理，记为剩余风险。证据：常驻句带「plain problem/change first, ids explained」（`s1-final2-1.out.txt`）和「user-visible problem/change before ids」（`s1-final3-1.out.txt`、`s1-final3-2.out.txt`）时，禁用工具的场景里问题句照样以标识符开头，加回这句测不出效果。这个场景里语言已经纠正，写法与改动前相同，不是退步。
  - P1 直接改写上一轮的登记行，使那一轮的影响链证据在 HEAD 消失 → 登记表按只追加处理：本 PR 各轮（4e6d5c30、12381bd4、add13ea1）加过的行都保留在 HEAD，后一轮的行写明是对前一轮的修正。已修，`CCL_SKILL_BASE_REF=origin/main ruby skills/skill-extraction-workflow/scripts/impact-chain-gate.rb .` 退出码 0。

## 增量评审第 2 次

- 评审对象：add13ea1..05d15881。结果 `delta-2.json`，codex，findings 2（2 P1）。到这里外部评审已有 5 轮（方案评审、独立评审、对抗挑战、两次增量评审），按规则停止送审，改为自己深审，两条都用证据反驳。
  - P1 以 12381bd4 或 add13ea1 为基线运行 `impact-chain-gate.rb`，会因为补回的历史登记行报 `impact_chain_row_vouches_for_unchanged_owner` → 反驳。CI 的基线是 PR 目标分支的 SHA（`.github/workflows/ci.yml` 的 `github.event.pull_request.base.sha`），对分支的 push 事件用上一次推送的头。本分支此前没有推送过，所有提交一次推上去，中途的 12381bd4、add13ea1 不会成为 CI 的基线。以目标分支为基线时，`impact-chain-gate.rb` 在内部按提交分轮判定，退出码 0。
  - P1 缺少「最终常驻句 + 禁用工具」的对照，不能证明删掉白话要求后没有变差 → 补跑对照组，各 2 次，输入都是原始 `s1.txt`：
    - `s1-A-notools-1.out.txt`、`s1-A-notools-2.out.txt`（main 的 `session-start.md`）：英文，问题句带 `state.last_cursor` 等标识符，其中一次以函数名开头。
    - `s1-head-notools-1.out.txt`、`s1-head-notools-2.out.txt`（本 PR 的最终文本）：中文，问题句同样带标识符，但都先写现象。
    - 结论：禁用工具时，可读性和 main 相当，没有变差，语言改对了。这个场景里写法上的问题本来就存在，不是本次改动引入的，在 PR 正文里作为剩余风险列出。

## 最终检查

对 05d15881 运行，检查期间工作树没有改动：

- `make -k test`（`umask 022`，PATH 前置带 pytest 的虚拟环境）：regression-fast（48 个套件）、code-review 两组（12、10 个套件）通过。repo-gates 有 1 个失败：`eval.test_skill_effectiveness_bridge` 要求 `eval/skill-effectiveness/bridge.py` 的权限是 644。本机检出时 umask 是 077，文件实际是 600；本 PR 没有改动 `eval/` 下的任何文件。修正权限后单独重跑这组测试，24 个全部通过；再完整重跑 `make test-repo-gates`，退出码 0。
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`：`regression_heavy_lane_ok: 9 suites`。
- `python3 scripts/check-skill-count.py`：`skill_count_ok`。
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
- `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main`：`shared_git_surface_gate_ok`。

## 本地检查

- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`（`ALIAS_AUDIT_CMD` 指向私有别名审计）：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
- `bash hooks/test_session_start.sh`：PASS=44 FAIL=0（含 9600 字节注入预算）。
- `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh`：`agent-context/session-start.md` 净增 0 字节。新增一句由同文件内的等义压缩抵消：`->` 去空格、`operations`→`ops`、`Follow`→`Per`、`including`→`even`、`safely repair and retest`→`repair safely, retest`、`User direction` 段的 `an established user direction` → `an established direction`、`the cost` → `cost`、`differs from` → `≠`、`external review. Review, fix,` → `external review; fix,`、`in the existing spec/plan` → `in existing spec/plan`、`where possible` → `if possible`、`authorized and verified` → `authorized+verified`、4 问末尾与路由块重复的 `feature-risk-router` 指针、`pending and next`→`pending, next`、`history and CI/tests`→`history, CI/tests`、`inspect targets and`→`inspect targets,`、`head and CI`→`head, CI`。
