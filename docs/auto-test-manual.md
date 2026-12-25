# Automated testing manual

How to set up test cases, automated tests and the test report in a project, and how to use them every day. The page [How the automated testing setup works](auto-test-scheme.md) explains the parts and why they are built this way.

Names such as `test-artifact-management` and `defect-diagnosis` are skills of the ccl-skills repository. Ask your AI agent to use them. The agent can do every step on this page for you.

## 0. Quick reference

| You want to | Command | When |
| --- | --- | --- |
| Run the tests and write the report | `make report-run` | Every normal test run |
| Write the report from results that are there | `make report` | After something else ran the tests |
| See which cases exist | Open `test/cases/all.md` | Before you write new cases |
| Get the next free case ID | `python3 test/scripts/gen_report.py --next-id` | When you add a case |
| Check the test matrix | `make report-validate-matrix MATRIX=test/cases/test-matrix.md` | After you change the cases or the matrix |
| Find tests that name a retired or unknown case | `make report-run`, then "Links between tests and cases that do not work" in the report | After you retire a case |

The report is one HTML file, `test/results/report.html`. Open it in a browser. It needs no network.

## Which part to read

| If you | Read |
| --- | --- |
| set up a project for the first time (developer) | All of §1, then §3 to link tests and §4 to run them |
| write test cases (QA or product manager) | §2.5 and the quick reference |
| develop every day | The quick reference, §3 and §4 |
| maintain the cases | §5 and §6 |

## 1. Setting up a new project

There are four steps: copy the files, write the config, install the helper library, and run once.

### 1.0 Copy the files

**Copy the script and the helper library into the repository of your project.** The project uses only its own copy, so a colleague or a CI machine does not need ccl-skills.

This is the standard layout:

```
project root/
├── Makefile                         # has the targets report, report-run and so on
└── test/
    ├── scripts/gen_report.py        # copied from ccl-skills
    ├── tc.{py,ts,dart}              # copy the one for your stack (Go: internal/testkit/tc/tc.go)
    ├── .report-config.json          # the config; commit it
    ├── cases/all.md                 # the test cases
    ├── cases/test-matrix.md         # the test matrix
    └── results/                     # results of the tests and the report; put it in .gitignore
```

**1. Copy the files** from a checkout of the ccl-skills repository. If you installed only the plugin, clone the repository first. The files are in `skills/test-artifact-management/references/`:

| File | Where it goes |
| --- | --- |
| `gen_report.py` | `test/scripts/gen_report.py`. It needs Python 3.9 or later, and nothing else |
| `tc_helpers/tc.{py,ts,dart}` | `test/`. Copy only the one for your stack |
| `tc_helpers/tc.go` | `internal/testkit/tc/tc.go`, because Go needs a package of its own |

**2. Add the targets to the Makefile.** If the project has no `Makefile`, make one from the [Makefile template](../skills/test-artifact-management/references/makefile-template.md). If it has one, the table "When to Apply" on that page lists what a Makefile can lack. Follow every row that fits yours, and change nothing else.

Then fill in two targets:

- `test`: the command that runs the tests of your stack.
- `clean-results`: every file that this command writes. This target runs before the tests. Without it, a run whose tests crash reports the results of the run before it.

**3. Add `test/results/` to `.gitignore`.**

**Later updates.** The script, the helper library and the Makefile work together, so update them together. Compare your copies with the new version, decide whether you want it, and say in the commit message what you adopted:

```bash
CS=/path/to/ccl-skills          # your local ccl-skills checkout
diff -u test/scripts/gen_report.py "$CS"/skills/test-artifact-management/references/gen_report.py
diff -u test/tc.py "$CS"/skills/test-artifact-management/references/tc_helpers/tc.py
```

### 1.1 Write the config

`test/.report-config.json` lists your suites. A suite is one test command and its result file:

```json
{
  "test_suites": [
    {
      "name": "unit",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "pytest tests/ --junit-xml=test/results/junit.xml --cov --cov-report=xml:test/results/coverage.xml",
      "results_file": "test/results/junit.xml",
      "coverage_file": "test/results/coverage.xml"
    }
  ]
}
```

