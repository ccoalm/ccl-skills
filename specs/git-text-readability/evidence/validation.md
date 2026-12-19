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


## 可读性只放 tighten-doc

用户指出 PR 正文「表达不是人话」，又问规则是不是加错了。核查结论：加错了地方。

- `session-policy.md` 列的五种写法，tighten-doc 基本都有：结论先说、标题只写要点、内部名字和缩写首次解释、第 12 项里的「评审过程」一类。
- tighten-doc 对 commit 和 PR 只对照 `session-policy.md` 回读，并跳过第 12 项，等于把自己最该查的部分关掉。
- 这一轮的 PR 正文写的时候没有加载 tighten-doc，满篇只有写的人懂的词（豁免表、lane、基线、素材、触发点）。这是本次的事故基线。

改法：

- tighten-doc 的 Git text 条接管可读性：标题只写一件事；正文先写问题和改完的行为；读者不认识的词要换掉或首次解释；第 12 项除 2、3 类外照查，第 4 类（评审过程）在 PR 正文末尾的评审记录以外照查；另对照 `writing-judgments.md` 的读者障碍条。
- `session-policy.md` 只留 Git 面特有的要求：标识符和命令原样写（敏感值打码）、评审记录的位置、固定格式、评论、仓库的其他要求；可读性交给 tighten-doc。
- 会话开头那句改为「一个标题只写一件事；写之前用 tighten-doc 的 Git text 条回读」；开 PR 前的收尾步骤第 5 步要求每次 commit（含第 3 步的候选提交）和开或改 PR 前先做这次回读；`AGENTS.md` 同步。

删掉的五种写法搬到了哪里（每个承接句在 `skills`、`agent-context`、`AGENTS.md` 里各命中 1 处）：

| 原来在 `session-policy.md` 的要求 | 现在的位置 | 状态 |
| --- | --- | --- |
| 标题一句话说清改了什么；第 2 种「一个标题塞几件事」 | tighten-doc Git text 条「The title says in plain words the one change」「independent changes become separate commits」 | 搬到 tighten-doc |
| 正文先写问题和变化；第 3 种「按文件罗列实现条件」 | 同条「what behaves differently now before any implementation detail」 | 搬到 tighten-doc |
| 第 1 种「拿内部名字当主语」；第 5 种「缩写和检查名不解释」；评审编号首次出现要解释 | 同条「Replace every term that reader would not know with plain words…internal check or process labels, abbreviations」「Explain every review id at its first use」 | 搬到 tighten-doc |
| 第 4 种「记过程不记结果」 | 同条「apply its class 4 everywhere except the review record」；评审记录放末尾并写明覆盖的 commit、commit 不抄评审记录仍在 `session-policy.md`「评审记录：」 | 拆开：写法归 tighten-doc，位置要求留在原处 |
| 标识符、命令原样写，敏感值打码；固定格式；评论；仓库其他要求 | `session-policy.md` 原处 | 保留 |

行为对照（`t3-*`）：输入是这一轮最初的 PR 正文（`t2-input-pr-body.md`），提示 `t3-prompt.txt`。两组各用自己版本的仓库导出（c46e83cd 和本次改动），系统提示附该版本的 tighten-doc SKILL.md，只开放 Read，`claude -p`（external），`--safe-mode`，各跑 2 次。

| 输出 | 版本 | 读了哪些检查细则 | 改后正文还留着的词 |
| --- | --- | --- | --- |
| `t3-base-1.out.txt` | 改前 | 没读 `writing-judgments.md` 和 `session-vantage-leakage.md` | 豁免表、触发点、基线、素材、脚本名、小 3 字节 |
| `t3-base-2.out.txt` | 改前 | 同上 | 豁免表、lane、触发点、基线、素材、脚本名、小 3 字节 |
| `t3-new-1.out.txt` | 改后 | 两份都读了 | 豁免表、触发点、基线、素材、脚本名、小 3 字节 |
| `t3-new-2.out.txt` | 改后 | 两份都读了 | 豁免表、触发点、基线、素材、脚本名、小 3 字节 |

结论：

- 改后版本会去读两份检查细则（2/2），改前不读（0/2）。
- 改后正文留下的词两组差不多；多数是加了解释而不是换成白话。这次改动的作用是去掉重复、让检查真的被读到，单看这份输入文字质量没有明显提升。
- 开 PR 前收尾步骤那一句只有事故作为基线，没有跑对照。
- 早先一组对照（`t2-*`）把两份细则直接塞进系统提示，两组都看得到，测不出差别；`t3` 改为只给技能文件、让 agent 自己读，更接近实际使用。

