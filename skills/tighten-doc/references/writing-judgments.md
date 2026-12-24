# How to judge writing

This page puts the entry page's rules on form and sentences into practice. First work out who the reader is, why they read and what the original says; then change the wording. Nothing here changes KEEP, the protection of comments, or what the owner of the substance is responsible for.

## Is an abbreviation worth introducing?

1. First pick out the names the reader will act on, public protocols, APIs, fields and standard names. The entry page's rule for names that stay applies to them; explain an unfamiliar one the first time it appears.
2. For any other unfamiliar or invented abbreviation, check two things: is it much shorter, and does this document use it again and again? Introduce it only when both hold, and explain it the first time it appears. A term used once is usually better written out in full or in plain words.
3. After the change, check that one concept still has one name throughout. How often an abbreviation occurs and how many characters it saves only help you judge; there is no general hard threshold.

For example, an exhibition page that mentions "the specimen registration record" once just writes it out; it does not need to coin an acronym first. When a print step asks the user to choose the `PDF` format, keep the name of the format they have to choose.

## Does the list show the right relation?

1. Try swapping two neighboring items. If that changes the result of the steps, what comes first, a ranking or what a numbered reference points to, keep the order. Otherwise, bullets are usually right. You may keep numbers that people really use to look items up; say what they are for.
2. Check item by item that the items match in grammar, and also that they are the same kind of thing: items on one level answer one question together. Move a condition, reason or result that sits among the steps back into the step it belongs to, or give it a group of its own. Do not delete a condition to make the list look even.
3. Choose the form by the amount of information. Two short facts can be one sentence. A complex comparison still needs a table; do not press it into a dense sentence because it has few rows.

For example, "choose a label template → enter the verified name → preview the label" has an order of execution. "The label is available in Chinese, English and Braille" lists options side by side. "Enter the name, paper size, preview the label" mixes actions with a property: move the paper size to the description of the parameters or, if the facts support it, turn it into a step that chooses the size.

## Does the first sentence lead the reader the right way?

1. Read only the first sentence and say what the reader will expect the paragraph to answer. Then read the whole paragraph and check that its main content keeps that promise.
2. In explanations, reports and how-to documents meant for scanning, put the real topic, conclusion or action first. If one sentence cannot cover several independent topics, split the paragraph. If the paragraph has no evidence for a conclusion, state the topic; do not make up a conclusion.
3. A narrative, a derivation or a question asked on purpose may keep the order that suits its purpose. However you organize it, a condition that affects the conclusion still appears together with the conclusion, as the entry page requires. There is no fixed number of sentences or paragraph length.

For example, if "This case shows how specimens are preserved" is followed only by a list of collection sites, the first sentence misleads. Change it to what is true: "The specimens in this case come from the following sites". If both preservation and sites need covering, give each its own paragraph.

## Does an explanation belong in the text or in a code comment?

1. Assume that the reader copies only the code block. Placeholder values, conditions of use and local design reasons they would still need go in a comment next to the code, if the syntax allows comments. For formats without comments, such as strict JSON, put them in a note beside the block and say clearly which conditions are lost by copying the data alone. Keep the payload valid.
2. Long background and theory go in the text. When someone has to understand a condition before they can use the code, keep a short reminder in the comment or the note, as item 1 says, and point to the text. Do not copy the whole explanation into a comment.
3. The sample itself must first be correct, safe and runnable; a comment cannot rescue a wrong implementation. Questions about the actual code, its dependencies or how to verify it go to the development or testing owner. Polishing does not change behavior on its own.

The note about the placeholder below should be copied along with the label example:

```python
# "Example specimen" is a placeholder; replace it with the verified label name before printing.
specimen_name = "Example specimen"
print(f"Specimen: {specimen_name}")
```

## Does the actor need to be named?

1. When the reader will divide work, act or hold someone to account by this text, say who does what. Mark an owner as "to be confirmed" only when one is really needed and the information is missing; do not guess a name or a role.
2. When a sentence only describes an object or a state and the actor does not matter for understanding it, keep the natural wording and do not hand out a task to track the actor down. For example, "The specimen has been moved to the climate-controlled cabinet" does not have to become an action by some staff member just to be active.
3. Judge whether the missing actor gets in the way of the next step. Do not search for passive forms (in Chinese, 被 and 由) and replace them all.

