# Figures and tables: the contract for drafting

`deliverable-doc-genre-skeletons.md` §4 settles which family draws which figures, and its §5 how to accept a figure you drew.
This page adds **what a figure or table must look like to comply**, and **which criteria a machine can check**. Nothing is repeated
between them: see §4 there for families and candidates, §5 there for acceptance, and this page only for form and for what can be decided.

## §1 Three grades of source; mix them and you will be caught out

Grade every figure or table rule before you write it down. The grade decides whether it stands up to "where does this number come from?":

| Grade | Meaning | How to use it |
|---|---|---|
| `[外]` (external) | There is an authoritative first-hand source | You may call it an industry baseline; name the source when you cite it |
| `[工]` (engineering) | An engineering convention + an observed class of failure | It prevents rework; **never call it an industry best practice** |
| `[禁]` (banned) | Checked, and confirmed to have no reliable source | Anyone who wants a rule with this number must first show where it comes from |

**In grade `[禁]` (checked; do not set them up again):**

- A density for bold or highlights.
- A chart density of one figure per N words. The only number found is a journal's **quota per printed page**, which comes from layout cost, not readability.
- "At most 40 Chinese characters per line", citing WCAG. The 40 for CJK in that criterion is half of the 80 for Latin script, and the original asks for "a **mechanism**" that lets users change the width, not for text set that wide. As a **community convention** it has another traceable source: Ruan Yifeng's style guide for Chinese technical documents, 《中文技术文档的写作规范》, does not accept a sentence of more than 40 characters. A personal style guide may be cited, but not as an authority on the level of a standard or vendor.
- "White space improves comprehension by about 20%" (a chain of wrong citations; checked again in 2026-08, and still no standard, vendor or academic first-hand source gives this figure).

**Moved to a different grade (checked again in 2026-08)**: "no more than 25 words per sentence" is no longer `[禁]`. The official GOV.UK writing guidance is a first-hand source
("Try to split up sentences that are over 25 words long", plus a GDS blog post). It is the **house style of a single organization**:
you may cite it (naming GOV.UK), but not make it a hard rule as if it were an industry standard. Its strength is that of `[工]`.

**A measured distribution within a genre ≠ a normative threshold**: you can say where this draft sits in the distribution of public samples of the same genre, but you cannot conclude from it that the draft is well written.
A position in a distribution allows a description, not a verdict. This is the same rule as the external-baseline rule in `tighten-doc`'s SKILL.md; follow it there.

## §2 Which figure: go by the shape of the claim

`[外]`, based on what the UML 2.5 diagram types mean. **The dividing question is whether explicit events trigger it**:

- Triggered by events, and about the lifecycle of an object and its legal / illegal transitions → **state diagram**
- Messages go back and forth between participants, and the order itself is the claim → **sequence diagram**
- No event trigger; moves on by itself as each action completes (decision branches included) → **flowchart / activity diagram**
- The claim is a static structure, what contains what and what depends on what → **architecture diagram** (decide the level of abstraction first)

The reverse is a rule too: without an order in time, no sequence diagram; without illegal transitions, no state diagram. If you draw a static containment as a flowchart,
its arrows cannot carry "contains" and the reader has to go back to the text. Such a figure is bound to fail the independence test in §5 of `deliverable-doc-genre-skeletons.md`.

**The three views of the architecture / proposal family** `[外]`: C4 (Context/Container/Component, Dynamic, Deployment),
arc42 (§5 Building Block / §6 Runtime / §7 Deployment) and 4+1 (Logical+Development / Process /
Physical) are three independent sources that converge on the same three: **static structure / runtime behavior / deployment topology**.
A missing kind of view is a missing kind of audience. Test completeness by the coverage of concerns in the same §5: at least one view answers every concern.

## §2b Data: a sentence, a table or a chart

First write the sentence that the data should tell the reader, then choose the form. If you cannot write that sentence, do not draw a chart.

