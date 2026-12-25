# Checks of the pages about documents and figures

The pages are `docs/doc-writing-handbook.md` and `docs/figure-and-table-handbook.md`, compared with commit `6a312a60`. They were correct English, but many sentences were packed with short forms, such as "proxy", "readback" or "independence test", which only the authors of the rules know. The rewrite says the same things in plain words, and in the order in which a reader needs them.

## Rules

Both pages were compared with their old versions rule by rule, several times, and with `skills/tighten-doc/` and its two checkers.

| Page | New or more exact | Reason |
| --- | --- | --- |
| Documents | Names the three modes that the line of evidence asks for: *draft*, *rewrite* and *tighten* | The old page asked for "the mode" and did not say which there are |
| Documents | Says when a waiver counts, and where it goes | The old page only had the word. When it counts is a rule of `skills/product-rd-workflow/references/stage-quality-and-landing.md`. No rule says where it goes, so the page puts it next to the line of evidence |
| Documents | A live page that is edited in place gets its last read after the last edit, and all of it is read | There is no moment "before you publish" for such a page. The rule is in `skills/tighten-doc/references/closeout-reread.md` |
| Documents | A document that was signed off is not even marked as retired | `skills/tighten-doc/references/wiki-upkeep.md` says so. The old page only said that it must not change |
| Documents | The rule that protects comments names no platform, and says that a small change can detach a comment too | The old page named one platform as an example, and only said that the rule exists. It is in `skills/tighten-doc/references/comment-safe-feishu.md` |
| Documents | Says what to do if some readers may not see the authoritative page | `skills/tighten-doc/references/wiki-upkeep.md` says so. A link would show these readers the name of a page that they are not meant to know |
| Documents | An old number goes if it was withdrawn or turned out to be wrong | The same file. The old page only said that an old number keeps its date |
| Documents | The last read is also due before a commit. Three cases do not need it, one of them only if the readers and the place stay the same | `skills/tighten-doc/references/closeout-reread.md` and `skills/product-rd-workflow/references/stage-quality-and-landing.md` |
| Documents | The last read is three reads, one for each kind of problem | The old page listed the kinds, but it was easy to miss that each needs a read of its own |
| Figures | Explains `figure-contract.json` at the start: the three fields that it must have, the four optional ones, and where the file goes | The old page named the file only in the example at the end. Two of the optional fields are described only in the code of the checker |
| Figures | Exit codes of the checkers: 1 with an ERROR, 2 with only WARNs or if nothing was checked | A script that stops at any code other than 0 also stops at a WARN, and a script that accepts 2 can miss that nothing was checked |
| Figures | Names what the checker skips if it cannot work out a color or a position, what it still guesses, and the usual reasons | The old page said "every criterion that depends on geometry" |
| Figures | Says which lines the checker takes for connectors, that it compares only colors written as `#…` with the contract, and that `connector_classes` has to be a list | Without this, "no errors" says more than the checker has looked at |
| Figures | "The number 40 is half of the 80 characters for other scripts" | The success criterion of WCAG names both numbers |

These statements were tried:

- `doc-lint.py`: a table with a column of numbers without a unit gives 2, a table with an empty header gives 1, and an unknown option gives 2.
- `figure-lint.py`: no file and a folder without an SVG file both give 2.
- The contract is found in the fifth folder above the figure, and not in the sixth. A name that the checker does not know is not reported. A note under the name `themes` makes the contract invalid.
- A `transform`, a color written as `rgb(…)` and a color written by its name each lead to `CONTRAST-UNSUPPORTED`. The list of checks that are skipped then comes from the code of `figure-lint.py`. With a `transform`, a figure without a legend and a figure with three boxes and no line still give their WARN.
- A color that is not in the contract gives an ERROR if it is written as `#FF0000`, and only `CONTRAST-UNSUPPORTED` if it is written as `rgb(255,0,0)`. In an arrowhead in `<defs>`, `#FF0000` gives the same ERROR, but `rgb(255,0,0)` and `red` give nothing.
- A line without an arrowhead gives an ERROR if it has the class `flow`, and nothing if it has no class or is a `<polyline>`. A `<path>` with two arrowheads gives an ERROR, a `<polyline>` with two gives nothing, and neither do two that cross.
- If the contract names other classes in `connector_classes`, `flow` no longer counts. If the field is one string, neither `flow` nor the classes in the string count.
- A rectangle and its text without a group give an ERROR. A circle and its text do not, unless the figure has no group at all.
- `doc-lint.py` finds a reference to figure 2 if the document has only figure 1, and does not find a reference to figure 1 in a document without figures.

The example of a good caption is new. The old one was about one particular system.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in six or seven situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Documents | 47 | 41 |
| Figures | 48 | 42 |

What stays is mostly file names, fixed terms and short headings. All 13 answers followed the pages. Three of them said that the page left something open: where a waiver is written down, in which form, and where to list two statements that conflict. The page now answers the first two. The third depends on the document.

`doc-lint.py` finds nothing in either page.

## Independent review

Gemini reviewed the pages, tried to break the corrected version, and then checked the corrections.

| Pass | Reviewed commit | Findings | Result |
| --- | --- | --- | --- |
| [Review](native-english-writing-review.json) | `6d18f89f` | 13 (1 P1, 8 P2, 4 P3) | All corrected in `01f4b116` |
| [Challenge](native-english-writing-challenge.json) | `e7de7895`, with main merged in | 10 (3 P1, 6 P2, 1 P3) | All corrected in `bffa9c76` |
| [Check of the corrections](native-english-writing-delta.json) | `bffa9c76` | 7 (5 P2, 2 P3) | All corrected in `4ed0b805` |

The four P1 findings:

- Figures: the page named only some of the checks that are skipped if the checker cannot work out a color or a position. The review found this, and the challenge found two more: the contrast in each theme, and colors that are not in the contract.
- Figures: the page said that the checker ignores every name in the contract that is not one of the three fields. It has four optional fields, and a note under the name `themes` made the contract invalid.
- Documents: the page gave the impression that a small change never harms a comment.

`4ed0b805` was not reviewed again. Every statement that it changes was compared with the code of the checker or with the rules of the skill, and those about the checker were tried. The trials are in the list above.