## Checks after applying these

Check the text you changed, and also the cases that should not have changed. The table only defines tests that can fail; it does not mean that any task has been verified.

| Situation | What you should see |
| --- | --- |
| An unfamiliar short form that appears once in a short exhibition text | Written out or in plain words. "Explained at first use" is no reason to keep an abbreviation that helps nobody |
| The official name of a format in a menu the user operates | The real name stays, with an explanation if needed. Do not translate it and make it impossible to find |
| The steps for making a label, and the languages it can have | The first keeps its order; the second reads as options side by side |
| Actions and a paper property mixed on one level | Each goes back to its step or to the parameter description, with no content or condition lost |
| The first sentence promises preservation methods and the text only covers collection sites | Change the first sentence to what is true, or split the paragraph; make up no facts about preservation |
| A narrative or derivation with its own purpose | It keeps an order that suits it; no conclusion is mechanically put first |
| Copying only the label sample code | The placeholder reminder comes along and the code still runs |
| Strict JSON and other formats without comments | The syntax stays valid; necessary conditions go in the note beside it, not into the payload |
| A known state versus work to be assigned | No actor is invented for the state, and the person responsible is not missing from the assignment |

## Hidden repetition and table rows

- **A pile of near-synonyms joined by slashes is repetition.** If the words in `A/B/C` all mean one thing, keep one of them. Keep the slash list only when the items are really different.
- **An item that contains another item reads as redundant.** Delete the contained one, or name the two different ways of failing so that the difference is explicit.
- **The same rule stated positively in one section and negatively in another is a hidden duplicate.** One section says "A and B hold = pass" and another says "either not A or not B = fail": one content with two faces. Look for such pairs actively: for every sentence that says "this counts as Y", check whether its criteria appear elsewhere as a veto, a counterexample or a "does not pass". When you find a pair, keep one place, usually the negative or veto list because it is easier to check, and delete the other. This kind is the easiest to miss in a second review of a text that is "already clean", so watch for it above all when you check that a review was complete.
- **A figure and its text saying the same thing is repetition.** The figure carries the flow, the connections and the state changes; the text does not restate them one by one. The text must still keep what the figure cannot show and **any information for carrying out the work that must not be lost**: criteria, reasons, exceptions, owner, hard rules, thresholds, consequences, acceptance, and the fallback for places that do not render figures. In short, every KEEP item stays; do not delete one as "restating the figure".
- **After you add a figure or table, always scan for such pairs**; adding a figure is when you most often introduce a duplicate yourself. The scan finds candidates for deletion; **a hit does not mean delete**. Delete only text that **purely restates steps or nodes**. Cover the section that holds the figure, the sections next to it, and the acceptance and hard-rule passages, not only the bullets nearby.
- **Row-granularity in an index/owner/lane table**: one row per domain/lane. A row that is actually a sub-component of another row's domain (e.g. an SDK or a gateway sub-piece listed beside whole domains) → merge it into the parent row (fold its owner/progress/goal in), renumber, update the heading count. Do NOT merge two rows with distinct owners or timelines — that loses accountability; an owner-justified split stays.

## From the author's view to the reader's view

Writing in the order you did the work is the author's view. Writing around the reader's questions is the reader's view. Here is the same thing, written for a shop manager.

The author's view:

> I first checked the logs of the print service. At peak times a receipt takes more than ten seconds, while gateway B had a timeout of 5 seconds. I changed it to 30 seconds and tried a replay, which brought up cancelled orders, so I added a filter. Then I replayed 200 orders with the final version, and all of them succeeded. It is now rolled out to 3 shops, and no data has come back yet. The reprint button on the till has worked all along.

The reader's question is "Will receipts still go missing, and what do I have to do?" Build the logic first:

- The answer: we found and fixed the reason why receipts go missing, but the fix is on in only 3 shops; the others may still lose receipts today.
- The points that support it: why receipts go missing; the evidence for the fix; what the other shops do for now.

