# 收尾回读：触发点、证据、语域漂移

`SKILL.md`「After multi-round edits…」那条的展开。触发与硬判据在那条，这里放执行细节；两处冲突以 `SKILL.md` 为准。

## 触发点

- 默认触发点是**分享 / 同步 / 提交 / 发布之前**。只含 typo / 链接 / 格式这类豁免小改的轮次，记豁免即可。
- **就地编辑线上文档（协作文档、wiki、已发布页面）没有「发布前」这一刻**：每一刀落地即发布，读者随时可能正在读。触发点顺延到**最后一次写操作之后**：收工前必须把整篇（或受影响那一面）整体回读一遍。
- 「逐刀都很小」不是跳过的理由。**逐刀都对 ≠ 整篇读着对**：重复、术语漂移、语域漂移都是跨刀才显形的缺陷，只有整体回读能看见。

## 这一遍要拿出的证据

按 rubric 回读受影响的交付面：重复（含你自己本轮早些时候改出来的**同内容换面孔**）、一坨、术语漂移、语域漂移、cell-fits-column。

回读后记下五项：

- 回读的是哪一面。
- 自上次整体回读以来动过的块——这是**扫描范围的下限不是上限**，含义被这轮改动改变的小节也要进来。
- 是否命中 `SKILL.md` 里的整卡 / 全家族扫描触发条件。
- 查出的缺陷，或明确写「无」。
- 范围如果停在动过的块，写清为什么。

## 不能顶替它的三类东西

写的时候逐条守 rubric、收尾只跑 grep（半角 / 残留词扫描）、以及实质性内容评审——这三样**单独或加在一起都不算**这一遍的证据。

反复踩的就是把它们当等价证据，然后把自己改出来的重复发出去——那正是整体回读一眼能看见的东西。

## 语域漂移：改写场景里最高频的自引入缺陷

给已有文档做修订时，新写的句子用了比原文更专业的词，读者门槛被你抬高了。病根是编辑落笔用的是**自己的词库**，不是宿主文档的词库；原文越是刻意写成大白话，越容易被抬高。

查法：

- 必须把本轮**新写的句子**单独拎出来单独看，不混在整篇里读——混着读就看不出是谁的词。
- 逐个术语查它**在改动之前的文本里**出现过没有；不得拿改完的文档做对照，否则新词自己就在里面，永远查不出候选。没出现过的就是候选。
- 每个候选必须二选一：换成原文已经在用的说法，或当场用一句白话把它解释掉；原样留着不算处理。
- 收尾只读新句：读着**不像原文同一个人写的**，就是漂了。

指针型改写同样受这条管——写「按 X 执行」而不抄数值时，称呼那份 X 要用原文已有的说法，别换成你自己的行话。

## 交付前 closeout checklist 与全量清扫细则

**交付前 closeout checklist（阻断项索引，不是通过证书）。** 报「已优化」仍需跑完 Workflow 1-4 + KEEP / decided-point 保全 + 下方 closeout-sweep 全量；本清单只把高频阻断项收敛成可判定的最后一道闸，逐项标 ✓ / N-A、任一未过即不得报已优化（每项指向下方 / FORM 的 canonical 规则，不在此复述全部语义）。发布、同步、commit 前离开生成态，把改过的块当"刚被粘进来"逐行读一遍再判：

1. **callout / 图内文字 = 一个要点**：无多点密块（一坨）就拆或降正文 / 表；图的形态项过 `figure-and-table-craft.md`。
2. **按 `SKILL.md` 的五问走完一遍**，换成目标读者只看成文，没有要停下来问、会误解的地方（只改错字的请求只核对改动处，不动别处）；读者不认识的内部叫法、管理 / 业务 jargon 已换成白话（协议 / API / 字段 / 契约名 + 用户认可的紧凑 `/` `+` 枚举保留；保留项里读者不熟的首次解释）。
3. **编号连续、父子号同步**；族内同义术语 / label 漂移**全族扫 = 0**。
4. **图 ↔ 文字无双写**（图承流程、文字留 KEEP 项）；外部基线 / 标准值独立列 + 命名来源，门权威按「外部基线」条（有内部门则其为准，无则标清来源不杜撰）。
5. **comment-safe**：协作文档先取真实评论数，> 0 则定向编辑不整篇 overwrite + 改后复核锚点 / 条数；N-A 仅限非协作 / 本地件或已取 comments = 0。
6. **脏扫 = 0**：grep 固定 token + 逐行 standalone-paste 人读（元语 / 修辞尾 / 跨节重复 / 假目标非固定 token，grep 会漏）。
7. **交付面逐面判定**（走枚举，不是单个 ✓）：先列出本交付物的**全部**面——远端副本 / 各附件 / 各导出件 / 历史多代产物，列不出面的清单等于没跑——再逐面标**四态之一（互斥、不叠加）**：已投放（带回读到的标志，只写「已上传 / 命令成功」不算）/ 授权不投放+理由 / blocked+补救+下一步 / **待安全处置**（命中删除要求即**替代**前三态，单独列不并进 blocked 或待投放；触发为客观命中——凭据 / 受删除请求约束的个人信息 / 已判定有害的错误说明——或有权 owner 的删除决定，拿不准按命中处理并问 owner）；多代并存另标当前版入口与退役方式；有交互源导出的另标已全展开再导并对照清点。**有 blocked 或待安全处置面即不得报已优化 / 已同步。** 三态定义、各自的绕过路径与转出规则见 `delivery-face-closeout.md`。