| What the reader needs to do | Use |
|---|---|
| Remember one or two numbers | A sentence |
| Look up one exact number, or check item by item | A table |
| Find which rule applies to their case, or compare several options | A table; qualifiers such as "in principle" and "may" go into the cells too |
| Compare the size of several categories | A bar chart; lay it on its side if the names are long; sort by size if there is no fixed order |
| See a trend over time | A line chart |
| See whether two quantities are related | A scatter plot |
| See the share of each part | A bar chart; a pie chart only for two or three slices that clearly differ |

`[外]`, based on the chart guidance of the UK Government Analysis Function and the 2021 review by Franconeri et al. (links in `source-evidence-map.md`). Experiments support the division of work between tables and charts, but the results do not fully agree: in some, a table did no worse than a chart on comparison questions either.

When you draw a chart:

- **The title states the conclusion, not the name of the data**: "Returns have fallen every month since June", not "Monthly return rate". Put the name of the data, the unit, the time range and the source in the subtitle or caption.
- **The value axis of a bar chart starts at 0.** Bars are compared by length, so cutting the axis exaggerates the difference. A line chart may start elsewhere if you mark the range.
- **Put names directly on the line or beside the bar** and use few legends, so that readers do not have to look back and forth.
- **Highlight only the one thing you want to say**: give it the accent color, make the rest gray, and write one sentence of explanation next to it.
- No 3D effects, double value axes or decorative shading.

## §2c Emphasis in the text

- **Use the platform's default styles for font, size and line spacing.** Show levels only with the platform's heading styles; do not fake a heading by changing size or color.
- **Use bold only for what the reader should see at a glance**: the conclusion, what they have to do, a limit that must not be broken. A whole paragraph in bold, or some bold in every line, emphasizes nothing. There is no limit on the number (see §1).
- **Color cannot be the only signal.** When you mark something red, also write "overdue" or "failed". `[外]` WCAG 2.2 SC 1.4.1.
- Fonts and colors of a product's interface belong to `product-ui-ux-design`.

## §3 Hard constraints for any figure you draw `[外]`

For every figure (the C4 notation and its review checklist of 21 items):

- The title states the **type and scope of the figure** (not "architecture diagram" but "container diagram of system XX")
- **There is a legend** that explains shapes, colors, borders, line styles and arrows
- **Every line has one direction and a specific label**. Single words such as `Uses`/`调用` (calls)/`依赖` (depends on) are not allowed; state the intent and the direction
- Lines between processes show the protocol / technology; every element shows its type + its responsibility in one sentence
- **Colors are consistent across figures** (original: consistent within and across diagrams), and the figure survives black-and-white printing and color vision deficiency

By type of figure:

- **Sequence diagram**: a lifeline is a participant, not a function. Synchronous / asynchronous calls use different arrows that are in the legend. **Either draw the error branches, or state in the caption
  that the figure shows only the happy path.** Not stating it hides them
- **State diagram**: the states are exhaustive (including initial, final and error states). **Illegal transitions are explicit** (draw the forbidden edge, or list in the caption the transitions that do not exist).
  Every edge shows **trigger event + guard condition**; without either one it cannot be verified
- **Flowchart**: the outgoing edges of every decision box **cover all its values**; do not use it for static containment

**The caption states a claim, not the content** `[工]`: "Figure 1: system architecture" says nothing. "Figure 1: the entry layer is separate from the API path,
and AI capabilities are called across clouds without tying them to the main cloud" is a claim. The caption carries half of the independence test.

## §4 Figures and tables in the research / report family `[外]`

Based on standard 9 of the nine analytic standards in ICD 203. Original text:

> visual presentations should be used when information or concepts (e.g., spatial or temporal
> relationships) **can be conveyed better in graphic form (e.g., tables, flow charts, images) than
> in written text** … **Analytic content in visual information should also adhere to other analytic
> tradecraft standards.**

Two consequences you can act on:

