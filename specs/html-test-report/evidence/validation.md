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

Seven tests were added after the first run.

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

- `register-firing-path-resolution.rb` accepted a recorded exception for a deleted script, but not for a deleted page. It now accepts both. The exception still holds only for the one old row whose checksum is recorded. A page that is missing without an exception still fails, and so does a changed row.
- `validate-skill.sh` checks the paths in all pages, and old rows of the register name the deleted page about the online table. It now skips this one path in the register. In any other page the path still fails, and so does any other missing page in the register.
- `check-ccl-skills.sh` already has a list of old rows with their checksums for this. It has one more entry.

`test_register_firing_path_wiring.sh` and `test_validate_skill_cross_refs.sh` cover both directions of the first two.

## What was not checked

- The page was opened only in Chromium, not in Firefox or Safari, and not with a real screen reader.
- Go and Dart run only through results that were recorded earlier, and through the tests with a real Go project.
- Nobody has moved a real project from the online table to the case file.