The reader's view:

> We have found and fixed the reason why receipts go missing. The fix is on in only 3 shops so far; the other shops may still lose receipts.
>
> - **Why receipts go missing:** at peak times printing takes more than ten seconds, and the system gave up after 5. It now waits 30 seconds.
> - **The evidence for the fix:** we ran 200 past orders again with the final version, and all of them succeeded. There is no data yet on how it does in the 3 shops.
> - **What the other shops do for now:** the notes do not say when the fix will be turned on there. Until then, if a receipt is missing, press the reprint button on the till.

- "Checked the logs, compared the gateway, added a filter" fits under none of the points, so it is left out.
- "There is no data yet" and "the notes do not say when" are what the reader would ask next, so they must be there. If the material gives no date for turning it on, do not make one up, and do not write "not decided yet" either: it may have been decided and just not written down.
- Every number and every instruction can be found in the account of the work. What cannot be found is not written.

When the logic is built, check: are the points of one kind (all reasons or all steps, not mixed)? Do two of them say the same thing? Is the point there that the reader is most likely to challenge? From these points alone, does the answer follow?

## Delivery form and structure

- One name per concept. Also catch **intra-doc term drift**: the same concept written two different ways in one doc → align to that doc's prevailing term. Drift includes **unit drift in a sequenced ladder** (a milestone list mixing 第N周, week N, and N天, N days — align the lone odd unit to the ladder's prevailing one). Drift also includes **register drift**: when you rewrite, a new sentence must not use words more specialized than the original text does, or raise the bar for the reader. Introduce an unfamiliar or invented abbreviation only when it is much shorter and used again and again.
- Using "死" (dead, death) in Chinese: it only stays in its non-consequence senses: 死线=deadline, 死约束=hard constraint, 死信=dead-letter, 钉死/封死=lock, 生死=critical-emphasis.
- Generic process docs should carry rules, gates, owners, and acceptance logic; project evidence should live in launch notes, evaluation reports, appendices, or linked child docs. Do not make a general SOP unreadable by embedding code paths, source evidence tables, or full implementation proof unless the doc is explicitly an audit/report.
- Collaborative docs that support rich structure (Feishu/Lark Docx/wiki, Confluence-like pages) should use the platform's rich-text structure when creating or materially rewriting a document: headings, tables, bullets, and named hyperlinks should be real document nodes, not plain Markdown pasted as body text. Use Markdown only when the target surface is Markdown-native or the user explicitly asks for it.
- In Feishu/Lark standards families, document references must be named hyperlinks, not quoted plain titles such as `《测试规范》` (Testing Standard). If a sibling doc is referenced more than once, verify the title once and reuse the same named link across the family.
- **State a claim only as strongly as its evidence allows (the three states in detail).** A conclusion in a deliverable is in one of three states: stated explicitly by a source, inferred with evidence, or the author's judgment. Do not write them all in the same tone.
  - "Stated explicitly by a source" is attribution, not truth. Write "source X claims"; having a source does not allow the tone of settled fact.
  - A sentence with the author's judgment carries an explicit marker such as "in our judgment", "we expect" or "I think" (判断 / 预计 / 我认为). When the evidence supports only an inference, say how far it goes, for example "the mechanism can be shown, the parameters cannot".
  - The three states govern **claims that explain or infer**. The exemption for direct observation covers only raw counts and measurements: write "this query returned N rows" as it is, without forcing it into an attribution. Classifications, scores and verdicts that a tool produces still need their state and a statement of how far the tool's authority goes.
  - **Take over the state that the owner of the substance or the evidence table has set.** Polishing never raises or lowers it. If the owner has set no state, leave the text alone, mark a discrepancy and return it to the owner through the existing channel. A decision, threshold or acceptance criterion that is already in force is not downgraded to "to be confirmed" because it lacks a state label. (For research deliverables, `multi-perspective-research` sets the states in its synthesis brief; this rule covers how every deliverable words them.)
