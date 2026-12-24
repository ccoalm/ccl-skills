# The test report as one HTML file, without Feishu

## Problem

The skill `test-artifact-management` keeps test cases in a Feishu table (Bitable) and publishes the test report as a Feishu document.

- **A long set-up comes before the first report.** A team needs a Feishu app, a table with twelve fields, a login for the command line tool, and secrets in CI.
- **Every case exists twice**, in the table and in a Markdown file. The script has a command that compares the two, and the pages have rules for the order in which people change them.
- **Without the table there is hardly a report.** The script then prints Markdown to the terminal. It names the tests that failed, but not why they failed.

About a quarter of the script and a third of the skill's pages are about this: reading and writing the table, comparing it with the file, keeping a log in one of its fields, publishing the document, and commenting on pull requests.

## Decision

The Feishu integration goes, at once and for good. There is no option to keep it.

| | Before | After |
| --- | --- | --- |
| Test cases | A Feishu table, with a copy in `test/cases/all.md` | Only `test/cases/all.md`, in Git |
| Test report | A Feishu document, or Markdown in the terminal | One HTML file, `test/results/report.html`, and a short summary in the terminal |
| In CI | Templates for GitHub Actions, GitLab CI and Jenkins, with a comment on the pull request | The script runs in CI like any other command. Its exit code says whether the tests passed. There are no templates and no comments |

The change covers the script and its tests, the pages of the skill, the guides, the lines in other skills that send people to the table, and the text that tells an agent which skill to load.

**What stays:**

- the test helpers, and how the script finds the test of a link
- the exit code, `--fail-on` and `TC_SIDECAR_STRICT`
- running the test commands, the deletion of old results before the run, and the backups of the blocking matrix check
- the check of `test/cases/test-matrix.md`. It now compares the matrix with the case file
- the rule in `tighten-doc` that protects comments when somebody edits an existing Feishu document, and the check that finds private links before they are published. Both are about Feishu documents in general, not about test cases

## The case file

`test/cases/all.md` holds one table, or one table for each module:

```markdown
| ID | Module | Feature | Priority | Layer | Type | Preconditions | Steps | Expected result | Status |
|---|---|---|---|---|---|---|---|---|---|
| TC-SY-001 | Sign-in | Correct password | P0 | integration | api-automation | A user exists | 1. Sign in | The home page opens | |
| TC-SY-002 | Sign-in | Fingerprint | P1 | manual | manual-verification | A phone with a sensor | 1. Tap the sensor | The home page opens | passed (Alex, 2026-12-20, 1.4.2) |
| TC-SY-003 | Sign-in | Sign in by text message | P1 | e2e | ui-automation | | 1. Ask for a code | A message arrives | retired (feature removed in 1.4) |
```

- `ID`, `Module`, `Feature` and `Priority` are required. The other columns can be left out, and a project can add its own.
- An ID has the form `TC-<module>-<number>`. The short name of the module consists of capital letters and digits, and starts with a letter. Until now, the matrix check and `--next-id` did not recognize names with a digit, such as `TC-H5-001`.
- The script also accepts the Chinese names of the old table, for columns and for statuses, because existing files have them.
- **`Status` holds only what a person decides.** It is empty for automated cases. A case that was tested by hand gets `passed`, `failed`, `blocked` or `skipped`, with who, when and which version in parentheses. A case that is no longer valid gets `retired` and the reason. Its row stays, so nobody uses its ID again.
- Git keeps the history: who changed a case, when, and why. The log field of the table is no longer needed.

The script never writes this file. It reads it before the tests run. It stops, and names the lines, if a row has the wrong number of cells, an ID appears twice or has another form, a required column is missing, or a status or priority has an unknown value. Otherwise a typing error could drop a case without a word.

A project without this file gets a report about its tests only. If the config names another file with `cases_file`, that file has to exist.

## The result of a case

1. If a linked test failed, the case has failed. So nobody can turn a failed test into a passed case by hand.
2. Otherwise, the result that a person wrote counts, if there is one. The page marks it as a result by hand and shows the note.
3. Otherwise, the worst result of the linked tests counts: blocked, then skipped, then passed. This order does not change.
4. Without any result, the case is "not tested".

## The verdict

The page starts with a verdict and its reasons. Everything that applies is a reason, and the strictest one decides:

| What the script finds | Verdict |
| --- | --- |
| There is no result at all, neither from a test nor by hand | Not ready for release |
| A suite has no readable results, and the config does not take it out of the gate with `matrix_gate: false` | Not ready for release |
| A test command failed, but none of its tests | Not ready for release |
| A failed or blocked test belongs to no active case, so nobody has said how important it is | Not ready for release |
| A P0 case failed, is blocked, was skipped or is not tested | Not ready for release |
| A suite outside of the gate has no readable results | Check before release |
| The results of a suite contain no test | Check before release |
| Another active case failed, is blocked, was skipped or is not tested | Check before release |
| A link between a test and a case was not used, or names an unknown or retired case | Check before release |
| Nothing of the above | Ready for release |