1. **The test is whether graphic form conveys it better than text, not whether there should be a picture.** Relations in space and time go into a figure first.
   A figure that does not meet this condition is decoration. **The reverse holds too: comparing sizes, or showing a structure, in a table is the wrong carrier.** A table is good for
   looking up single items and exact values; it does not show how sizes differ.
2. **The analytic content of a figure or table is bound by the other eight standards too**: a judgment in a figure must also trace back to a source, express its uncertainty,
   and separate information from assumptions. As a test you can run: how often the name of an entity in the figure occurs in the text of the evidence / how often in its titles /
   whether the evidence number it cites exists. If all three are empty, **remove the box**; do not leave one that "looks plausible".

**Grade the parts separately; do not hang the whole rule on `[外]`.** The **principle for choosing the carrier** in item 1 is `[外]`.
But the **thresholds** by which the checker recognizes a table that compares sizes (number of rows, share of number columns, number of columns) are `[工]`:
conservative lower bounds that the checker set for itself, with no external basis. Marking both as `[外]` is exactly the mixing of grades that §1 is meant to prevent,
and an independent review of this round caught this page itself on this very point: a rule that claims to grade by source had graded itself wrong.

Two more standards of the same family bear directly on this. **Standard 2** requires that uncertainty is expressed in a fixed vocabulary of seven steps
(`almost no chance / very unlikely / unlikely / roughly even chance / likely / very likely /
almost certain`) and that you state which indicators would change its level. **Standard 7** requires an explanation of how the judgment in this version has
changed from the last one, or stayed consistent. **It turns a revision round from "polishing that wears people down" into content that must be there: leaving it out is a gap, not diligence**.

The visual notation of charts and tables in reports has an international standard of its own, **ISO 24896:2026 "Notation for business reporting"**
(published 2026-06-11; IBCS 2.0 is aligned with it). This page does not copy its clauses and only registers it as the authority for that family.

## §4b Layout of a figure: the one branch with experiments behind it `[外]`

§1 is right that specific numbers such as "chart density" and "N Chinese characters per line" have no reliable source (WCAG 1.4.8 itself is a source, but it asks for an adjustable mechanism, not a fixed width). **Properties of layout, however, have a literature that really ran experiments**,
which this repository did not cover at all until now. Layout is one of the few properties that both have experimental support and can be calculated exactly in SVG.

**Purchase, "Which aesthetic has the greatest effect on human understanding?" (Graph Drawing 1997)**
measured five aesthetics by time to understand and number of errors. Its conclusions:

> Reducing edge crossings is **by far the most important** aesthetic, while minimizing the number of bends and maximizing symmetry have a lesser effect.
> **Maximizing the minimum angle between edges leaving a node, and fixing edges and nodes to an orthogonal grid, had no statistically significant effect.**

**Huang, Eades, Hong, "Larger crossing angles make graphs easier to read" (JVLC 25(4), 2014)**:
larger crossing angles make a graph easier to read, and **they need not be right angles**.

Two consequences you can act on:

1. **Priority when they conflict**: edge crossings > bends > symmetry. **Do not sacrifice these three to align with an orthogonal grid or to widen the angles between outgoing edges**:
   those two were not statistically significant, so nothing experimental supports a tradeoff in their favor. This half is `[外]` as well; it is a basis for what not to do.
2. **When a crossing cannot be avoided, the larger its angle the better**, but do not insist on 90°.

**Cite three limits along with it, or you are misquoting it**:

- **The experiments used abstract node-link graphs, not labeled architecture diagrams.** Subjects answered questions of graph theory (connectivity, shortest path),
  not "how does this system work". The nodes of an architecture diagram have names, semantic groups and layers. **State that you are extrapolating; never treat it as verified.**
- **It gives a ranking, not a threshold.** "Edge crossings matter most" does not mean "crossings ≤ N".
  Any specific number derived from it is of the same kind as the four predicates removed in §9.
- **Only the first two can be calculated mechanically**: the number of edge crossings (intersecting the segments) and of bends (the corner points of a path) can be calculated exactly.
  Symmetry cannot be calculated reliably, so it is not checked.

