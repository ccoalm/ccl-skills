# Writing and polishing documents

Use this page when you write a document for other people, improve its wording or structure, cut filler or AI tone, or get it ready to publish. [`tighten-doc`](../skills/tighten-doc/SKILL.md) takes care of how a document reads. What the document says has to be settled first, with the skill that is responsible for the subject.

In short: **settle the content, run the text through `tighten-doc`, and read it once more before you publish.**

## Settle the content first

`tighten-doc` makes a text easier to read. It does not decide what the text should say. Start here:

```mermaid
flowchart TD
  D["You write or change a document"] --> Q{"What are you changing?"}
  Q -->|"only the format: alignment, tables, code fences"| FMT["Just edit it. No skill is needed"]
  Q -->|"architecture, scope, rules or facts"| OWN["Settle it first, with the skill from the table below"]
  Q -->|"wording, structure, length or tone"| T["tighten-doc"]
  OWN --> T
  T --> WHEN["Run it each time a change to the text or structure is finished"]
  WHEN --> PUB["Before you publish: stop writing, read once more for each kind of problem, and record one line of evidence"]
```

## Which skill settles the content

| What you are writing | Settle the content with |
|---|---|
| User stories or acceptance criteria | `requirement-intent` |
| A PRD or requirements document | `requirement-doc-writer` once the requirement is settled, `requirement-intent` until then |
| A launch document, release notes or release evidence | `release-doc-writer` |
| A technical design, spec or plan, or documents for a delivery in several stages | `product-rd-workflow` |
| Test case documents | `test-artifact-management` |
| A retrospective, reusable lessons, or a change to a skill | `skill-extraction-workflow` |
| A research brief | `multi-perspective-research` |

## When to run `tighten-doc`

Once the content is settled, run it **every time you finish a change to the text or structure of the document**, even if each edit was small. Running it once, on the first draft, is not enough. Running it again and again while you are still in the middle of a change is too much. Run it after you have:

- added, deleted, split or merged paragraphs or list items
- added a heading or a callout
- turned prose into bullets or a numbered list, or the other way round
- changed the order of sections
- introduced or renamed a term

You **do not need it** when you only fix typos, links or format. You also do not need it for text that has already been through it in the same workflow and that you only move, as long as its readers and the place where it is published stay the same.

## The five questions it answers

`tighten-doc` has one purpose: readers understand exactly what the author means with as little effort as possible, and can act on it. It answers five questions in this order:

1. **Who is the reader, and what do they most want to know?**
2. **Does the logic hold?** Start with the answer to the reader's question, in one clear conclusion. Support it with two to five points, each backed by reasons or evidence. Do not write in the order in which you did the work. If you have a flat list of metrics or items, first work out which are results, which may be causes and which are details, and group them that way. Do not present something unproven as cause and effect.
3. **Is everything they need there, and everything they do not need gone?** If the document teaches people to do something, walk through it from the start as if you had nothing installed and no permissions. Does each step have what it needs? How do you know that it worked? If it did not, what do you do, and whom do you ask?
4. **Does the reader understand each sentence the first time?**
5. **Did the meaning change, or did anything get lost?** Before you rewrite an old document or a wiki page, or shorten a text, list every item in the part that you will change: statements, numbers, steps, rules, exceptions, links, goals. Afterwards, find each one in the new text. If you delete anything after this check, check again. Everything already decided (goals, owners, rules, thresholds and so on) must still be there. If you drop anything else, tell whoever gave you the task what you deleted and why. You need no list when you only fix typos.

"Concise" does not mean "fewer words". Delete what is useless, and make a short sentence longer if readers cannot follow it. The sections below, on what `tighten-doc` removes and how it shapes the text, apply these questions.

`skills/tighten-doc/references/source-evidence-map.md` lists the sources behind these rules and the limits of each.

## Updating and tidying a wiki

**To bring new information into a page**, do not just add it at the end. For each new fact, change every place on the page that it affects: the conclusion at the top, the numbers, risks and to-dos, and the questions and answers.

- Where there is no new number, keep the old one with its date, unless it was withdrawn or turned out to be wrong. Write "to be measured" only for something that was never measured. If it was measured and only the result is missing, write that.
- If the page told people to do something and that has changed, do not just delete the old instruction. Write what to do now.
- If the new information does not say that something is allowed now, keep the old restriction.

**To clean up several pages on one subject**, first decide which page is authoritative for each topic, and link the other pages to it.

- Before you replace content with a link, check that all readers can open the authoritative page. If some of them are not meant to see it, keep a separate page with the part that they may see. Publish that page only after the owner of the authoritative one has confirmed it, and do not say in it where the content comes from.
- If two statements conflict and you cannot tell which is right, list both for the person who is responsible for the content.
- Mark an old page as retired, with a link to the new one, only when all its content has moved and no question is open. Keep its text and its comments. If some of its readers cannot see the new page, do not name or link it. Write only that the old page is retired, and where these readers can go.
- If a document was signed off and has to stay exactly as it is, do not change anything in it. Do not even write on it that it is retired. When its replacement is complete, say so on the new page or in the index.
- Do not delete anything yourself. Whoever gave you the task decides that.

