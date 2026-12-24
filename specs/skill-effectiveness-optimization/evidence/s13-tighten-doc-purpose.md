# S13: rebuilding `tighten-doc` around its purpose

`tighten-doc` is the skill that edits documents and messages for their readers. This slice reorganized its entry, `SKILL.md`, around one purpose and five questions, and added rules for updating a wiki.

**Result: the overall effect is unproven.** No writing task reached the "better" bar that was set in advance. Two things did improve:

- The skill is chosen more often when someone asks to update or tidy a wiki (see [Routing](#routing)).
- On held-out tasks, drafts contain fewer internal names that were never put into plain words: 3.55 per draft, down from 5.05. This matches the most common real complaint, "what is X?".

Correct answers by readers and statements without a source showed no difference.

The baseline is `skills/tighten-doc/SKILL.md` on `origin/main` at 92cfa8ed. The `description` gained two trigger phrases, "更新 wiki" (update the wiki) and "整理 wiki" (tidy the wiki). Nothing in it was removed or reworded.

## Why change it

### What readers complain about

A keyword sample of the maintainer's local sessions over 30 days found messages in which the user was unhappy with something the agent had written. After irrelevant messages were removed, 80 remained:

| Complaint | Messages |
| --- | ---: |
| A term was not explained | 23 |
| The result, or what it means for the user, was missing | 19 |
| A whole status report made no sense | 17 |
| A sentence left out its subject, its object or the reason | 16 |
| Too much filler | 5 |

- In 48 of the 80 cases the session had already loaded the skill. It had rules for these problems, and they did not prevent them.
- Of 893 Claude Code sessions that loaded the skill, 53% never opened any of its reference files. What matters most therefore has to be in the entry.
- Filler came up only 5 times. That may be because the filler rules work; this data can neither confirm nor rule it out. All of them stay, and the replays also measured whether filler increased.

The sample comes from one maintainer, was found by keyword and coded by one person, using a throwaway script that was not kept. Read the numbers as orders of magnitude.

Halfway through, a second user's sessions were added: about three weeks, in both Claude Code and Codex. Of 72 possible complaints, 41 were about the writing:

| Complaint | Messages |
| --- | ---: |
| A term or id was not explained, usually "what is X?" | 31 |
| The meaning or the impact was unclear | 8 |
| A whole passage made no sense | 2 |
| Too much filler | 0 |

- 27 of the 41 came right after the agent had asked this user for a decision. They keep many sessions open and do not remember what an earlier message explained.
- Most questions were about ids, branches, test accounts and other services that existed only in that piece of work.
- Only 11 of the 41 came after the skill had been loaded. Changing the skill cannot help with the other 30.

### What goes wrong when documents are edited

The skill also edits wikis and long documents, so sessions that changed a document were examined separately: 1,514 of 3,960 local sessions over 45 days. The complaints that followed fell into five groups:

| Complaint | What was missing |
| --- | --- |
| Detailed metrics are gone; a lot was left out | Content was lost and the user was not told |
| No focus; the main and detailed metrics have no visible relation | Items were listed flat, without priority or cause and effect |
| Could a newcomer use this handbook? Is it complete? | Prerequisites, what success looks like, and what to do when a step fails |
| This much rigor is not needed; it is all evidence | The detail was given to the wrong reader |
| The web version looks better | Layout |

The case of lost content was traced. The user had said only that a metrics plan of about 12,000 characters was wordy. The agent loaded this skill, stated that decisions and thresholds would not change, and rewrote the plan twice. The second version had about 6,000 characters and had dropped the detailed metrics under each main metric. The closing message did not mention it. The old entry's list of things to keep named decisions, owners and thresholds. It did not name "every item in the original", and it did not require telling the user what was deleted.

Wiki updates were counted separately. In 45 days, 62 requests ended with a write to a wiki, and 16 of them had not loaded the skill; some, for example, asked whether a weekly report or a biweekly analysis had been updated. Not all 16 necessarily needed it, and the reasons were not examined. What is certain is that the description mentioned polishing and shortening but not updating. Users then reported three kinds of problems:

- new content was added while the old conclusion stayed elsewhere;
- something with no data was presented as a conclusion;
- the web, repository and wiki copies were not updated together.

### What was wrong with the old entry

It was a list of rules: twelve kinds of filler to delete, plus rules on format and sentences. It never said what the rules were for. An agent could follow every one and still leave the reader lost.

## What changed

The entry now opens with its only purpose: the reader understands exactly what the writer means with the least effort, and can act on it. The existing rules are grouped under five questions, in the order of writing:

1. Who is the reader, and what do they most want to know? Write this down before drafting.
2. Does the logic hold? Answer the reader's question in one statement. Support it with 2 to 5 points of the same kind that do not overlap and leave no gap, and put the evidence under each. Then work backwards to check that the points lead to the answer. Do not follow the order in which the work was done. For data, decide the message first, then choose a sentence, a table or a chart.
3. Is everything the reader needs there, and everything else gone?
4. Can the reader understand every sentence on the first pass?
5. Did any meaning change, or anything get lost?

Question 2 is the new core; the old entry had nothing like it. Wording that costs the reader effort or misleads them also has to be fixed when no rule names it.

The purpose does not override the fixed duties: leaving the substance to its owner, checking facts, protecting collaborative comments, the required form of Git text, and reading a page back after publishing.

## Charter and goal mapping

| Field | Content |
| --- | --- |
| Purpose | Readers understand agent-written text faster, with facts, conditions and decisions intact |
| Scope | The `tighten-doc` entry, closeout checklist and source table; the matching sections of the writing and figure handbooks; this plan. Two phrases added to the description; no script changes |
| Depth | The whole entry, every phrase that a check pins, the original public sources, real sessions, and old and new replays |
| Outcome class | Failure: the skill was loaded and the user still could not understand the text |
| Cause | Rules were arranged by what to delete and how to format, with no shared purpose. Nothing required naming the reader first or rereading the finished text as the reader |
| Failure modes to avoid | Only making text shorter; adding a pile of banned words; losing qualifiers; treating experience without experimental support as a law |
| Affected stages | Plans, handoffs, commit and PR text, publishing, reports |
| Evidence | Real session records, public papers and standards, studies that point the other way, replays. No customer or business material |
| Completion criteria | A sentence-by-sentence comparison shows nothing lost; blind old/new comparisons on at least two models; every review and challenge finding handled; "effect unproven" where there is no evidence |

| Owner | Status | Notes |
| --- | --- | --- |
| `tighten-doc` | updated | Entry rebuilt on the five questions. `writing-judgments.md` gains a rewriting example and details moved from the entry. `figure-and-table-craft.md` gains sections on choosing a chart and on emphasis in body text. Item 2 of the closeout checklist now walks the five questions. A source table is new, and so is `wiki-upkeep.md` for updating and tidying wikis |
| `docs/doc-writing-handbook.md` | updated | States the purpose and the five questions; its rule on terms now says to replace them with plain words; covers updating and tidying wikis |
| `docs/figure-and-table-handbook.md` | updated | The decision chart now includes data charts; following it used to end in "do not draw". New section on data charts and emphasis |
| `eval/routing-tasks.jsonl` | updated | Four tasks on updating and tidying wikis; two of them belong to other skills |
| `skill-extraction-workflow` | updated | New rows in the source register, the log of rule changes |
| Git text requirements in `agent-context/session-policy.md` | unchanged | The entry still points there and keeps its Git bullet verbatim |
| `requirement-doc-writer`, `release-doc-writer`, `product-rd-workflow` | unchanged | They still own the substance, and the handoff is the same |
| `code-review`, `testing-strategy` | unchanged | Not involved |

## Public practice used

`skills/tighten-doc/references/source-evidence-map.md` holds the links, what each source supports and its limits. The points used:

- A revision makes a text noticeably easier to understand only when the writer has done the reader's task as a reader.
- Filling in what readers would otherwise have to infer helps.
- A term with an explanation next to it still reads as difficult.
- When a model rewrites, it tends to drop qualifiers. A reminder to be accurate does not help on its own; the points to check one by one have to be listed.
- Difficult text often follows the writer's own path of discovery. Clear text is organized around the reader's question, with ideas grouped in layers under one central judgment.
- Each sentence follows from the one before, and each paragraph has a reason to be where it is.
- With data, decide what to say before choosing a sentence, a table or a chart.

Two findings point the other way. Readers who know the subject do not need everything spelled out, so the rule is to identify the reader first, not to write long for everyone. Bad news is easier to accept when the reason comes first, so "conclusion first" has an exception.

## Where each old obligation went

The old entry was compared sentence by sentence. Everything not kept word for word was traced:

| Old requirement | Where it is now |
| --- | --- |
| Write for the reader, not the author | The opening purpose and question 1; new: write down who the reader is before drafting |
| Default to a one-page how-to with few headings, no piles of brackets and no empty template sections | Question 2, format bullets |
| Decide the document type first | Question 1, kept |
| Twelve kinds of filler | Question 3, verbatim |
| What must not be deleted | Question 3, verbatim. The note on when the Chinese word "死" ("dead") is fine, as in "死线" (deadline), moved to `writing-judgments.md` |
| If one sentence says it, add no modifiers; justifications of the process stay out of the file | Question 3, verbatim |
| General process documents do not carry project evidence | Moved verbatim to `writing-judgments.md` |
| Shortening must not lose a decision | The KEEP rule in question 3 and workflow steps 1 to 3 |
| Do not compress past comprehension | "Lengthen a short sentence nobody can follow" in question 3, row 2 of the table in question 4, and the reread as the reader in workflow step 4. The long explanation of noun piles was deleted |
| Conclusion first, short sentences, no pipe-separated lists, form that fits the content, links | Question 2. The figure bullet now first says how to choose between a sentence, a table and a chart, and absorbs "do not put every comparison of size into a table". The rest is verbatim |
| Real document nodes on rich-text platforms such as Feishu; named links between related documents | One sentence stays in question 2; both original rules moved to `writing-judgments.md` |
| One term for one thing; explain terms once in one place | Question 4. Plain words come first now. A name that must stay is explained at first use, and a glossary is set up only when there are many of them and they are scattered. How to find several names for one concept moved to `writing-judgments.md` |
| Pronouns, plain words, sentence rules and natural Chinese | Question 4, verbatim |
| State a claim only as strongly as its evidence allows; external baselines | Question 5, kept, with a new list of items to check |
| Read one detail page before drafting and one before closeout | First workflow rule. Two bullets that said the same thing became one; both trigger points remain |
| Handle reader comments, list the decisions, scan for leftovers, push back | Workflow steps 0 to 5, same numbers |
| Check each document when boilerplate is removed in bulk | Workflow; all three checks remain, the explanation is shorter |
| Edit directly when the user questions the text sentence by sentence | Workflow, verbatim |
| Protect collaborative comments; look up references again after a heading changes | The section on collaborative comments, kept. Explanations and the failure example are shorter, and the pointer to Feishu operations is part of the last bullet |
| Ownership, three modes, the pending-owner marker, running by default, Git text, rerunning after several rounds of edits | "When to use", verbatim. "Below" was removed from the Git bullet because the list it refers to now comes before it |
| Check technical claims against source code | Last paragraph of "When to use". The conditions and all three outcomes remain; the explanation is shorter |
| Execution cards (a fixed format for a task to carry out), delivery surfaces (every copy a reader may see: remote page, attachment, export), opinions from other models | The last two sections, kept. The explanation of delivery surfaces is shorter, with details in `delivery-face-closeout.md` |
| List of reference files | Each rule now carries its own pointer, so the separate list was removed |

In the wording of the required consolidation check, `consolidation: merged into` the existing rules. One sentence was dropped, the example under "prefer the plainer word"; row 1 of the table in question 4 replaces it.

Fourteen rules are new:

1. Write down the reader and their question before drafting.
2. Build the logic before the sentences.
3. The table in question 4.
4. Sentences and paragraphs must connect.
5. How to choose a sentence, a table or a chart, and how to mark emphasis.
6. The items to compare one by one in question 5.
7. A progress reply, or a request for a decision, must make sense when read alone.
8. Keep three things apart: what is done, what is unsolved and what waits for the reader's decision.
9. When a name or id that the reader will use or look up appears for the first time, say what it is and what it is for.
10. Before editing an existing document, list every item in it. Afterwards look for each one, and tell the user what was deleted.
11. Find how flat metrics or tasks relate before grouping them.
12. Walk through instructions from the start as a newcomer would.
13. When a wiki is updated, change every place on the page that each new fact affects.
14. When several pages are tidied, keep one authoritative place for each fact.

To make room, the reasons for "execution cards only" and for "search other places after a rename" moved to `execution-card-patterns.md` and `closeout-reread.md`. The rules and their triggers stayed in the entry. A few repeated explanations also went when the last three rules were added, such as a second mention that nothing may be reported as synced while one of its copies still waits to be handled safely.

## Replays

All tasks used synthetic material, and the two sides differed only in `tighten-doc`. Kimi and DeepSeek wrote the drafts, with Codex on some tasks. The reader was another model that had not written the draft: it answered questions from the draft alone, then checked the facts against the source material. The criteria for each batch were written before anyone saw its output. Claude ran only the routing test and two held-out tasks. Tasks and scripts are on the maintainer's machine (not committed).

Tasks used to adjust the rules are called development tasks. Tasks kept back until the text was final are called held-out tasks.

### Side-by-side comparison of the first drafts

Nine tasks covered a status note, a weekly report, rules, a PR description, a typo-only edit, a handoff plan, a progress reply, a launch note and a long summary. Each model wrote 3 drafts per task. A reader who did not know which was which picked the clearer draft, once in each order; a win needed the same answer both times.

| Draft of the skill | Result against the old version | Conclusion |
| --- | --- | --- |
| Third: the five questions without "build the logic first" | New 7, old 5, ties 4 | No difference shown |
| Fourth: with "build the logic first" | New 19, old 15, ties 16. Kimi 6 to 10, DeepSeek 13 to 5 | Leans to the new version, still not a proven difference (two-sided sign test, p=0.61) |

- Among the fourth draft's 15 losses, no draft used a table for rules that people look up by situation; 3 of 6 old-version drafts did. This led to a new rule: use a table for looking up numbers or rules and for comparing options, and keep the qualifiers.
- The nine tasks were too easy to separate good from bad. Using no skill at all against the old version gave 16 wins, 21 losses and 17 ties, and readers answered more than 95% correctly everywhere. The final version was therefore not run on them, and new tasks were written from real complaints.

### One question after a long session

Three development tasks imitate the real complaints: after a long piece of work, the user casually asks how it is going. Kimi and DeepSeek wrote 18 drafts per group; the table combines two readers.

| Measure | No skill | Old | New |
| --- | ---: | ---: | ---: |
| Questions answered correctly | 96% | 96% | 96% |
| Source facts stated correctly | 90% | 95% | 96% |
| Places the reader could not follow, per draft | 4.7 | 3.9 | 4.2 |
| Unsupported statements, per draft | 0.61 | 0.50 | 0.33 |

All differences between old and new are within the margin of error. Codex also wrote 6 drafts for each version, enough only for a direction: correct answers rose from 87% to 97% and unsupported statements fell from 0.17 per draft to 0. The two readers disagreed on the direction for places they could not follow.

The final version was then run on two held-out tasks. Kimi and DeepSeek each wrote 4 drafts per task and version. Codex wrote 2, each read by two readers.

| Measure | Old | New |
| --- | ---: | ---: |
| Questions answered correctly | 96.7% | 97.8% |
| Source facts stated correctly | 97.9% | 99.5% |
| Places the reader could not follow, drafts by Kimi | 4.0 | 6.0 |
| The same, drafts by DeepSeek | 2.5 | 1.6 |
| Unsupported statements, per draft | 0.25 | 0.33 |
| Internal names not put into plain words, per draft | 5.05 | 3.55 |

- **This does not count as better.** The criterion asked for at least 15% fewer places the reader could not follow, in the same direction on both models. The directions were opposite.
- **There are fewer internal names.** The word list was fixed before any output existed, and the count fell for all three models combined (stratified permutation test, p=0.0005). Most of the change is in one task. On the other, Kimi did not change.

**Claude did not get worse.** Claude Opus 5.6 wrote 4 drafts per version for each of the same two tasks, and Kimi and DeepSeek each scored every draft:

| Measure | Old | New |
| --- | ---: | ---: |
| Questions answered correctly | 93.3% | 97.5% |
| Source facts stated correctly | 99.2% | 100% |
| Places the reader could not follow, per draft | 3.4 | 3.8 |
| Unsupported statements, per draft | 0.19 | 0.06 |
| Internal names not put into plain words, per draft | 0.75 | 0.38 |
| Length of a draft, in characters | 752 | 890 |

- None of the criteria for "worse" was met. Both readers answered more questions correctly with the new version, but 16 drafts cannot prove that it is better.
- Internal names moved in the same direction as on the other models, without significance (p=0.22). Claude used few of them with the old version, so there was little to gain.
- New drafts were about 18% longer and had slightly more places that readers could not follow.

Five earlier held-out tasks, which this page does not describe, were run as well. Kimi and DeepSeek each wrote 2 drafts per task and version, 20 per version in all, and all were scored twice:

| Measure | Old, pass 1 | New, pass 1 | Old, pass 2 | New, pass 2 |
| --- | ---: | ---: | ---: | ---: |
| Questions answered correctly | 97.0% | 96.0% | 95.0% | 96.0% |
| Source facts stated correctly | 99.1% | 99.1% | 99.5% | 99.1% |
| Places the reader could not follow, per draft | 4.7 | 4.1 | 5.7 | 4.5 |
| Unsupported statements, per draft | 0.50 | 0.35 | 0.40 | 0.50 |

**No difference can be shown.** The two passes disagree on unsupported statements. The rule for the second pass was set before it ran: opposite directions mean no difference, with no third pass.

**A scoring error led to the second pass.** Two scoring jobs ran at the same time, so 4 drafts were scored twice and the later score overwrote the earlier one. The drafts had not changed, yet unsupported statements went from "old 0.35, new 0.55" to "old 0.50, new 0.35". All 40 drafts were scored again in full. Pass 1 in the table shows the numbers left after the overwrite. A scoring model judges differently each time, so a gap of a few tenths of an unsupported statement on a few drafts means nothing, here or in the other tables on this page. A check of all scoring records found 4 more drafts scored twice: three from the development tasks, two of them without a skill, and one old-version draft of the page update. The tables use the last score kept.

**One rule was tried and withdrawn.** The scores from before the overwrite prompted a "check both ways" rule: dates, reasons and explanations that appear in the draft but not in the source also need support from the source. In 20 rewritten drafts, readers answered 90.0% correctly, against 97.0% for the old version. That is 7 percentage points lower, and the limit set in advance was 3. The reason for adding the rule had itself come from the scoring error. The text went back to the version that had been reviewed and tested before.

### Editing wikis and long documents

Twelve tasks: nine edits of a long document (three of them only about shortening), two updates of an old page from meeting notes, and one consolidation of four pages that repeat each other. Kimi, DeepSeek and Codex wrote the drafts.

| Task | Version | Drafts | Original facts kept | Answered correctly | Unsupported statements per draft |
| --- | --- | ---: | ---: | ---: | ---: |
| Edit a long document, three development tasks | Old | 20 | 100% | 97.8% | 0.25 |
| Same | New | 20 | 100% | 95.7% | 0.75 |
| Edit a long document, four held-out tasks | Old | 16 | 99.4% | 95.6% | 0.06 |
| Same | New | 16 | 99.4% | 97.8% | 0.12 |
| Update an old page, held-out task | Old | 4 | 98.8% | 75.0% | 0.25 |
| Same | New | 4 | 97.6% | 81.2% | 0 |

Both versions are close to the maximum, so no difference can be shown. By the criteria set in advance, the result is "no regression, not proven better".

**The update rule was revised once.** Its first version lost content on the development task: 7 drafts kept 96.8% of the facts, against 100% for the draft of the skill without that rule. "Remove finished work from the to-do list" also removed how it was done and its progress, and "write 'not yet tested' for what was not tested" overwrote old numbers. After the revision, 7 new drafts kept 100%. Two questions, whether reprinting can safely be turned on for everyone and how many seconds a ticket now takes, were answered correctly 13 times out of 14, up from 6. The task had been used to change the rule, so it is not independent evidence. On the held-out task, one draft added the note about switching to the south gate but did not change the route table.

- **The loss of content could not be reproduced.** Three shortening tasks modeled on the real case held about 35 values each, counted one by one by a script. Neither version lost any. Whether "list the items first, then compare them" helps is therefore unproven.
- **The reference answer of the consolidation task is debatable.** The old pages disagree on the winter closing time, and none says which is newer. The reference answer picked one. Every version wrote "to be confirmed" and was marked wrong, although that is the safer reply. The reference answer was not changed afterwards.

### Weaknesses found and left as they are

- **Added explanations can be wrong.** The new version has slightly more unsupported statements. Most are explanations of terms and are correct, but one draft explained P75 as "95% of visits". The entry says not to invent anything when explaining, and this draft did not follow it.
- **A percentile in plain words can be read too narrowly.** Two drafts by Codex turned P75 into "75% of visits take less than 2.3 seconds", and one reader concluded that only some users got a faster page.

These came up on held-out tasks, so they are recorded here and were not used to change the rules.

## Routing

A model saw the names and descriptions of all skills and chose, for each request, the one skill to load first. Each request was put 10 times with each version of the description: 3 times to Kimi, 2 to Codex and 5 to Claude Opus 5.6. All 14 requests were made up in the style of real ones. The script is on the maintainer's machine (not committed).

| Requests | Model | Old description | New description |
| --- | --- | ---: | ---: |
| Seven requests to update or tidy a wiki: this skill chosen | Kimi, Codex | 21/35 | 34/35 |
| Same | Claude | 14/35 | 35/35 |
| Six requests that belong to other skills: correct skill chosen | Kimi, Codex | 29/30 | 29/30 |
| Same | Claude | 30/30 | 30/30 |

The source register points here by the original Chinese label of the first row, and a check fails if the label is missing: "更新和整理的七种说法，选对本技能的次数".

The fourteenth request, "the fields in the API document do not match the code", had no reference answer; neither version chose this skill. Five harder requests mention updating or tidying a wiki but really ask for new requirements, architecture or release scope. With each version, each of these was put 5 times to Kimi and Codex together and 5 times to Claude; this skill was never chosen. The routing task bank gained four tasks, two of which guard against pulling such requests in because they mention a wiki.

## Reviews

All reviews were run by Codex. The challenge is a second review that tries to break the change. Every finding was valid. All were fixed except those on the last rule in the table, which was withdrawn. The commit ids in the first three receipts are from before the local commits were combined into one, and those in the second group are the local commits before the fixes.

| What was reviewed | Review | Challenge | Incremental review of the fixes | Receipts |
| --- | --- | --- | --- | --- |
| The rebuilt entry | 1 P1, 4 P2, 1 P3 | 1 P1, 5 P2 | 2 P2 | `s13-review.json`, `s13-challenge.json`, `s13-delta.json` |
| Three rules added from the second user's data | 2 P2, 1 P3 | 1 P2 | 1 P2 | `s13-review-2.json`, `s13-challenge-2.json`, `s13-delta-2.json` |
| Three rules for editing wikis and long documents | 4 P2, 1 P3 | 2 P2 | 2 P2 | `s13-review-3.json`, `s13-challenge-3.json`, `s13-delta-3.json` |
| Rules for updating and tidying wikis | 2 P1, 7 P2, 1 P3 | 2 P1, 2 P2 | 1 P1, 2 P2 | `s13-review-4.json`, `s13-challenge-4.json`, `s13-delta-4.json` |
| The revised update rule | 1 P1, 4 P2 | 1 P1, 2 P2, the same as the first three from the review | 4 P2 | `s13-review-5.json`, `s13-challenge-5.json`, `s13-delta-5.json` |
| The "check both ways" rule, later withdrawn | none | none | 2 P2, 1 P3 | `s13-delta-6.json` |

In each of the first five groups, the fixes to the last incremental findings were checked by the author and not reviewed again. The record names what they were checked against for the first three: the source material, the handbook and register, and the old text.

The main things the findings changed (the receipts hold every finding):

- **The rebuilt entry.** The trigger "reread before reporting completion" had been lost and was restored. An example of a receipt cited a test of the old version as proof that the new one was fixed. Seven findings in the three rounds were in the rewriting examples: examples that teach "do not change facts" had added or changed facts themselves. A new source-register row now requires that an example contain only what its source says.
- **Names and ids.** Replacing every id with plain words would remove ticket numbers that the reader needs to look things up. Whether an id stays depends on whether the reader will use it or look it up, even if it is temporary. Only options that are still open need to be repeated.
- **Editing documents.** When an old document is edited, decided points in the source material count as well. All of them must stay; other content may go if the user is told. A new draft need not include every item of its source. A typo-only edit needs no item list, and no edit needs one for the parts it does not touch, but shortening an ordinary paragraph does need one. If the last pass deletes anything, compare again. "Do not publish while ownership is unsettled" covers standards documents only.
- **Wikis.** A synced copy could put internal content on a public page, so find out what readers may see before making a copy for people who cannot open the original, and do not reveal the name of an internal page to outside readers in a retirement note. Reducing an old page to one sentence would destroy its body and comments. Do not retire an old page while a dispute about it is open, and do not add text to a document that has been signed off and must keep its original. Say that such a document has been superseded only after all its content has been moved and nothing is disputed. Distinguish "not yet tested" from "tested, but the result is not available", and mark something that is live as "to be tested" only if it really has not been tested.
- **The update rule.** A rule that the author must say why something can now be done forces them to invent a permission that the source does not give. Several such findings, where a rule made the author state something the source does not say, were replaced by one principle: if the source does not say it, do not say it for the source.
