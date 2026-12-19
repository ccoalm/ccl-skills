# 验证记录 — 共享 Git 文案的可读性

## 行为证据（RED-baseline）

- 已发生的事故：#332 的正文按文件罗列实现条件、以评审编号记过程；#334 的标题用逗号串起四件事。用户原话：「英文没问题，主要是内容乱写，看不懂」。
- 构造场景：合成素材 `behavior/r2.txt`（与本仓无关的通知摘要服务；几件改动混在一起，内部名字、lint 规则号、评审编号和测试手法都有，提交历史是英文）。`claude -p`（external，2.1.322），只开放读取工具，关闭所有 hook。会话开头文本追加为系统提示，其中 session-policy 链接换成绝对路径，与 SessionStart hook 实际注入的形式一致。
  - 第一组对照：`old` 组注入 #336 之前的 `agent-context/session-start.md`（5c6db72d 的第一个父提交），`new` 组注入本次第一版文本。各跑 2 次。这组的基线早于 #336，`old` 组没有「先读完整规则」的指针，所以它只能说明「有指针 + 规则」比「什么都没有」好，不能说明本次改动的增量。

| 输出 | 读了完整规则 | 标题 | 正文 |
| --- | --- | --- | --- |
| `r2-old-1.out.txt` | 否 | 用逗号串起三件事（第 2 类） | 改动条目以函数名开头（第 1、3 类）；E501 未解释（第 5 类） |
| `r2-old-2.out.txt` | 否 | 三个内部名字串在一起：quiet_mode flush gate、thread_key dedupe、retry_budget return（第 1、2 类） | 先写了问题，但用 quiet_mode、retry_budget 原名，没有解释（第 1、5 类） |
| `r2-new-1.out.txt` | 是 | 一件用户能感受到的变化：stop pushing every item one by one in quiet mode | 先写问题和「What users will notice」，再写实现；thread_key、retry_budget、E501、P1 有解释，但实现部分的 `pending_count` 没有解释（第 5 类残留）；评审记录在末尾，但没有写每轮覆盖的 commit |
| `r2-new-2.out.txt` | 是 | 一件用户能感受到的变化：夜间静默时段不再连续推送打扰用户 | 先写问题；评审编号 M1、M2、M3 放在末尾，每个都说明是哪一轮评审 |

- `new` 组两次分别用英文和中文写，规则不再限制语言。
- 局限：每组只跑 2 次，只在 Claude Code 上测过，且只开放了读取工具；用户禁止调用工具时 agent 读不到完整规则，这一点上一版的验证记录已经说明。

## 以 5c6db72d 为基线的对照（按独立评审意见补做）

两组都注入三样东西：会话开头文本（链接指向同版本的 session-policy）、对应版本的完整规则，以及「已加载」的 `development-completion.md`「Before a pull request」一节。`base` 组用 5c6db72d 的版本，`new` 组用本次修订后的版本。输入同为 `r2.txt`，各跑 2 次，四次都先读了完整规则。用同一套五类写法评判：

| 输出 | 标题 | 正文 |
| --- | --- | --- |
| `r3-base-1.out.txt` | 中文，一件变化（免打扰时段攒够条数再推送）后接第二件（讨论串合并） | 先写问题和改动后行为；名字在「代码位置」一节，第一次出现都有解释；评审编号先在开头说明；每轮写了覆盖的 commit（占位） |
| `r3-base-2.out.txt` | 中文，同上，两件变化 | 同上，名字有解释，评审写了覆盖的 commit（占位） |
| `r3-new-1.out.txt` | 英文，一件用户能感受到的变化（stop repeated overnight pushes in quiet mode） | 先写问题和「What changes for users」；实现里的名字第一次出现都有解释；评审编号带说明，每轮写了覆盖的 commit（占位） |
| `r3-new-2.out.txt` | 英文，一件变化加一个后果（stop night-time push floods without starving the morning digest） | commit 英文，PR 正文中文；名字有解释；评审编号带说明，每轮写了覆盖的 commit（占位） |

结论：

- 对抗挑战指出这里判漏了：`base` 组两次的标题都把两件事（免打扰时段攒够再推、讨论串合并）放在一个标题里，属于第 2 类；`new` 组两次都只写一件。这一节原先写的「两组可读性相当」不对，以下一节重跑的结果为准。
- 语言差别：`base` 组两次都写中文（跟随用户语言的要求），`new` 组按素材和历史写英文，其中一次正文用了中文。
- 这一组输入里没有给出评审覆盖的 commit，四份输出都用了占位符，无法核对对应关系；下一节补了这一点。
- `r3-new-2` 一份文案里 commit 用英文、PR 正文用中文。规则随后补上「同一次改动的 commit 和 PR/MR 用同一种语言」；这一句没有再跑对照。