本清单是可判定下限，不替代下方 closeout-sweep 全量（改后重扫早期类、长散文转 bullet / 编号等）；用户还能单 paste 挑出同类缺陷 = 清单未真跑，是 firing 失败，不是"reactive 再补一处"。

- **Review-completeness gate — a reactive single-point pass is not "optimized", and "脏扫 0" from it is a false claim.** When a converged reference card already exists in the family, optimizing a sibling means a **systematic full-card audit against that reference skeleton + the entire rubric in one pass**: scan every section for the same defect classes the reference already shed (RACI/owner-枚举, 阈值机制 owner-detail, jargon/英文 token, 跨节重复, run-on `+`/`、` mega-lines, 元语/why-wall) and fix them all at once before reporting done. Do not declare 已优化/脏扫0 while the user can still point at same-class defects you didn't sweep — that recurring "你不认真看么" is the compliant-but-weak defect. Proactively de-jargon for the product/biz/exec reader; do not wait to be asked "这是什么/看不懂" line by line.
- **A jargon term/label rename is a family-wide sweep, not per-card.** When plain-ifying a term or label that recurs across sibling cards (a gate name, a status word, an acronym), rename it across the whole card family in one pass and residual-scan the old term = 0 across all family cards; renaming only the card in hand causes intra-family term drift.
- **Standards-family dirty scan must include cross-doc drift terms.** For R&D standards, scan all sibling docs for old jargon, plain-text doc references, and bulk-replace artifacts before reporting done. Typical Chinese team-doc cleanup terms include `owner`, `deadline`, `runbook`, `Bitable`, `lockfile 未漂移`, `有限值`, bare quoted sibling titles, and spacing artifacts like `负责人 和` or `截止时间 和`. Preserve true protocol/field names when they are part of the technical contract, but rewrite management/action wording into reader-facing Chinese.
- **Full-pass ≠ token-pass — every audited line must be parsed as if user just pasted it standalone.** Full-card R1 / "逐行修改" / "整文档优化" 都让 attention 摊薄 across N lines → pattern-match 过快 → token-level defects 经常漏：同义词堆（"宁过度拒答不越界" + "不按比例" + "0 容忍" 三处同 threshold）、paren 重述前句（"AI 只读、只建议、只生成草稿" 第 3 项是 "只建议" 的子情况）、reorder 后 ordinal 错位（序换 "A 改为 B" → "B 不是 A" 但 "前者" 仍指 A）、单 sentence 内正反复述（"须给路径，不得只否决不给出路"）、severity paren 与 sibling rule verbatim subset（红线 L1 severity + 五前置 L2 同句）。规则：full-pass 每行必跑 standalone-paste-parse — 每 token 检 redundancy / 每 paren 与前句配对扫 echo / 每 "前者/后者/前一项" 在 reorder 后追位 / 每 sub-list 与 cross-section verbatim subset 配对查 R2 ladder。声明 "R1 clean" 而 user 单 paste 即可挑出问题 = evidence-depth overstatement；下一句 single-line paste 必破。
- **New drafts don't escape the rubric.** Any newly-drafted content during this workflow — premise-rejection re-derive, doc split / new sub-card creation, family-wide refactor, or skeleton-from-scratch — must run steps 1–4 (decided-points → DELETE → FORM → dirty-scan = 0) before push. "User approved the split / structure / premise core" approves the *structure*, not the content; the rubric still applies to every new draft. Skipping line-by-line audit on new content lets 元语 / cross-句正反复述 / label-self dup / R2 ladder verbatim subset / 假目标 slip through, and the next message will be "有用技能优化内容么".
  - **Cadence for added blocks**: owner decides substance → run one tighten pass each time deliverable text/structure settles → a final closeout sweep before "done".
  - **The closeout sweep is a read separate from drafting** — leave generate-mode and re-read the changed blocks as if just pasted, swept by the defect-classes present, re-scanning an earlier class if a later edit reintroduces it. Applying the rubric inline while still drafting is the default miss (established self-editing practice: one blended sweep lowers catch rate).
  - **What the sweep does (FORM)**: replace newly-coined or internal jargon with plain words; preserve protocol/API/field/contract names and explain them at first use if the target reader — default: a new teammate without source context — wouldn't know them (one-stop 术语 block when many such names scatter); convert long prose to bullets and decision-blobs to numbered lists.
  - **Fire on the objective edits** (add/**delete**/split/merge paragraphs or list items — deleting a paragraph or list item also fires, since it can silently drop a KEEP / decided point — new heading/callout, prose↔bullet/numbered, section reorder, introduce/rename term), not a vague "materially"; trivial already-rubriced edits stay exempt **only for same-workflow carry-over with audience and publication surface unchanged** (re-fire when an already-swept block is moved to a different reader, publish target, or a later/unrelated workflow). Leaving these for the user to surface term-by-term or 段-by-段 is the "baggage 是啥 / 这也要优化成 1,2,3" reactive-discovery failure.
  - **A regeneration / re-sync that rebuilds or may change reader-facing prose/structure is itself a firing pass — machine re-emit is NOT exempt.** Rebuilding a deliverable from updated source and re-publishing it (re-pushing a Feishu/wiki page, regenerating a doc) feels mechanical, but each such regen re-authors prose/structure and must run the closeout sweep on the changed output — running tighten once on the first draft and skipping it across later regens is how filler/meta accretes unseen. (A byte-identical republish, metadata-only sync, or unchanged already-swept block stays exempt.) The sweep especially targets review-round artifacts that pile up across iterations: in a **non-provenance** deliverable, process/version self-narration (version-composition notes, "已过 N 方评审" review-history) and review-provenance tags (parenthetical "(per <reviewer/rule>)"-style cross-refs added during review rounds) are 元语自证 / 编辑性括号 (DELETE #1/#9) — they belong in chat or review notes, never baked in; a genuine changelog / audit / release-note may legitimately carry version content.

## 终版修订零损核对与读者版/工作版分离

- **终版修订不 append，每轮修订过零损核对。** 适用域：**可原位维护的 reader-facing 交付物**（本体即 changelog / 审计记录 / 发布说明 / 正式勘误，或已签发、append-only、必须保留原版的文档，走版本化或附录，不受此禁令）。对适用域内已定稿交付物的后续修订：就地整合进原结构（改正文、改表格、必要时重排节），不得在文末追加「修订 / 更新 / 补充说明」节——逐轮追加会把终版退化成过程日志。**协作文档上 comment-safe 优先于不 append**：评论锚点使安全的原位重排不可行时，允许版本化替代件或明确的勘误/附录（旧版保留并指向新版），不得为满足形式禁令破坏评论。每轮修订收尾跑零损核对：**对照的是稳定标识 + 关键值/单位/结论限定的清单，且核对应关系（哪个值/限定挂在哪个实体/系列/行上——值全在但对应关系接错同样是损），计数只是快速 sanity check**——计数不变可能是错误替换（假绿），计数变化可能是正当的合并/撤回（假红），本轮有意的增删并入预期变更清单后再判；**清单随工作版或访问受控的工作区持久化（工作记录不进 reader-facing 发布目录）并绑定修订前版本**——修订跨会话时从该基线重建 diff，不得从当前输出反推基线（丢了的实体会被当成"本来就没有"）；**派生物同查**——由本文重生成的图表 / 导出件 / 附件按同一清单比对修订前后，不凭观感扫一眼——重生成是最容易静默丢数据的一步。
- **读者版与工作版分离：过程痕迹换归宿，不是删除。** 同一交付物既要服务外部读者、又要承载内部工作记录（全量附录、覆盖工作表、评审史、修订史）时，读者版围绕「怎么读 / 只记三件事 / 怎么用」重构，覆盖工作表、修订史、评审记录只进工作版。**拆分本身是结构决定，不归本技能自裁**：spec / standards / guideline 族按上面 When-to-use 的规则先报拆分候选、owner 确定 doc set 后执行；单体交付物的拆分也须用户或内容 owner 明确同意，拆时登记：**工作版为承重内容的唯一可编辑真值源，读者版单向派生**（承重字段——数字、限定、结论——不得在读者版单独改，发现差异回工作版改再派生；读者版的表达层调整也须回写工作版或存为可重放的派生调整，否则下次重派生会静默覆盖）、工作版的访问边界（评审史等内部内容不随读者版外发）、同步绑定的工作版版本；**读者版评论反向回流**——每次从工作版重生成读者版前，先处置读者版**全部**未解决评论：涉承重内容的登记回工作版处置完再派生，其余按 comment-safe 红线保留锚点，防止两版长期分叉或评论静默丢失。上面 regen 条删的过程自述在有工作版时不是丢弃——移过去。（调研类交付物侧的同款纪律由 `multi-perspective-research` 的"过程自省不进交付物"条持有。）

## 改名或删标题后查别处的引用

入口的 `git grep -F --untracked -- "$old_heading"` 每一段都有用：

- `-F --`：标题以 `-` 开头时不会被当成选项。
- `--untracked`：还没暂存的新文件也查，不会误报干净。
- 非 Markdown 文件（安装和构建脚本、CI 配置、Makefile 帮助、代码注释）文档检查器从不打开，只能靠这一步。
- 链接检查器只核文件在不在，不核 `#fragment`，也看不到“见某文件的某段”这种写在句子里的指引。
- 段落被移走后，原来指向它的地方可能再也到不了要保留的决定，等于悄悄丢了它；移走后要逐条确认还到得了。
- 批量删重复句之前也一样：在多数文档里是套话的一句，可能正是某一篇的全部内容。
