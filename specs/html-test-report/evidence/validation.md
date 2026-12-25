# Checks of the case file and the HTML report

What was built and why is in the [plan](../plan.md). The page is described in [page.md](../page.md).

## Tests

`skills/test-artifact-management/references/test_gen_report.py` was written before the script was changed.

| Run | Result |
| --- | --- |
| New tests, old script | 251 failed, 102 passed |
| New tests, new script, pytest | 360 passed |
| The same with Python 3.9 | 360 passed |
| `run_pytestless.py`, on a machine without pytest | 360 passed, 0 failed, 0 skipped |

Seven tests were added after the first run. The corrections after the [reviews](#reviews) brought 32 more, so there are 392 now. All pass in the three ways above.

**Do the tests notice errors?** The new script was broken on purpose in 85 ways, one at a time.

- 73 were caught at once.
- One change made no difference: it removed a sorting step that did nothing. The step is gone.
- 11 showed gaps in the tests. After new or stricter tests, all 11 are caught.

**Recorded results.** The comments in two test helpers changed. So the results of the real tools were recorded again with the changed helpers: pytest 9.2.0, Vitest 5.1.2, and Jest 30.5.2 with jest-junit 17.0.0. Only the times differ from the files in the repository, so those stay as they are.

## Setting it up from the pages

A new agent (Claude Sonnet 5.6) got a small made-up project with a requirements page, three tests and one planted bug. It had the skill, and was told to write the cases, link the tests, set up the report, and say whether version 1.0 can be released.

It needed no help. It wrote eight cases and the matrix, linked the three tests, and changed the Makefile. `make report-run` wrote the report. Its answer was the verdict of the report, "Not ready for release", with the planted bug, the two P0 cases that nobody had tested, and the path of the file. It did not set the case that needs a real phone to "passed".

It found one error in the Makefile template: the commands called `python`, which this machine does not have. The template now has the variable `PYTHON`, set to `python3`, and the pages say `python3`.

This was one run with one model and a small project. It shows that the steps are complete, not that every agent will follow them.

## Which skill a request reaches

The description of the skill no longer names the online table, and now names the test report. `eval/routing-tasks.jsonl` lost two requests that only asked for that table, and has three new ones: for the report, for its set-up, and for retiring a case.

23 requests were measured with the old and the new description, each ten times, with Claude Sonnet 5.6: every request about test cases or reports, and those of the two release skills, whose words are close. The numbers are in [routing.json](routing.json).

| Requests | Old description | New description |
| --- | --- | --- |
| "Run the tests and make an HTML test report. Can we release this version?" | 0 of 10 | 10 of 10 |
| "Set up a test report for this project" | 0 of 10 | 10 of 10 |
| "This feature is gone. Retire its test cases, and deal with the linked tests" | 5 of 10 | 10 of 10 |
| 19 others | 10 of 10 each | 10 of 10 each |
| `p3-spec-then-tc`: "Write the requirements document first, then the test cases" | 0 of 10 | 0 of 10 |

The last one always goes to `requirement-doc-writer` instead of `product-rd-workflow`, with both descriptions, so this change did not cause it.

The list of requests changed, so results of the whole list from before cannot be compared with later ones. The other requests were not measured, because neither their words nor their skills changed.

## The checks of this repository

Three of them flag a page that was deleted on purpose, because old rows of the register still name it and nobody may edit those rows:

- `register-firing-path-resolution.rb` accepted a recorded exception for a deleted script, but not for a deleted page. It now accepts one deleted page, which it names, and only for the old rows whose checksums are recorded. Any other missing page fails, and so does a changed row.
- `validate-skill.sh` checks the paths in all pages, and one old row of the register names the deleted page about the online table. It now leaves out exactly this row of the register, by its checksum. A new or changed row that names the page fails, and so does the same row in another file.
- `check-ccl-skills.sh` already has a list of old rows with their checksums for this. It has one more entry.

`test_register_firing_path_wiring.sh` and `test_validate_skill_cross_refs.sh` cover both directions of the first two.

## Reviews

Gemini reviewed and challenged commit `57a35959` in three parts: the script with the repository checks, the skill pages, and the guides. The results are next to this file. They have 67 findings; many are about the same thing. A third pass read only the corrections, up to commit `2beb932e`, and has 5 findings ([delta-review.json](delta-review.json)). All five were right.

Before the push, four rows of the register were moved to the commit that brought their rules. So the commits have other names now than in the result files; the content is the same.

**What was wrong and is corrected.** Each correction of the script has a test that failed before it.

- **The report could look better than the run was.** A status that is only in parentheses counted as empty. Three backticks inside a line ended a code block, so a whole table could be left out without a word. A suite without `results_file` and without a layer made the page red, but not the exit code. A test that was skipped and then failed in its clean-up counted as skipped. `make report-run` did not say that the test command had failed if every test had passed, for example because of a low coverage.
- **The blocking matrix check counted links from earlier runs**, so a removed ID could still let it pass. It now counts only the links of its own run.
- **The comparison with the last run** could lose good data when a suite wrote no test, or start from a run without a test.
- **Smaller points in the script:** IDs in bold, as code or misspelled in a table without the column `ID`; blanks around an ID; two spellings of one results file; settings of the wrong kind; the order of the failures; an ID shown twice.
- **The two exceptions in the repository checks were too wide.** They now cover only the deleted pages. Four rules that the register had waived without a new place have rows of their own.
- **The pages** did not say that a retired ID must leave the matrix, that suites outside the gate need the column `manual` or `blocked`, that old results by hand count until somebody empties them, which words make a skipped test blocked, and what to change in `tc.dart` for Flutter. One page claimed that an old result by hand cannot hide a missing test; it can, and the page now says so. A rule about requirement records in other systems was deleted together with Feishu, and is back without the product name.

**What the third pass found.** The corrections have tests that failed before them.

- A suite outside the gate without results hid that `make test` had failed: the verdict was only "Check before release", and `make report-run` ended with 0. Now the exit code of `make test` always counts. This is stricter than before for one case: if `make test` itself runs a suite outside the gate and that suite crashes, the run fails, too. The script cannot tell this from a coverage that is too low. A `-` before the command of such a suite in the Makefile keeps the old behaviour, and the pages say so.
- If one results file could not be put back after the matrix check, the others stayed in their backups, and the next check could delete a backup if a folder stood in its place. Now the others are put back, and the backup stays.
- `validate-skill.sh` left out the old row in any file, not only in the register.
- One row of the register pointed to a sentence that was cut off at a semicolon, and one reason in this record was wrong. Both are corrected.

**What was not changed, and why**

- A link whose own test has no result can count for a test **without** a link that has the same path and name in another folder. The results do not contain what would tell the two apart. The page now names this limit.
- The same can happen with two Python tests whose names give the same class name in the results, such as `tests/test_a.py::TestB_test::test_login` and `tests/test_a/TestB_test.py::test_login`.
- A row that still has the old mark `[废弃]` in `Feature` stays retired when only its status is emptied. The report shows it as retired, so it does not get lost.

## What was not checked

- The page was opened only in Chromium, not in Firefox or Safari, and not with a real screen reader.
- Go and Dart run only through results that were recorded earlier, and through the tests with a real Go project.
- Nobody has moved a real project from the online table to the case file.
