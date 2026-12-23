# Figures and tables

> **When to come here**: a document needs a figure or a table, or a figure is drawn but looks wrong and you cannot say why.
> The criteria themselves are in [`tighten-doc/references/figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md);
> this page is the entry for people. The text belongs to [writing and polishing documents](doc-writing-handbook.md), and document families with their candidate figures to
> [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md).
>
> In one sentence: **freeze the layout first, let the claim decide the chart type, leave to a script what a machine can judge, and settle the rest with one test: can people understand it without the text?**

## The order while drafting

The order cannot be reversed. **A figure drawn before the layout is frozen is thrown away by the next change of content**: it is booked as "adjusting the figure", but it is really drawing it again.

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

*Figure 1: the order of decisions while drafting. The layout contract is a precondition, not finishing work. The chart type follows from **the shape of the claim it carries**, not from the document type or habit.*

## Data charts and emphasis in the text

- **First write the sentence the data should say, then choose the form**: put one or two numbers in a sentence, use a table to look up exact values, a bar chart to compare sizes, and a line chart to show a trend. If you cannot write that sentence, do not draw a chart.
- **The chart title states the conclusion**. The value axis of a bar chart starts at 0, names stand directly on the line or beside the bar, and only the one thing you want to say is highlighted.
- **Font, size and line spacing of the text use the platform's default styles**. Use bold only for conclusions, things to do and limits that must not be broken. Color cannot be the only signal.

The full rules are in §2b and §2c of `figure-and-table-craft.md`.

## The three rules people are asked about most

| Rule | Source grade | Explanation |
|---|---|---|
| The shape of the claim decides the chart type; the dividing question is **whether explicit events trigger it** | `[外]` | The semantics of UML 2.5 diagram types. Without an order in time, no sequence diagram; without illegal transitions, no state diagram |
| A figure must have a **title and a legend**, and **every line has one direction and a specific label** | `[外]` | C4 notation. One-word labels such as `Uses`, `calls` or `depends on` are not allowed, nor are `调用` and `依赖` in a Chinese figure |
| Text on its background **≥4.5:1**, large text (≥18pt, or ≥14pt bold) **≥3:1** | `[外]` | WCAG 2.2 SC 1.4.3. Small explanatory text inside figures breaks it most often |

## Three grades of source; mix them and you will be caught out

Grade every figure or table rule before you write it down. **The grade decides whether it stands up to "where does this number come from?"** The skill and its checkers write the grades as the Chinese tags below.

| Grade | Meaning | What it allows | What it does not allow |
|---|---|---|---|
| `[外]` (external) | There is an authoritative first-hand source | Calling it an industry baseline; name the source when you cite it | — |
| `[工]` (engineering) | An engineering convention + an observed class of failure | Preventing rework, writing it into the team contract | **You must not call it an industry best practice** |
| `[禁]` (banned) | Checked, and confirmed to have no reliable source | Stopping others from setting it up again | Bringing it back in any form |

Rules confirmed as `[禁]`; **do not set them up again**: a density for bold or highlights; a chart density of one figure per N words; "no more than 40 Chinese characters per line" citing WCAG (the original criterion asks for "a **mechanism** so that users can change it", and the CJK figure of 40 is derived by halving the Latin figure of 80); "no more than 25 words per sentence"; "white space improves comprehension by about 20%".

**A measured distribution within a genre ≠ a normative threshold**: you can say "where this draft sits in the distribution of public samples of the same genre", but you cannot conclude from it that the draft is well written.

## What each of the two checkers covers

```
python3 skills/tighten-doc/scripts/figure-lint.py <svg directory or file>
python3 skills/tighten-doc/scripts/doc-lint.py   <document.md>
```

| | `figure-lint.py` | `doc-lint.py` |
|---|---|---|
| Input | SVG | Tables and structure of Markdown |
| Blocking | Missing title, text overflow, ungrouped cards, deviation from the contract, invalid geometry | Fake table headers, text that refers to a missing figure, read failures |
| Not blocking | Missing legend, unlabeled connectors, a background that cannot be resolved | Number columns without a unit, something that should be a figure pressed into a table, too much carried by tables |
| Not covered | Whether the chart type is right, whether the caption states a claim, the independence test | Quality of the text (belongs to `tighten-doc`) |

**Why a missing legend and unlabeled connectors do not block**: the C4 rule itself is `[外]`, but recognizing them by **closeness and by counting color blocks** is a `[工]` proxy, and in tests it was wrong in both directions: a valid legend with two entries is rejected, while the word `legend` in a comment lets a figure through. A proxy should not block someone's commit. To make them blocking again you need a **structural link** (a group declared in the contract / `aria-labelledby` / `textPath`), not a better-tuned threshold.

## The only acceptance test for a figure

> **Can people understand this figure on its own, without the text?**

You can decide it: send the figure alone to someone who has not read the text. Can they say **what the figure claims**? If not, the figure is not finished.

The caption carries half of this test: **the caption says what the figure claims, not what is drawn in it**. "Figure 1: system architecture" says nothing. "Figure 1: the entry layer is separate from the API path, and AI capabilities are called across clouds without tying them to the main cloud" is a claim.

## Three cases where you cannot trust the checkers

1. **Green locally is not green on the target.** When you push to a target that reorders the z-order, a rectangle can cover the text of an ungrouped "shape + text", while the local rendering is all green. **Accept by reading back on the target.**
2. **The number reported is a lower bound, not the total.** Labels of connectors are detected by closeness, so a section title near the midpoint hides an unlabeled connector.
3. **When a background cannot be resolved, it says so** (`CONTRAST-UNSUPPORTED`), and every criterion that depends on geometry is then skipped. **Do not read "no error" as "no problem".**

## Worked example: adding figures to a solution

1. **Freeze the layout**: write `figure-contract.json` (canvas ratio, font size scale, color tokens and the contrast of each, text limit per cell, grouping unit). A missing contract is a defect in itself: consistency cannot be decided.
2. **Choose the chart type by the claim**: a deployment diagram only when deployments differ, a sequence diagram only when components interact in an order; **if there is no such claim, do not draw**.
3. **Draw it, and write a caption that states the claim**.
4. **Run the checkers**: fix every ERROR, judge each WARN yourself.
5. **Pass the independence test**: looking at this figure alone, can you say what it claims?
6. **Read back on the target**: after pushing to Feishu or a wiki, read it back to confirm; the local rendering does not count.

## Further reading

- [The criteria themselves: `figure-and-table-craft.md`](../skills/tighten-doc/references/figure-and-table-craft.md) (with the rules of the checkers and a record of removed predicates)
- [Writing and polishing documents](doc-writing-handbook.md) (the text)
- [`deliverable-doc-genre-skeletons.md`](../skills/tighten-doc/references/deliverable-doc-genre-skeletons.md) (which document family draws which figures)
