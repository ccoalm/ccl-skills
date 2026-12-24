---
name: tighten-doc
description: "Polish a finished doc or diagram without changing facts. Triggers: 更新 wiki, 整理 wiki, 图不对劲, 要不要配图, 写份给同事的分享, 该画时序图还是状态机, 润色文档, 精简文档, 文档定稿, AI 味太重, 废话太多, polish, make shorter. Wrong content → its owner skill."
---

# tighten-doc — writing and polishing documents

**There is one purpose: let the reader understand exactly what the author means with the least effort, and be able to act on it.** The rules below are examples that help you recognize problems, not a checklist to tick off. If something costs the reader effort or misleads them, fix it even when no rule here names it. When a rule about wording or format conflicts with the purpose, the purpose wins. That changes nothing about who owns the content, checking facts, collaborative comments, the fixed Git requirements or reading delivery surfaces back.

## Five questions

### 1. Who is the reader, and what do they most want to know?

**Before you write, put this down (in your work notes, not in the document): who it is for; what they already know; what they will decide or do after reading; and so which question they most want answered.** If the request does not say, infer it from whom the text goes to. If you cannot, write for "a colleague who was not involved and has not read the code"; do not stop to ask.

**Progress replies and messages that ask for a decision:** the reader is busy with several things, does not remember your last message, and does not know the numbers, branches and accounts that first appeared in this round. This one message must be enough to understand and to decide. Restate every option that is still open.

**Decide the type of document before its shape**: is the reader **using something that already exists** (the four modes tutorial / how-to / reference / explanation), or **deciding on or carrying out something not finished yet** (proposal or architecture / research / current state / review / plan)? For the test for each type, the sections it must have, how to split text and evidence, which figures fit, and the limit "only mark candidates for splitting, never split on your own", see `references/deliverable-doc-genre-skeletons.md`.

### 2. Does the logic hold? (Build it before you write sentences)

**Do not write in the order you did the work.** The reader needs the opposite order:

1. **Answer their question in one sentence.** Make it a judgment, not "a note about X".
2. **Support it with 2–5 points.** Each point is a complete judgment too, and answers what they would ask next: why, how, or so what. Points on one level are of the same kind, do not overlap and leave nothing out. Order them by importance, by time or by component, and use only one order.
3. **Put the basis under each point**: facts, numbers, conditions, examples.
4. **Check it backwards**: do these points alone lead to the answer? If a point has no basis, look for one; if you find none, say so. Content that fits under no point stays out of a new draft; when you revise an old one, find another place for any KEEP content.

Group a flat list of metrics or items into results, possible causes and details, and do not write something unproven as cause and effect. The headings and the first sentence of each paragraph must be enough to get the gist. A short text follows the same rules but needs no levels. Order a tutorial by its steps; list reference material completely, by what people look up; bad news may start with the reasons. For an example see `references/writing-judgments.md` (`## From the author's view to the reader's view`).

- Conclusion first (BLUF, the inverted pyramid): a bullet or paragraph meant for scanning starts by default with the **conclusion, action or topic**; examples and background that is not part of the conclusion come later. The first sentence must say accurately what the paragraph contains; narrative or reasoning may follow the purpose of reading. **A condition that changes the conclusion, its scope, a hard rule, a NO-GO, a threshold, an exception or who is responsible must be in the same sentence and on the same screen as the conclusion**; never move it later or weaken it by putting it in brackets. Reorder only inside a bullet or paragraph, never delete or downgrade a KEEP item, and keep execution cards in the order of their fixed skeleton.
- A how-to or reference is one page by default, with few, short headings, no piled-up brackets and no empty template scaffolding.
- Write short sentences, one thing per bullet, and use a table for enumerations. Keep what is done, what is unsolved and what waits for the reader's decision apart. Put anything with a deadline, or that will cause trouble, first.
- No inline `｜` / pipe-delimited lists (RACI / division of work) — break into bullets or a table.
- **Match the form to the content**: put one or two numbers in a sentence; use a table to look up numbers or rules and to compare options, and keep the qualifiers; use a figure for gaps and trends, with a title that states the conclusion. **The shape of the claim decides the type of figure** (triggered by events → state diagram / order of messages → sequence diagram / moves on as each step completes → flowchart). **A figure must have a title and a legend, and every connector must point one way and carry a specific label.** For how to draw figures and use bold and color, see `references/figure-and-table-craft.md`.
- Named hyperlinks, never bare URLs: `[real document name](url)`. Verify the real title before naming a reference; don't fabricate version prefixes.
- On rich-text platforms such as Feishu and Confluence, use real heading, table and link nodes; do not paste Markdown source. The rules for citing documents are in `references/writing-judgments.md`.

