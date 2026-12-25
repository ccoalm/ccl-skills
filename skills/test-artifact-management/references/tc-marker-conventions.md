# TC Marker Conventions

A small helper for each stack links tests to the cases in `test/cases/all.md`. The helper appends one
JSON line for each link to `test/results/tc-map.jsonl`. `gen_report.py` then looks
for the test of each link in the JUnit XML, by its file (in Go, its package) and its name.

Playwright needs no helper: [the test names its case itself](#playwright).

The function name stays clean: the link is metadata, not coupling.

## Sidecar format

`test/results/tc-map.jsonl` — line-delimited JSON, append-only, one entry per link:

```jsonl
{"test": "tests/test_auth.py::test_login_success", "root": "/work/shop", "tc_ids": ["TC-SY-001"]}
{"test": "tests/test_auth.py::TestImport::test_bulk", "root": "/work/shop", "tc_ids": ["TC-SY-001", "TC-SY-002"]}
{"test": "example.test/shop/auth::TestLoginSuccess", "root": "/work/shop", "tc_ids": ["TC-SY-001"]}
```

`root` is the folder in which the path of the test file starts. In Go, it is the folder of the module.

**Delete this file before each test run.** The Makefile template and `gen_report.py --run-tests` do
that. Otherwise it keeps the links of earlier runs. A test that was renamed or deleted then leaves a
link without a test, and a test without a link can look as if it had one.

**All tests of a unit write to one file in the unit's folder.** The helper finds that folder
itself: it starts in the folder in which the tests run and goes up until it finds
`test/.report-config.json`. A command can therefore change the folder first, as in
`cd web && npx vitest run`. Go tests always depend on this search, because `go test` runs the
tests of each package in that package's folder.

If no folder on the way has that file, the Go helper records nothing and says why: under
`TC_SIDECAR_STRICT=1` the test fails, otherwise only `go test -v` shows the reason. The other
helpers then use the folder in which the tests run.

## How a link finds its test

The helper records the test as the test tool knows it. `gen_report.py` knows how each tool writes
that name into its result file:

| Tool | The helper records | `classname` in the JUnit XML | `name` in the JUnit XML |
|---|---|---|---|
| pytest | `tests/test_auth.py::TestLogin::test_ok` | `tests.test_auth.TestLogin` | `test_ok` |
| Go, `go-junit-report` | `example.test/shop/auth::TestLogin/empty` | `example.test/shop/auth` | `TestLogin/empty` |
| Vitest | `src/auth.test.ts::Auth > login` | `src/auth.test.ts` | `Auth > login` |
| Jest, `jest-junit` | `src/auth.test.ts::Auth login` | `src/auth.test.ts` | `Auth login` |
| Dart, `junitreport` | `test/auth_test.dart::Auth login` | `test.auth` | `Auth login` |
| Flutter, `junitreport` | the same | `.work.shop.test.auth` (the full path) | `Auth login` |

Jest needs `JEST_JUNIT_CLASSNAME="{filepath}"` in the test command. Without it, the result file does
not say in which file a test is, and no link finds its test.

A test can have several links, for example from the marker and from a call in its body. It then gets
the IDs of all of them. A test without a link belongs to no case; the report lists it, too.

**A link is used only if it is clear which test it means.** Otherwise a case could get a wrong
result. It is not clear if

- another test with the same file and name has no link, or has other IDs
- two folders of the unit have a linked test with the same path and name, and only one of the two tests
  has a result

The script cannot see one thing: the linked test has no result, and a test **without** a link in another
folder of the unit has the same path and name. With pytest, `tests/test_a.py::TestB_test` and
`tests/test_a/TestB_test.py` also look the same in the results. This other result then counts for the case.
Give such tests different names, or link both.

### Links without a test

`gen_report.py` lists every link that it did not use, in the report under "Links between tests and
cases that do not work". The verdict is then "Check before release" at best, and with
`TC_SIDECAR_STRICT=1`, the run fails. The report gives one of these reasons:

- `the results contain no such test`: no result has this file and name.
- `several tests have this name, and it is not clear which one is meant`: see above.
- `this line cannot be read`: this line of the sidecar, or the whole file, cannot be read, or an ID in the line is blank.

Usual causes:

- The run stopped early, or the test command selects only some of the tests. In Dart and Flutter, a
  test that `--name`, `--exclude-tags` or `testOn` leaves out still has a link.
- No suite in `test_suites` reads the result file.
- After the last `make test`, someone ran tests by hand, and then only created the report. With
  Vitest 2 to 4, an editor that lists the tests adds links in the same way.
- Jest runs without `JEST_JUNIT_CLASSNAME="{filepath}"`, or pytest runs with `--junit-prefix`.
- `tcTest` is inside a plain `describe` or `group`. Use `tcDescribe` or `tcGroup`.
- The helper and `gen_report.py` are not from the same version. Copy both again.
- Vitest runs with `--root` together with projects in folders of their own, or with a `name` in its
  config. Change the folder first (`cd web && npx vitest run`) instead of using `--root`.

### Strict mode (recommended in CI)

By default, a link that gets lost fails nothing, so CI is green although the report shows the case
as not tested. Set `TC_SIDECAR_STRICT=1` to change that:

- The helper raises an error if it cannot write the link (permissions, full disk, read-only mount), or
  cannot tell which test it belongs to.
- `gen_report.py` fails the run if [a link has no test](#links-without-a-test), except with
  `--fail-on=never`. If a suite with `matrix_gate: false` has no results, a link whose test has no
  result does not count, because it can belong to that suite.

```bash
# In CI environment / Makefile / GitLab job:
export TC_SIDECAR_STRICT=1
```

Recommended for CI. Leave it off locally: a full disk, or a run of only some tests, should not
fail there. Set it for the test command and for `gen_report.py`.

## Per-stack install

### Python (pytest)

1. Copy `tc.py` from `tc_helpers/` into the project (e.g. `<project>/test/tc.py`).
2. Make it importable. This needs pytest 7.0 or newer. In `pyproject.toml`:

   ```toml
   [tool.pytest.ini_options]
   pythonpath = ["test"]
   ```

   pytest reads its settings from only one place. If the project already has them elsewhere, add
   `pythonpath` there: in `[tool.pytest]`, or in a file such as `pytest.toml`, `pytest.ini`,
   `tox.ini` or `setup.cfg`. Even an empty `pytest.ini` counts. In `pytest.ini`:

   ```ini
   [pytest]
   pythonpath = test
   ```

   The path starts in the folder of the file that has the setting. If `pythonpath` is already set,
   add `test` to it.

   In every case, load it as a pytest plugin in the `conftest.py` next to that file:

   ```python
   pytest_plugins = ["tc"]
   ```

   - If `conftest.py` already sets `pytest_plugins`, add `"tc"` to it.
   - Do not put `-p tc` into `addopts`. Before version 8.4, pytest loads such a plugin before
     it reads `pythonpath`, and stops with `Error importing plugin "tc"`. If an older set-up has it
     there, delete it.
   - Start pytest in the folder of this `conftest.py` or below it. Below it, the helper needs the
     unit's `test/.report-config.json` to find the right folder. In a folder above, pytest stops with
     an error, or it writes the links into a file that the report of the unit does not read.
   - To see that it works, run a test that has a marker. `test/results/tc-map.jsonl` must then have
     a line for it. With `--noconftest`, with `--confcutdir` for a folder below, and for tests outside
     of the folder, pytest does not load this `conftest.py`. It then runs the test without a link, and
     only warns: `Unknown pytest.mark.tc`. With `--strict-markers` on the command line, it stops
     instead.
   - Do not declare the marker `tc` in the config. The helper does that. If the config does it too,
     pytest cannot warn you when the helper is missing.

3. Use the `@pytest.mark.tc(...)` marker:

   ```python
   import pytest

   @pytest.mark.tc("TC-SY-001")
   def test_login_success():
       # ... assertions

   @pytest.mark.tc("TC-SY-002")
   @pytest.mark.skipif(sys.platform != "linux", reason="requires linux")
   def test_env_only():
       # Elsewhere, the body never runs, but TC-SY-002 is still "blocked":
       # gen_report.py knows the word "requires" in the reason

   @pytest.mark.tc("TC-SY-003", "TC-SY-004")
   def test_bulk_import_partial_failure():
       # ... assertions
   ```

   The plugin reads markers at collection time and writes the sidecar BEFORE
   any test body runs — so `@skip`, `@skipif`, `xfail`, and fixture-failure
   cases all register correctly.

4. For TC IDs computed at runtime (rare — property-based tests, etc.):

   ```python
   from tc import tc
   def test_dynamic():
       tc(decide_tc_id())
       # ... assertions
   ```

   Only useful when the ID isn't knowable at collection time. Reaches the
   sidecar only when the body actually runs; skipped tests are NOT registered
   via this form.

Tests that `-k` or `-m` leaves out get no link.

### Go

1. Copy `tc.go` from `tc_helpers/` into a shared test-only package, e.g.
   `internal/testkit/tc/tc.go` (or `gopkg/testkit/tc/tc.go`).
2. **`tc.Mark` must be the first non-comment line in the test, BEFORE any
   `t.Skip` / `t.Skipf` / setup that may call `t.Fatal`** — otherwise the
   sidecar entry isn't written for skipped tests.

   ```go
   import "<your-module>/internal/testkit/tc"

   func TestLoginSuccess(t *testing.T) {
       tc.Mark(t, "TC-SY-001")        // first
       // ... assertions
   }

   func TestEnvOnly(t *testing.T) {
       tc.Mark(t, "TC-SY-002")        // ← BEFORE t.Skip
       if runtime.GOOS != "linux" {
           t.Skip("requires linux")
       }
       // ... body
   }

   func TestBulkImportPartialFailure(t *testing.T) {
       tc.Mark(t, "TC-SY-001", "TC-SY-002")
       // ... assertions
   }
   ```

`Mark` is safe under `t.Parallel()`. No `TestMain` needed; each call appends.

**Run the tests with `-count=1`.** Without it, Go can reuse the result of an earlier run,
and a test that does not run records nothing.

**A helper of your project can call `Mark` too.** The link always belongs to the test of the `t` that
you pass:

```go
func Smoke(t *testing.T, ids ...string) {
    t.Helper()
    tc.Mark(t, ids...)
}
```

If `Mark` cannot record the link, `go test -v` shows the reason. With `TC_SIDECAR_STRICT=1`, the test
fails.

### Vitest / Jest

1. Copy `tc.ts` from `tc_helpers/` into the project, e.g. `test/tc.ts`. It becomes project source: make sure the `tsconfig` that type-checks tests includes it, and do not exclude it to silence an error (`typescript-dev` owns the type-check gate).
2. **Wrapper form (preferred — required for `test.skip` / `skipIf` / `todo`):**

   ```typescript
   import { test, describe } from 'vitest'              // or '@jest/globals' for Jest
   import { createTcSuite } from './tc'
   const { tcTest, tcDescribe } = createTcSuite(test, describe)

   tcDescribe('Auth', () => {
     tcTest('TC-SY-001', 'login success', () => {
       expect(...).toBe(...)
     })

     tcTest(['TC-SY-001', 'TC-SY-002'], 'bulk import', () => { /* ... */ })

     // Skipped tests still register their TC IDs because tcTest writes the
     // sidecar at registration time, BEFORE the runner decides to skip.
     tcTest.skip('TC-SY-003', 'wip feature', () => { /* never runs */ })
     tcTest.skipIf(!process.env.LIVE)('TC-SY-004', 'live only', () => { /* ... */ })
     tcTest.todo('TC-SY-006', 'pending')

     tcDescribe('nested', () => {
       tcTest('TC-SY-008', 'deep test', () => { /* ... */ })
     })
   })

   // Top-level (no surrounding describe) also works
   tcTest('TC-SY-007', 'standalone', () => { /* ... */ })
   ```

   **Use `tcDescribe`, not plain `describe`.** Only then does the helper know the full name of a test,
   for example "Auth > nested > deep test".

   With Jest, `tcTest.todo` registers a skipped test, because `jest-junit` writes a `todo` test as
   passed.

   **`tcTest.each` takes an array of rows:** `tcTest.each(table)(ids, title, fn)`. For a template
   string it throws an error. The helper fills in the title itself and registers one test for each
   row, so the name is the same in every version of Vitest and Jest. It knows `%s` `%d` `%i` `%f` `%j`
   `%o` `%O` `%p` `%#` `%$` `%%`, and `$key`, `$key.key`, `$0` and `$#`. All rows have the same TC IDs. If a row
   needs its own ID, register that row with plain `tcTest`.

3. For TC IDs computed at runtime (rare — derived from test input):

   ```typescript
   import { test, expect } from 'vitest'
   import { tc } from './tc'

   test('login success', () => {
     tc(decideTcId())
     expect(...).toBe(...)
   })
   ```

   Only useful when the ID isn't knowable at registration time. Reaches the
   sidecar only when the body actually runs; skipped tests are NOT registered
   via this form.

   Never call `tc()` in the body of `test.concurrent`. Vitest does not say which of these tests is
   running, so the helper reports the link as lost. Jest before 29.6 names another test, and then the
   link counts for that one. Use `tcTest.concurrent` instead.

   Tests that call `tc()` need different full names. The helper knows a running test only by its
   name, so two tests with the same name get one link, and the report lists it as unclear.

### Playwright

Do not use `tc.ts` here. Name the case in an annotation of the test (Playwright 1.42 or later).
Playwright writes it into its JUnit file, so there is no link that could get lost:

```typescript
test('login', { annotation: { type: 'tc', description: 'TC-SY-001' } }, async ({ page }) => {
  // ... assertions
})
```

Add one annotation for each ID: `annotation: [{ … }, { … }]`. An annotation on `test.describe` counts
for all tests of the group. Skipped tests keep their case.

### Dart / Flutter

`test()` does not expose the current test name inside the body, so the helper
wraps `test()` and records by description at registration time — **this means
skipped tests register correctly by design** (no extra setup needed).

1. Copy `tc.dart` from `tc_helpers/` into the project, e.g. `test/tc.dart`.
2. In test files:

   ```dart
   import 'tc.dart';

   void main() {
     tcGroup('Auth', () {
       tcTest(['TC-SY-001'], 'login success', () {
         // ... assertions
       });
     });

     tcTest(['TC-SY-001', 'TC-SY-002'], 'bulk import partial failure', () {
       // ... assertions
     });

     // Skipped tests still register — the wrapper writes sidecar before
     // dart-test evaluates the skip parameter.
     tcTest(['TC-SY-003'], 'wip feature', () {
       // never runs
     }, skip: 'wip');
   }
   ```

**Use `tcGroup`, not plain `group`.** Only then does the helper know the full name of a test. It takes
the options of `group`: in Flutter only `skip` and `retry`, in Dart also `testOn`, `timeout`, `tags`
and `onPlatform`.

- The tests must be in files named `*_test.dart`.
- Give a reason for `skip`. `junitreport` writes a skipped test without a reason as passed, so for
  `skip: true` the helper fills in `no reason given`.
- The helper needs `sh` to write its lines. Without it, as on most Windows machines, the links are lost.

For Flutter, change `tc.dart`: import `package:flutter_test/flutter_test.dart` instead of
`package:test/test.dart`, and remove the `//` in front of `tcTestWidgets`.

### Other tools

For a tool without a helper, such as Cypress or Espresso, there are two ways:

- If the tool can write a property for each test into its JUnit file, write
  `<property name="tc" value="TC-SY-001"/>` into the `<properties>` of the `<testcase>`.
- Otherwise, append the lines to the sidecar yourself. `test` is `<classname>::<name>`, both exactly as
  in the JUnit file. Write one line for each test, also for skipped tests. Read
  [Overriding the sidecar path](#overriding-the-sidecar-path) to find the file.

## Multi-TC tests

Pass all relevant TC IDs in a single call:

```python
@pytest.mark.tc("TC-SY-001", "TC-SY-002", "TC-SY-003")
def test_bulk_import_partial_failure():
    ...
```

Each of these cases gets the result of the test, so if the test fails, all of them fail. If a case has
several tests, the worst result counts: `failed`, then `blocked`, then `skipped`, then `passed`.

## CI

- The Makefile target `clean-results` deletes `test/results/tc-map.jsonl`, the results and the
  report of the last run before each run. CI inherits this for free when
  using `make test` or `make report-run`.
- For non-Makefile CI runners, add `rm -f test/results/tc-map.jsonl` (or
  `rm -f "$TC_SIDECAR"` if overridden) before the test command, and delete the
  JUnit XML and coverage files that the test command writes too. `gen_report.py --run-tests` does all of that itself.
- The sidecar file is generated output; add `test/results/` to `.gitignore`.

## Overriding the sidecar path

Set `TC_SIDECAR` to use another file. A relative path starts in the unit's folder, also for
tests that run in a subfolder. Set the variable for every command that uses the file: `make`, a
test command that you run without `make`, and `gen_report.py`. In CI, set it for the whole job.

Use an absolute path in two cases, because the helper cannot find the unit's folder there:

- The config of the unit is not at `test/.report-config.json`.
- The unit runs tests that are outside its folder, as in `go test ../../pkg/...`.

In both cases:

- Replace the `TC_SIDECAR` line in the unit's Makefile with
  `TC_SIDECAR := $(or $(TC_SIDECAR),$(CURDIR)/test/results/tc-map.jsonl)`. This is still the default
  file, so `gen_report.py` finds it without a setting.
- If this Makefile also starts the tests of another unit, the other unit must not get this path.
  Otherwise both units write to one file. Take the variable away for that command:
  `env -u TC_SIDECAR $(MAKE) -C ../app test`.

Use one file for all stacks of a unit. `gen_report.py` reads only one, and the helpers only append
to it. Do not give each stack its own file and join them in `make test`: the blocking matrix check
runs the suites without `make test` and would not find the links.

## Discovery (grep-friendly)

Search for tests linked to a TC ID:

```bash
grep -rn '"TC-SY-001"' test/results/tc-map.jsonl    # the links of the last run
grep -rnw 'TC-SY-001' --exclude-dir=node_modules --exclude-dir=results --exclude='*.md' .    # the code
```

Use both. A test that computes its ID shows only in the sidecar. A Playwright test shows only in the
code, because its case is in an annotation. Search the code for the ID alone: a formatter can spread
a call over several lines.