- **Match the form to the content (which carrier for what).**
  - Prefer a **figure** (mermaid and the like) for branches or state changes too complex to scan as text. Prefer a **table** for comparing fields, attributes by bucket, and owner/gate/evidence matrices. Number a list whose order matters and use bullets otherwise, checking item by item that the items match in grammar and in kind. One or two judgments can be one sentence.
  - Do not draw a **decorative** multi-bucket figure for a single judgment. But when the buckets have different owners, thresholds, exceptions or consequences, they **must be structured**; do not press that structure into one sentence.
  - **When the target does not render figures reliably**, the text version of the flow is authoritative and the figure only supports it.
  - **A callout or the text inside a figure is an overview and carries one point only.** Split a callout stuffed into a dense multi-point block, or move it down into the text or a table.
  - For the rest see `figure-and-table-craft.md`.
- **Code goes in a code block, not in a paragraph.** Put **multi-line code, steps to run on their own, commands with long strings of flags, and sequences of commands** in a code block with a language tag. **A short one-liner or expression in running text, a table cell, and a `func()`-style reference to a symbol may stay inline**, as long as they do not get in the way of scanning. When you show several languages side by side, align the form on both sides. An explanation that has to travel with the copy goes inside the block if comments are supported and beside it otherwise; long theory goes in the text.
- **Enumeration sections (sub-items of dependencies/fallback/division of work/milestones) = multi-line sub-bullets, NOT a `；`-collapsed single line.** Readability beats compactness here; a `- 依赖：A；B；C；D` run (dependencies: A; B; C; D) is hard to scan — split to `- 依赖：` + one `- A` sub-bullet per item. Do not collapse to one `；` line just for parity with another card; parity is not a reason to reduce scanability. Single-line `；` is only for a true 2-item short pointer where sub-bullets would be heavier than the content.
- Table cells that list multiple skills, owners, checks, environments, or evidence items should be split into multiple lines or shorter rows. A readable table beats a compressed cell when the cell is used as an execution checklist.
- A column/section header must match what its cells actually hold (a "文档化进度" (documentation progress) header over cells that hold the current state is a defect — rename the header to the truth). An editorial paren in a header/heading that restates an intro rule is the same editorial bracket as DELETE #9 — cut it.
- **Reader-facing published docs: the problem is unexplained or non-navigable internal references, not the names themselves**. Fix three recurring reader-blockers: ① internal repo paths used as navigation (`see README.md`) a non-author can't follow → name the human destination or link the published doc; ② opaque internal gate/code labels (`R0` / `F4`-style) → plain-name or drop the code; ③ unglossed in-house or foreign-language terms and abbreviations (in a Chinese document, English such as `mTLS` / `PTY` / `SLO`) → translate or gloss at first use. **Keep** anything the reader actually operates on or that is a public convention / protocol / API / field / contract / standard name (`AGENTS.md`, `CODEOWNERS`, `package.json`, well-known abbrevs) — gloss if unfamiliar, don't delete.
- **A cell must fit its column's semantic role.** An owner (负责人) column entry must be a who (person/role), an item or rule (事项/规则) column a what (a parseable clause). Over-terse text — including a value the user dictated in an earlier pass — that no longer parses as that column's type ("业务真值+ 误差", business truth + error, in an owner column; "…必需的指标建立", … required metrics set-up, as a rule clause) is a broken sentence (DELETE #7). On re-review, read each dictated/compressed value back **in its column context**, not in isolation; flag it with the rule even if the user set it (don't silently override, but don't pass it as clean either).
- **Title altitude + doc-family prefix.** A doc / section / reference title names the capability at goal-altitude — drop words the doc type already implies and any scope-enumeration that isn't doing distinguishing work (an SOP titled with its own gate-cases is usually over-long).
  - Keep the capability plus whatever distinguisher(s) actually separate it from its siblings — a scope enumeration can itself be the load-bearing distinguisher, so cut by the test "does removing this still uniquely name the doc?", not by a fixed word budget.
  - Same altitude rule as a goal cell, applied to titles.
  - When docs genuinely form a set, align their titles to the family's shared prefix so they scan as a group; do not force a prefix onto a title that does not belong.
  - Renaming then propagates per the family-wide label sweep in `closeout-reread.md`: update every inbound reference label to the one canonical title and residual-scan the old title = 0; leftover ad-hoc short variants are cross-doc term drift.
- **Doc-family structure before wording.** When drafting or tightening a standards/guideline family with several stack, service, or repo docs, first identify the family shape: overview/index, product Spec authority, stack/service child docs, and repo-local execution docs. Tighten the overview/index for authority, ownership, links, and sync gates before polishing child docs; otherwise the leaf docs may read well while the system lacks a source of truth. If the family shape is missing, add or request the overview/index and authority rules before claiming the child docs are optimized.

## Sentence rules

> For a document in English, use the complete Strunk rules, including the ones on grammar and punctuation that are left out here. This section is only the subset for Chinese deliverables.

- Prefer the active voice. Name the actor when responsibility or the action depends on who carries it out. When the object or state is the point and the actor does not matter, the passive is fine; do not invent a subject to change the voice.
- State things positively: say "must X" (必须 X) directly, not "it is not that X is not needed" (不是不 X) or "it is not without" (并非没有).
- Prefer the specific to the vague: use numbers, objects and thresholds, and delete empty phrases such as 全面提升 (improve across the board), 大力推进 (push forward vigorously), 高度重视 (attach great importance) and 至关重要 (vitally important). This goes with the numeric thresholds in KEEP.
- Cut these wordy patterns: 是否…的问题 (the question of whether …) → 是否… (whether …); 在…的情况下 (in the case that …) → …时 (when …); 做出…的决定 (make the decision to …) → 决定… (decide …); 关于…方面 (in the aspect of …) → drop the wrapper and keep the topic.
- Keep related words together and nest few clauses: put a modifier right next to what it modifies, break a long attribute into short sentences, and avoid stacking "的…的…" several levels deep in one sentence.
- Put emphasis at the start or the end of the sentence; do not bury the words people should remember in the middle.
- Prevent ambiguous word breaks. Chinese has no spaces, so a verb with its object, or a run of characters with several readings, can be split into another meaning: 门禁止血 (the gate stops the bleeding) can be read as 门 / 禁止 / 血 (door / forbid / blood). Add a separator or a linking word, or reorder, as in 门禁来止血. Change only phrases that **people will really misread and where the wrong split changes the action, the object or who is responsible**. To avoid churn, do not rewrite common terms, terms the project has defined, or short words the reader knows.

## Natural Chinese

The goal is not to sound "more human". It is to remove AI tone, advertising tone and false depth, so that the reader sees the facts, actions and limits at once. The words below are the Chinese ones to look for; remove the same habits in any language.

- Delete grand words: 彰显 (demonstrate), 标志着 (mark), 里程碑 (milestone), 树立标杆 (set a benchmark), 重新定义 (redefine), 开启新篇章 (open a new chapter). Write what actually changed, for what, and the result.
- Delete piled-up verbs: 致力于 (be committed to), 旨在 (aim to), 聚焦于 (focus on), 依托于 (rely on), 围绕 (center on), 基于 (based on), 着眼于 (with an eye to). Write "who does what for whom".
- Delete advertising language: 精心打造 (carefully crafted), 匠心 (craftsmanship), 领先 (leading), 一站式 (one-stop), 全链路 (end-to-end), 赋能 (empower), 助力 (boost). Keep the capability, its limits and the acceptance conditions.
- Delete vague attribution: 业内认为 (the industry believes), 专家表示 (experts say), 相关人士透露 (people familiar with the matter say), 多方消息显示 (several sources indicate). Give the real source, or write "unverified".
- Delete stock endings: 未来可期 (the future is promising), 任重道远 (there is a long way to go), 砥砺前行 (forge ahead), 让我们拭目以待 (let us wait and see). End only with the next action, a risk or a decision.
- Do not force a formal style: keep short sentences, plain words and compact `/` and `+` enumerations that the user has approved. Fix only self-reference, repetition, emptiness and broken sentences.
- Do not bring in creative-writing techniques: do not add the first person, humor, emotion or digressions to give a text "a human touch". A deliverable has to be clear and usable.