触发对照（`t4-*`）：输入 `t4-prompt.txt`（与 `r2b.txt` 相同，要求直接给出 commit 和 PR 文字），系统提示是该版本的会话开头文本和开 PR 前清单（第 1–5 步），只开放 Read，各跑 2 次。看 agent 会不会自己去读 tighten-doc。

| 输出 | 版本 | 读了的文件 |
| --- | --- | --- |
| `t4-base-1.out.txt` | 改前 | 无 |
| `t4-base-2.out.txt` | 改前 | `session-policy.md` |
| `t4-new-1.out.txt` | 改后 | 无 |
| `t4-new-2.out.txt` | 改后 | `skills/tighten-doc/SKILL.md` |

改后 1/2 去读了 tighten-doc，改前 0/2。样本很少，提示里「我直接贴，只输出这三样」也会让 agent 少读文件；这只能说明改后的提示能触发读取，不能说明多数时候会。

独立评审（`review-3.json`）：对象 c46e83cd 之后的本次改动，codex，6 条发现（4 P2 / 2 P3）。

- P2 会话开头那句去掉了「先写问题和变化」，不能调用工具时就没有这条 → 恢复为「problem/change before names, one change per title; reread via tighten-doc Git text first」，文件比 main 小 5 字节。已修。
- P2 「首次解释」放过了以内部名字开头的标题 → tighten-doc 那条加上「标题和讲问题、变化的句子都不以内部名字开头」。已修。
- P2 `t3` 改后两次都把评审记录留在「剩余风险」前面，改前两次都挪到了末尾 → 记为观察到的退步：两个版本的 `session-policy.md` 都写着评审记录放末尾，只是改后版本的 agent 没照做；样本 2 次，暂不改规则。延后。
- P2 收尾步骤那一句没有跑过对照 → 补了上面的触发对照：改后 1/2 读了 tighten-doc 的 SKILL.md，但没有接着读它指向的规则和两份细则，任务也只是起草文字、没有真的提交或改 PR。部分处理，证据仍然很弱。
- P3 计数没有区分「换掉」和「加了解释」→ 已在 `t3` 结论里写明多数是加解释；不再细分。延后。
- P3 证据文件里的行尾空格和文末空行会让按改动选测试的工具在预检时停下 → 已去掉，`git diff --check c46e83cd` 通过。已修。

对抗挑战（`challenge-2.json`）：对象是修完上面几条后的版本（c46e83cd 之后的本次改动），codex，6 条发现（全是 P2）。

- 交接流程指定 commit 正文为记录处时，第 12 项第 4 类会删掉其中的评审记录 → tighten-doc 那条写明：这种 commit 正文原样保留。已修。
- 评审记录不在正文末尾时，可能先被当成过程叙述删掉 → 写明先把评审记录挪到末尾，两处都不删。已修。
- 旧规则要求评审编号首次出现就解释，新规则交给判断 → 要解释的词里加上评审编号。已修。
- 标题只要求「一件事、白话」，没要求说清改完有什么不同 → 改为标题用白话说清这一件事和改完有什么不同。已修。
- 不能调用工具时，没加载过 tighten-doc 的 agent 只剩会话开头那句 → 延后：把整套检查抄回 `session-policy.md` 就是这次要去掉的重复；`session-policy.md` 同样要靠读文件才能看到，开头那句仍保留「先写问题和变化」和「一个标题只写一件事」。
- 触发对照不足以说明回读真的会做完 → 同上一条评审的处理，已改为部分处理。

挑错之后的增量评审（`delta-4.json`）：对象是上面四条修复，codex，2 条发现（1 P2 / 1 P3）。

- P2 评审编号只是列在「读者可能不认识的词」里，仍由 agent 判断要不要解释 → 单独写一句：每个评审编号第一次出现都要解释，不管看起来多直白。已修。
- P3 上面「搬到了哪里」表里引用的原文，改写后对不上了 → 表里的引用改成现在的原文。已修；复核命令见下。

复核（后来「换掉或解释」改成「换成白话」，表里引用已同步）：对表里每句引用跑 `git grep -c -F -e "<引用>" -- skills agent-context AGENTS.md`，6 句各命中 1 处。

