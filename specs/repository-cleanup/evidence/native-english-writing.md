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
| Documents | The rule that protects comments names no platform | The old page named one as an example. The rule holds for every platform |
| Documents | The last read is three reads, one for each kind of problem | The old page listed the kinds, but it was easy to miss that each needs a read of its own |
| Figures | Explains `figure-contract.json` at the start, what the checker reads in it, and where the file goes | The old page named the file only in the example at the end |
| Figures | Exit codes of the checkers: 1 with an ERROR, 2 with only WARNs or if nothing was checked | A script that stops at any code other than 0 also stops at a WARN, and a script that accepts 2 can miss that nothing was checked |
| Figures | Names what the checker skips if it cannot work out a color or a position, and the usual reasons | The old page said "every criterion that depends on geometry" |
| Figures | "The number 40 is half of the 80 characters for other scripts" | The success criterion of WCAG names both numbers |

These statements were tried:

- `doc-lint.py`: a table with a column of numbers without a unit gives 2, a table with an empty header gives 1, and an unknown option gives 2.
- `figure-lint.py`: no file and a folder without an SVG file both give 2.
- The contract is found in the fifth folder above the figure, and not in the sixth. A name that the checker does not know is not reported.
- A `transform`, a color written as `rgb(…)` and a color written by its name each lead to `CONTRAST-UNSUPPORTED`. The list of checks that are skipped comes from the code of `figure-lint.py`.

The example of a good caption is new. The old one was about one particular system.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in six or seven situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Documents | 47 | 41 |
| Figures | 48 | 42 |

What stays is mostly file names, fixed terms and short headings. All 13 answers followed the pages. Three of them said that the page left something open: where a waiver is written down, in which form, and where to list two statements that conflict. The page now answers the first two. The third depends on the document.

`doc-lint.py` finds nothing in either page.