`figure-lint` therefore provides `GRAPH-CROSSINGS` (**WARN; it reports a number and sets no threshold**): it gives the number of pairwise crossings and the smallest crossing angle
and leaves the judgment to people. **Without a basis for a threshold, set none.** The form of this predicate is itself the grading discipline of §1 at work.

## §4c Color vision deficiency: meaning carried only by color fails `[外]` mechanism / `[工]` criterion

**The mechanism (first-hand)**: protanopia comes from a missing or altered opsin gene for the long-wave (L) cones,
so protanopes easily confuse **red with black**. Red does not turn into another color; sensitivity to long wavelengths drops as a whole.
In colorimetry, colors on the same **confusion line** cannot be told apart by that type.
The standard simulation projects colors onto an invariant plane in LMS space (Brettel/Viénot/Mollon 1997; Viénot/Brettel/Mollon 1999).

**The criterion that follows is not "avoid certain colors" but "never let meaning rest only on a pair of colors on the same confusion line".**

- **Calculating beats matching patterns.** Checking for pairs such as "red-orange / blue-yellow / low saturation" in this repository's real token set
  **finds only one in three**. The other two pairs (primary/muted, protan distance 14; primary/normal state, tritan distance 19)
  fit none of the preset patterns and are just as hard to tell apart.
- **Reference points come from measurement**: the smallest pairwise dichromat distance is **38** for the eight Okabe-Ito colors and **10** for eight random colors.
  This repository's original token set had **14**, close to random.
- **Color is not the only encoding**: meaning also needs a shape, an icon or a text as redundancy.
- **Measure only the colors the contract explicitly declares as semantic, and report the number without a verdict** (`CVD-DISTANCE`). Reviews had to send these points back before they were right:
  ① At first it compared **all colors rendered** in the figure (decoration, borders and backgrounds included), which assumes that any two colors encode different meanings.
  A decorative color on a confusion line is no defect, so semantic colors must be **declared** in `semantic_colors` of `figure-contract.json`.
  Without a declaration nothing is reported, instead of guessing for the author;
  ② At first the text said "report only", but the code used 25 as a trigger, and **that is a threshold**.
  The three reference points above (38 / 14 / 10) were measured; `25` was not. It now reports the distance and the reference points unconditionally, and people judge whether it is acceptable;
  ③ If "report only" uses the `WARN` level, the exit code becomes non-zero, and **the exit code contradicts the claim on the spot**.
  So this one has a level of its own, `INFO`: printed, without affecting the exit code. Every measurement without a basis for a threshold uses this level.
- **`semantic_colors` must be validated as part of the contract.** Written as an array or a string, it crashes `.values()` downstream.
  Written as a mapping with an invalid color, it is silently reduced to an empty set, and "no CVD report" could then mean "the distances are fine"
  or "nothing was measured at all". The two must be distinguishable. `validate_contract` now checks the type, the `#RRGGBB` syntax and
  that it is a subset of `color_tokens`; a violation is `CONTRACT-INVALID`.

**The anchor you verify against can be wrong too (this page fell for it)**: the implementation was once checked with "red should get darker after simulation". The luminance went up,
and a correct algorithm was nearly judged buggy. The simulation projects red onto the **invariant axis at 575 nm, yellow**,
so rising luminance is what the correct algorithm does. "Red looks dark" is about **red and black being hard to tell apart**, which is a different quantity.
**Measuring a correct implementation with the wrong ruler is harder to notice than an error in the implementation**, because the other anchors pass.

