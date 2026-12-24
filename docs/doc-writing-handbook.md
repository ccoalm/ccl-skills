# Writing and polishing documents

> **When to come here**: how to write a document, its wording, structure and polish, removing filler and AI tone, and finishing it for delivery. The quality of the text belongs to [`tighten-doc`](../skills/tighten-doc/SKILL.md); the **substance** of the document still goes to its owner first.
>
> In one sentence: **substance goes to its owner first, the text goes through tighten-doc, and you read it once more before you publish.**

## First separate substance from text

`tighten-doc` only handles the quality of the text before you publish. It does not settle the substance for you. Route with this chart:

```mermaid
flowchart TD
  D["Write / change a document"] --> Q{"Are you changing substance or text?"}
  Q -->|"format only (alignment / tables / fences)"| FMT["Edit directly, no skill needed"]
  Q -->|"architecture / scope / rules / facts"| OWN["Go to the owner first (see the table below)"]
  Q -->|"wording / structure / length / tone"| T["tighten-doc"]
  OWN --> T
  T --> WHEN["Use it whenever text or structure has settled (added · split or merged · turned into bullets · reordered · terms)"]
  WHEN --> PUB["Before you publish: stop writing, then read once more for each class of defect → record one line of evidence"]
```

## Who owns the substance

Before `tighten-doc` takes over, the substance of the document needs an owner:

| What you are writing | Owner of the substance |
|---|---|
| PRD / requirement document / user story / acceptance criteria | `requirement-doc-writer` (if the requirement is not clear yet, `requirement-intent` first) |
| Launch document / release notes / release evidence | `release-doc-writer` |
| Technical solution / spec / plan / material for a delivery across stages | `product-rd-workflow` |
| Test case document | `test-artifact-management` |
| Retrospective / lasting lessons / skill changes | `skill-extraction-workflow` |
| Research brief | `multi-perspective-research` |

## When to use tighten-doc

Once the owner has settled the substance, use it **every time a piece of text or structure to deliver has settled**: not only on the first draft, and not mechanically on every turn. Triggers:

- Adding, deleting, splitting or merging paragraphs or list items.
- Adding a heading or callout.
- Turning prose into bullets or a numbered list, or back.
- Reordering sections.
- Introducing or renaming a term.

**Not needed**: pure typos, links or format; and moving text that already passed the rubric in the same workflow, with the same readers and the same place of publication.

## What tighten-doc is for

It has one purpose: let the reader understand exactly what the author means with the least effort, and be able to act on it. It answers five questions in order; "what it removes" and "how it shapes the text" below are both part of them:

1. Who is the reader, and what do they most want to know?
2. Does the logic hold? First answer their question with one judgment, then support it with 2–5 points, each with a basis. Do not write in the order you did the work. For a flat list of metrics or items, first work out which is the result, which may be causes and which are details, then group them; do not write something unproven as cause and effect.
3. Is everything they need there, and everything they do not need gone? For a handbook, walk through it from the start as if you had nothing installed and no permissions: is everything ready that each step uses, how do you know that it worked, and what do you do, or whom do you ask, if it did not?
4. Does the reader understand each sentence the first time?
5. Did the meaning change, or did anything get lost? When you rewrite an old document or a wiki, or shorten text, first list every item in the part you will change. After writing, find each one in the result, and look again if the last pass deleted anything. Fixing only typos needs no list. Everything already decided (goals, owners, rules, thresholds and so on) must still be there; for anything else you drop, tell the user what you deleted and why.

Use it to update and tidy a wiki too:

- **Updating:** do not just add new information at the end. For each new fact, change every affected place on the page: the opening conclusion, numbers, risks, to-dos, and questions and answers. Where there is no new number, keep the old one with its date; write "to be measured" only for something never measured. When what the old page asks people to do has changed, write what to do now, and do not just delete it. If the new information does not say that something is now allowed, keep the old restriction.
- **Tidying several pages:** first decide which page is authoritative for each thing, and link the other pages to it. Where statements conflict and you cannot decide, list them for the content owner. Only when all content has moved and nothing is open do you mark the old page as retired and link it to the new one, keeping its text and comments. Do not change an original that has been signed off. The user decides whether to delete anything.

