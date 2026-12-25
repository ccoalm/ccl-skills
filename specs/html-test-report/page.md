# The design of the report page

This is the design record of `test/results/report.html`, the page that the [plan](plan.md) introduces. The first three parts were written before the code.

## Design brief

| Field | Content |
| --- | --- |
| `slice_id` | `html-test-report` |
| `candidate_ref` | The branch of this change, based on main |
| `surface` | A static HTML file, opened from disk in a desktop or phone browser. Dense: tables and lists |
| `consumer_inventory` | The page has one producer, `gen_report.py`, and people as its only readers. Source: a search of the whole repository for the script's name, its options and its output. No other program reads the old Markdown report. Callers of the script: the Makefile template and the commands on the pages of the skill, all part of this change. Unchanged: the tests of the npm package and of the test selection, which only name the file |
| `trigger_class` | `new-or-reshaped-screen`. Work modes: none |
| `user_and_task` | A developer or tester, right after a test run, who wants to know: can we release this? If not, what is wrong, and where? They know the project, but not always the test tools. Sometimes they send the file to a colleague who has neither the repository nor the tools |
| `intent_and_risk` | Decide about a release, or start to fix. The danger is a page that looks better than the run was: a missing result file, a lost link, a result by hand that is out of date. So everything that makes the numbers incomplete comes before the numbers |
| `structure` | See "Structure" |
| `state_matrix` | See "States" |
| `adaptation_matrix` | From 320 to 1280 pixels and wider, text zoom of 200 %, light and dark by the setting of the system, mouse, touch and keyboard, print. Names of tests and cases can be in any language and very long |
| `behavior_contract` | Links jump within the page, and `<details>` elements open and close. Nothing else reacts. The page stores and sends nothing |
| `difference_class` | `behavior-change`: the output is a file and no longer a document or Markdown. The layout is `design-freedom` |
| `criteria` | See "Criteria" |
| `design_source` | None for the look. The content comes from the old report: every section of it has a place on the page, or is named under "Left out" |
| `design_record` | This file |
| `reference_surface` | None in this repository. For the order of the content: the public HTML reports of Playwright (counts by status on top; a click on a test shows its errors) and of `pytest-html` (one self-contained file; passed rows are folded) |
| `visual_source` | None. Searched: `README.md`, `docs/`, `docs/figure-and-table-handbook.md`, the `AGENTS.md` files, and all HTML, CSS and SVG files of the repository. There is a logo for one plugin catalog, and drawings that serve as test data |
| `visual_conformance` | See "Look". Every row is `design-freedom`, `source-light`: the maintainer decides |
| `owners` | Design: the author until the page can be shown, then the maintainer. Tests: the author with `testing-strategy`. Producer: `gen_report.py`, with `python-service-dev`. Client: no installed owner covers a static page that a Python script writes (`web-react-dev` is for React), so the conventions of the project apply: `skills/test-artifact-management/references/AGENTS.md` and the tests next to the script |
| `evidence_plan` | Tests of the HTML; pictures from a real browser for each state below; a check with the keyboard; an automatic check for accessibility. No users have tried the page, and none will before the release |

### Structure

From top to bottom:

1. **Title and facts:** name of the project folder, date and time with the offset, version, who ran it.
2. **Verdict** with its reasons. Each reason names the first three cases, tests or suites that it is about, and links to the section with the details. Below the reasons: how many results are by hand, and how old the oldest one is.
3. **Suites without results or tests**, because all counts are then incomplete.
4. **Counts.** Cases: a tile for each number, and one bar with the shares. Tests: the same without a bar. Then P0 cases passed, and line coverage if there is any.
5. **Failed and blocked:** P0 first, then tests without an active case. Each entry shows the test, its cases with their priority, its suite, and the first line of the message. The whole message is folded. A test that did not fail in the last run is marked as new.
6. **Since the last run:** newly failed, fixed, other changes, and tests that have no result any more.
7. **Cases that are not tested yet**, P0 first. Skipped cases are here too, with the reason.
8. **Links that were not used**, and links to retired or unknown cases.
9. **All cases by module.** For each module a line with its counts. Unfolded, it shows the cases, and each case its steps and expected result.
10. **Cases by layer and by type**, if the case file has these columns.
11. **All tests by suite**, folded, failed ones first. Next to the name of a suite: its layer and type from the config.

A section without content does not appear. The bar and the tiles for cases do not appear without a case file.

**Left out:** the source of the run ("CI" or "local"), because it helps neither to decide nor to fix anything, and the list "coverage and residual risk", because its points are now the reasons of the verdict.

### States

| State | What the page shows |
| --- | --- |
| Everything passed | A green verdict, the counts, and the complete lists |
| Something failed | A red or yellow verdict. Its reasons name the first cases and tests that failed, so nobody has to scroll to see what is wrong |
| No case file | A sentence that says so and where the file belongs. Only tests are counted, and the green verdict says "All tests passed". If tests name cases, the verdict is yellow |
| Only results by hand, no suite | The cases and the age of the oldest result, without the sections about tests |
| A suite without results | The red verdict, and the suite with its reason above all numbers |
| A command failed, but none of its tests | The red verdict, with the name of the suite |
| A results file without tests | The yellow verdict, with the name of the suite |
| No result at all | The red verdict: "There is no result" |
| First run | No section "Since the last run" |
| Results by hand | The mark "by hand" and the note next to the status |
| Long content | Names wrap. A message longer than 4,000 characters is cut, and the page says how much is missing and in which file it is |
| HTML in the data | It appears as text |
| Loading, offline, no permission, retry, optimistic update | Not applicable: the file is complete when it opens |

### Look