`[外]` Source of the palette: Okabe & Ito, *Color Universal Design (CUD)*, J\*Fly (<https://jfly.uni-koeln.de/color/>).
Bang Wong made it widely known in *Nature Methods* in 2011, so it is often called the "Wong palette", but Okabe and Ito created it.

## §4d Is the figure worth drawing, and what does it degenerate into? `[工]`

- **If one sentence says it faster, write that sentence.** A figure is worth it when it shows a cold reader **a mechanism they would otherwise have to piece together from prose**.
- **Draw the mechanism, not the name.** A box that says "cache" tells less than prose does. The path a request takes through it, the two stores it sits between,
  the arrow that disappears without it: those are what words cannot say.
- **A group of labeled boxes without connections is not a comparison but a list drawn as a figure** (`FIGURE-IS-A-LIST` checks this).
  To compare options, draw the **difference**: two versions side by side, before and after, the one edge each option adds or removes.
- **A legend is worth it only when the same encoding occurs repeatedly**; otherwise write the meaning directly on the mark.
- **The flow has one direction**: L→R or T→B, not both (`FLOW-DIRECTION-MIXED`). The criterion **depends on coordinates**,
  so it is skipped entirely when the figure uses a transform or other presentation it cannot resolve (otherwise a rotated or mirrored group would be judged to flow another way).
  Edges with arrows at both ends do not count, and an edge with only `marker-start` counts in reverse.
  **A line without an arrow at either end is skipped**: giving it a direction from the order in which `d` was written would invent one,
  and three lines that look undirected could trigger a mixed flow only because their endpoints were written in a different order.
- **An outdated figure is worse than none: it actively misleads.** When you change what a figure describes, change the figure in the same commit.
  In a review, flag an outdated figure you find even when it is out of scope.
- **Choose the tool by size** (what practitioners do, not experimental): mermaid for ≤10 elements; flowchart for <15 when you need control over the layout;
  plantuml for >15 or for crossings that will not go away (its direction hints can fix them).
- **Practitioners' target for edge crossings**: <5 for a complex figure, 0 for a simple one. **This repository sets no threshold.** `GRAPH-CROSSINGS` only reports the number;
  the experiments (§4b) give a ranking, not a bar. The target is noted here for reference and is not used for a verdict.

**These cannot be decided mechanically and are only hints**: visual hierarchy (the system boundary should stand out most) and Gestalt proximity (related elements form groups).
Both are visual judgment, so this page has no checker for them. To really judge them, you need the rendering acceptance of `product-ui-ux-design`.

## §5 The layout contract: freeze it before drafting `[工]`

**Consistency itself is an `[外]` requirement** (C4 says: consistent within and across diagrams; ICD 203 §2:
consistency in the terms used is critical). **But which steps you freeze is the team's choice**, so the rule is
**conformance to the contract**, not a threshold. A magic number ("at most 6 font sizes") is wrong: 6 has no basis, but a deviation from the contract does.

Before you start the first draft, fix `figure-contract.json`, in the same directory as the figure source or above it:

```json
{
  "canvas_ratios": [1.778],
  "font_scale": [12, 13, 15, 18, 19, 36],
  "color_tokens": { "ink": "#111827", "muted": "#667085", "primary": "#356A8A",
                    "ok": "#12805C", "warn": "#B54708", "critical": "#B42318",
                    "surface": "#FFFFFF", "surface-2": "#F7F8FA" },
  "semantic_colors": { "ok": "#12805C", "warn": "#B54708", "critical": "#B42318" },
  "themes": { "light": { "surface": "#FFFFFF" }, "dark": { "surface": "#0B0F19" } },
  "_retired": { "#98A2B3": "2.58:1 on white, below WCAG AA 4.5:1; retired" }
}
```

- **A missing contract is a defect in itself**: without a frozen layout, consistency cannot be decided, and every change of content means adjusting the geometry again
- **Retired entries state the reason**: the next person who wants to use one sees why it cannot be used, not just that it is not in the table
- Changing the contract changes the norm, not one figure
- The contract also has to cover two things that §4 leaves open: the **text limit per cell** (set by "must fit on one line", not by a guessed number of characters) and
  the **grouping unit** (every card = a shape + its text wrapped in one group)
- `semantic_colors` **declares a subset** of `color_tokens`: the tokens that carry a distinction in meaning (§4c measures only these).
  Not declared = not measured, which is not the same as "measured and fine"
- **Use `currentColor` for strokes and text that carry no meaning; do not hard-code a hex value.** It inherits the foreground color of the host document,
  follows a light or dark background automatically and does not even need a token table. In hand-written inline SVG this is less work than swapping tokens.
  Only the few colors that **carry meaning** (a status, the one edge you emphasize) are worth hard-coding in `semantic_colors` and measuring by §4c.
  `THEME-CONTRAST` reports where it fails; this item is how to fix it
- `themes.<name>.surface` must be `#RRGGBB`. `"black"` or a value that is not a string used to pass validation, which only tested whether it was truthy,
  and was then silently skipped because it did not start with `#`: **a theme was declared, never measured once, and the report was green**. It is now rejected by its syntax
- **Judge text by theme only when it lies directly on the theme's background** (`THEME-CONTRAST`). For text on a local card,
  the card decides the actual background: dark text on a white card that does not change with the theme is **readable** on a dark page, and judging it by the global background reports a false error.
  The test is whether the panel covers the whole canvas: a full panel counts as the page background, and only one clearly smaller than the canvas is a card.
  Two more conditions also came only after reviews sent it back. **An outline with `fill="none"` is not a panel**
  (otherwise a border around low-contrast text would exempt it). **If the background cannot be resolved reliably, the whole check is skipped and reported explicitly as
  `THEME-UNASSESSED`**: cards that are circles, paths or gradients do not enter `rects`, so "no card found" would be taken for
  "the text lies on the theme background" and give a false red. **What was not assessed must be reported as not assessed, never silently as green**

## §6 Readability and rendering: three hard facts `[外]`

- **WCAG 2.2 SC 1.4.3**: body text on its background ≥4.5:1; large text (≥18pt, or ≥14pt bold) ≥3:1; the only exceptions are pure decoration and logos.
  The small explanatory text in figures breaks this most easily, because it is both small and light. That is why the token table in §5 must state the contrast
- **WCAG 2.2 SC 1.3.1 (Level A)**: if bold carries information, it needs semantic markup or a text alternative. This is about whether the bold has a meaning,
  not about how much there is. For tables: **a real header, never a bold row that poses as one**
- **SVG `<text>` does not wrap by default**: this is specified behavior, not a preference. Text beyond its container does not break; it overflows. So the
  "text limit per cell" is a functional requirement, not an aesthetic one

**Three rules for rendering on the target** `[工]`:

1. **Accept by reading back on the target, not by the local checker.** Everything green locally and characters lost on the target has already happened; the checker does not simulate
   how the target writes
2. **A card must be grouped.** At least one target reorders the z-order of an ungrouped "shape + text" and puts the rectangle on top of the text,
   and each overwrite hits a different card. The right order in the payload does not help; the reordering happens on the writing side
3. **Expand an interactive source completely before you export it to a static image** (collapsible nodes, hover labels, scroll areas, paginated tables), then count the entities
   against the interactive source

With several carriers, registering them and keeping them in sync belongs to `multi-perspective-research` and is not repeated here.

## §7 Figures and text agree

`[工]`, but it serves the independence test and ICD 203 §6 (clear and logical argumentation):

- A figure number cited in the text must exist; a dangling reference is a defect
- Once you use numbered captions, the text should cite every one of them. A figure the text never mentions means that figure and text talk past each other,
  and the reader does not know at which step to look at it
- A single illustration in the text need not be numbered (otherwise a normal way of writing would be judged a defect)
- `doc-lint.py` recognizes only Chinese numbering (`图 N`). It misses a dangling "Figure N" in an English document, and once there are three figures it warns that none is cited even when they are. Check English numbering by reading

## §8 Rules for the checkers themselves `[工]`

That this section exists is itself a lesson: the first version of the contrast checker in this round judged white text on a colored block as 1.0:1 (false positive),
and later a caption counted itself as a citation in the text (false negative).

1. **Prove that it can report a failure before you trust its green**: one fixture per predicate + a clean control group. If the control group is reported, the checker is defective
2. **When you change a criterion, you must change its fixture too.** After false reports were fixed in this round, the fixture of the orphan predicate no longer tested anything and still "passed".
   This is the step where coverage is lost silently most easily
3. **A contrast check must resolve the background the text actually lies on**; it cannot assume white
4. **Tie a predicate to structure and entities**, not to file names or a word list of titles. After a rename, a word-list predicate either reports falsely or passes silently
   while the checker still reads the old file, and the second is more dangerous
5. **Test the freshness of a derived artifact in two ways**: the number of entities matches the canonical source (catches outdated content) + the file is not older than the canonical source
   (catches "renamed, but the count is the same"). Checking only the count is all green in a round of pure renames
6. **A derived artifact outside the gate is the next carrier to go stale silently.** Add it to the gate the moment you create it

## §9 Removed predicates (do not add them back)

Four predicates once existed and **have been removed**: title too long, whole paragraph in one cell, parallel enumeration inside a paragraph, several sentences in one list item.

They were not removed for being too strict but because **the criterion was wrong**: all four used a width or a count as a proxy for "is it well expressed",
and such thresholds were checked and have no reliable source (see grade `[禁]` in §1). That is a `[禁]` rule set up again under another name.

The cost was measured: on a full trial run over 392 normal documents, these four produced **318 ERRORs in 150 files**,
and in the sample **not one** was the defect it claimed to be. Most hits were ASCII separators and example headings in fenced code blocks.
Without them, total findings fell from 718 to 23, ERRORs to zero, and the files involved to 13/392.

**A criterion for a real defect does not hit 38% of the files in a normal repository.** The hit rate itself is evidence of whether a criterion holds.
Measure a new predicate on a real corpus once before you add it.

Two wrong premises were fixed along the way (also exposed by the full trial run):
- **Fenced code blocks and their content take no part in the structural analysis**: separators, example headings and example tables in a code block are not document structure
- **A "dangling reference" presupposes that the document really uses figures**: in a document without a single one, "图 N" (Figure N) talks about figures
  and does not cite one. This page itself was misjudged that way once

## §9b Why two proxy predicates do not block (know this before you read the results)

`C4-LEGEND` and `C4-EDGE-LABEL` are not exact criteria. They fail in different directions, so their numbers mean different things:

- **`C4-LEGEND` gave true positives when measured.** On 18 real architecture diagrams it reported 17 without a legend. A check of 3 of them
  found 0 small color blocks, no legend keyword, and only content, no legend entries, in the text at the bottom. What it reports is what there is.
- **`C4-EDGE-LABEL` tends to miss, not to report falsely.** It takes "free text outside boxes within 90px of the midpoint of a line" for a label,
  but in the measurement most free text outside boxes was **section titles** ("entry layer", "data layer") and **side notes**, not edge labels.
  A line that really has no label counts as labeled if a section title happens to be near its midpoint.
  **So the number it reports is a lower bound, and the truth can only be worse.** Do not take it for the total.

**Both have been downgraded to WARN (non-blocking).** An adversarial review measured that they **are wrong in both directions**:
`C4-LEGEND` rejects a valid legend with only two entries, while the string `legend` anywhere in a comment, a `<desc>` or a class
lets a figure without one pass. `C4-EDGE-LABEL` misses an unlabeled line because of a section title near its midpoint,
and rejects a valid label placed elsewhere on the line. **The C4 rule itself is `[外]`, but recognizing it by closeness and by counting color blocks is a `[工]` proxy**,
and a proxy should not block someone else's commit. To make them blocking again you need a structural link (a group declared in the contract / `aria-labelledby` / `textPath`),
not a better-tuned threshold.

Taking a lower bound for the total gives false comfort.
The same goes for `est_width`: it is a conservative estimate (CJK 1em / Latin 0.55em) that only judges "clearly does not fit"; it is not reliable near the limit.

## §10 Checks you can run

`../scripts/figure-lint.py` (SVG) and `../scripts/doc-lint.py` (tables and structure of Markdown) implement
the part above that can be decided mechanically. `../scripts/tests/` holds one fixture per predicate and the control group; as item 1 of §8 says, test them before you trust them.

```
python3 skills/tighten-doc/scripts/figure-lint.py <svg directory or file>
python3 skills/tighten-doc/scripts/doc-lint.py   <document.md>
```

**The documents of a whole repository can also be scanned in one go**, and **in any repository**: the script uses the linter that sits next to it,
derives what to exclude from the same place, and does not assume that the scanned repository contains this skill:

```
python3 <skill install path>/skills/tighten-doc/scripts/doc-lint-repo.py <path of the repository to scan>
# in this repository:
python3 skills/tighten-doc/scripts/doc-lint-repo.py .
```

(Measured in 2026-12: 1058 documents in 0.8s. This repository runs it in `make test-repo-gates`.) Three rules for this scan:

- **DOC-STRUCTURE-GATE-TIER: only ERROR may block; never make WARN blocking.** This is not caution
  but the rule of §9b itself: a proxy that cannot tell a defect from a matter of judgment must not be a gate. When it landed, it measured 0 ERROR / 75 WARN;
  a blocking WARN would have turned the repository red that day over a pile of judgment calls. ERROR is the objective half:
  a table without a real header, a reference to a figure that does not exist, a file that cannot be read.
- **DOC-STRUCTURE-GATE-SCOPE: the checker's own fixture directory must be excluded. The exclusion may only be one prefix
  and must be derived from the location of the linter, never hard-coded.** Those documents carry 2 ERRORs by construction, so scanning them would keep this gate red forever
  over the input that proves the checker works. But hard-coding a path of one repository errs the other way: in a consuming repository this skill
  is installed elsewhere, and a hard-coded prefix would swallow real documents that happen to have the same name. The derived prefix matches in this repository and resolves to
  nothing in a consuming one (nothing is excluded), so both are right. An exclusion written as a pattern would also grow quietly: it is the only part of the scanner that can make it
  print a pass while covering less than it claims.
- **DOC-STRUCTURE-GATE-BIDIRECTIONAL: the exclusion must be asserted in both directions, and the defect must lie on the path that would be swallowed.**
  The fixtures must be dropped, and a real document that looks like a fixture must stay. The second was wrong at first: the defective document lay on a path without
  `tests/`, so when the prefix was loosened to a substring match, only a clean document was lost, the verdict did not change and that leg stayed green,
  although its comment said "both directions". **A mutation probe found it; reading did not.**
  A one-directional test of an exclusion is just as green when the exclusion has grown to cover half the repository.

And one rule for figures, which `figure-lint.py` checks:

- **DOC-STRUCTURE-GATE-SELF-CONTAINED: an inline SVG must not contain `<script>`, `<foreignObject>` or references to external resources.**
  An inline SVG differs from an image file: it enters the DOM of the host document, so a `<script>` is an **injection surface**, not a question of tidiness.
  `<foreignObject>` brings in arbitrary HTML, leaves the semantics of SVG and is not rendered on most export/print paths.
  When `image`/`use`/`feImage`/`pattern` point to `http(s)` or a relative file, the link breaks as soon as the figure is rendered somewhere else
  (the figure travels with the document; what it refers to does not). Use `href="#id"` or embed with `data:`. `SVG-NOT-SELF-CONTAINED` checks this.
  **`<style>` and `<a>` are deliberately allowed**: a neighboring skill bans `<style>` because of its own lane (the page already has a CSS layer),
  which is no general criterion, and figures in this repository use inline `<style>` legitimately. A hyperlink fetches nothing at rendering time and has nothing to do with being self-contained.
  **Borrow the theory of an external pack, not its implementation: copying a neighbor's constraint imports its premises.**

**What a machine cannot decide stays with people**: whether the type of figure is right, whether the caption states a claim, the independence test,
and whether entities in a research figure trace back to evidence. The checkers only stop the mechanical items and do not replace the acceptance in §5 of `deliverable-doc-genre-skeletons.md`.
