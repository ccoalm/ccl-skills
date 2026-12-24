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
2. **Verdict** with its reasons. Each reason links to the section with the details.
3. **Suites without results or tests**, because all counts are then incomplete.
4. **Counts.** Cases: a tile for each number, and one bar with the shares. Tests: the same without a bar. Then P0 cases passed, and line coverage if there is any.
5. **Since the last run:** newly failed, fixed, other changes, and tests that have no result any more.
6. **Failed and blocked:** P0 first. Each entry shows the case or test, its priority, and the first line of the message. The whole message is folded.
7. **Cases that are not tested yet**, P0 first. Skipped cases are here too, with the reason.
8. **Links that were not used**, and links to retired or unknown cases.
9. **All cases by module.** For each module a line with its counts. Unfolded, it shows the cases, and each case its steps and expected result.
10. **Cases by layer and by type**, if the case file has these columns.
11. **All tests by suite**, folded, failed ones first.

A section without content does not appear. The bar and the tiles for cases do not appear without a case file.

**Left out:** the source of the run ("CI" or "local"), because the name of the person already says it, and the list "coverage and residual risk", because its points are now the reasons of the verdict.

### States

| State | What the page shows |
| --- | --- |
| Everything passed | A green verdict, the counts, and the complete lists |
| Something failed | A red or yellow verdict. The first failure is visible without scrolling on a desktop screen |
| No case file | A sentence that says so and where the file belongs. Only tests are counted, and the green verdict says "All tests passed" |
| Only results by hand, no suite | The cases, without the sections about tests |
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
| Colors for a status | Green `#0aac23`, yellow `#fbb315`, orange `#f18a59`, red `#dc3c3d` | Four steps that people with a color deficiency can tell apart. Yellow and orange have a low contrast on white, so a color never stands alone |
| A status in text | A sign and a word (`✓ passed`, `✕ failed`), in the normal text color, with a colored mark | The meaning survives without color, in print and in a screen reader |
| Surfaces | White on light gray; in the dark mode `#191919` on `#0b0b0b` | The colors above are chosen for these |
| Font | The font of the system; names of tests in its monospaced font | Nothing has to load |
| Numbers | Large in the tiles, aligned in tables | They are read first |
| Bar | One bar with a gap of two pixels between the parts, and a legend with the numbers | One look at the shares |

### Criteria

| ID | Condition | If it fails |
| --- | --- | --- |
| C1 | The verdict and its first three reasons are visible without scrolling at 1280 × 900 and at 375 × 812 pixels | The reader has to search for the answer |
| C2 | Each reason leads to the section with its details | The reader knows that something is wrong, but not what |
| C3 | A failed test shows its name, its case, its suite and its message | The reader needs another tool |
| C4 | Each status has a word, not only a color | Some people cannot read the status |
| C5 | Text has a contrast of at least 4.5 : 1, in light and dark | The same |
| C6 | Each count equals the number of entries in its list, and missing results stand above the counts | The page says something wrong |
| C7 | Nothing from a test, a case or the config can add an element, run code or load something | Opening a report becomes dangerous |
| C8 | At 320 pixels, and with a text zoom of 200 %, the page itself does not scroll sideways | Text is lost on a phone |
| C9 | All links and folded parts can be reached and used with the keyboard, and the focus is visible | Some people cannot open the details |
| C10 | The page opens from disk without a network, and looks the same | A colleague cannot read the file |
| C11 | A result by hand is marked, with its note. The page is not green if the script ends with an error | The page looks better than the run was |
| C12 | Headings are in order, tables have header cells, and the page names its language | Screen readers cannot move around |

## What proves each criterion

| Criterion | Layer | Proof |
| --- | --- | --- |
| C2, C6, C7, C11, C12 | Test of the HTML, `test_gen_report.py` | The page is parsed with Python's `html.parser`. Targets of links exist; counts equal list entries; only known elements and attributes appear, and hostile text appears as text |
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

Not yet available. This part gets the bound commit, the results for each criterion, the pictures and the verdict.