### 3. Is everything they need there, and everything they do not need gone?

Ask of every sentence: without it, what would the reader not know, or do wrong? If nothing, delete it. What would they still have to come back and ask? If there is something, add it. About progress and results they usually ask: did it work, and can I use it; how does it affect me; what do you want me to decide or do, and what follows from each choice; what is still untested, unsolved or undecided. Find the facts you add in the material, the code or the sources. If they are not there, write "not known yet"; do not guess.

If the text teaches people to do something, walk through it from the start as if you had nothing installed and no permissions: is everything each step uses ready, how do you know it worked, and what do you do, or whom do you ask, if it did not?

Delete what is useless, and make a short sentence longer when nobody understands it. Do not explain what the reader already knows or has no use for, and say each thing only once.

**KEEP (substance; delete it and a decision is lost):** owner · goal · hard rule · completion criteria/DoD · smallest deliverable · milestone · numeric threshold · the real build-vs-buy decision · severity/consequence rationale ("=资损法律风险" legal risk from lost money / "=假安全" false safety / "=刑责风险" criminal liability / "损失大" heavy loss). **Word a consequence as severity, never as death; in Chinese, never as "死" (dead).** "死" (资损法律死/刑责死/信任死/组织死) is rejected — reword to 风险高 (high risk) / 损失大 (heavy loss) / 刑责风险 (criminal liability) / 信任崩 (trust collapses) / 组织级风险 (risk to the whole organization).

**DELETE (filler, in any language; the Chinese phrases are examples):**