| Treatment | Choice | Reason |
| --- | --- | --- |
| Colors for a status | Passed: green `#0aac23`. Failed: red, `#b71c1c` on white and `#c43333` in the dark mode. Blocked: yellow `#fbb315`. Skipped: gray `#8a8a8a`. Not tested: an empty mark with a gray border | Three colors for a finding, and gray where there is none. A validator for palettes was run for every pair and both modes: people with a color deficiency can tell each two of them apart. The first choice failed this check: its red looked like the green, and its orange like the yellow |
| A status in text | A colored mark, then a sign and a word in the normal text color (`✓ passed`, `✕ failed`) | On white, the green has a contrast of 3.0 : 1 and the yellow of 1.8 : 1, which is too little for text. So no text has a status color, no text stands on one, and the meaning survives in print and in a screen reader |
| Surfaces | White on light gray; in the dark mode `#191919` on `#0b0b0b` | The colors above are chosen for these |
| Font | The font of the system; names of tests in its monospaced font | Nothing has to load |
| Numbers | Large in the tiles, aligned in tables | They are read first |
| Bar | One bar with a gap of two pixels between the parts, and a legend with the numbers. It is a small SVG drawing | One look at the shares. Browsers leave out the background of elements when they print, but not a drawing |

### Criteria

| ID | Condition | If it fails |
| --- | --- | --- |
| C1 | The verdict and its first three reasons are visible without scrolling at 1280 × 900 and at 375 × 812 pixels | The reader has to search for the answer |
| C2 | Each reason leads to the section with its details | The reader knows that something is wrong, but not what |
| C3 | A failed test shows its name, its case, its suite and its message | The reader needs another tool |
| C4 | Each status has a word, not only a color | Some people cannot read the status |
| C5 | Text has a contrast of at least 4.5 : 1, in light and dark | The same |
| C6 | Each count equals the number of entries in its list, and missing results stand above the counts | The page says something wrong |
| C7 | Nothing from a test, a case or the config can add an element or an attribute, run code or load something | Opening a report becomes dangerous |
| C8 | At 320 pixels, and with a text zoom of 200 %, the page itself does not scroll sideways | Text is lost on a phone |
| C9 | All links and folded parts can be reached and used with the keyboard, and the focus is visible | Some people cannot open the details |
| C10 | The page opens from disk without a network, and looks the same | A colleague cannot read the file |
| C11 | A result by hand is marked, with its note, and the verdict names the age of the oldest one. The page is not green if the script ends with an error | The page looks better than the run was |
| C12 | Headings are in order, tables have header cells, and the page names its language | Screen readers cannot move around |

## What proves each criterion

| Criterion | Layer | Proof |
| --- | --- | --- |
| C2, C6, C7, C11, C12 | Test of the HTML, `test_gen_report.py` | The page is parsed with Python's `html.parser`. Targets of links exist; counts equal list entries; only known elements and attributes appear, and hostile text appears as text; headings are in order, tables have header cells |
| C3, C4 | The same, and pictures | The words are in the text next to each status |
| C1, C8, C10 | A real browser, by hand with a script that is not part of the repository | Position of the verdict, width of the document at 320 and 375 pixels and at 200 % zoom, no request in the network log |
| C5, C9, C12 | The same | An automatic check (axe-core), and the page used with the Tab, Enter and Space keys |
| The look | The maintainer | Pictures and the page itself |

**Data for the pictures:** four runs with made-up projects: problems of every kind, everything passed, no case file, and very long and hostile text. Each in light and dark, 1280 and 375 pixels wide.

**Result before the change:** there is no page. The old script prints Markdown, or needs a Feishu login. So every test of the page fails.

## Before the first edit

| Field | Content |
| --- | --- |
| Rule applied | "Report generation must not fabricate pass status; blocked, skipped, failed, and unlinked cases must remain distinguishable" (`skills/test-artifact-management/references/AGENTS.md`). So each status has its own word, a result by hand is marked, tests without a case have their own place, and a missing result file turns the verdict red |
| Target | The file as `gen_report.py` writes it, opened from disk in Chromium |
| Command | `python3 gen_report.py --run-tests` in a made-up project, then the browser script |
| Unchanged | The exit code, the links between tests and cases, `last-run.json` as the only stored state |

## Result

The pages were opened from disk in Chromium with a script that is not part of the repository. The commit that this result belongs to, and the verdict of the maintainer, are in the pull request.

| Criterion | Result |
| --- | --- |
| C1 | Met, except for the run with very long names at 1280 × 900: there the third reason ends below the first screen. The verdict and the first reason are visible |
| C2, C3, C4, C6, C7, C11, C12 | Met; tests in `test_gen_report.py` |
| C5 | Met. The lowest contrast of text is 6.3 : 1 in the light mode and 7.7 : 1 in the dark one |
| C8 | Met at 1280, 375 and 320 pixels and at a zoom of 200 %, in both modes, with all details unfolded |
| C9 | Met. All 20 places that Tab reaches have a visible outline, and Enter and Space open the details |
| C10 | Met. The file is the only request, and the console has no messages |
| axe-core | No violations. It could not decide on the contrast of the signs `✕`, `○` and `✓`; the word next to each has the contrast of C5 |

**The pictures showed three errors, which are corrected:**

- The part for "not tested" in the bar was cut off.
- Names in a language that is written from right to left moved the words around them.
- Without a case file, the reason spoke of cases.

**Size and time**, with 5,000 tests and 1,000 cases:

| | Writing | Size | Opening in Chromium |
| --- | --- | --- | --- |
| 50 tests failed | 0.7 s | 2.9 MB | 0.3 s |
| All tests failed | 1.7 s | 5.6 MB | 1.0 s |

The limit of 2 seconds and 5 MB was meant for the first row. A run in which every one of 5,000 tests fails is larger, but still opens in a second.

**Verdict of the design:** open. The maintainer decides whether the page is right.