Without a case file, nobody has said what has to be tested. Then the last row says "All tests passed" and not "Ready for release".

The verdict is for people. The exit code still looks only at the tests that ran, so that a case which waits for a person does not stop a pipeline. The other way round, the page is never green if the script ends with an error.

## The page

It is one file. It has no script, loads nothing, and opens without a network or a server. [The design record](page.md) has its structure, states and acceptance criteria.

- Problems come first: suites without results, failed and blocked tests with their messages, cases that nobody has tested, links that were not used.
- Complete lists follow, folded: all cases by module, all tests by suite.
- "Since the last run" compares each test with the run before. The unit is now the test and not the case, so it also works for tests without a case.

**Text from tests is data.** Names of tests, error messages and cell contents can contain HTML. One small function builds every element and escapes everything that is not already an element. A policy in the page forbids scripts and external content as a second barrier.

**The page shows the output of failed tests**, and such output can contain addresses or keys. The set-up already puts `test/results/` into `.gitignore`. The pages of the skill now also say to look at a report before sharing it.

A run deletes the old page first. So if it stops halfway, no page is left that looks current.

## What goes

- **Options:** `--init`, `--bitable-url`, `--as`, `--source`, `--dry-run`, `--detect-orphans` (now a part of every report), `--unfreeze`, `--unfreeze-reason`, `--diff-md`, `--inventory`, `--inventory-md`, `--pr-summary`; and the variables `TC_INFO_KEEP` and `TC_LAST_RUN`.
- **Config keys:** `base_token`, `table_id`, `folder_token`, `report_doc_url`.
- **Files:** `references/bitable-setup.md`, `references/ci_templates/`, `docs/feishu-binding-handbook.md`.
- **Make targets of the template:** `report-init`, `report-orphans`, `report-diff-md`, `inventory`, `inventory-md`, `pr-summary`.
- **The optional requirement record in Feishu** in `product-rd-workflow`.

A config that still has a value in one of the old keys stops the script, with a message that says what to do. The skill tells projects to copy the new script over the old one. Without this stop, all cases and the rule for P0 cases would disappear from their report, and it would look fine.

## What a project loses, and what it can do

No project is known to use the integration. A project that does:

| Loses | Instead |
| --- | --- |
| Editing cases in a table, also for people without Git | A change to the case file, for example in the web editor of the Git host |
| Filters and views of the table | The page groups the cases by module, layer and type |
| The fields for the assignee and the log | The note after the status, and the history in Git |
| One address where the newest report is always found | The file. CI systems can keep it as an artifact |
| The comment on the pull request | The exit code and the summary in the job's log |

To move:

1. With the **old** script: `python test/scripts/gen_report.py --inventory-md > test/cases/all.md`. The export leaves out retired cases, the status, the assignee and the log. Copy by hand what is still needed.
2. Copy the new `gen_report.py`. The helpers do not change, except for comments.
3. Delete the four keys from the config.
4. Delete from the Makefile and from CI: `report-init`, `--as`, `--pr-summary`, the login for the Feishu tool, and its two secrets.

## Other ways that were rejected

- **HTML as a second output next to Feishu.** Then every case still exists twice, and the part that causes the work stays.
- **YAML, JSON or CSV for the cases.** Tools read them more easily, but people review the cases, and a diff of a Markdown table is easier to read. The file already exists in this form.
- **An existing HTML report**, such as `pytest-html` or the report of Playwright. Each belongs to one test tool. None of them knows the cases, and a project often has suites in several languages.
- **Filters and sorting with JavaScript.** The page would need a script, and then a hole in the escaping could run code. Failures come first anyway.

## Order of the work

These are the steps for removing a feature from `feature-deprecation-cascade.md`:

1. **Scope:** this plan.
2. **Test cases:** the table in the next section, written before the code.
3. **Tests:** new and changed tests first, and each of them fails with the old script. Tests of removed parts go together with the code.
4. **Code:** the script, then the pages of the skill, then the other skills, the guides and the text for the agent.
5. **Follow-through:** see below.
6. **Orphans:** a search for every removed option, key, file, heading and word.
7. **Status:** the pull request says what goes, and what a project has to do. The next release notes need the same text.

| Follow-through | State |
| --- | --- |
| Dashboards and alerts | Not applicable: there are none |
| Feature flags | Not applicable |
| Scheduled jobs | Not applicable |
| Generated contracts | Not applicable |
| CI gates of the feature | Removed: the tests that start the CI templates |
| Guides for users | Removed or rewritten: see "What goes" |
| Release notes | For the release that contains the change |

