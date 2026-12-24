# Closeout reread: triggers, evidence, register drift

This page expands the "After multi-round edits…" rule in `SKILL.md`. The trigger and the hard criteria are in that rule; the details of how to do it are here. If the two conflict, `SKILL.md` wins.

## When it is due

- By default, **before you share, sync, commit or publish**. For a round that contains only exempt small edits (typo / link / format), recording the exemption is enough.
- **Editing a live document in place (a collaborative doc, a wiki, a published page) has no "before publishing" moment**: every edit is published as you make it, and someone may be reading at that moment. The trigger moves to **after your last write**: before you finish, you must read back the whole document, or the whole affected surface, once.
- "Each edit was small" is no reason to skip it. **Every edit being right does not make the whole read right**: repetition, term drift and register drift only show across edits, and only a read of the whole can see them.

## Evidence this pass must produce

Read the affected delivery surface back against the rubric: repetition (including **the same content with a new face** that you introduced yourself earlier in this round), dense blocks, term drift, register drift, and whether each cell fits its column.

Afterwards, record five things:

- Which surface you read back.
- Which blocks changed since the last read of the whole. This is **the least you scan, not the most**: a section whose meaning this round's edits changed comes in too.
- Whether one of the triggers below for scanning the full card or the whole family applied.
- The defects you found, or an explicit "none".
- If the scope stopped at the changed blocks, why.

## Three things that do not replace it

Following the rubric line by line while you write, running only a grep at the end (a scan for half-width characters or leftover words), and a review of the substance: **neither alone nor together** are these evidence for this pass.

The mistake that keeps coming back is to take them as equivalent evidence and then publish the repetition you introduced yourself, which is exactly what one read of the whole would have shown.

## Register drift: the defect that rewriting introduces most often

When you revise an existing document, your new sentences use words more specialized than the original, and the bar for the reader goes up. The cause: an editor writes from **their own vocabulary**, not from that of the host document. The more deliberately plain the original, the more easily this happens.

How to check:

- You must take out this round's **new sentences** and read them on their own, not mixed into the whole text. Mixed in, you cannot tell whose words they are.
- Look up each term **in the text as it was before the change**. Never compare against the edited document: the new word is already in it, so you would never find a candidate. A term that did not occur before is a candidate.
- For every candidate you must do one of two things: replace it with wording the original already uses, or explain it on the spot in one plain sentence. Leaving it as it is does not count.
- At the end read only the new sentences. If they **do not sound like the person who wrote the original**, the register has drifted.

This also covers rewrites that point elsewhere: when you write "follow X" instead of copying the values, call X by the name the original already uses, not by your own jargon.

## Closeout checklist and full sweep before delivery

**The closeout checklist lists what blocks delivery; it is not a certificate.** Before you report "optimized" you must still finish Workflow 1–4, preserve every KEEP item and decided point, and do the whole closeout sweep below. The checklist only turns the most frequent blockers into a last gate that can be decided. Mark each item ✓ or N-A; if any item fails, do not report "optimized". Each item points to its canonical rule below or in the five questions and does not repeat all of it. Before you publish, sync or commit, stop generating, read each changed block line by line as if someone had just pasted it in, and only then judge:

1. **A callout, or the text inside a figure, makes one point.** Split a dense block with several points, or move it down into the text or a table. Check the form of figures against `figure-and-table-craft.md`.
2. **You have gone through the five questions in `SKILL.md` once**, and as the target reader, reading only the finished text, you find nothing you would stop to ask about or misunderstand (for a request to fix only typos, check only the places you changed and leave the rest). Internal names and management or business jargon the reader does not know are now plain words. Protocol, API, field and contract names stay, and so do compact `/` and `+` enumerations the user approved; explain a name that stays at first use if the reader does not know it.
3. **Numbering is continuous, and parent and child numbers match.** Drift in synonyms or labels within the family: **scan of the whole family = 0**.
4. **The figure and the text do not say the same thing twice** (the figure carries the flow; the text keeps the KEEP items). External baselines and standard values stand separately and name their source. Which gate decides follows the external-baseline rule: the internal gate if there is one; if not, state the source and do not invent a gate.
5. **Comment-safe**: for a collaborative document, first get the real number of comments. If it is > 0, make targeted edits instead of overwriting the whole document, and check the anchors and the count again afterwards. N-A only for a document that is local or not collaborative, or when you have fetched the comments and there are 0.
6. **Dirty scan = 0**: grep for fixed tokens, plus a human read of every line as if it had been pasted on its own (text about itself, rhetorical tails, repetition across sections and fake goals are not fixed tokens, so grep misses them).
7. **Every delivery surface has been decided** (an enumeration, not one ✓). First list **all** surfaces of this deliverable: remote copies, each attachment, each export and earlier generations. A checklist without the list of surfaces has not been run. Then give each surface **one of four states (mutually exclusive, never combined)**:
   - Published, with the marker you read back; "uploaded" or "command succeeded" alone does not count.
   - Not published by authorization, with the reason.
   - Blocked, with the remedy and the next step.
   - **Pending security disposition**, which **replaces** the other three when a deletion requirement applies. List it separately, not under blocked or still to publish. It is triggered by an objective finding (a credential, personal information under a deletion request, or incorrect instructions already judged harmful) or by the deletion decision of an owner with that authority. When unsure, treat it as triggered and ask the owner.

   If several generations exist, also mark the entry point of the current version and how the old ones were retired. If there is an export from an interactive source, also mark that it was exported fully expanded and counted against the source. **While any surface is blocked or pending security disposition, do not report "optimized" or "synced".** The definitions, the ways each state gets bypassed, and the handover rules are in `delivery-face-closeout.md`.

This checklist is the minimum that can be decided. It does not replace the full closeout sweep below (scanning again for an earlier class of defect after a later edit, turning long prose into bullets or numbered lists, and so on). If the user can still paste one line and point out a defect of the same class, the checklist was not really run: the check failed to fire, and "fix one more place reactively" is not the answer.

- **Review-completeness gate — a reactive single-point pass is not "optimized", and "dirty scan 0" from it is a false claim.** When a converged reference card already exists in the family, optimizing a sibling means a **systematic full-card audit against that reference skeleton + the entire rubric in one pass**: scan every section for the same defect classes the reference already shed (RACI/owner enumerations, owner-level detail on threshold mechanics, jargon and foreign-language tokens, repetition across sections, run-on `+`/`、` mega-lines, text about itself, why-walls) and fix them all at once before reporting done. Do not declare "optimized" or "dirty scan 0" while the user can still point at same-class defects you didn't sweep — the recurring complaint "你不认真看么" (did you not read it properly?) is the compliant-but-weak defect. Proactively de-jargon for the product/biz/exec reader; do not wait to be asked "这是什么/看不懂" (what is this / I do not understand) line by line.
- **A jargon term/label rename is a family-wide sweep, not per-card.** When plain-ifying a term or label that recurs across sibling cards (a gate name, a status word, an acronym), rename it across the whole card family in one pass and residual-scan the old term = 0 across all family cards; renaming only the card in hand causes intra-family term drift.
- **Standards-family dirty scan must include cross-doc drift terms.** For R&D standards, scan all sibling docs for old jargon, plain-text doc references, and bulk-replace artifacts before reporting done. Typical cleanup terms in Chinese team docs include `owner`, `deadline`, `runbook`, `Bitable`, `lockfile 未漂移` (lockfile has not drifted), `有限值` (finite value), bare quoted sibling titles, and spacing artifacts like `负责人 和` or `截止时间 和` (a stray space before "and"). Preserve true protocol/field names when they are part of the technical contract, but rewrite management/action wording into the language the readers use.
- **Full-pass ≠ token-pass — every audited line must be parsed as if the user had just pasted it on its own.** A full-card audit, "逐行修改" (revise line by line) or "整文档优化" (optimize the whole document) spreads attention thin across N lines, so you match patterns too fast and miss defects at token level. Run this standalone-paste parse on every line of a full pass:
  - Check every token for redundancy. Typical miss, a pile of synonyms: "宁过度拒答不越界" (rather refuse too much than overstep) + "不按比例" (not by proportion) + "0 容忍" (zero tolerance) state one threshold three times.
  - Pair every bracket with the clause before it and look for an echo. In "AI 只读、只建议、只生成草稿" (AI only reads, only suggests, only drafts) the third item is a sub-case of "只建议" (only suggests).
  - After a reorder, trace every "前者/后者/前一项" (the former / the latter / the previous item). When "A 改为 B" (change A to B) becomes "B 不是 A" (B, not A), "前者" (the former) still points at A.
  - Look for the same rule stated positively and negatively within one sentence: "须给路径，不得只否决不给出路" (must give a path, must not only veto without offering a way out).
  - Pair every sub-list with verbatim subsets in other sections: for example, the severity in brackets on hard rule L1 repeats a sentence of its sibling, the five preconditions in L2.

  Declaring a full pass clean when the user can find a problem by pasting one line overstates the depth of your evidence, and the next single-line paste will prove it.