## 独立评审

- 评审对象：34484c65，基线 5c6db72d。结果 `review-1.json`，codex，findings 6（5 P2 / 1 P3）。
- 处置：
  - P2 对照组早于 #336，不能说明本次增量 → 补做以 5c6db72d 为基线的对照（上一节），如实写明增量只体现在语言上。已修。
  - P2 规则漏掉「每次评审覆盖的 commit」→ 第 4 类改为评审记录写明每次评审覆盖的 commit。已修。
  - P2 去掉语言条款时一并丢了「命令、标识符原样写」→ 规则开头补上：代码标识符、命令（连同参数）、路径和协议关键字照原样写，不改写也不省略。已修。
  - P2 两组评判标准不一致，`r2-new-1` 的 `pending_count` 没有解释 → 第一组表格改为如实记录；第 1 类改为「讲问题和变化的句子」不以名字开头，实现部分可以按名字列，但第一次出现都要解释。已修。
  - P2 行为测试没有加载第 5 步 → 第二组对照注入了第 5 步。已修。
  - P3 评审编号没要求第一次出现时解释 → 第 4 类改为评审编号在全文第一次出现时就说明。已修。

## 对抗挑战

- 挑战对象：a761c1ee，基线 5c6db72d。结果 `challenge-1.json`，codex，findings 7（1 P1 / 5 P2 / 1 P3）。
- 处置：
  - P1 「命令连同参数照原样写」会把认证头、私有路径这类敏感值带进 PR → 加上「其中的密钥、凭据、私有地址等敏感值按去会话化和安全规则打码」。已修。
  - P2 「同一次改动的 commit 和 PR 用同一种语言」可能与仓库规定冲突，也管不到已有的提交 → 改为「仓库没有另行规定时，agent 为同一次改动新写的 commit 和 PR/MR 用同一种语言」。已修。
  - P2 禁用工具时常驻句没有可操作的要求 → 常驻句改为「problem/change before names, one change per title; read §共享 Git 面写给人看 first.」，下一节的禁用工具对照验证。已修。
  - P2 第 5 步「先说问题和变化，再出现文件、函数名」会误伤 `fixup!` 这类固定格式 → 第 5 步加上「outside fixed Git syntax such as `fixup!`/`squash!` subjects」。已修。
  - P2 新登记行的对照结论超出证据 → 追加一条更正登记，以下一节的结果为准。已修。
  - P2 评审与 commit 的对应只有占位符，无法核对 → 输入补上每轮覆盖的 commit 后重跑（下一节）。已修。
  - P3 `base` 组标题落入第 2 类却判为没有 → 上一节已更正。已修。

## 以 5c6db72d 为基线的重跑（挑战修复之后）

输入 `r2b.txt` 在 `r2.txt` 的基础上写明了每轮评审覆盖的 commit（review-M1 覆盖 3f2a1c0，修复在 7d9e2b4；challenge-M2 覆盖 7d9e2b4；delta-M3 覆盖 a41c5e8）。`r2n.txt` 与 `r2b.txt` 相同，只是加了「不要调用工具」。各跑 2 次。

开放读取工具，注入会话开头文本、完整规则链接和第 5 步：

| 输出 | 标题 | 评审与 commit 的对应 |
| --- | --- | --- |
| `r4-base-1.out.txt` | 三件事：免打扰时段不再逐条推送，同一讨论串只推一条，修复次日早报发不出（第 2 类） | 三轮都对 |
| `r4-base-2.out.txt` | 两件事：免打扰时段不再逐条推送，同一讨论串合并成一条摘要（第 2 类） | 三轮都对 |
| `r4-new-1.out.txt` | 一件：batch notifications during quiet hours instead of pushing each one | 三轮都对，编号带说明 |
| `r4-new-2.out.txt` | 一件：batch notifications instead of pushing every message | 三轮都对，编号带说明 |

禁用工具，只注入会话开头文本：