1. The document talking about itself: "这是X不是Y文档" (this is an X document, not a Y one), "本文档/本卡…" (this document/card …), "读者是…" (the reader is …), "别写空话" (no empty talk). **The form agents insert most often** is a guiding opener or closer on a paragraph they just wrote: "本节只做X" (this section only does X), "本页/这里不维护Y" (Y is not maintained here), "这张表只是…" (this table is only …), "执行时不要只按本页…" (do not go by this page alone …), and an opening blockquote that explains its own use ("用于配套《X》…放引用链接", goes with "X" … holds the links). Delete them all. Before publishing any paragraph **you wrote yourself**, first check whether its opening or closing sentence is one of these. (An opening that carries a real decision, boundary, limit on the audience, exception or consequence does not count; delete only sentences that say no more than "this section exists" or "this is what this section is".)
2. Raking up the past / blame: "没人跟全空" (nobody followed up, all empty), "证据：…当初也写过" (evidence: … it was written down back then too).
3. A rhetorical tail or slogan used as a closer: "…= 没解决" (… = not solved), "做得再全也…" (however complete it is, …), "上线≠X" (shipped ≠ X) as a rallying shout.
4. Empty calls to action: "周会点名" (call it out in the weekly meeting; doesn't say who / when / what) — replace with the real mechanism.
5. Needless lead-ins: "…时" (when …), "节奏跑不动时" (when the rhythm stalls), "总之" (in short), "换句话说" (in other words), "值得一提的是" (it is worth mentioning that).
6. Repetition: a heading restating the table's column names; a clause duplicated in another section. **Index docs especially**: define each term/role exactly once — later sections reference, never re-explain. When a line is challenged, first check if its content already appears in another section; keep only the delta. Aggregation / cross-cut / "references" sections are the prime filler suspect — collapse to a plain short gate list or delete. For piles of slashes, an item that contains another, a rule stated positively in one section and negatively in another, text that repeats a figure, and how much one table row covers, decide by `references/writing-judgments.md` (`## Hidden repetition and table rows`).
7. Broken sentences / bulk-replace artifacts: e.g. "一键回退排障手册" (one-click rollback troubleshooting guide; missing separator).
8. Invented version numbers or prefixes: never invent "v7 战略文档" (v7 strategy document) — verify the real title first; a `_v1` filename ≠ the doc title.
9. Editorial subtitles in brackets: "（按对的赌注不折中）" (on the right bet, no compromise), "（诚实校准）" (honestly calibrated), "（怎么算通过）" (what counts as passing), "（含…前置底座）" (including … as the base).
10. A superfluous explanation at the end: "中途不换手" (no change of hands midway), "（DoD）" tacked onto an already-clear line.
11. Fake goals: a goal/DoD cell that is a bare verb with no object or threshold ("V1 修完 + V2 决议", V1 fixed + V2 decided; "止血/打通/完善", stop the bleeding / connect / improve; "韧性补齐", fill the resilience gaps). Not filler-to-delete but filler-to-fix → rewrite as a falsifiable DoD traced to the owning card (never invent a threshold); if the real DoD lives in that card, replace with the pointer "见〔X 域卡〕" (see the X domain card). If the cell references an undefined term (e.g. "V2"), trace it to its definition point and either inline-gloss it once so the cell is self-explanatory, or point to the card.
12. Session-vantage leakage: the sentence takes the standpoint of the writing session, not of the document. **You must read `references/session-vantage-leakage.md` first and go through all 8 classes: dead session / PR stack / change history and unanchored references / review orchestration / self-justification / derivation log / hedge / working language.** Can a reader at HEAD resolve it? Keep the fact and delete the process. Do not delete stable versions, issues, reasons for suppressions, counterfactual pins or measured values.
- If one sentence says it, don't pile modifiers.
- Process self-justification stays in chat, never in the file.

### 4. Does the reader understand each sentence the first time?

| Where the reader gets stuck | How to fix it | Example (facts come from the source material) |
| --- | --- | --- |
| Internal names, temporary names, abbreviations, numbers | Replace them with plain words for what the thing does, and drop the original term. Keep names and numbers the reader will use or look up (fields, protocols, services, ticket numbers), and say what each is and what it is for the first time it appears | "冷启走兜底桶" (cold start goes to the fallback bucket; the material says that people without a personal record see popular items) → "没有记录的人会看到热门内容" (people without a record see popular content) |
| The subject, verb, object or reason is missing and only a string of nouns is left | Say in full who does what to what | "撤回不再带走草稿" (withdrawing no longer takes the draft along) → "撤回文章时，作者没发布的修改会保留，以前会被删掉" (when an article is withdrawn, the author's unpublished changes are kept; they used to be deleted) |
| Only an action or a status is reported | Give the result, and say whether it can be used | "导出测试没跑" (the export test was not run) → "导出还没测，不能确定可用" (export has not been tested, so we cannot be sure it works) |
| Only a number or the name of a metric | Say what is measured and what it is compared with | "查询 P95 4s→1s" (query P95 4s→1s) → "95% 的查询在 1 秒内返回，以前是 4 秒内" (95% of queries return within 1 second; it used to be 4) |

- One name per concept throughout, including the units in milestones; set up a separate glossary only when many must-keep names are scattered through the text. When you rewrite, a new sentence must not use words more specialized than the original text does, or raise the bar for the reader. For how to check for drift, see `references/writing-judgments.md`.
- Make every reference clear. The noun must come first and the pronoun (它 / 它们 / 其; it, they, its) after it; if the noun is far away or another noun comes between, repeat the noun. Replace a bare 这 / 那 / 该 / 此 (this, that) with a noun or put a noun after it ("这会拖慢构建", this slows the build → "这次全量扫描会拖慢构建", this full scan slows the build).
- Sentences must connect: be able to say how each sentence and paragraph follows from the one before. If you cannot, add the link or move the sentence. Put what you want to stress at the end.
- When you rework sentences (active voice, positive statements, specifics, redundant words, clauses, emphasis, ambiguous word segmentation), you must load `references/writing-judgments.md` (`## Sentence rules`).
- When you remove AI tone, advertising tone, grand words, piled-up verbs, vague attribution or stock endings, you must load `references/writing-judgments.md` (`## Natural Chinese`). Keep compact wording that the user has approved, and bring in no creative-writing techniques.

### 5. Did the meaning change, or did anything get lost?

- **Before you rewrite an old document or a wiki, or shorten a text, you must make a list** (only of the part you will change; none when you fix only typos). List every item of the original (metrics, steps, rules, exceptions, links, goals) before you write, and find each one in the result afterwards. Every KEEP item must be there. For anything else you leave out, tell the user what you deleted and why.
- **Updating a wiki:** for each new fact, you must change every affected place on the page: the opening conclusion, numbers, risks, to-dos, and questions and answers. Where there is no new number, keep the old one with its date. When what the reader has to do has changed, write what to do now. **Tidying several pages:** first decide which page is authoritative for each thing, and link the other pages to it. Read `references/wiki-upkeep.md` first.

Compare the result with the original item by item: numbers and units; conditions, exceptions and scope; words of degree such as "about", "expected", "may" and "in principle"; planned, in progress or done; tested or not; decided or not. Add no conclusion, promise, date or reason that the original does not have. Do not invent anything when you use plainer words or add an explanation either; if the material does not make a term clear, keep the term as it is. When the user asks only for typos, broken sentences or format, change only those places and leave every other sentence exactly as it was.

- **State a claim only as strongly as its evidence allows.** Keep three states of a conclusion strictly apart: stated explicitly by a source / inferred with evidence / the author's judgment. Before you change the tone, wording or status of any claim, and before you adjust code blocks, enumerations, table columns, internal references, headings or the structure of a document family, you must read `references/writing-judgments.md` (`## Delivery form and structure`).
- **An external baseline or standard value in a document is marked separately and names its source, and the internal gate, if there is one, still decides. Judging your own draft is the other half:** when you judge how your own document measures up in presentation (bold density, sentence length, heading levels), choose words that help people find something (a package's or repository's `description` and `keywords`, tags / topics, title words on search surfaces, product positioning nouns), or make any other judgment "compared with others of its kind", first measure a baseline if public samples of the same genre exist, with a sampling frame frozen in advance. Internal acceptance gates, hard limits and direct checks of correctness or safety are judged by the gate and need no "not benchmarked" note; **a gate that itself assumes "how others of its kind do it" still owes this baseline**. Before you cite an external baseline or judge your own draft, you must read `references/self-benchmark-baseline.md` and follow it.

## WORKFLOW

- **Every time this skill is used, you must read two detail pages; do not pick by situation.** Before you write, read `references/writing-judgments.md` (details and word lists for repetition, delivery form, sentences and natural Chinese). Before you report completion, claim "optimized" or "dirty scan 0", publish, sync, commit or push, and before you revise a settled deliverable, regenerate and sync it, or split it into a reader's and a working edition, read `references/closeout-reread.md` (the 7-item closeout checklist and the full sweep).

0. Reader annotations: decide the class of the root cause, and fix the same class through the whole text (`references/annotation-driven-revision.md`).
1. Write down the answer to question 1. List the KEEP items from the original and the material; for an old document, list everything, as question 5 says.
2. Build the logic by question 2, then write by questions 3 and 4, keeping everything in KEEP.
3. Compare item by item, as question 5 says: every item is there, or you have explained why not.
4. Forget the material and the session. As the reader you wrote down for question 1, read only the finished text: at which word or sentence would you stop to ask, or misunderstand? Fix each one, and check question 5 again wherever you deleted something. If you are only fixing typos, do not touch anything else. Dirty-scan = 0 (no internal codes / agent names / meta / Day-Week tokens, no bare-URL refs, no AI tone / advertising tone / false depth, no `｜`). A keyword grep is a **fixed-token prefilter, not sufficient** — text about itself / rhetorical tails / filler prefixes / repetition across sections aren't fixed tokens, so dirty-scan-0 needs the grep **plus** a human read against the DELETE list and the rules in questions 2 and 4.
5. Push back, respecting the COMMENT-SAFE rule.

- **Global boilerplate-strip + retitle = per-card guarded, never a blanket `replace` fallback.** When deleting a globally-duplicated line and retitling its section across N docs: (1) check the line isn't that doc's *substance*; (2) compute what remains in each doc and title the section for **all** remaining sub-blocks, not just the first; (3) exclude any doc the user flagged as do-not-touch.

When the user probes sentence-by-sentence ("这是废话么" is this filler / "什么意思" what does this mean / "能精简么" can it be shorter), answer per this rubric, give the tightened version, and apply it — don't ask permission unless the comment-safe red line is triggered.

## COMMENT-SAFE EDITING (hard rule)

Never destroy collaborative comments. Before editing a collaborative doc, fetch its real title and count comments.

- 0 team comments on a doc you own: full overwrite can be safe after title/body checks.
- >0 team comments: do not overwrite the whole doc. Use a platform-safe targeted edit, or return a read-only audit for the user to apply.
- **A restructure that deletes, renames, merges, or reorders a section must re-resolve every internal reference that points into the changed area.** After a structural edit, list the document's internal cross-references/anchors and confirm each still resolves to a present target; repoint or remove otherwise.

  - **Inbound references must be re-resolved too.** So on any heading you delete or rename, run `git grep -F --untracked -- "$old_heading"` repo-wide, then repeat for its **anchor slug** (`install-and-update`). Read the exit code: `0` = repoint the hits, `1` = clean, `≥2` = the scan failed and proves nothing. Neither pass sees a paraphrase — that needs a read.
- If changing a quoted/commented string, preserve anchors deliberately or delete/re-add only your own comment at the new text.
- After any comment-affecting edit, re-list comments and verify anchors/count; do not infer safety from substring search alone.
- For Feishu/Lark commands, range updates, overwrites and cross-doc renames, load `references/comment-safe-feishu.md` before editing.

## When to use

Use any time you rewrite, tighten, polish, or finalize a doc someone else must read, after owner and scope are clear: strategy, plan, spec, task card, runbook, release note, or collaborative doc.

Three modes:

- Draft: after the owner skill has settled the substance, turn rough intent, notes, meeting output, or task context into a readable first version. Route to an owner when substance is unsettled and the type matches an installed owner skill: spec/standards/guideline -> `product-rd-workflow`, test cases -> `test-artifact-management`, release or test-handoff document -> `release-doc-writer`, architecture -> architecture skill, code/correctness -> stack/review skill. For new standards/spec authoring, `product-rd-workflow` is the single entry; the hand-back marker is product-rd `owner-ready` with authority statement, doc-family layer, and enumeration evidence — after that, finish wording here. If that marker is absent for a standards/spec artifact, polish only locally and mark `pre-owner blocked`. Standalone non-spec artifacts without family references skip it. If no owner skill is installed or reachable, draft from the charter plus user/session-supplied substance — never invent substantive decisions; they stay owner/user-provided. For a document that goes through several rounds, lock the charter first: `references/doc-charter-first.md`
- Rewrite: restructure an existing doc so decisions, owners, gates, and next actions are easier to scan.
- Tighten: remove filler, duplication, AI tone, meta narration, and over-long sentences without deleting decisions.

For spec/standard/guideline artifacts, `pre-owner blocked` applies to all three modes: do not share/publish until the owner marker exists, and keep the label through local polish.

Before sharing, syncing, committing, or publishing a concrete deliverable artifact, run Tighten mode by default. Do not ask the user whether to optimize unless the edit would change a substantive decision, remove required detail, or risk collaborative-comment loss. A request to write a template, SOP, report, checklist, Feishu/Lark doc, task card, or launch material already includes the optimization pass after the owner skill has settled the substance.

- Git text: commit and merge messages, PR/MR titles, descriptions and comments are reader text too, written for someone who has seen neither the code nor the session. Before committing, opening or editing a PR/MR, or posting a comment, reread the exact text once against `agent-context/session-policy.md` "Write shared Git text for people" (the Git-only requirements), the DELETE list and the reader-blocker item in `references/writing-judgments.md` (`## Delivery form and structure`). The title says in plain words the one change and what behaves differently; independent changes become separate commits, or a summary title with the changes listed in the body. The body says what was wrong and what behaves differently now before any implementation detail, file or check name, and neither the title nor a sentence about the problem or change leads with an internal name. Replace every term that reader would not know with plain words: names coined during the work, function or field names, internal check or process labels, abbreviations, working-language fragments; a gloss beside the term does not count as a replacement. Keep the original only where the text must stay verbatim (what `session-policy.md` requires verbatim, fixed Git syntax, review ids) and explain it at first use. Explain every review id at its first use, whatever it looks like. For these texts this bullet replaces WORKFLOW: do not load the closeout reread; apply DELETE 12 except its classes 2–3, since a commit or PR is where the change story belongs, and apply its class 4 everywhere except the review record: first move the review list to the end of a PR/MR description, and leave a commit body that a handoff flow names as its record intact, never deleting either; keep the ids the delivery flow requires (each review with the commit it covered, verification commands verbatim) through the dirty-scan.

After multi-round edits that added, restructured, or changed reader-facing prose or meaning, always run the Tighten mode before sharing or publishing; rounds of only exempt trivial edits (typo/link/format) may record that exemption instead. **Editing a live document in place has no "before publishing" moment**, so the trigger moves to after your last write. For how to check, see `references/closeout-reread.md`.

**Technical / reference documents: polished form ≠ checked content.** If this round **added, rewrote or published** load-bearing technical claims that source code can verify (API signatures, env behavior / precedence, field / label names, defaults), **and the user gave you the first-hand source, it is available in the current workspace, or the user explicitly authorized looking it up**, also check those claims against it (SDK / specs / fixtures / commands you can run). When one does not match: you may correct **only a slip in a source literal, such as a typo, a name or a default**, directly from the evidence; mark **anything that would change a substantive contract / decision** as discrepancy / pending and hand it to the owner (stack / review skill). If the source is not available or out of scope for this round, or you were only asked for a light polish, do form only and state "form optimized, content not checked"; never just say "document optimized / accurate".

## Execution cards and delivery surfaces

- Before you create, change or review an execution card or domain card (执行卡／域卡), you must read [the tightening pattern for execution cards](references/execution-card-patterns.md) and follow its skeleton and its flow for a rejected premise.
- **Applicability guard — this pattern is ONLY for execution/domain cards.** Do NOT apply it to a **spec**, **ops runbook/playbook**, **strategy doc**, or **index doc**. For those, stop and ask scope.
- **Delivery surfaces: edited ≠ delivered (publishing / retiring / faithful exports).** Remote copies, attachments, exports and earlier artifacts with the same name are all surfaces to deliver. Decide the state of each one; until you have, do not report "updated" or "synced". **① Read the remote back to confirm both the content and the location; a local action proves neither.** A surface counts as published only when you have found this round's identifiable marker there; in nested containers, also check where it landed. If there is a machine validator, run it after reading back and rework on failure, and still do the human read. **A failed push is blocked; never record it as a decision not to publish**; while any surface is blocked or pending security disposition, do not report synced. **② Give the current version a stable entry point. Retire old versions only in reversible ways; this rule does not authorize deletion.** Mark a surface that **someone requires you to delete** separately as `pending security disposition`, hand it to the security / legal / content owner, and list it apart from blocked. **③ Expand an interactive source completely before you export it to a static image**, then count the load-bearing entities against the source. Details are in `references/delivery-face-closeout.md`.

## CROSS-MODEL / CODEX CO-REVIEW CAVEAT

Cross-model agreement is a recommendation, not a decision: take only rubric hits, reject every rewrite from plain to formal wording (口语化→书面) and any re-expansion of a deliberately terse line, present its output verbatim, state what you took/rejected and why — `references/cross-model-co-review.md`.