The details are in `skills/tighten-doc/references/wiki-upkeep.md`.

## What it removes

- filler, padding and stock phrases
- text about the document itself ("In this section we will…")
- repetition
- the tone of AI-written text: too many polite phrases, one sentence after the other with the same pattern, summaries that say nothing
- words that add nothing, so that the text gets shorter and clearer and still contains every decision

It also protects comments, whatever platform the document is on. It overwrites a whole shared document only if the document is yours and nobody else has commented on it. Otherwise it changes only the passages that need it, or gives you a list of proposed changes. Even a small change can detach a comment, if it touches the words that the comment is attached to. So `tighten-doc` looks up these words before it edits, keeps them as they are, and checks the comments again afterwards.

## How it shapes the text

Removing filler is only half of the work. The other half is how the text is presented:

- **Give every link a name.** Write `[real document name](url)`, not a bare URL.
- **Make one point per line.** If a sentence contains a list, turn it into bullets or a table. Do not join the items into one long line with `;` (or `；` in Chinese).
- **Use plain words for anything the reader does not know.** If you do not know who will read the text, write for a new colleague who has no context. Replace internal names, and labels and numbers that were invented during the work. An explanation next to them is not enough. Keep the names and numbers that readers will use or look up, even temporary ones: protocols, fields, contracts, services, ticket numbers. The first time one appears, say what it is and what it is for. Introduce an unfamiliar abbreviation, or one of your own, only if it is much shorter and you use it again and again.
- **Put the conclusion first.** If people will scan a bullet or paragraph, start it with the conclusion, the action or the exact topic. Tell a story or build an argument in the order that the reader needs. A condition that **changes the conclusion**, such as a hard rule, a threshold or an exception, must stay in the same sentence and on the same screen as the conclusion. Do not weaken it by moving it further down or into parentheses.
- **Prefer the active voice and specific words.** Where work is divided or someone has to act, say who does what. If a sentence describes a state and it does not matter who caused it, leave it as it is, and do not invent a subject. Use numbers, objects and thresholds. Delete empty phrases such as "drive alignment" or "take it to the next level".

For abbreviations, the order of lists, first sentences, code comments, and active or passive voice, see [how to judge writing](../skills/tighten-doc/references/writing-judgments.md).

## The last read before you publish

Do this read **before you share, publish, sync or commit a document that others will read, or open a merge request (MR) with it**: a spec, a technical design, an SOP, a template, a checklist, a report, a task card, launch material. If you edit a live page, where every change is public at once, do it after your last edit, and read the whole page.

You do not need it for a private draft that nobody reviews yet. You also do not need it for a text that has not changed since its last recorded read, as long as its readers and the place where it is published stay the same. If this round only fixed typos, links or format, it is enough to write that down.

1. Check that the document has been through `tighten-doc` in this round of changes.
2. **Stop writing.** Then read at least every block that you changed, as if a stranger had just pasted it in. Read once for each kind of problem: first for structure and for repetition across sections, then for wordy sentences and mixed languages, and then for things that do not belong in the text, such as internal codes, text about the document itself and bare URLs. If you change something during this read, look again for the problems that the change may have brought back.
3. Record one line of evidence, for example in your report or in the merge request: the mode, the document, and what you changed or why nothing needed a change. The mode is *draft* (notes become a first version), *rewrite* (a document gets a new structure) or *tighten* (filler and overlong sentences go).

If you publish without this read, record a waiver in the same place: a line that says why. A waiver counts in only two cases: whoever gave you the task asked for it, or something makes the read impossible. In the second case, name the obstacle, the risk, and who acts next. A reason of your own, such as being short of time, does not count. If the document needs the read and has neither the read nor such a waiver, do not report it as published, shared, synced or committed.

Rereading while you write **does not count**. If you say "I ran `tighten-doc`" while you are still writing, this read has not happened. There is a simple test: if a reader still finds a sentence with one of the problems from step 2, you did not do this read.

A review of the content, by another AI model or by an engineer, may mention readability along the way, but it **does not replace** this read.

## Example: sending out the first draft of a design

1. **Content.** Settle the architecture and scope with `product-rd-workflow`, or with another skill from the table above.
2. **Text.** Use `tighten-doc` to remove filler, improve the structure, and use the same term for the same thing.
3. **Last read.** Read it once more and record the line of evidence.
4. **Shared document.** If the design is also in a shared document, update it in a way that leaves the comments of others alone.

## Further reading

- [Figures and tables](figure-and-table-handbook.md): how to choose a type of figure, the rules for drawing it, and scripts that check it. The page you are reading covers only the text.
- [The `tighten-doc` skill](../skills/tighten-doc/SKILL.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md): the content of a written retrospective is settled there.
- [`CONTRIBUTING.md`](CONTRIBUTING.md#if-you-change-only-pages-for-people), the part on changing docs