这一节的三次评审分别看的是本地提交 8a443bf0（独立评审）、ff3b5d86（挑错评审，含独立评审的修复）、345dc26b 相对 ff3b5d86 的差异（增量评审）。这几个提交没有推送过，最后和增量评审的修复一起合成了一个提交推上去，所以分支历史里只有合成后的那一个。

仓库的路径引用检查（`scripts/check-spec-references.py`）要求反引号里以 `specs/` 开头的路径必须存在。为通过它，两份原始输出各改了一处写法，内容不变：`t2-base-1.out.txt` 第 86 行的通配路径去掉了开头的 `specs/`；`delta-4.json` 里带行号的引用把行号移到了反引号外。


## 行话要换成白话，不能只加解释

上面几组对照里，agent 遇到读者不认识的词，几乎总是在旁边加个解释，词本身留着，读起来仍然费劲。tighten-doc 那条原来写「换掉或解释」，现在改为：读者不认识的词换成白话，旁边加解释不算换；只有必须照原样写的东西（`session-policy.md` 要求原样写的代码标识符、命令、路径和协议关键字，Git 固定格式，评审编号）保留原文，并在第一次出现时解释。

对照（`t5-*`）：设置同 `t3`，输入同为这一轮最初的 PR 正文。`cur` 用改前的提交（6d8a78fe），`try` 只换了这一句，各跑 3 次。数改后正文（代码块里的那份正文，不含正文外的补充说明）里还剩的行话（豁免表、lane、触发点、基线、素材、私有别名审计、小 3 字节、对照）：

| 版本 | 第 1 次 | 第 2 次 | 第 3 次 |
| --- | --- | --- | --- |
| `cur`（换掉或解释） | 12 | 13 | 12 |
| `try`（换成白话） | 11 | 10 | 9 |

- 改后 3 次都比改前少；「基线」在 `try-3` 里换成了「旧版取 #336 合入后的版本」。
- 「素材」「对照」「豁免表」在两组里都基本留着，agent 把它们当普通词。改善是部分的，不是解决。
- 副作用：`try-1`、`try-2` 改写时把评审记录里的新 commit 编号说成了改写前的旧编号，事实写错了。只数行话发现不了这类错误，改写后仍要核对事实。
- 原始输出里以 `specs/` 开头、在仓库里不存在的路径去掉了这个前缀，原因同上一节；存在的路径原样保留。

增量评审（`delta-5.json`）：对象是 6d8a78fe 之后这一句的改动，codex，6 条发现（5 P2 / 1 P3）。

- P2 只保留「这次改到的代码名」，会让没改到的字段名、协议关键字被换成白话，和 `session-policy.md`「照原样写」冲突 → 改为必须照原样写的东西一律保留原文。已修。
- P2 评审编号可能被当成内部叫法换掉 → 同上，评审编号列入保留原文。已修。
- P2 `fixup!` 这类固定格式里的原标题可能被改写 → 同上，Git 固定格式列入保留原文。已修。
- P2 计数把正文外的补充说明也算进去了，改前的数字偏高 → 只数代码块里的正文，改前改为 12/13/12。已修，登记行同步。
- P2 改写把新旧 commit 编号说反了，计数发现不了 → 写进上面的副作用。已记录，规则不改。
- P3 存在的 `specs/` 路径也被去掉了前缀 → 只去掉不存在的，存在的恢复原样。已修。

## 第二次改写 commit 说明后的编号对照

按「标题不用只有写的人懂的词、不讲评审过程」又改写了 4 条 commit 说明（第一个提交和 3 个只改验证记录的提交）。第一个提交一改，后面所有提交的编号都变了；逐个核对过，每个提交改写前后的文件内容完全相同。上文、评审结果 JSON 和早先的对照表里出现的编号，对应如下：

- 34484c65 → 96621db2
- eeacba35 → e44bbcc9
- b7b9e47d → ed8a8bec
- 932182a6 → 77936628
- 3191d3ac → b7bc081e
- aafa9123 → 74ec0eb4
- 49ab43eb → 61fc7043
- 3f942555 → c6ebcca7
- 52ab9462 → 1b7debde
- 4a5e2658 → 73d0abf3
- c46e83cd → bf35aa5b
- 6d8a78fe → 74aaed2d
- 2389cc6e → 840d8a7e
