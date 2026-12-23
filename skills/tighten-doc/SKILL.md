---
name: tighten-doc
description: "润色文档 / 精简文档 / AI 味太重 / 废话太多 / 文档定稿 / 写份给同事的分享 / polish / make shorter；该画时序图还是状态机 / 要不要配图 / 图不对劲 → 内容已定后改措辞、结构和图表，不改事实与决策。内容本身要改 → 对应技能。"
---

# tighten-doc — 文档写作与优化

**目的只有一个：让读者花最少的力气，准确明白作者的意思，并能照着用。** 下面的规则是认出问题的例子，不是打勾清单；没列到但让读者费力或误解的，也要改。措辞和格式规则与目的冲突时，以目的为准；内容归属、事实核验、协作评论、Git 固定要求和交付面回读不在此列，照做不变。

## 五问

### 1. 读者是谁，他最想问什么？

**动笔前先写下这句话（留在工作记录，不进成文）：给谁看；他已经知道什么；看完要决定或做什么；所以他最想问的是哪个问题。** 请求没说就从发送对象推断；推不出，按“没参与、没看过代码的同事”写，不停下来问。

**先判文档类型，再定形态**：读者是在**用一件已存在的东西**（tutorial / how-to / reference / explanation 四模式），还是要**据此决定或执行一件尚未做完的事**（方案·架构 / 调研 / 现状梳理 / 评审 / 计划）。每类的判据、必答节、正文与证据分册、图形态，以及「只标记拆分候选、不自行拆分」的边界，见 `references/deliverable-doc-genre-skeletons.md`。

### 2. 逻辑立得住吗？（先搭好再写句子）

**不要照自己做事的顺序写。** 读者要的顺序正好相反：

1. **一句话回答他的问题。** 要是判断，不是“关于某某的说明”。
2. **用 2–5 条撑住它。** 每条也是一句完整的判断，回答他接着会问的“为什么、怎么做到、所以呢”。同一层的几条要同类、不重叠、不漏，按重要性、时间或组成部分排，只用一种顺序。
3. **每条下面放依据**：事实、数字、条件、例子。
4. **倒过来查**：只看这几条，推得出那句回答吗？没依据的去查，查不到就写明；挂不到任何一条下面的，新稿不写，改旧稿时把 KEEP 的内容另找位置放。

只读标题和每段第一句，就应读懂大意。短文也这样想，只是不分层写。教程按步骤排；参考资料按查找项列全；坏消息可以先讲原因。例子见 `references/writing-judgments.md`（`## 从作者视角改成读者视角`）。

- 结论前置（BLUF / 倒金字塔）：供扫读的 bullet、段落默认以**结论 / 动作 / 主题信息**开头，例子和非结论性背景后置；首句须准确预告本段内容，叙事或推导可按阅读目的组织。**改变结论、适用范围、红线 / NO-GO / 阈值 / 例外 / 责任边界的条件必须与结论同句同屏**，不得后置或塞括号弱化。只重排 bullet/段落内部，不得删除或降级 KEEP 项，执行卡仍按固定骨架排序。
- how-to / reference 默认写成一页纸；标题少而短，不堆括号，不留模板空架子。
- Short sentences, one point per line, enumerations as tables.
- No inline `｜` / pipe-delimited lists (RACI / 分工) — break into bullets or a table.
- **表达形式匹配内容**：一两个数写句子；查数、查规则、比选项用表，限定词照留；差距、走势用图，图题写结论；**图种由主张形态定**（有事件触发→状态机 / 消息序→时序 / 随完成流转→流程）；**画了必须有标题与图例、连线单向且标签具体**；图的画法、加粗和颜色见 `references/figure-and-table-craft.md`。
- Named hyperlinks, never bare URLs: `[真实文档名](url)`. Verify the real title before naming a reference; don't fabricate version prefixes.
- 飞书、Confluence 这类富文本平台要用真实的标题、表格和链接节点，不贴 Markdown 源文；文档引用规则见 `references/writing-judgments.md`。

### 3. 他需要的都在吗，不需要的都去掉了吗？

逐句问：删掉它，读者会少知道什么、做错什么？都不会就删。他还得回头问什么？有就补。进展和结果类文字，他常问：成了没有、能不能用；对我有什么影响；要我决定或做什么、各有什么后果；还有什么没测、没解决、没定。补的事实从素材、代码或来源里找，找不到就写“还不知道”，不猜。

没用的删掉，看不懂的短句写长。他本来就懂或用不上的不解释，同一件事只说一次。

