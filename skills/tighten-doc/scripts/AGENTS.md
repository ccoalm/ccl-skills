# skills/tighten-doc/scripts Agent Contract

The scripts here run deterministic checks on the **figures and tables** of deliverable documents while they are being drafted: `figure-lint.py` checks SVG,
and `doc-lint.py` checks the tables and structure of Markdown. The criteria and the grades of their sources are defined in
`../references/figure-and-table-craft.md`.

Rules:

- **Every predicate must state the grade of its source**, matching the grades in `figure-and-table-craft.md` §1:
  `[外]` (external) has an authoritative first-hand source, `[工]` (engineering) is an engineering convention (never call it an industry best practice), `[禁]` (banned) was checked and confirmed to have no source.
  If a new predicate is `[工]`, a comment in the code must say openly that its threshold is a guessed lower bound. Never write it as if it had a basis.
- **Introduce no numbers without a source, such as a "readability threshold".** Bold density, chart density and characters per line were checked and have no reliable source
  (see grade `[禁]` in `figure-and-table-craft.md` §1). Sentence length has only the house style of one organization behind it
  (`[工]` strength, same section) and is no basis for a hard rule. None of them may come back as a threshold in any form.
- **Judge consistency as conformance to the contract, never by a magic number**: report only a deviation from the declared `figure-contract.json`.
  "How many steps are too many" is not a criterion. A missing contract is reported separately as `CONTRACT-MISSING`.
- **A contrast check must resolve the background the text actually lies on** and must not assume white: that would report white text on a colored block falsely.
- Tie predicates to **structure and entities**, not to file names or a word list of titles.
- The exit codes of the two linters mean the same (also with `--json`): any ERROR returns 1, only WARN returns 2, clean returns 0.
  A change to one must be made to the other, or callers will take a normal result for a failed run.

Validation (all of it is required):

- `bash skills/tighten-doc/scripts/test_figure_and_doc_lint.sh`: a differential test per predicate + positive and negative cases for the three states of the contract.
  **When you change a criterion, you must change its fixture too**: in this directory, a fixture once stopped testing anything right after false reports were fixed, and still passed.
- **After you add or change a predicate, you must run a real mutation test**: `bash skills/tighten-doc/scripts/mutation_probe.sh`.
  For each predicate it replaces the code literal so that it disappears from the results, and confirms that the suite turns red. If it stays green for any predicate, that predicate is not covered and the script exits non-zero.
  The script is evidence that can be rerun, not a one-off command; reviewers can run it to check for themselves. Two traps already fallen into: ① the mutation has to act on the dimension the oracle really observes
  (changing the severity while the assertion compares the set of codes is no mutation at all and passes falsely, all green); ② judge a mutation by the **exit code**,
  because looking only for `FAIL` lines reads a crash of the script as green.
- **Before you add a predicate, measure its hit rate on a real corpus.** A fixture only proves that a predicate **can** report, not that it reports **correctly**:
  the author builds the fixture, so it naturally fits the author's assumptions. Whether a criterion holds shows in its distribution over real documents that were **not prepared for it**.
  Measured here: four threshold predicates produced 318 ERRORs on 392 normal documents and hit 38% of the files.
  In the sample not one was the defect it claimed to be, and all four were removed. **A criterion for a real defect does not hit 38% of the files in a normal repository.**
  Reference command: `python3 doc-lint.py $(find docs skills -name '*.md' -not -path '*/tests/*') --json`.
- **Do not add removed predicates back**: title too long, whole paragraph in one cell, parallel enumeration inside a paragraph, several sentences in one list item.
  For the reasons and the measured cost see `../references/figure-and-table-craft.md` §9.
- Never write an assertion as an OR (any one of three passes): the other dimensions would lose their coverage for good.
- **The table of expectations must match in full**: a file in the report that the table does not list, or a file in the table that the report does not have, turns the test red.
  Asserting only the fixtures you name leaves findings on unexpected files (a wildcard that matches other files, a new fixture nobody registered) without anyone looking at them.
- **When you change a function's signature, you must change its call sites too.** A parameter was once added to the signature and a call site forgotten; the first expectation was swallowed as that parameter,
  and everything stayed green although the control group was no longer clean. Too few arguments now turn the test red directly.
- This test is registered in `test-repo-gates` in the `Makefile`. Register a new `test_*.sh` as well:
  this directory is **not** covered by the registration gate of `skill-extraction-workflow`, so an unregistered test silently never runs.
- In shell scripts, always write `${var}` when interpolating into a string: bash swallows CJK punctuation right after `$var` into the variable name
  (this directory fell into that trap twice).
- `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`
