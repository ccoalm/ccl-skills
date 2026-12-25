# Session-vantage leakage

A kind of filler that agents write into **durable documents** (READMEs, design and architecture docs, comments and docstrings, decision records, skill text, delivery reports): the sentence takes the standpoint of **the session in which it was written**, not of the repository or document. It cites something only that session could see, says what changed instead of what is, or argues with a reviewer who is long gone. To a reader at HEAD such a sentence either cannot be resolved or is noise. It is a close relative of tighten-doc's DELETE #1 (the document talking about itself) but harder to spot: it seems to convey information while it really conveys how the author worked.

## The one test

Ask of every suspicious sentence: **can a reader who has only the repository or document at HEAD, and no session log, PR thread or uncommitted draft, resolve every reference in it and verify every claim?**

- No → first rewrite the **facts that are still true** as present-tense statements that stand on their own, then delete the process narration around them. Delete a whole sentence only when it contains no fact at all (an audit number, a retelling of the control flow).
- Yes → it is not leakage, even if it sounds "historical". But on a page that describes the **current state** (README, docs, docstring), a "change story" is still change narration even when it resolves: treat it as class 3 and move it to its home (commit / PR / decision record / postmortem).

## The 8 classes

1. **References to a dead design session**: `(decision 7)`, `(audit C2)`, `design §4.7`, `plan §1.4`, phase codes (`T4` / `W3` / `P-I`), "the design ledger", "(B ruling)". If there is a committed owner, cite it by name and path. If not, delete the reference and restate its fact so that it stands on its own.
2. **Stack / PR vantage**: "a later PR in this stack", "this PR adds", "the previous commit", "上一个 MR" (the previous MR). Write the mechanism or extension point that was delivered; unfinished work goes into a `TODO` marker or an issue reference.
3. **Change narration and words that depend on the moment of writing**: "used to", "no longer", "the old X", "以前 / 现在 / 不再" (before / now / no longer), and, on a page that describes the **current state**, words without an anchor that only made sense at the moment of writing ("this cut", "本次改动" (this change), "today", a "now" that contrasts with the past). The same wording does not count in a genre about change history that already names the version or incident. Describe the present behavior. Write a fixed regression as a **present-tense counterfactual** ("without X, Y happens"), not as repository history ("Y used to happen"). **Stable version identifiers are not in this class**: API / schema / protocol / product version numbers (a `v1` endpoint, `apiVersion: v2`, wire versions, package versions) resolve at HEAD and determine which contract a client must use. They are facts about the current state and must stay. What this class deletes is **using a version to tell a story** ("in v1 we did it this way, now it has changed").
4. **Review orchestration**: "Rejected in review:", "the reviewer confirmed", draft numbers ("v5 of this note"), attribution to a round ("r3 accepted"). Keep the decision and its reason; delete who said it and when.
5. **Comments that defend themselves to a reviewer**: "the cast is safe — it simply…", "this is correct because…", "这里不会越界，因为…" (this cannot go out of bounds, because …). A comment that defends its own correctness addresses the reviewer, not the maintainer. State the invariant that makes the code safe, and delete what the code already shows.
6. **Retelling and derivation logs**: control-flow narration ("first we X, then we Y"), walkthroughs of a test, proofs of an obvious branch. Delete them; keep only contracts or invariants that are not obvious.
7. **Hedges and leftover planning**: "probably fine for now", "should be enough", an unmarked "以后再说" (we'll deal with it later). Turn it into a `TODO`/`FIXME` that states the actual limit, or write that limit directly. Delete the hedge.
8. **Fragments of the working language**: in a passage written in one language, leftover pieces of another working language, or separators such as private section lines and untranslated terms; or the reverse. Translate or delete them.

## Related: three habits that go stale on pages about the current state

This extends class 3 to READMEs, architecture docs, package descriptions and other pages that **describe the current state**. Decision records, postmortems and changelogs are exempt, because change stories belong there.

- **Change history in place of the current state**: "previously / now / no longer / renamed / was moved", PR numbers, commits, positions in a stack. Describe the present mechanism. Put the change story into the commit / PR / decision record / postmortem and link to it when needed.
- **Notes on implementation status**: "implemented!", "future: …" or "TODO: 上线后…" (TODO: after launch …) in prose or in a figure. Status goes stale; its home is the repository layout and the manifest files. Write it as a fact, or turn it into a `TODO`/issue with an owner.
- **Inflated emphasis**: bold everywhere, words in capitals, "critically / 务必 (be sure to) / 极其重要 (extremely important)". Emphasizing everything emphasizes nothing. Keep emphasis only for **the clause that changes behavior**.

## What is not leakage (the overcorrection trap)

A sweep for references without this list goes wrong in both directions: it deletes durable references and leaves dead ones. The following must stay:

- **Issue / ticket references**: `#1470`, `TODO(name):` and "issue #N owns the follow-up" resolve at HEAD. Leave them where they are, on any page.
- **References to merged PRs / issues in decision records and postmortems**: change stories are what these two genres are for, so these are permitted evidence.
- **Reasons for suppressions**: why a lint-disable or coverage-ignore is there, what an empty catch means. This prose is needed. Correct a wrong reason; do not delete it.
- **Regression pins written as present-tense counterfactuals**: "without X, Y happens", "a naive X would …".
- **Measured values**: a calibration constant such as "(measured: 512 nests ≈ 0.15s)". The word "measured" says where it comes from, and that carries weight.
- **Old and new states at run time**: "new connections are accepted only after the old ones have drained" describes a runtime lifecycle, not change history.
- **Names of stages in the change-story section of a decision record**: "the first version delivered X" is safe there. Deictic words ("this cut" / "本次改动", this change) are banned on **pages about the current state**, which name no version or date, so the reader cannot know which change is meant. In a genre about change history (decision record, postmortem, changelog, release notes) they are normal prose as long as the document or section already says which version / release / incident / decision is meant. Do not delete them there.
- **Stable version identifiers**: a `v1` route prefix, `apiVersion`, schema/wire versions, package versions, the target version of a migration. They are facts about the current state and stay on any page.
- **External references that by design resolve outside the repository**: section numbers of a standard (RFC 9110 §10.1.5), the frame names of a design file. The ban on § is about uncommitted internal drafts, not about external standards or committed documents with section numbers of their own.
- **The project's voice, and the conventions of a genre**: "we" as the voice of the project; the Alternatives considered section of a decision record.

## How to fix it, and in what order

1. Ask for an explicit scope; do not assume that it is the whole repository. Leave frozen history (archived records, recorded fixtures / snapshots, output under test) alone: it keeps its original voice.
2. Audit read-only first. Find candidates with a bulk grep that includes hidden directories, then **judge each by its meaning**: the patterns are a probe, not the definition. Every round of human review finds instances that grep missed, so also read the densest prose in scope (module docstrings, READMEs, decision records).
3. Change the source before what is derived from it. For a generated list or table, change the source JSDoc / template and regenerate. For a string a model sees, the wording is behavior: mark it as a change that needs snapshot/eval support, and do not just tidy the words in passing.
4. Before you delete any sentence, list every proposition in it, then check it against the overcorrection trap above. It is a mistake to turn an obligation into an endorsement, to write an assumption as if it had been delivered, to delete a true fact, or to lose a source.
5. Verify. Run the bulk grep again and allow only hits on the exceptions above and in this section itself; confirm that every remaining reference resolves at HEAD; run the documentation gates for the surfaces you touched.

## How this relates to other rules here

- It belongs to the same family as DELETE #1 (the document talking about itself), #9 (editorial brackets) and #3 (rhetorical tails), but sorts by **vantage**, so that you can clean up class by class when you review a durable document an agent generated.
- The rule in `multi-perspective-research` that reflection on the process stays out of the deliverable, and the rule in `skill-extraction-workflow` that decision records of an implementation use the present tense and no spec-speak, are the same principle applied to their own deliverables.
- In a code review, cite this section through the comment and documentation items in `product-rd-workflow/references/code-review-checklist.md`.