- **`results_file` must be the path where the JUnit XML really ends up.** Two things write it: the `test` target of the Makefile, which `make report-run` uses, and `command`, which the blocking check of the matrix uses (§5.4). Both must write to this path. Otherwise the report says that the suite has no results.
- **Set `layer` from the start.** The check of the matrix needs it.
- **`clean-results` in the Makefile must delete the `results_file` and the `coverage_file` of every suite that `make test` runs.** It must not delete the results of suites that you run with another command. It must not delete `last-run.json` either, because the next run is compared with it.

All keys are described on the page about [the config, the case file and the report](../skills/test-artifact-management/references/report-config-schema.md).

#### Several stacks in one unit

A **unit** is something that is released on its own and has its own owner, such as a web front end or one backend service. If one unit has Python, Go and TypeScript, for example, configure one suite for each stack, and give each stack a target of its own in the Makefile. All stacks add their links to the same mapping file, so do not set `TC_SIDECAR` in a command. The Makefile page has a [complete example](../skills/test-artifact-management/references/makefile-template.md#several-stacks-in-one-unit).

#### Several units in one repository

In a monorepo, every unit has its own config, cases and report. The Makefile in the root directory only calls the Makefile of each unit, with `$(MAKE) -C <unit> ...`. The reports are not merged.

### 1.2 Install the helper library

You need it only if you have test cases. You copied the `tc` file for your stack in §1.0. In Python, pytest also has to find and load it. Add this to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
pythonpath = ["test"]
```

and this to the `conftest.py` next to it:

```python
pytest_plugins = ["tc"]
```

Start pytest in this folder or in one below it. The page about the helper library has [more on this](../skills/test-artifact-management/references/tc-marker-conventions.md#python-pytest), for example for a project with a `pytest.ini`.

### 1.3 First run

```bash
make report-run
```

Then open `test/results/report.html`. Without a case file, the report covers only the tests, and says so.

## 2. Writing cases

The cases are in `test/cases/all.md`, a Markdown file with one table for each module. You review a change to a case in the same pull request as the code.

| Column | What it holds |
| --- | --- |
| `ID` | `TC-<module>-<number>`, such as `TC-SY-001` |
| `Module` | The module |
| `Feature` | The specific feature that is tested |
| `Priority` | `P0` must pass before a release, `P1` should, `P2` can wait until after it |
| `Layer` | Test layer: `unit`, `contract`, `integration`, `e2e` or `manual` |
| `Type` | How it is tested, such as `api-automation` or `ui-automation` |
| `Preconditions` | What has to be true before the test starts |
| `Steps` | The steps, with numbers. Write `<br>` for a new line |
| `Expected result` | What a person can observe afterwards |
| `Status` | Empty for a new case. Only for what a person decides, such as `passed (Alex, 2026-12-20, 1.4.2)` or `retired (feature removed in 1.4)` |
| `Notes` | Anything else, such as a link to a bug |

**Never write the result of an automated test into the file.** The report takes it from the tests.

### 2.1 A new feature

1. Choose the sources: requirement document, Figma, code or API contract.
2. `test-artifact-management` reads the sources and writes the cases.
3. Write `test/cases/test-matrix.md` at the same time. It has one row for each module, and the columns `unit`, `contract`, `integration`, `e2e`, `manual` and `blocked`. The cells hold the case IDs. List every ID on its own, because the script does not understand a range such as `TC-PY-001..005`. In the `blocked` column, also write the reason and an owner.

If you are not sure which classic method suits a case, look at the page about [test design techniques](../skills/test-artifact-management/references/classical-test-design-techniques.md). For each method it says when to use it, when not to, and how to apply it here, with an example. It covers equivalence partitioning and boundary values (EP, BVA), decision tables, state transitions, pairwise testing, exploratory testing in sessions (SBTM), soap opera tests, CRUD, visual regression, error guessing, checklists and syntax testing.

### 2.2 A change to an existing feature

> ⚠️ Read `test/cases/all.md` first. Without knowing the cases that exist, you will write some of them twice.

What the requirement document says about a feature decides what happens to its case:

| The document says that the feature is | Is there a case? | What you do |
| --- | --- | --- |
| new | No | Add a row with the next free ID |
| changed | Yes | Change the steps or the expected result. If somebody tested the case by hand, empty its status, because the result is about the old behavior. Change the linked tests too |
| removed | Yes | Retire the case, and deal with the test code as described in §5.2 |
| the same as before | Yes | Nothing |

### 2.3 A regression case for a bug

1. Let `defect-diagnosis` find the root cause first.
2. `test-artifact-management` writes a P0 case with `[regression]` in `Feature`. The steps are copied from the reproduction in the bug report. The expected result is the correct behavior from the report. `Notes` links to the bug and the fix.
3. Write the test and link it with `tc("TC-XX")`.

### 2.4 Race conditions and bugs that do not always reproduce

| Column | What to write |
| --- | --- |
| `Feature` | `[regression][race]` and a short label |
| `Preconditions` | What triggers the bug: concurrency, a cold cache, network latency, the size of the database pool |
| `Steps` | The load: M rounds with K running in parallel, and the seed |
| `Expected result` | Something that must always hold (an invariant), not one exact output |
| `Notes` | A link to the root cause analysis, the rate of reruns you accept (the flake budget), and the seed that reproduces the bug |

### 2.5 For QA and product managers: working without code

You can use this setup even if you never write test code. You can edit the file in the web page of your Git platform, or ask an agent to do it. You do four things:

1. **Turn the requirement into cases.** Split each feature into cases as in §2.1, and fill in the columns. `Status` stays empty.
2. **Take case IDs that are free.** Get the next free ID of each module with `--next-id` (§5.5). IDs of retired cases must not be used again.
3. **Enter the result of a manual test.** Write `passed`, `failed`, `blocked` or `skipped` into `Status`, with your name, the date and the version in parentheses: `passed (Alex, 2026-12-20, 1.4.2)`. The date is required.
   **When the tests of a new version start, first empty these entries.** The script cannot know whether an old result still holds. It counts as before, and the report shows only how old it is.
4. **Help the developers link the tests.** Tell them which IDs to use in the test code. They find the details in §3.

If you are a product manager, read the top of the report: the verdict, and every reason for it.

**You are done when all of this is true.** You do not have to wait for the developers to confirm it.

- [ ] Every specific feature in the requirement has a case ID.
- [ ] Every case has a priority, steps and an expected result, and its status is empty.
- [ ] In `test/cases/test-matrix.md`, every module that the requirement touches has a case ID in at least one cell, and every blocked entry states a reason and an owner.
- [ ] The developers know which case IDs to use in the test code. Send them a list, or mention them in a comment on the pull request.
- [ ] After the next report, you have checked whether any of your cases are among the failures or the cases that nobody has tested.

## 3. Writing test code

Link tests to cases with the helper library for your stack. **Never put a case ID into the name of a test function.** The library writes the ID and the full name of the test to the mapping file `test/results/tc-map.jsonl` when the test is registered, so **a test that is skipped is still recorded**. In Go, it does so when the test runs.

After the run, the script looks for a test with this name in the results, and the case gets the result of that test. If there is no such test, or if several could be meant, the link does not count, and the report lists it with the reason.

### 3.1 Python (pytest)

```python
# tests/test_login.py
import sys
import pytest

@pytest.mark.tc("TC-SY-001")
def test_login_success():
    ...

@pytest.mark.tc("TC-SY-002")
@pytest.mark.skipif(sys.platform != "linux", reason="requires linux")
def test_env_only():
    ...                          # recorded in the mapping file even when it is skipped
```

### 3.2 Go

```go
// internal/auth/login_test.go
import "yourrepo/internal/testkit/tc"

func TestLoginSuccess(t *testing.T) {
    tc.Mark(t, "TC-SY-001")      // ⚠️ must be the first line
    if runtime.GOOS != "linux" {
        t.Skip("requires linux")  // skip only after Mark
    }
    // ...
}
```

- **Run the tests with `go test -count=1`.** Otherwise Go can reuse the result of an earlier run. The test then does not run, and its link is missing.
- **Keep the config at `test/.report-config.json`.** Go runs the tests of each package in the folder of that package. To find the mapping file, the library goes up from there until it finds this config. If it finds none, it records nothing, and `go test -v` shows why.
- A function of your own project can call `tc.Mark(t, ids...)` too. The case is linked to the test that `t` belongs to.

### 3.3 Vitest / Jest

```typescript
// test/auth.test.ts
import { test, describe } from 'vitest'
import { createTcSuite } from './tc'
const { tcTest, tcDescribe } = createTcSuite(test, describe)

tcDescribe('Auth', () => {
  tcTest('TC-SY-001', 'login', () => { /* ... */ })
  tcTest.skip('TC-SY-002', 'wip', () => { /* ... */ })
  tcTest.skipIf(!process.env.LIVE)('TC-SY-003', 'live only', () => { /* ... */ })
  tcTest.each([1, 2, 3])('TC-SY-004', 'row %s', (n) => { /* ... */ })
})
```

> ⚠️ **Use `createTcSuite(test, describe)`, not only `createTcTest(test)`, and write `tcDescribe` instead of `describe`.** Otherwise the library does not know the full name of the test, and the link finds no test.<br>
> ⚠️ **Jest needs `JEST_JUNIT_CLASSNAME="{filepath}"` in the test command.** Otherwise the results do not say in which file a test is, and no link finds its test.

### 3.4 Dart / Flutter

In a Flutter project, change two things in your copy of `tc.dart`: import `package:flutter_test/flutter_test.dart` instead of `package:test/test.dart`, and remove the `//` in front of `tcTestWidgets`. Then write `tcTestWidgets` instead of `testWidgets`.

```dart
// test/login_test.dart
import 'tc.dart';

void main() {
  tcGroup('Auth', () {           // not plain group
    tcTest(['TC-SY-001'], 'login success', () { /* ... */ });
  });
  tcTest(['TC-SY-002'], 'wip', () { /* ... */ }, skip: 'pending');
}
```

> ⚠️ **`flutter test --machine` prints JSON, not JUnit XML.** Install the converter with `dart pub global activate junitreport`, and use it in the Makefile:<br>
> `flutter test --machine | tojunit --output test/results/flutter.xml`

### 3.5 End-to-end, browser and device tests

As soon as these tests produce JUnit XML, they are part of the same report. You need three things:

- **JUnit XML**: a test framework that writes it, or output that you can convert, as with Flutter.
- **A link to the case.** How you write it depends on the tool:
  - A tool from §3.1 to §3.4, for example pytest with Appium: as described there.
  - Playwright: without the helper library, in an annotation of the test:
    `test('login', { annotation: { type: 'tc', description: 'TC-SY-001' } }, async ({ page }) => { /* ... */ })`
  - Other tools, such as Cypress, Espresso or mini-program automation: there is no helper library for them, but [two other ways to link the tests](../skills/test-artifact-management/references/tc-marker-conventions.md#other-tools).
- **A suite in `test_suites`.** For slow tests, or tests that need a device or a live service, set `"matrix_gate": false`. The blocking check of the matrix (§5.4) then does not run them and does not look at their results. In the matrix, put their cases into the column `manual` or `blocked`, with an owner. If they stand in a column such as `e2e`, the check fails. `make report-run` still counts their results if there are any, also old ones, until somebody deletes the file. If there are none, the run does not fail, but the verdict is at best "Check before release". If `make test` runs such a suite, put a `-` before its command in the Makefile: otherwise a crash makes `make test` fail, and `make report-run` with it. You can also keep them out of the fast tests with a marker, and run them only when somebody asks for them.

This manual explains only how to connect end-to-end tests. **How to write them, what to assert, which smoke tests each client needs, and what to do when such a test is blocked or unavailable** is explained in [writing tests and test cases](testing-handbook.md) and in `testing-strategy`.

## 4. Running the tests and reading the report

### 4.1 Running

```bash
make report-run
```

This deletes the results of the last run, runs `make test`, finds the cases of each test, and writes `test/results/report.html`. The exit code is not zero if a test failed or was blocked, or if a suite has no valid results. Cases that wait for a person do not change it. With `TC_SIDECAR_STRICT=1`, a link without a test also fails the run. Set it in CI, for the whole command.

The same command works in any CI: the exit code stops the pipeline, and you keep `test/results/report.html` as an artifact, also when the job fails. If the report should say what changed since the last run, keep `test/results/last-run.json` from one run to the next too, for each branch and unit, for example in the cache of the CI.

> ⚠️ **Do not make `test` a prerequisite, as in `report-run: test`.** If a test fails, make then stops before `gen_report.py` starts, and there is no report just when you need it. The template runs `$(MAKE) test` in the recipe instead, and tells the script if it failed.

### 4.2 Reading

Read the top first: the verdict says whether the version can be released, and lists every reason if not. The other parts are listed under [What the report contains](auto-test-scheme.md#what-the-report-contains).

> ⚠️ **Look at the report before you send it to somebody.** It shows the output of failed tests, and that can contain addresses, names or keys.

## 5. Maintenance

### 5.1 Changing a case

Edit its row, and say why in the commit message. The history of the file in Git shows who changed what and when.

### 5.2 Retiring a case

1. Write `retired (<reason>)` into `Status`. Do not delete the row, because its ID must not be used again. Remove the ID from the matrix.
2. Find the tests that are linked to the case:

   ```bash
   grep -rn '"TC-XX-001"' test/results/tc-map.jsonl
   grep -rnw 'TC-XX-001' --exclude-dir=node_modules --exclude-dir=results --exclude='*.md' .
   ```

   Use both commands. The first one searches the links of the last run, the second one the code. A test that computes its case ID shows up only in the links. A Playwright test shows up only in the code, because its case is in an annotation.

3. Find out whether product code still uses the code that these tests check. A text search alone is not enough. The commands for each stack are under "Deprecation cascade: is the business code still in use?":
   - [Python](../skills/python-service-dev/references/testing-and-quality-patterns.md)
   - [Go](../skills/go-microservice-dev/references/quality-and-testing-patterns.md)
   - [React and TypeScript](../skills/web-react-dev/references/web-quality-release.md)
   - [Flutter, Android and iOS](../skills/app-cross-platform-dev/references/mobile-quality-release.md)
   - [Mini-programs](../skills/miniapp-product-dev/references/qa-release.md)
4. Decide what happens to the test:
   - If it belongs only to retired cases and the code is gone, delete the test in the same commit.
   - Otherwise keep the test, and remove only the retired ID from it.

### 5.3 Bringing back a case that was retired by mistake

Delete `retired (…)` from `Status`, put the ID back into the matrix, and say why in the commit message.

### 5.4 Checking the test matrix

```bash
make report-validate-matrix MATRIX=test/cases/test-matrix.md
```

This reports four kinds of mismatch:

- The matrix lists a case that the case file does not have.
- The case file has a case that the matrix does not list.
- The matrix lists a case that is retired.
- The matrix puts a case into a layer, but the case did not pass in a suite of that layer. This includes cases that ran there and failed, were blocked or were skipped. Layers are checked only if at least one suite of the blocking check has a `layer`. Then every case in the column of an automated layer needs such a test. If a column has no suite at all, this command only mentions it, but the blocking check fails.

**This command only prints what it finds. It then exits with 0 and never blocks CI or a merge.** If it should block, use the blocking check. Do not search the printed text in a script of your own:

```bash
make report-validate-matrix-gate MATRIX=test/cases/test-matrix.md
```

This one runs the tests itself, and fails for each of these mismatches and if a test fails. It does not look for links without a test. `make report-run` does.

### 5.5 Getting the next free ID

```bash
python3 test/scripts/gen_report.py --next-id
```

This prints the next free ID of each module. It sees only your branch. If two branches took the same ID, the script stops after the merge and names both lines. Whoever merged later then gives their case a new ID, in the case file, in the matrix and in the tests.

## 6. FAQ

### 6.1 The run and the report

**`make report-run` succeeds, but a test failed. How can that be?**

Then the script did not count the failure. Check two things:

- Is the suite listed in `test_suites`, with the right `results_file`? The script does not read the results of any other suite.
- Was `--fail-on` changed, for example to `never` or `suite-only`? The default, `any`, also fails for a failed or blocked test.

If the Makefile has `report-run: test`, you see something else: the run fails, but there is no new report. §4.1 says what to write instead.

**All tests passed, but the report says "Not ready for release". Why?**

The reasons are under the verdict. The usual one is a P0 case that nobody has tested: no test is linked to it, and nobody has entered a result by hand.

**`make report-run` does not find `gen_report.py`**

The script was not copied into the project (§1.0). Copy it to `test/scripts/gen_report.py`, where the Makefile template looks for it.

**The script stops at the case file**

It names every line that it cannot read, such as a row with too few cells, an ID that appears twice, or a status that it does not know. Correct them, and run it again. It stops because a typing error could otherwise drop a case without a word.

**The report says that a suite has no readable results**

There are two usual causes:

- The tests stopped before they wrote their results, for example because of a build error. The output of `make test` shows where.
- The `test` target of the Makefile writes the file to a different path than `results_file` in the config. Check the output path of `pytest --junit-xml=...`, `go-junit-report > ...` or `tojunit --output ...`.

**The report lists links that do not work**

The script found no test for these links, or several that could be meant, or the case is unknown or retired. The report names the test and the reason of each. [More about links without a test](../skills/test-artifact-management/references/tc-marker-conventions.md#links-without-a-test)

**No test is linked to a case, and the report lists no broken links either**

Then the script found no links at all. Check:

- Python: does the `conftest.py` next to `pyproject.toml` have `pytest_plugins = ["tc"]`?
- Is the config at `test/.report-config.json`? The library looks for this file to find the folder of the unit. If yours is somewhere else, [set `TC_SIDECAR`](../skills/test-artifact-management/references/tc-marker-conventions.md#overriding-the-sidecar-path).
- Does a command set a `TC_SIDECAR` of its own? The script reads only one mapping file, so all stacks must write to the same one.

**A test still counts for a case that you removed from it**

New links are added to those that are already in the mapping file, so an old link stays until the file is deleted. In the Makefile, `clean-results` does that before every run. Check that you have this target, and that `test` and `report-run` depend on it (§1.0).

The blocking check of the matrix (§5.4) does not count old links, but it keeps them, because it does not run all suites. They are gone after the next `make test`.

**Why is there no comparison with the last run?**

`test/results/last-run.json` does not exist yet, cannot be read, or was written by another version of the script. As soon as a run has written the file, the next run is compared again. A run does not replace the file if a suite has no readable results, or has no test any more. Only suites with `"matrix_gate": false` do not matter here.

### 6.2 Structure of the project

**How does this work in a monorepo with several units?**

Each unit has its own config, cases and report. See [Several units in one repository](#several-units-in-one-repository).

**Can a test do without a case ID?**

Yes. This is normal for unit tests, boundary tests and tests of internal invariants, and you do not have to link them. The report lists them like all other tests. If such a test fails, the run still fails.

### 6.3 Status of a case

**Several tests belong to one case. Which result does the case get?**

The worst one, in this order: failed, blocked, skipped, passed. This also holds when the tests are in different suites, and for a result that somebody entered by hand.

**A test was skipped with `@skip`. Is its case blocked or skipped?**

That depends on the reason you gave. If the reason contains one of these words, the environment was to blame, and the case is blocked: `requires` or `needs` with a space after it, `no driver`, `no device`, `service unavailable`, `ci only`, `platform`, `linux`, `windows`, `darwin`, `fixture not ready`, `environment`, `credential`. With any other reason, somebody chose to leave the test out, and the case is skipped.

**When does a failure count as new?**

When the test did not fail or block in the last run, or was not part of it.

## Further reading

- [How the automated testing setup works](auto-test-scheme.md)
- [The `test-artifact-management` skill](../skills/test-artifact-management/SKILL.md): all the rules, the five kinds of sources and how to combine them, and the test matrix
- [The config, the case file and the report](../skills/test-artifact-management/references/report-config-schema.md): every key, every column, and what leads to which verdict
- [Linking tests to cases](../skills/test-artifact-management/references/tc-marker-conventions.md): the helper library in detail
