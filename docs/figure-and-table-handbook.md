# Figures and tables

> **When to come here**: your document needs a figure or a table, or you have drawn a figure that looks wrong and you cannot say why.
> The criteria themselves are in [`tighten-doc/references/figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md);
> this page introduces them for people. For the text, read [writing and polishing documents](doc-writing-handbook.md). For document families and the figures each may need, read
> [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md).
>
> In short: **freeze the layout first, let the claim decide the chart type, and leave to a script whatever a machine can judge. Settle the rest with one test: can people understand the figure without the text?**

## The order while drafting

Do not change the order. **If you draw a figure before the layout is frozen, the next change of content throws it away.** You will call that "adjusting the figure", but you are drawing it again.

```mermaid
flowchart TD
  S["The document needs a figure / table"] --> C{"Is the layout contract frozen?"}
  C -->|"no"| F["Freeze first: canvas ratio · font size scale · color tokens and their contrast · text limit per cell · grouping unit"]
  F --> Q
  C -->|"yes"| Q{"What shape does this claim have?"}
  Q -->|"triggered by explicit events · about a lifecycle and illegal transitions"| SM["State diagram"]
  Q -->|"messages between participants · the order itself is the claim"| SEQ["Sequence diagram"]
  Q -->|"no event trigger · moves on as each action completes"| FLOW["Flowchart / activity diagram"]
  Q -->|"what contains what · what depends on what"| ARCH["Architecture diagram (decide the level of abstraction first)"]
  Q -->|"comparing fields · attributes by bucket · looking up entries"| TAB["Table"]
  Q -->|"differences · trends · relations in data"| DATA["Data chart (bar / line / scatter)"]
  Q -->|"none of these"| NONE["Do not draw. A decorative figure is a burden"]
  SM --> V["Run the checkers → pass the independence test → read back on the target"]
  SEQ --> V
  FLOW --> V
  ARCH --> V
  TAB --> V
  DATA --> V
```

*Figure 1: the order of decisions while drafting. The layout contract comes first; it is not finishing work. The chart type follows from **the shape of the claim it carries**, not from the document type or habit.*

## Data charts and emphasis in the text

- **First write the sentence the data should say, then choose the form**: put one or two numbers in a sentence, use a table to look up exact values, a bar chart to compare sizes, and a line chart to show a trend. If you cannot write that sentence, do not draw a chart.
- **The chart title states the conclusion**. The value axis of a bar chart starts at 0, labels sit directly on the line or beside the bar, and only the one thing you want to say is highlighted.
- **Use the platform's default font, size and line spacing for the text**. Use bold only for conclusions, things to do and limits that must not be broken. Color cannot be the only signal.

The full rules are in §2b and §2c of `figure-and-table-craft.md`.

## The three rules people are asked about most

| Rule | Source grade | Explanation |
|---|---|---|
| The shape of the claim decides the chart type. The question to ask is **whether explicit events trigger it** | `[外]` | What the UML 2.5 diagram types mean. If there is no order in time, do not draw a sequence diagram; if no transition is illegal, do not draw a state diagram |
| A figure must have a **title and a legend**, and **every line has one direction and a specific label** | `[外]` | C4 notation. One-word labels such as `Uses`, `calls` or `depends on` are not allowed, nor are `调用` and `依赖` in a Chinese figure |
| Text on its background **≥4.5:1**, large text (≥18pt, or ≥14pt bold) **≥3:1** | `[外]` | WCAG 2.2 SC 1.4.3. Small explanatory text inside figures breaks it most often |

## Three grades of source; mix them and you will be caught out

Grade every figure or table rule before you write it down. **The grade tells you whether you can answer "where does this number come from?"** The skill and its checkers write the grades as the Chinese tags below.

| Grade | Meaning | What it allows | What it does not allow |
|---|---|---|---|
| `[外]` (external) | There is an authoritative first-hand source | Call it an industry baseline, and name the source when you cite it | — |
| `[工]` (engineering) | An engineering convention + an observed class of failure | Use it to prevent rework, and write it into the team contract | **You must not call it an industry best practice** |
| `[禁]` (banned) | Someone checked and confirmed that it has no reliable source | Use the entry to stop others from making it a rule again | You must not bring it back in any form |

These rules are confirmed as `[禁]`. **Do not make them rules again**:

- A density for bold or highlights.
- A chart density of one figure per N words.
- "No more than 40 Chinese characters per line", citing WCAG. The original criterion asks for "a **mechanism** so that users can change it", and the CJK figure of 40 comes from halving the Latin figure of 80.
- "White space improves comprehension by about 20%".

"No more than 25 words per sentence" is no longer on this list. It is the house style of GOV.UK. You may cite it by name, but only as `[工]`, not as an industry standard.

**A measured distribution within a genre is not a threshold that a draft must meet.** You can say where this draft sits among public samples of the same genre, but you cannot conclude from that that it is well written.

## What each of the two checkers covers

```
python3 skills/tighten-doc/scripts/figure-lint.py <svg directory or file>
python3 skills/tighten-doc/scripts/doc-lint.py   <document.md>
```

| | `figure-lint.py` | `doc-lint.py` |
|---|---|---|
| Input | SVG | Tables and structure of Markdown |
| Blocking | Missing title, text overflow, low contrast, ungrouped cards, a connector with no direction or with two, content that is not self-contained, a missing or invalid contract or a deviation from it, invalid geometry, read failures | Table headers with only empty or placeholder cells, text that refers to a missing figure (only references written as `图 N`), read failures |
| Not blocking | Missing legend, unlabeled connectors, a background that cannot be resolved | Number columns without a unit, a table that should have been a figure, too much carried by tables |
| Not covered | Whether the chart type is right, whether the caption states a claim, the independence test | Quality of the text (belongs to `tighten-doc`) |

**Why a missing legend and unlabeled connectors do not block**: the C4 rule itself is `[外]`, but the checker recognizes them by **proximity and by counting color blocks**, which is a `[工]` proxy. In tests the proxy was wrong in both directions: it rejected a valid legend with two entries, and it let a figure through because a comment contained the word `legend`. A proxy should not block someone's commit. To make these checks block again, you need a **structural link** (a group declared in the contract / `aria-labelledby` / `textPath`), not a better-tuned threshold.

## The only acceptance test for a figure

> **Can people understand this figure on its own, without the text?**

To find out, send the figure alone to someone who has not read the text. Can they say **what the figure claims**? If not, the figure is not finished.

Half of this test depends on the caption: **write what the figure claims, not what is drawn in it**. "Figure 1: system architecture" says nothing. "Figure 1: the entry layer is separate from the API path, and AI capabilities are called across clouds without tying them to the main cloud" is a claim.

## Three cases where you cannot trust the checkers

1. **Green locally does not mean green on the target.** Some targets change the z-order when you push to them. A rectangle can then cover the text of an ungrouped "shape + text", while the local rendering is all green. **Read the figure back on the target before you accept it.**
2. **The number reported is a lower bound, not the total.** The checker finds connector labels by proximity, so a section title near the midpoint can hide the fact that a connector has no label.
3. **When the checker cannot resolve a background, it says so** (`CONTRAST-UNSUPPORTED`) and skips every criterion that depends on geometry. **Do not read "no error" as "no problem".**

## Worked example: adding figures to a design document

1. **Freeze the layout**: write `figure-contract.json` (canvas ratio, font size scale, color tokens and the contrast of each, text limit per cell, grouping unit). A missing contract is a defect in itself, because nobody can then judge consistency.
2. **Choose the chart type by the claim**: draw a deployment diagram only when deployments differ, and a sequence diagram only when components interact in an order. **If there is no such claim, do not draw anything**.
3. **Draw it, and write a caption that states the claim**.
4. **Run the checkers**: you must fix every ERROR; judge each WARN yourself.
5. **Pass the independence test**: looking at this figure alone, can you say what it claims?
6. **Read it back on the target**: after you push to Feishu or a wiki, open it there to confirm; the local rendering does not count.

## Further reading

- [The criteria themselves: `figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md) (with the rules of the checkers and a record of removed predicates)
- [Writing and polishing documents](doc-writing-handbook.md) (the text)
- [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md) (which figures each document family needs)
