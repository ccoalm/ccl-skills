# Checks of the pages about documents and figures

The pages are `docs/doc-writing-handbook.md` and `docs/figure-and-table-handbook.md`, compared with commit `6a312a60`. They were correct English, but many sentences were packed with short forms, such as "proxy", "readback" or "independence test", which only the authors of the rules know. The rewrite says the same things in plain words, and in the order in which a reader needs them.

## Rules

Both pages were compared with their old versions rule by rule, twice, and with `skills/tighten-doc/` and its two checkers.

| Page | New or more exact | Reason |
| --- | --- | --- |
| Documents | Names the three modes that the line of evidence asks for: *draft*, *rewrite* and *tighten* | The old page asked for "the mode" and did not say which there are |
| Documents | Says where a waiver goes and when it counts | The skill has this rule, the page only had the word |
| Documents | A live page that is edited in place gets its last read after the last edit | There is no moment "before you publish" for such a page. The rule is in the skill |
| Documents | The last read is three reads, one for each kind of problem | The old page listed the kinds, but it was easy to miss that each needs a read of its own |
| Figures | Explains `figure-contract.json` at the start, and where the file goes | The old page named the file only in the example at the end |
| Figures | Exit codes of the checkers: 1 with an ERROR, 2 with only WARNs | A script that stops at any code other than 0 also stops at a WARN |
| Figures | The checker skips contrast, overflowing text, groups and labels of connectors if it cannot work out a background or a position | The old page said "every criterion that depends on geometry" |
| Figures | "The number 40 is half of the 80 characters for other scripts" | The success criterion of WCAG names both numbers |

The exit codes were tried with `doc-lint.py`: a table with a column of numbers without a unit gives 2, and a table with an empty header gives 1.

The example of a good caption is new. The old one was about one particular system.

## Readers who saw only the new page

Gemini read each page without the old text and without other files. It quoted what sounded translated or had to be read twice, and said what it would do in six or seven situations.

| Page | Passages quoted | Now worded differently |
| --- | --- | --- |
| Documents | 47 | 41 |
| Figures | 48 | 42 |

What stays is mostly file names, fixed terms and short headings. All 13 answers followed the pages. Three of them said that the page left something open: where a waiver is written down, in which form, and where to list two statements that conflict. The page now answers the first two. The third depends on the document.

`doc-lint.py` finds nothing in either page.