**KEEP（实质，删了就丢掉决定）：** owner · 硬规则 · 完成标准/DoD · 里程碑 · 数值阈值 · the real build-vs-buy decision · severity/consequence rationale ("=资损法律风险 / =假安全 / =刑责风险 / 损失大" — that IS the judgment, keep it). **Word it as severity, never as "死".** The consequence label is KEEP, but the word "死" (资损法律死/刑责死/信任死/组织死) is rejected — reword to 风险高 / 损失大 / 刑责风险 / 信任崩 / 组织级风险. Compression ≠ deleting decisions: before compressing, extract the decided-points checklist (目标 / owner / 硬规则 / 后果论据 / build-vs-buy / DoD / 里程碑 / 最小交付) and verify each survives the rewrite.

**DELETE（废话）：**

1. 元语自证 / doc-about-itself: "这是X不是Y文档", "本文档/本卡…", "读者是…", "别写空话". **最高频的 agent 自插入形态**：给自己新写的段落加的向导式 opener/closer —— "本节只做X", "本页/这里不维护Y", "这张表只是…", "执行时不要只按本页…", 以及自述用途的引用开场（"用于配套《X》…放引用链接"）。读着像帮读者，其实是 元语自证 + 废话；删掉让内容自己站住。发布任何**你自己写的**段落前，先扫它的开场/收尾句是否是这一类——这正是"我把信息写对了"之后还残留、要读者来挑的废话。（承载真实决策/边界/受众约束/例外/后果的开场不算，删的是只描述"本节存在/本节是什么"的句子。）
2. 翻旧账 / blame: "没人跟全空", "证据：…当初也写过".
3. 修辞尾巴 / 口号 used as a closer: "…= 没解决", "做得再全也…", "上线≠X" as a rallying shout.
4. 无动作语气词: "周会点名" (doesn't say who / when / what) — replace with the real mechanism.
5. 无谓条件前缀 / 连接: "…时", "节奏跑不动时", "总之", "换句话说", "值得一提的是".
6. 重复: a heading restating the table's column names; a clause duplicated in another section. **Index docs especially**: define each term/role exactly once — later sections reference, never re-explain. When a line is challenged, first check if its content already appears in another section; keep only the delta. Aggregation / cross-cut / "references" sections are the prime filler suspect (they compress per-card content into slash-soup that also duplicates the cards) — collapse to a plain short gate list or delete. 斜杠堆、子集并列、跨节正反复述、图文双写、表行粒度按 `references/writing-judgments.md`（`## 隐蔽重复与表格行粒度`）判留删。
7. 病句 / bulk-replace artifacts: e.g. "一键回退排障手册" (missing separator).
8. 自造版本号或前缀: never invent "v7 战略文档" — verify the real title first; a `_v1` filename ≠ the doc title.
9. 编辑性括号副标题: "（按对的赌注不折中）", "（诚实校准）", "（怎么算通过）", "（含…前置底座）".
10. 画蛇添足的解释尾: "中途不换手", "（DoD）" tacked onto an already-clear line.
11. 假目标: a 目标/DoD cell that is a bare verb with no object or threshold ("V1 修完 + V2 决议", "止血/打通/完善", "韧性补齐"). Not filler-to-delete but filler-to-fix → rewrite as a falsifiable DoD traced to the owning card (never invent a threshold); if the real DoD lives in that card, replace with the pointer "见〔X 域卡〕". If the cell references an undefined term (e.g. "V2"), trace it to its definition point and either inline-gloss it once so the cell is self-explanatory, or point to the card — a reader having to ask "X 是啥" means the cell failed.
12. 会话视角泄漏：句子立足于写作会话而非文档；**必须先读 `references/session-vantage-leakage.md`，逐项走完 8 类：死会话 / PR-stack / 变更史与无锚点 / 评审编排 / 辩护 / 推导账 / hedge / 工作语言**；HEAD-reader 可解？存事实、删过程；勿删稳定版本、issue、抑制理由、反事实钉、实测。
- If one sentence says it, don't pile modifiers.
- Process self-justification stays in chat, never in the file.

### 4. 每句话他读一遍就懂吗？

| 读者卡在哪 | 怎么改 | 例子（事实取自素材） |
| --- | --- | --- |
| 内部叫法、做事时起的名字、缩写 | 换成说明它做什么的白话，不再带原词；正式名称（字段、协议、按钮）保留，第一次出现时解释 | “冷启走兜底桶”（素材：无个人记录者看热门）→“没有记录的人会看到热门内容” |
| 省掉了主语、动词、对象或原因，只剩一串名词 | 补全谁对什么做了什么 | “撤回不再带走草稿”→“撤回文章时，作者没发布的修改会保留，以前会被删掉” |
| 只报动作或状态 | 写明结果，以及能不能用 | “导出测试没跑”→“导出还没测，不能确定可用” |
| 只有数字或指标名 | 写明量的是什么、和什么比 | “查询 P95 4s→1s”→“95% 的查询在 1 秒内返回，以前是 4 秒内” |

- One name per concept throughout，含里程碑里的单位；must-keep 名称多而分散时才另设术语表。改写时新句用词不得高出原文水位、抬高读者门槛。查漂移的方法见 `references/writing-judgments.md`。
- 歧义代词消歧：它 / 它们 / 其 必须先有名词、后有代词，指代名词离得远或中间插入另一名词就直接重复名词；指示词 这 / 那 / 该 / 此 要么换成名词，要么后接名词（「这会拖慢构建」→「这次全量扫描会拖慢构建」）。
- 句子要接得上：说得出每句、每段怎么从上一句、上一段来的，说不出就补联系或挪位置；要强调的放句尾。
- 改写句子层（主动语态、肯定式、具体化、删冗词、从句、强调位、分词歧义）时，必须加载 `references/writing-judgments.md`（`## 句子层精简细则`）。
- 清除 AI 腔、广告腔、宏大意义词、动词堆砌、模糊归因或套路结尾时，必须加载 `references/writing-judgments.md`（`## 中文自然表达细则`），保留用户认可的紧凑表达且不引入创作向技巧。

### 5. 意思变了没有？

拿成文和原文逐项对：数字和单位；条件、例外、适用范围；“大约、预计、可能、原则上”这类程度词；计划、正在做、已完成；测过还是没测；已定还是没定。原文没有的结论、承诺、日期和原因不加；换白话、加解释时也不编，素材没说清的叫法照用原词。用户只要求改错别字、病句或格式时，只改那几处，其他句子一字不动。

- **断言写到证据等级为止。** 交付结论严格区分「来源明确陈述 / 有证据支持的推论 / 作者判断」三态。改写任何断言的口气、措辞或主张状态前，以及调整代码块、枚举、表格列、内部引用、标题与文档族结构前，必须读 `references/writing-judgments.md`（`## 交付形态与结构细则`）。
- **外部基线 / 标准值入文档 = 独立标注 + 命名来源 + 内部门（若有）仍权威。** **评自己的稿是这条的另一半**：**评自己产出的文档的可实测呈现属性（加粗密度、句长、结构层级）时，或为可发现性词汇（包 / 仓库的 `description`、`keywords`、tags / topics、搜索面标题词、产品定位名词）选词时**，先按事先冻结的抽样框取同体裁公开样本建实测基准，再下判断 / 选词——**这两类只是已知实例：其他属性只要问的是「相对同类如何」且有同体裁公开样本，同样适用，不得因没被点名就放过；但内部验收门、硬限额与对错 / 安全的直接核验照门判、不记「未对标」；**门里若含「同类怎么做」的前提，它仍欠本条****；**引用外部基线或评自己的稿，都先读 `references/self-benchmark-baseline.md` 并照它执行**。

## WORKFLOW

- **每次调用都必须先读两份细则，不按场景挑**：动笔前读 `references/writing-judgments.md`（DELETE / FORM / 句子层 / 中文自然表达的细则与词表）；报完成、宣布「已优化 / 脏扫 0」、发布、同步、commit、push，或对已定稿交付物做后续修订、重生成同步、读者版/工作版拆分前，读 `references/closeout-reread.md`（7 项 closeout checklist 与全量清扫）。

0. 读者批注：判根因类、全文修同类（`references/annotation-driven-revision.md`）。
1. 写下第 1 问的回答；extract the decided-points checklist from the current text and its source material.
2. 先按第 2 问搭逻辑，再按第 3、4 问写，keep everything in KEEP.
3. 按第 5 问逐项对照；confirm every decided point still present.
4. 忘掉素材和会话，当自己是第 1 问写下的那位读者，只看成文读一遍：在哪个词、哪句话会停下来问或误解？逐处改掉；只改错字时不动别处。Dirty-scan = 0 (no internal codes / agent names / meta / Day-Week tokens, no bare-URL refs, no AI腔/广告腔/假深度, no `｜`). A keyword grep is a **fixed-token prefilter, not sufficient** — 元语自证 / 修辞尾 / 废话-prefix / 跨节重复 aren't fixed tokens, so dirty-scan-0 needs the grep **plus** a human read against the DELETE/FORM rubric; never claim "脏扫 0" from grep alone.
5. Push back, respecting the COMMENT-SAFE rule.

- **Global boilerplate-strip + retitle = per-card guarded, never a blanket `replace` fallback.** When deleting a globally-duplicated line and retitling its section across N docs: (1) check the line isn't that doc's *substance* — boilerplate in most docs may be the entire point of one; (2) compute what remains in each doc and title the section for **all** remaining sub-blocks, not just the first; (3) exclude any doc the user flagged as do-not-touch.

When the user probes sentence-by-sentence ("这是废话么 / 什么意思 / 能精简么"), answer per this rubric, give the tightened version, and apply it — don't ask permission unless the comment-safe red line is triggered.

## COMMENT-SAFE EDITING (hard rule)

Never destroy collaborative comments. Before editing a collaborative doc, fetch its real title and count comments.

- 0 team comments on a doc you own: full overwrite can be safe after title/body checks.
- >0 team comments: do not overwrite the whole doc. Use a platform-safe targeted edit, or return a read-only audit for the user to apply.
- **A restructure that deletes, renames, merges, or reorders a section must re-resolve every internal reference that points into the changed area.** A removed or renamed target leaves an `[title](#anchor)`, a "见〔X 域卡〕", a "see the Y section", or a numbered cross-reference **dangling** even when its own text is untouched, and a moved KEEP/decided-point a pointer no longer reaches is a silent drop. After a structural edit, list the document's internal cross-references/anchors and confirm each still resolves to a present target; repoint or remove otherwise.

  - **Inbound references must be re-resolved too — that half is what link checkers miss.** Other artifacts name the section too, including non-Markdown files a doc linter never opens (scripts, CI configs, Makefile help, code comments), and link checkers miss prose pointers and `#fragment`s. So on any heading you delete or rename, run `git grep -F --untracked -- "$old_heading"` repo-wide, then repeat for its **anchor slug** (`install-and-update`) — an anchored link carries the slug, not the heading text. `-F --` keeps a `-`-leading heading from parsing as an option; `--untracked` keeps a new unstaged file from reading as clean. Read the exit code: `0` = repoint the hits, `1` = clean, `≥2` = the scan failed and proves nothing. Neither pass sees a paraphrase — that needs a read.
- If changing a quoted/commented string, preserve anchors deliberately or delete/re-add only your own comment at the new text.
- After any comment-affecting edit, re-list comments and verify anchors/count; do not infer safety from substring search alone.
- For Feishu/Lark commands, range updates, overwrites and cross-doc renames, load `references/comment-safe-feishu.md` before editing.

## When to use

Use any time you rewrite, tighten, polish, or finalize a doc someone else must read, after owner and scope are clear: strategy, plan, spec, task card, runbook, release note, or collaborative doc.

Three modes:

- Draft: after the owner skill has settled the substance, turn rough intent, notes, meeting output, or task context into a readable first version. Route to an owner when substance is unsettled and the type matches an installed owner skill: spec/standards/guideline -> `product-rd-workflow`, test cases -> `test-artifact-management`, release or test-handoff document -> `release-doc-writer`, architecture -> architecture skill, code/correctness -> stack/review skill. For new standards/spec authoring, `product-rd-workflow` is the single entry; the hand-back marker is product-rd `owner-ready` with authority statement, doc-family layer, and enumeration evidence — after that, finish wording here. If that marker is absent for a standards/spec artifact, polish only locally and mark `pre-owner blocked` (share/publish gate below). Standalone non-spec artifacts without family references skip it. If no owner skill is installed or reachable, draft from the charter plus user/session-supplied substance — never invent substantive decisions; they stay owner/user-provided. 多轮文档先锁 charter：`references/doc-charter-first.md`
- Rewrite: restructure an existing doc so decisions, owners, gates, and next actions are easier to scan.
- Tighten: remove filler, duplication, AI tone, meta narration, and over-long sentences without deleting decisions.

For spec/standard/guideline artifacts, the `pre-owner blocked` marker rule applies to all three modes — do not share/publish until the owner marker exists; local wording polish must preserve the blocked label.

Before sharing, syncing, committing, or publishing a concrete deliverable artifact, run Tighten mode by default. Do not ask the user whether to optimize unless the edit would change a substantive decision, remove required detail, or risk collaborative-comment loss. A request to write a template, SOP, report, checklist, Feishu/Lark doc, task card, or launch material already includes the optimization pass after the owner skill has settled the substance.

- Git text: commit and merge messages, PR/MR titles, descriptions and comments are reader text too, written for someone who has seen neither the code nor the session. Before committing, opening or editing a PR/MR, or posting a comment, reread the exact text once against `agent-context/session-policy.md`「共享 Git 面写给人看」 (the Git-only requirements), the DELETE list and the reader-blocker item in `references/writing-judgments.md` (`## 交付形态与结构细则`). The title says in plain words the one change and what behaves differently; independent changes become separate commits, or a summary title with the changes listed in the body. The body says what was wrong and what behaves differently now before any implementation detail, file or check name, and neither the title nor a sentence about the problem or change leads with an internal name. Replace every term that reader would not know with plain words: names coined during the work, function or field names, internal check or process labels, abbreviations, working-language fragments; a gloss beside the term does not count as a replacement. Keep the original only where the text must stay verbatim (what `session-policy.md` requires verbatim, fixed Git syntax, review ids) and explain it at first use. Explain every review id at its first use, whatever it looks like. For these texts this bullet replaces WORKFLOW: do not load the closeout reread; apply DELETE 12 except its classes 2–3, since a commit or PR is where the change story belongs, and apply its class 4 everywhere except the review record: first move the review list to the end of a PR/MR description, and leave a commit body that a handoff flow names as its record intact, never deleting either; keep the ids the delivery flow requires (each review with the commit it covered, verification commands verbatim) through the dirty-scan.

After multi-round edits that added, restructured, or changed reader-facing prose or meaning, always run the Tighten mode before sharing or publishing; rounds of only exempt trivial edits (typo/link/format) may record that exemption instead. **就地编辑线上文档没有「发布前」这一刻**，触发点顺延到最后一次写操作之后。查法见 `references/closeout-reread.md`。

**技术 / 参考文档：form 优化 ≠ 内容已核。** 本轮**新增 / 改写 / 发布**了可对源码核验的承载性技术断言（API 签名、env 行为 / 优先级、字段 / label 名、默认值），**且一手源用户已给、在当前工作区可得、或用户明确授权查证**时，还要对一手源码（SDK / specs / fixtures / 可跑命令）核一遍。核出不符：**仅 source-literal 的 typo / 名称 / 默认值笔误**可直接照证据改；**会改动 substantive contract / decision 的**只标 discrepancy / pending 交 owner（stack / review skill）。源不可得、超出本轮范围、或只是轻量润色：只做 form 并声明「形式已优化、内容未核」，不得裸称「文档已优化 / 准确」。

## 执行卡与交付面

- 生成、修改或审阅执行卡／域卡前，必须先读[执行卡精简范式](references/execution-card-patterns.md)，按其中的骨架与前提被拒重推流程执行。
- **Applicability guard — this 范式 is ONLY for 执行/域卡.** Do NOT apply it to: a **spec** (the detail IS the deliverable), an **ops runbook/playbook** (steps are the value), a **strategy doc** (WHAT/WHY/WHEN, different purpose), or an **index doc** (rule there is define-once + cross-section dedup, not altitude-strip). For those, stop and ask scope instead of auto-processing.
- **交付面：改完 ≠ 交出去（投放 / 退役 / 导出保真）。** 远端副本、附件、导出件和历史上的同名产物都是要交付的面。逐面判定，未判定不得报「已更新 / 已同步」：**①投放与定位都要回读远端、不认本地动作**——核到本轮的可识别标志才算已投放，放进多级容器的另核落点；发布面有机器校验器就在回读后跑，失败即返工，人读照跑。**推不上去是 blocked 不是「不投放」**，有 blocked 面或待安全处置面即不得报已同步。**②当前版给稳定入口，旧版退役只用可逆做法，本条不授权删除**；**被要求删除**的面单标 `待安全处置` 转出给安全 / 法务 / 内容 owner，与投放类 blocked 分开列，其结案前不得报已同步。**③交互源导成静态图前全部展开再导**，导出后对照交互源清点承载性实体。四态定义、定位判据、绕过路径和转出规则见 `references/delivery-face-closeout.md`。

## CROSS-MODEL / CODEX CO-REVIEW CAVEAT

Cross-model agreement is a recommendation, not a decision: take only rubric hits, reject every 口语化→书面 rewrite and any re-expansion of a deliberately terse line, present its output verbatim, state what you took/rejected and why — `references/cross-model-co-review.md`.
