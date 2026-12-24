# Writing and polishing documents

> **When to come here**: you are writing a document, working on its wording or structure, polishing it, cutting filler and AI tone, or finishing it for delivery. [`tighten-doc`](../skills/tighten-doc/SKILL.md) owns the quality of the text; the **substance** of the document still goes to its owner first.
>
> In one sentence: **substance goes to its owner first, the text goes through tighten-doc, and you read it once more before you publish.**

## First separate substance from text

`tighten-doc` only handles the quality of the text before you publish. It does not settle the substance for you. This chart shows where to go:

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
| User story / acceptance criteria | `requirement-intent` |
| PRD / requirement document | `requirement-doc-writer`, once the requirement is settled (until then, `requirement-intent`) |
| Launch document / release notes / release evidence | `release-doc-writer` |
| Technical design / spec / plan / material for a delivery across stages | `product-rd-workflow` |
| Test case document | `test-artifact-management` |
| Retrospective / lasting lessons / skill changes | `skill-extraction-workflow` |
| Research brief | `multi-perspective-research` |

## When to use tighten-doc

Once the owner has settled the substance, use it **every time you finish a change to the text or structure of the deliverable**. Once on the first draft is too little, and on every turn is too much. Triggers:

- Adding, deleting, splitting or merging paragraphs or list items.
- Adding a heading or callout.
- Turning prose into bullets or a numbered list, or the other way round.
- Reordering sections.
- Introducing or renaming a term.

**Not needed** when you only fix typos, links or format, or when you move text that already passed the rubric in the same workflow and its readers and place of publication stay the same.

## What tighten-doc is for

It has one purpose: the reader understands exactly what the author means, with the least effort, and can act on it. It answers five questions in order. The two sections below on what it removes and how it shapes the text are part of the same five:

1. Who is the reader, and what do they most want to know?
2. Does the logic hold? First answer their question with one judgment, then support it with 2–5 points, each with a basis. Do not write in the order you did the work. If you have a flat list of metrics or items, first work out which is the result, which may be causes and which are details, then group them. Do not present something unproven as cause and effect.
3. Is everything they need there, and everything they do not need gone? For a handbook, walk through it from the start as if you had nothing installed and no permissions. Does each step have what it needs? How do you know it worked? If it did not, what do you do, and whom do you ask?
4. Does the reader understand each sentence the first time?
5. Did the meaning change, or did anything get lost? When you rewrite an old document or a wiki, or shorten text, first list every item in the part you will change. After writing, find each one in the result, and look again if the last pass deleted anything. Fixing only typos needs no list. Everything already decided (goals, owners, rules, thresholds and so on) must still be there; for anything else you drop, tell the user what you deleted and why.

Use it to update and tidy a wiki too:

- **Updating:** do not just add new information at the end. For each new fact, change every affected place on the page: the opening conclusion, numbers, risks, to-dos, and questions and answers. Where there is no new number, keep the old one with its date; write "to be measured" only for something never measured. When what the old page asks people to do has changed, write what to do now, and do not just delete it. If the new information does not say that something is now allowed, keep the old restriction.
- **Tidying several pages:** first decide which page is authoritative for each thing, and link the other pages to it. If two statements conflict and you cannot tell which is right, list them for the content owner. Once all the content has moved and nothing is open, and not before, mark the old page as retired and link it to the new one. Keep its text and comments. Do not change an original that has been signed off. The user decides whether to delete anything.

Details are in `skills/tighten-doc/references/wiki-upkeep.md`.

"Concise" does not mean fewer words. Delete what is useless, and make a short sentence longer if readers cannot follow it. The sources and the limits of each are in `skills/tighten-doc/references/source-evidence-map.md`.

## What tighten-doc removes

- Filler, padding and stock phrases.
- Talk about the document itself ("In this section we will…").
- Repetition and redundancy.
- AI tone (excessive politeness, piled-up parallel phrases, empty summaries).
- Wordiness. The text gets shorter and clearer and speaks to the reader, without losing a decision.

For collaborative documents (Feishu/Lark) it has comment-safe editing rules that keep comment anchors intact.

## How tighten-doc shapes the text (FORM)

Removing filler is only half of what `tighten-doc` does. The other half is giving the text its form:

- **Named links, not bare URLs**: `[real document name](url)`, not a long string of links.
- **One point per line**: break an enumeration into bullets or a table, not one long line joined with `;` (or `；` in Chinese).
- **Replace words the reader does not know with plain ones**: write for the reader (by default, a new colleague without context). Replace internal names, and names and numbers made up during the work; adding a gloss beside them is not enough. Keep the names and numbers a reader will use or look up, such as protocol, field, contract and service names or ticket numbers, even temporary ones. The first time one appears, say what it is and what it is for. An unfamiliar or invented abbreviation is worth introducing only when it is much shorter and used again and again.
- **Conclusion first (BLUF)**: start a bullet or paragraph meant for scanning with the conclusion, the action or the exact topic. Order narrative and reasoning by what the reader needs from them. **A condition that changes the conclusion** (a hard rule, threshold or exception) must stay in the same sentence and on the same screen as the conclusion. Do not weaken it by moving it later or into brackets.
- **Prefer the active voice, and the specific over the vague**: where work is divided or someone has to act, say who does what. If a sentence describes a state and the actor does not matter, leave it as it is; do not invent a subject. Use numbers, objects and thresholds, and delete empty phrases such as "improve across the board" or "push forward vigorously".

For how to judge abbreviations, reordering lists, what a first sentence promises, code comments and voice, see [how to judge writing](../skills/tighten-doc/references/writing-judgments.md).

## The read before you publish

**Before you share, publish, sync or open an MR** with any document that others will read (a spec, technical design, SOP, template, checklist, report, task card, launch material), confirm that it went through tighten-doc in this round. Record one line of evidence (the mode, the document, and what was applied or why nothing was), or an explicit waiver. A review of the substance (codex review, an engineering review) may mention readability along the way, but it does **not replace** this dedicated read.

> **This read is a separate pass from drafting**: reading as you write does not count. Stop writing, treat the changed block as if a stranger had just pasted it, and read it once for each class of defect: structure and repetition across sections, then wordy sentences and mixed language, then leftovers such as internal codes, talk about the document itself and bare URLs. If you say "I ran tighten" while you are still writing, this read has not happened. The test: if a reader can still paste you a single sentence with a leftover of the same class, you did not do the read.

## Worked example: sending out the first draft of a design

1. Substance: the architecture and scope of the solution → settle them with `product-rd-workflow` or the owner in the table above.
2. Text: once the substance is settled, use `tighten-doc` to remove filler, put the structure in order and use one term for each thing.
3. Before publishing: read it once more and record the line of evidence.
4. Sync to Feishu: comment-safe, without touching existing comments.

## Further reading

- [Figures and tables](figure-and-table-handbook.md) (how to choose a chart type, the hard rules of notation, the layout contract, and checkers you can run; this page covers only the text)
- [`tighten-doc` skill](../skills/tighten-doc/SKILL.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md) (it owns the substance of a written retrospective)
- [`CONTRIBUTING.md`](CONTRIBUTING.md), the part on changing docs