## Tests

| Layer | Decision | Why |
| --- | --- | --- |
| Unit | Add and change, `test_gen_report.py`, with pytest and with `run_pytestless.py` | Rules for cases, results, verdict, escaping |
| Integration | Add and change, in the same file: the script runs as a process in a temporary project, also with the recorded results of the real tools | Config, files, exit code, terminal text |
| End to end | Run by hand once for each state of the page: a real browser, light and dark, 1280 and 375 pixels wide | A test of the HTML does not show how the page looks |
| Manual | The maintainer looks at the page | The look has no source in this repository |

Each row below becomes at least one test. "Now" is the result with the old script.

| # | Case | Expected | Now |
| --- | --- | --- | --- |
| T1 | A case file with English names, with Chinese names, with several tables, with `\|` and `<br>` in a cell | All cases are read | fail |
| T2 | A file that the old script exported | All cases are read | fail |
| T3 | Wrong number of cells, an ID twice or in another form, a missing column, an unknown status or priority, no table | The script stops before any test runs, and names every line | fail |
| T4 | `cases_file` names a file that does not exist; no key and no file | It stops; it reports tests only, and says so | fail |
| T5 | Every combination of a test result and a result by hand | As under "The result of a case" | fail |
| T6 | A retired case, in both ways to write it | It is not counted, and a test that still names it is listed | fail |
| T7 | Each row of the table under "The verdict", alone, and two of them together | The right verdict with these reasons | fail |
| T8 | A run in which everything passed: with a case file, without one, and with results by hand only | "Ready for release"; "All tests passed"; "Ready for release". No empty section | fail |
| T9 | HTML in the name of a test, a message, every column of the case file, a path, the version, and the author | The page contains only elements that the script uses, and the text appears as text | fail |
| T10 | A failed test with a long message | The page shows the start and says how much is missing | fail |
| T11 | The number of cases and tests in the counts and in the lists | They are equal | fail |
| T12 | Two runs, and a second report for the second run | Both compare with the first run | pass, but with cases |
| T13 | A run without results for one suite | The old comparison data stays; the page names the suite first | pass, but in the document |
| T14 | An old page exists and the script stops early | The old page is gone | fail |
| T15 | One of the old config keys has a value | It stops, and says what to do. An empty value does not matter | fail |
| T16 | The matrix check, against the case file, also for a module name with a digit | As before with the table | fail |
| T17 | `--next-id` | The next number for each module, also after retired cases and for a module name with a digit | fail |
| T18 | The exit code for each `--fail-on`, with and without `TC_SIDECAR_STRICT` | Unchanged. Whenever the default is 1, the page is not green | pass, without the page |
| T19 | A lost link | On the page with its reason, and in the terminal | pass, but in the document |
| T20 | A removed option | The script refuses it | fail |

Each test must fail when the behavior that it names is broken. This is checked by breaking the code on purpose.

## Quality checks

- **Domain model:** the case file is the only source for cases, the result files for test results. The script writes neither. A case is active or retired. Its result is never stored, only computed.
- **Observability:** every problem that changes a number is on the page and in the terminal: a missing suite, a lost link, an unknown case. Error messages name the file and the line.
- **User experience:** [the design record](page.md).
- **Performance:** a run with 5,000 tests and 1,000 cases takes less than two seconds on top of the tests, and its page stays below 5 MB. Measured once, by hand.
- **Security:** see "Text from tests is data". The script reads only files of the project, and writes only into `test/results/`.

## Before the first edit

| Point | State |
| --- | --- |
| Baseline | Main, with the change that lets every version of pytest load the helper |
| Scope | One slice: the script, then all text that describes it |
| Owner of the code | `python-service-dev`, loaded. Its rules for this change: pytest without a network, `ruff`, no new dependency |
| Owner of the tests | `testing-strategy`, loaded |
| Owner of the page | `product-ui-ux-design`, loaded. Record: [page.md](page.md) |
| Owner of the skill's text | `skill-extraction-workflow` and `tighten-doc`, loaded |
| Work by other agents | None (`multi-agent-delegation`, loaded). The pages describe the script and share its names, so no part is independent |
| Class of the change | `gate implementation`: projects can stop a merge with the exit code of this script. What leads to which exit code does not change. New reasons to stop with an error: a wrong case file, an old key in the config, and a page that cannot be written |
| Risk review | `shared-gate`: an independent review and a challenge before the push, and tests that fail when the code is broken on purpose. No money, permissions, customer data or production system. The script deletes only its own page and the result files that the config names, as before |
| Tests first | Yes, the table above |

## Review

The change is too large for one review. It is reviewed in three parts, each against the same plan: the script with its tests; the pages of the skill; the guides, the other skills and the text for the agent. Each part gets one review and one challenge, and later changes get another pass.