- **New drafts don't escape the rubric.** Any newly-drafted content during this workflow — premise-rejection re-derive, doc split / new sub-card creation, family-wide refactor, or skeleton-from-scratch — must run WORKFLOW steps 1–4 (KEEP list → logic and writing → comparison item by item → read as the reader, dirty scan = 0) before push. "User approved the split / structure / premise core" approves the *structure*, not the content; the rubric still applies to every new draft. Skipping line-by-line audit on new content lets text about itself / the same rule stated positively and negatively across sentences / a label repeating itself / verbatim subsets of another section / fake goals slip through, and the next message will be "有用技能优化内容么" (did you use the skill to optimize this?).
  - **Cadence for added blocks**: owner decides substance → run one tighten pass each time deliverable text/structure settles → a final closeout sweep before "done".
  - **The closeout sweep is a read separate from drafting** — leave generate-mode and re-read the changed blocks as if just pasted, swept by the defect-classes present, re-scanning an earlier class if a later edit reintroduces it. Applying the rubric inline while still drafting is the default miss (established self-editing practice: one blended sweep lowers catch rate).
  - **What the sweep does**: replace newly-coined or internal jargon with plain words; preserve protocol/API/field/contract names and explain them at first use if the target reader — default: a new teammate without source context — wouldn't know them (one glossary block when many such names scatter); convert long prose to bullets and decision-blobs to numbered lists.
  - **Fire on the objective edits** (add/**delete**/split/merge paragraphs or list items — deleting a paragraph or list item also fires, since it can silently drop a KEEP / decided point — new heading/callout, prose↔bullet/numbered, section reorder, introduce/rename term), not a vague "materially"; trivial already-rubriced edits stay exempt **only for same-workflow carry-over with audience and publication surface unchanged** (re-fire when an already-swept block is moved to a different reader, publish target, or a later/unrelated workflow). Leaving these for the user to surface term by term or paragraph by paragraph is the reactive-discovery failure ("baggage 是啥", what is "baggage"? / "这也要优化成 1,2,3", this should be a 1, 2, 3 list too).
  - **A regeneration / re-sync that rebuilds or may change reader-facing prose/structure is itself a firing pass — machine re-emit is NOT exempt.** Rebuilding a deliverable from updated source and re-publishing it (re-pushing a Feishu/wiki page, regenerating a doc) feels mechanical, but each such regen re-authors prose/structure and must run the closeout sweep on the changed output — running tighten once on the first draft and skipping it across later regens is how filler/meta accretes unseen. (A byte-identical republish, metadata-only sync, or unchanged already-swept block stays exempt.) The sweep especially targets review-round artifacts that pile up across iterations: in a **non-provenance** deliverable, process/version self-narration (version-composition notes, "已过 N 方评审" (reviewed by N parties) review history) and review-provenance tags (parenthetical "(per <reviewer/rule>)"-style cross-refs added during review rounds) are text about itself / editorial brackets (DELETE #1/#9) — they belong in chat or review notes, never baked in; a genuine changelog / audit / release-note may legitimately carry version content.

## Zero-loss check for final revisions, and separate reader's and working editions

- **Do not append to a final version, and end every revision round with a zero-loss check.**
  - **Applies to** reader-facing deliverables that **can be maintained in place**. The ban on appending does not apply where the document itself is a changelog, audit record, release note or formal erratum, or has been signed off, is append-only or must keep its original: use versioning or an appendix there.
  - **Integrate the change into the existing structure** of a settled deliverable: correct the text or the table, and rearrange sections if necessary. Never add a "revision", "update" or "additional notes" section at the end; round after round of appending turns the final version into a process log.
  - **On a collaborative document, comment-safe comes before not appending.** When comment anchors make a safe rearrangement in place impossible, a versioned replacement or a clearly marked erratum or appendix is allowed (the old version stays and points to the new one). Never destroy comments to satisfy a ban on form.
  - **Run the zero-loss check at the end of every round.** Compare against a list of **stable identifiers plus key values, units and the qualifiers of conclusions, and check what belongs to what**: which value or qualifier hangs on which entity, series or row. All values present but attached to the wrong thing is a loss too. A count is only a quick sanity check: an unchanged count may hide a wrong replacement (false green), and a changed count may be a legitimate merge or withdrawal (false red). Put the additions and deletions you intended this round into the list of expected changes before you judge.
  - **Keep the list with the working edition or in an access-controlled workspace** (work records do not go into the directory you publish to readers) **and tie it to the version before the revision.** When a revision spans sessions, rebuild the diff from that baseline. Never infer the baseline from the current output, or a lost entity will look as if it had never been there.
  - **Check derived artifacts too**: compare charts, exports and attachments regenerated from this document before and after the revision against the same list, not by a glance. Regeneration is where data is lost silently most easily.
- **Separate the reader's edition from the working edition: process traces move to another home, they are not deleted.** When one deliverable has to serve outside readers and also carry internal records (full appendices, coverage worksheets, review history, revision history), restructure the reader's edition around "how to read it / the three things to remember / how to use it". Coverage worksheets, revision history and review records go only into the working edition.
  - **The split itself is a structural decision that this skill does not make on its own.** For the spec / standards / guideline family, first report a split candidate, as §0 of `deliverable-doc-genre-skeletons.md` says, and carry it out after the owner has settled the doc set. Splitting a single deliverable also needs the explicit consent of the user or the content owner.
  - **When you split, record** that **the working edition is the only editable source of truth for load-bearing content and the reader's edition is derived from it in one direction**; the access boundary of the working edition (review history and other internal content does not go out with the reader's edition); and the version of the working edition it is synced to. Never change load-bearing fields (numbers, qualifiers, conclusions) in the reader's edition alone: when you find a difference, correct the working edition and derive again. Changes to the wording of the reader's edition must also be written back to the working edition or stored as derivation changes that can be replayed; otherwise the next derivation silently overwrites them.
  - **Comments on the reader's edition flow back.** Each time before you regenerate the reader's edition from the working edition, first deal with **every** unresolved comment on it. Register those about load-bearing content in the working edition and resolve them there before you derive; for the rest, preserve the anchors under the comment-safe hard rule. This keeps the two editions from diverging for good and comments from disappearing silently.
  - Process self-narration that the regeneration rule above deletes is not thrown away when a working edition exists: move it there. (The same discipline for research deliverables is held by the rule in `multi-perspective-research` that reflection on the process stays out of the deliverable.)

## After renaming or deleting a heading, look for references elsewhere

Every part of the entry page's `git grep -F --untracked -- "$old_heading"` matters:

- `-F --`: a heading that starts with `-` is not taken for an option.
- `--untracked`: new files that are not staged yet are searched too, so the result is not falsely clean.
- A document checker never opens files that are not Markdown (install and build scripts, CI configuration, Makefile help, code comments). Only this step covers them.
- A link checker only checks that the file exists. It does not check the `#fragment`, and it does not see a pointer written into a sentence, such as "see the X section of that file".
- After a paragraph has moved, the places that pointed to it may no longer lead to a decision that has to stay, which amounts to losing it silently. Confirm for each of them that it still gets there.
- Do the same before deleting a repeated sentence in bulk: a sentence that is boilerplate in most documents may be the whole content of one.