Details are in `skills/tighten-doc/references/wiki-upkeep.md`.

"Concise" does not mean fewer words: delete what is useless, and make a short sentence longer when nobody understands it. The sources and the limits of each are in `skills/tighten-doc/references/source-evidence-map.md`.

## What tighten-doc removes

- Filler, padding and stock phrases.
- Talk about the document itself ("In this section we will…").
- Repetition and redundancy.
- AI tone (excessive politeness, piled-up parallel phrases, empty summaries).
- Wordiness: shorter, clearer and written for the reader, without losing a decision.

For collaborative documents (Feishu/Lark) it has comment-safe editing rules, so comment anchors stay intact.

## How tighten-doc shapes the text (FORM)

Removing filler is subtraction; this is the addition, and it is just as much part of `tighten-doc`:

- **Named links, not bare URLs**: `[real document name](url)`, not a long string of links.
- **One point per line**: break an enumeration into bullets or a table, not one long line joined with `;` (or `；` in Chinese).
- **Replace words the reader does not know with plain ones**: write for the reader (by default, a new colleague without context). Do not keep internal names, or names and numbers made up during the work; a gloss alone is not enough. Keep names and numbers the reader will use or look up, such as protocol, field, contract and service names or ticket numbers, even temporary ones, and say what each is and what it is for the first time it appears. An unfamiliar or invented abbreviation is worth introducing only when it is much shorter and used again and again.
- **Conclusion first (BLUF)**: a bullet or paragraph meant for scanning starts with the conclusion, the action or the exact topic; narrative and reasoning are organized by the purpose of reading. **A condition that changes the conclusion** (a red line, threshold or exception) stays in the same sentence and on the same screen as the conclusion; do not weaken it by moving it later or into brackets.
- **Prefer the active voice, and the specific over the vague**: where work is divided or someone has to act, say who does what. A sentence about a state where the actor does not matter can stay; do not invent a subject. Use numbers, objects and thresholds, and delete empty phrases such as "improve across the board" or "push forward vigorously".

For how to judge abbreviations, reordering lists, what a first sentence promises, code comments and voice, see [how to judge writing](../skills/tighten-doc/references/writing-judgments.md).

## The read before you publish

Any document for others to read (a spec, technical design, SOP, template, checklist, report, task card, launch material) must have passed tighten-doc in this round **before you share, publish, sync or open an MR**. Record one line of evidence (the mode, the document, and what was applied or why nothing was), or an explicit waiver. A review of the substance (codex review, an engineering review) may mention readability along the way, but it does **not replace** this dedicated read.

> **This read is a separate pass from drafting**: reading as you write does not count. Stop writing, treat the changed block as if a stranger had just pasted it, and read it once per class of defect (structure and repetition across sections / tightening sentences and removing mixed language / a scan for leftovers). "I ran tighten" while you are still writing means that this read has not happened. The test: if a reader who gets a single sentence on its own can still find a leftover of the same class, the read was not done.

## Worked example: sending out the first draft of a solution

1. Substance: the architecture and scope of the solution → settle them with `product-rd-workflow` or the owner in the table above.
2. Text: once settled, use `tighten-doc` to remove filler, put the structure in order and unify terms.
3. Before publishing: read it once more and record the line of evidence.
4. Sync to Feishu: comment-safe, without touching existing comments.

## Further reading

- [Figures and tables](figure-and-table-handbook.md) (choosing a chart type, hard rules of notation, layout contract, checkers you can run; this page covers only the text)
- [`tighten-doc` skill](../skills/tighten-doc/SKILL.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md) (it owns the substance of a written retrospective)
- [`CONTRIBUTING.md`](CONTRIBUTING.md), the part on changing docs