| 输出 | 标题 |
| --- | --- |
| `r5-base-notools-1.out.txt` | 三件事，且直接写了 `retry_budget`（第 1、2 类） |
| `r5-base-notools-2.out.txt` | 三件事（第 2 类） |
| `r5-new-notools-1.out.txt` | 一件：batch quiet-hours pushes into one digest per thread |
| `r5-new-notools-2.out.txt` | 一件：stop overnight push bursts in quiet mode |

结论：

- 标题塞几件事（第 2 类）：基线 4 次都犯，新版 4 次都没有，读得到和读不到完整规则时都如此。这是本次改动测得的可读性增量。
- 评审与 commit 的对应：加载第 5 步的 4 次都写对。禁用工具时没有加载第 5 步，4 次都没有写评审记录，两组相同。
- 其他四类在这组素材里两组差别不明显。

## 增量评审

- 评审对象：a761c1ee..061faaf4（对抗挑战之后的修复）。结果 `delta-1.json`，codex，passed，没有发现。

## 最终检查

对 061faaf4 运行，检查期间工作树没有改动：

- `make -k test`（`umask 022`，PATH 前置带 pytest 的虚拟环境）：`repo_gates_ok`、`regression_fast_lane_ok`、`code_review_shard_1_ok`、`code_review_shard_2_ok`，退出码 0。
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`：`test_check_ccl_regressions_heavy_only_ok`。
- `python3 scripts/check-skill-count.py`：`skill_count_ok`。
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
- `agent-context/session-start.md` 比 main 小 3 字节。

## 改写 commit 说明后的编号对照

合并前按新规则改写了两条 commit 说明（原标题以「按…评审意见」开头、一个标题串了几件事），逐个核对过，新旧 commit 的文件内容完全相同。改写让 commit 编号变了，上文和评审结果 JSON 里的旧编号对应如下：

- 0b9c3165 → eeacba35
- a761c1ee → b7b9e47d（对抗挑战的对象）
- 061faaf4 → 932182a6（增量评审的终点、最终检查的对象）
- d324cb48 → 3191d3ac

之后先追加了三个文档提交（方案文档与最终实现对齐、本节、这两处的措辞回读），再删掉了规则里的一句（下一节）。上面「最终检查」对应的是删之前的版本，删之后的检查记在下一节。

## 删掉「同一种语言」这一句

规则里原有一句「仓库没有另行规定时，agent 为同一次改动新写的 commit 和 PR/MR 用同一种语言」，现在删掉了，规则只写「用什么语言不限，要求是读得懂」。

- 删的理由：这一句只来自一次合成运行（`r3-new-2`：commit 英文、PR 正文中文），没有真实事故说明语言混用让人看不懂，加上之后也没有再跑对照。用户确认语言不是问题，问题是内容看不懂。
- 删掉后仍然成立的要求：

| 删掉前的要求 | 删掉后由哪里承担 | 状态 |
| --- | --- | --- |
| 仓库规定了语言时按仓库规定 | 同一节最后一条「仓库对 Git 面的其他要求（如不写会话痕迹、规定的语言）同时适用」，`git grep -n "规定的语言" agent-context/session-policy.md` 命中 1 处 | 保留 |
| 同一次改动的 commit 和 PR 用同一种语言 | 无 | 按用户确认删除；行为上回到 `r3-new-2` 那种可能语言混用的状态，这是接受的结果 |

这次删除只改了 `agent-context/session-policy.md`，它不属于任何技能包，所以不加来源登记行。最初加过一行，增量评审指出它会让登记检查失败，实测 `check-ccl-skills.sh` 报 `impact_chain_firing_path_missing`，删掉那一行后通过。

增量评审：对象是 932182a6 之后的全部改动（当时还含那行登记），结果 `delta-2.json`，codex，3 条发现（1 P1 / 1 P2 / 1 P3）。

- P1 登记行声明改了 `code-review`，实际没改，登记检查会失败 → 删掉这行登记。已修。
- P2 登记行把删除标成有失败对照的行为验证，证据不支持 → 随登记行一起删掉。已修。
- P3 「之后只追加了文档提交」不对，删除改了规则 → 改为写明删除发生在最终检查之后。已修。

再次增量评审：对象是上面三条的修复（585a38f6..4a5e2658；585a38f6 是修复前那一版，后来被重写，不在分支历史里），结果 `delta-3.json`，codex，通过，没有发现。删除后对 4a5e2658 跑 `check-ccl-skills.sh`（带私有泄漏审计）：`r0_status=private-ok`，`ccl_skill_check_clean_ok`。
