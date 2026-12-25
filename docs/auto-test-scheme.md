# How the automated testing setup works

> Test cases are kept in a Markdown file in the repository, `test/cases/all.md`. `tc("TC-XX")` in the test code links a test to its cases.<br>
> `make report-run` runs the tests, writes a report as one HTML file, and exits non-zero if something failed. The command is the same on your machine and in CI.
>
> To set it up or to use it, read the [automated testing manual](auto-test-manual.md).

Names such as `test-artifact-management` are skills of the ccl-skills repository, which your AI agent loads for the work.

## Which part to read

| If you | Read |
| --- | --- |
| work on the product or write test cases | [Where the data is](#where-the-data-is) and [Where cases come from](#where-cases-come-from) |
| write test code | [Linking tests to cases](#linking-tests-to-cases), then §3 of the [manual](auto-test-manual.md) |
| read a report | [What the report contains](#what-the-report-contains) |
| are new to the project | The whole page |

## When to use it

| Use it for | Do not use it for |
| --- | --- |
| Projects that need a library of test cases, automated tests and reports: web, mini-program, app, admin console or backend service | One-off scripts, research spikes, projects with fewer than 10 tests in total, and personal projects that nobody else works on |

You can also use the report without test cases. It then covers only the tests, and says so.

## Where the data is

Each place has one job, so check which one you need before you edit.

| Place | What it holds | In Git? |
| --- | --- | --- |
| `test/cases/all.md` | The test cases, and the results that people entered by hand. **The only authority on the cases** | Yes |
| `test/cases/test-matrix.md` | For each module, which cases are tested at which layer (unit, contract, integration, end-to-end), which are tested by hand, and which are blocked. This is the plan | Yes |
| `test/.report-config.json` | The test commands and where they write their results | Yes |
| `test/results/tc-map.jsonl` | Which test belongs to which cases (the mapping file). The tests write it during the run | No |
| `test/results/last-run.json` | The results of the last run, to compare this run with | No |
| `test/results/report.html` | The report: results of the tests joined with the cases | No |

The cases are in the repository so that a change to a case is reviewed in the same pull request as the code, and so that Git keeps its history. The result of an automated test is never written into the case file: it comes from the tests, each time.

## Where cases come from

Cases can come from any of these five sources, alone or together.

| Source | What you use it for | What to take from it |
| --- | --- | --- |
| **A. Requirement document** | What the product should do, the scope, the priorities | The list of features, the acceptance criteria, roles and permissions |
| **B. Figma design** | What the user sees, and the steps they take | The states of each screen (such as empty, loading, error and disabled), design tokens, and hints that help users recover |
| **C. Code in the repository** | What the system does now | API contracts, business rules, error paths |
| **D. API contract** (OpenAPI, proto, GraphQL, IDL) | The interfaces of a service | What each endpoint has to do, a negative case for each required field, the branches of a `oneOf`, streaming RPCs |
| **E. Bug report**, after `defect-diagnosis` has found the root cause | Regression cases | The details of the bug, which go into the matching columns of the case. The case is marked `[regression]` and gets the highest priority, P0 |

When two sources contradict each other, the one that counts depends on the question:

| Question | Source that counts |
| --- | --- |
| What does the system do now? | The code |
| What should the product do? | The requirement document |
| What does the user see? | The Figma design |
| What does the service promise its callers? | The API contract |
| What goes into a regression case? | The bug report, before every other source |

**Write down every conflict. Never settle one silently.**

## From the sources to the report

```
Sources A to E
   │  test-artifact-management writes the cases
   ▼
test/cases/all.md + test/cases/test-matrix.md
   │  the dev skill of each stack writes the test code and links it with tc("TC-XX")
   ▼
JUnit XML + test/results/tc-map.jsonl
   │  make report-run runs gen_report.py
   ▼
   ├─ writes report.html
   ├─ saves last-run.json
   └─ sets the exit code (non-zero if something failed)
```

| Skill | What it does here |
| --- | --- |
| `test-artifact-management` | Sources, cases, test matrix and report: most of this setup |
| `testing-strategy` | Decides at which layer a case is tested, how it is verified, and which fixtures and test doubles to use |
| The dev skill of each stack | The test code itself: pytest, go test, vitest, flutter test |

## Linking tests to cases

There is one small helper library for each stack. You call each of them differently, but they do the same job: they write the case ID and the full name of the test to the mapping file **before the test can be skipped**, so a skipped test is still recorded for its case. In Python, TypeScript and Dart this happens automatically, when the test is registered. In Go it happens when the test runs, so `tc.Mark` has to be the first line of the test, before any `t.Skip`.

| Stack | How you link a test | When the ID is written | Works for skipped tests |
| --- | --- | --- | --- |
| Python (pytest) | `@pytest.mark.tc("TC-XX")` | When pytest collects the tests | ✅ |
| Go | `tc.Mark(t, "TC-XX")` on the first line | When the test runs, before `t.Skip` | ✅, if it is on the first line |
| Vitest, Jest | `tcTest` and `tcDescribe`, which `createTcSuite(test, describe)` gives you | When the test is registered | ✅, including `.skip`, `.skipIf`, `.todo`, `.each` and `.concurrent` |
| Dart, Flutter | `tcTest([...], desc, fn, skip: '...')` and `tcGroup` | When the test is registered | ✅ |

Playwright needs no helper library: the test names its case in an annotation, which Playwright writes into its results.

After the run, the script looks in the JUnit results for the test of each link, by its file and its full name. A link counts only if it is clear which test it means. The report lists every other link with the reason.

The details are in [TC marker conventions](../skills/test-artifact-management/references/tc-marker-conventions.md).

## Hard rules

All of these are mandatory. If you break one, the report or the exit code is wrong.

- **Every unit has its own config, cases and report.** A unit is something that is released on its own and has its own owner: a web front end, a mini-program, an app, an admin console or one backend service. A case ID is unique within one unit. Two units may use the same ID.
- **Never use the ID of a retired case again.** That is why its row stays in the file.
- **Do not put a case ID into the name of a test function.** Link it through the helper library, and keep the name clean.
- **Never write the result of an automated test into the case file.** `Status` is only for what a person decides.
- **`clean-results` in the Makefile must list every file that the test command writes.** It deletes them before the tests start. Otherwise a run whose tests crash reports the results of the run before.
- **Never make `test` a prerequisite of `report-run`** (`report-run: test`). A failed test would stop make before the report is written. Take the target from the template: it runs `$(MAKE) test` in the recipe, and tells the script if it failed.
- **Set `TC_SIDECAR_STRICT=1` in CI**, for the test command and for `gen_report.py`. Without it, a link that gets lost fails nothing: CI is green although the case counts as not tested.
- **Look at the report before you share it.** It shows the output of failed tests, and that can contain addresses, names or keys.

## What the report contains

Some parts appear only when there is something to show.

1. **The verdict**: "Ready for release", "Check before release" or "Not ready for release", with every reason. [What leads to which verdict](../skills/test-artifact-management/references/report-config-schema.md#the-verdict).
2. **Results**: how many cases and tests passed, failed, were blocked, were skipped or are not tested, and the code coverage if it was measured.
3. **Failed and blocked**: each failed test with its message and its case.
4. **Since the last run**: what failed newly, what was fixed, and which tests are gone.
5. **Cases that are not tested yet**: the most important ones first.
6. **Links between tests and cases that do not work**: a link without a test, or a test that names an unknown or retired case.
7. **All cases by module** and **all tests by suite**, with their details.

The verdict and the exit code answer different questions. The exit code looks only at the tests, so that a case that waits for a person does not stop a pipeline. The verdict looks at the cases too. It is never good if the exit code is not 0.

## Further reading

- [Automated testing manual](auto-test-manual.md): setting it up and using it every day
- [Writing tests and test cases](testing-handbook.md): which kinds of automated tests there are, and how to do automated end-to-end tests. `testing-strategy` decides at which layer something is tested
- [The `test-artifact-management` skill](../skills/test-artifact-management/SKILL.md): all the rules. **Copy the script and the helper library into your own repository**, as the manual describes, so that nothing depends on a skill that happens to be installed
