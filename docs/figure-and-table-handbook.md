# Figures and tables

Use this page when your document needs a figure or a table, or when a figure looks wrong and you cannot say why. It explains the rules that people need most. The complete rules are in [`figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md). For the text, read [Writing and polishing documents](doc-writing-handbook.md). For the figures that each type of document may need, read [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md).

In short: **decide the layout first. Let the claim, the one thing that the figure is meant to show, decide the type of figure. Let scripts check whatever a script can check. Judge the rest with one test: can people understand the figure without the text?**

## Decide the layout before you draw

Write the layout down once, in a file named `figure-contract.json`, and then keep to it for all figures. This is the layout contract. It must list the aspect ratios of the canvas (`canvas_ratios`), the font sizes (`font_scale`) and the colors (`color_tokens`). If one of them is missing, the checker rejects the contract.

The contract also has to say how much contrast each color has with its background, how much text fits into one box, and which elements form a group. There are no fixed fields for these, so write them into the file under names of your own; the checker ignores names that it does not know. Do not use the names of its four optional fields for this:

| Field | Meaning |
|---|---|
| `themes` | The background color of each theme, for example light and dark. The checker tests the contrast of the text on each of them |
| `semantic_colors` | The colors that have a meaning, such as a status. The checker measures how well people with a color vision deficiency can tell them apart |
| `ratio_tolerance` | How far an aspect ratio may be off. Without it, the ratio has to match exactly |
| `connector_classes` | A list of the CSS classes that mark a line as a connector, for example `["flow", "call"]`. Without it, they are `flow`, `edge`, `link`, `connector` and `arrow`. If you write one string instead of a list, no class counts, and the checker does not tell you |

Put the file into the folder of the figure or into one of the five folders above it. The checker does not look further up. There is an example in §5 of `figure-and-table-craft.md`.

Keep to the order below. **If you draw before the layout is decided, the next change of content means drawing the figure again**, even if you call it "adjusting the figure".

```mermaid
flowchart TD
  S["The document needs a figure or a table"] --> C{"Is there a layout contract?"}
  C -->|"no"| F["Write it first"]
  F --> Q
  C -->|"yes"| Q{"What does this claim describe?"}
  Q -->|"changes that are triggered by events: a lifecycle, transitions that are not allowed"| SM["State diagram"]
  Q -->|"messages between participants, where the order is the point"| SEQ["Sequence diagram"]
  Q -->|"steps, where each starts as soon as the one before it is done"| FLOW["Flowchart or activity diagram"]
  Q -->|"what contains what, what depends on what"| ARCH["Architecture diagram (choose the level of abstraction first)"]
  Q -->|"fields to compare, attributes by group, entries to look up"| TAB["Table"]
  Q -->|"differences, trends or relations in data"| DATA["Data chart: bar, line or scatter"]
  Q -->|"none of these"| NONE["Do not draw. A figure that only decorates is a burden"]
  SM --> V["Run the checkers, test the figure without the text, and look at it on the page where it is published"]
  SEQ --> V
  FLOW --> V
  ARCH --> V
  TAB --> V
  DATA --> V
```

*Figure 1: decide the layout first, then the type of figure. The type follows from **what the figure is meant to show**, not from the type of document or from habit.*

## Data in charts, and emphasis in the text

- **First write one sentence that says what the data shows. Then choose how to present it.** One or two numbers need no chart: the sentence is enough. Use a table to look up exact values, a bar chart to compare sizes, and a line chart to show a trend. If you cannot write that sentence, do not draw a chart.
- **Let the title of the chart state the conclusion.** Start the value axis of a bar chart at 0, put labels directly on the line or beside the bar, and highlight only the data that supports the conclusion.
- **Keep the platform's default font, size and line spacing for the text.** Use bold only for conclusions, actions, and limits that must not be broken. Color must never be the only signal.

The full rules are in §2b and §2c of `figure-and-table-craft.md`.

## The three rules people ask about most

The tag shows how strong the source of the rule is. The next section explains it.

| Rule | Source | What it means |
|---|---|---|
| What the figure is meant to show decides its type. Ask first **whether the changes are triggered by events** | `[外]` | This follows from what the diagram types mean in UML 2.5. If there is no order in time, do not draw a sequence diagram. If every transition is allowed, do not draw a state diagram |
| A figure must have a **title and a legend**, and **every line has one direction and a specific label** | `[外]` | These rules come from [C4](https://c4model.com/diagrams/notation), a way to draw software architecture. A label must say what happens. A bare `Uses`, `calls` or `depends on` is not allowed, and neither are `调用` and `依赖` in a Chinese figure |
| Text must have a contrast of **at least 4.5:1** with its background, and large text (18pt or more, or 14pt or more in bold) **at least 3:1** | `[外]` | WCAG 2.2, the guidelines for accessible web content, success criterion 1.4.3. The small explanations inside figures break this rule most often |

## How strong is the source of a rule?

Grade every rule about figures or tables before you write it down. **The grade tells you whether you can answer the question "where does this number come from?"** The skill and its checkers write the grades as the Chinese tags below.

| Tag | Meaning | What you may do | What you must not do |
|---|---|---|---|
| `[外]` (external) | There is an authoritative first-hand source | Call it an industry baseline, and name the source when you cite it | — |
| `[工]` (engineering) | It is an engineering convention, and people have seen what fails without it | Use it to prevent rework, and write it into the team's contract | **Call it an industry best practice** |
| `[禁]` (banned) | Someone checked and confirmed that it has no reliable source | Show people this entry when they want to make it a rule again | Bring it back in any form |

These rules are confirmed as `[禁]`. **Do not make them rules again**:

- A limit on how much of a text may be bold or highlighted.
- One figure for every N words.
- "No more than 40 Chinese characters per line", citing WCAG. WCAG only asks for a **way** for readers to make the lines that short. It does not say that you have to set your text like that. And the number 40 for Chinese, Japanese and Korean is just half of the 80 characters for other scripts.
- "White space improves comprehension by about 20%".

"No more than 25 words per sentence" is a different case. It is the house style of GOV.UK. You may cite it by that name, but only as `[工]`, not as an industry standard.

**What you measure in similar documents is not a threshold either.** You can say how your draft compares with public samples of the same kind, but that does not show that it is well written.

## What each of the two checkers covers

```
python3 skills/tighten-doc/scripts/figure-lint.py <svg directory or file>
python3 skills/tighten-doc/scripts/doc-lint.py   <document.md>
```

| | `figure-lint.py` | `doc-lint.py` |
|---|---|---|
| Checks | SVG figures | Tables and structure of Markdown documents |
| Blocks on (ERROR) | A missing title, text that overflows, low contrast, boxes whose shape and text are not grouped, a connector with no direction or with two, scripts inside the figure (also in attributes such as `onclick`), HTML inside the figure, anything that the figure loads from elsewhere (an image, symbol, font, style, filter and so on), a layout contract that is missing, invalid or not followed, invalid geometry, a file it cannot read | A table header that has only empty or placeholder cells, text that refers to a missing figure (only references written as `图 N`, and only if the document has a figure or a numbered caption), a file it cannot read |
| Only warns about (WARN), for example | A missing legend, connectors without a label, a background it cannot resolve | A column of numbers without a unit, a table that should be a figure, a document that puts too much into tables |
| Does not check | Whether the type of figure is right, whether the caption states a claim, whether people understand the figure without the text | How well the text reads (that is the job of the skill `tighten-doc`) |

The exit code is 1 if there is an ERROR and 2 if there are only WARNs. A script that stops at any exit code other than 0 therefore stops at a WARN too. **But 2 can also mean that nothing was checked**: no file was given, the folder has no SVG file, or `doc-lint.py` does not know an option. So never let a 2 pass without reading the output.

**A missing legend and an unlabeled connector do not block**, although the C4 rule itself is `[外]`. The checker can only guess whether they are there: it **measures distances and counts blocks of color**, and that method is only `[工]`. In tests it was wrong in both directions: it rejected a valid legend with two entries, and it let a figure pass because a comment contained the word `legend`. A guess should not block someone's commit. To make these checks block again, **the SVG itself has to say what belongs together** (with a group declared in the contract, `aria-labelledby` or `textPath`). A better threshold is not enough.

## The test that decides whether a figure is finished

> **Can people understand this figure on its own, without the text?**

To find out, send only the figure to someone who has not read the text. Can they tell you **what the figure claims**? If they cannot, the figure is not finished.

Half of this depends on the caption: **write what the figure claims, not what is drawn in it**. "Figure 1: system architecture" says nothing. "Figure 1: web pages and API calls take separate paths, and the AI services can run in any cloud" is a claim.

## When not to trust the checkers

1. **A figure that looks right on your machine can still be broken where it is published.** At least one platform changes which element lies on top when a figure is uploaded. If a shape and its text are not grouped, the shape can then cover the text. The checker finds this only for rectangles, or if the figure has no group at all. **Look at the published figure before you accept it.**
2. **The checker does not see every line as a connector.** It checks only a `<path>` or `<line>` that has an arrowhead or one of the classes for connectors. If you draw a line without either, or as a `<polyline>`, it checks nothing about that line: not its direction, not its label, and not whether it crosses another line.
3. **There can be more connectors without a label than the checker reports.** It looks for a label near the middle of each line. A section title that happens to be there hides a missing label.
4. **The checker skips checks if it cannot work out a color or a position.** Reasons are, for example, `transform`, a gradient, a CSS variable, a color written as `rgb(…)` or by its name, or a filled shape that is not a rectangle. It then warns with `CONTRAST-UNSUPPORTED` and skips these checks: contrast, everything about the themes, overflowing text, whether each shape is in one group with its text, the labels of connectors, lines that cross, and whether the lines run in one main direction. It still guesses whether there is a legend and whether the figure is only a list, but then these guesses can be wrong too. Check all of these yourself.
5. **The checker compares only colors written as `#…` with the contract.** If another color is not in the contract, it does not say so. If such a color is in `<defs>`, for example in an arrowhead, there is not even a `CONTRAST-UNSUPPORTED`.

**"No errors" does not mean "no problems".**

## Example: adding figures to a design document

1. **Decide the layout.** Write `figure-contract.json` as described above. A missing contract is a defect in itself, because nobody can then judge whether the figures are consistent.
2. **Choose the type of figure by the claim.** Draw a deployment diagram only if there are different deployments to show, and a sequence diagram only if components act in a certain order. **If there is no such claim, do not draw anything.**
3. **Draw the figure**, and write a caption that states the claim.
4. **Run the checkers.** You must fix every ERROR. Judge each WARN yourself.
5. **Look at the figure alone.** Can you say what it claims?
6. **Look at the published figure.** After you upload it to a shared document or a wiki, open it there. How it looks on your machine does not count.

## Further reading

- [All the rules: `figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md), with the rules for the checkers and a record of the checks that were removed
- [Writing and polishing documents](doc-writing-handbook.md), for the text
- [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md), for the figures that each type of document may need
