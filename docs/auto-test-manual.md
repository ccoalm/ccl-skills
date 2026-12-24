# Automated testing manual

How to use the setup described in the [automated testing scheme](auto-test-scheme.md).

> Some names below are in Chinese because the script writes and matches them literally: the Bitable field names, the status values, the `[回归]` label and the messages of `gen_report.py`. Copy them exactly.

---

## 0 Quick reference

> 8 commands cover 90% of daily work. Read §1 for a first setup, §3 to write code, §4 to run tests.

| Task | Command | When |
| --- | --- | --- |
| Initialize | `make report-init [BITABLE_URL=...]` | First setup, once the project has the Makefile |
| Run tests and produce the report | `make report-run` | Every day, every time |
| List existing cases | `make inventory` | Before writing new cases |
| Get the next free ID | `gen_report.py --next-id` | When several people add cases in parallel, to avoid ID clashes |
| Check the plan | `make report-validate-matrix MATRIX=...` | After the matrix changes |
| Check drift after editing cases | `make report-diff-md MD=...` | After editing directly in the Bitable |
| Find orphan cases | `make report-orphans` | Periodic check |
| Undo a mistaken retirement | `gen_report.py --unfreeze IDs --unfreeze-reason "..."` | After a case was marked `废弃` (retired) by mistake |

## Find your part by role

| Who you are | What to read |
| --- | --- |
| First setup of a project (developer) | All of §1 → §3 write test code → §4 run and report |
| Writing test cases (QA / PM) | §2.5 QA / PM workflow + §0 quick reference |
| Daily development | §0 quick reference + §3 + §4 |
| Maintenance | §5 maintenance + §6 FAQ |
| CI maintenance | §1.0 paths and dependencies + §4.2 GitLab + §6.1 CI |

---

## 1. Setting up a new project

> 6 steps: install dependencies → decide the path → initialize the config → install the helper library → configure the suites → run once. The first setup takes about 30 minutes.

### 1.0 Install dependencies (step 0, required)

> Principle: **copy every script and helper library into the project repository** and depend on no global path. The version in the repository is the truth, and a CI runner does not need ccl-skills.

**Standard layout** (the default, unless the project overrides it with `GEN_REPORT` / `TC_SIDECAR` / the pytest pythonpath):

```
project root/
├── Makefile                         # contains targets such as report-init / report-run
├── .gitlab-ci.yml                   # CI template
└── test/
    ├── scripts/gen_report.py        # ← copied from ccl-skills
    ├── tc.{py,go,ts,dart}           # ← copy the one for your stack
    ├── .report-config.json          # config (commit it)
    ├── cases/all.md                 # md mirror of the cases
    ├── cases/test-matrix.md         # test matrix
    └── results/                     # JUnit + tc-map.jsonl + last-run.json (.gitignore)
```

**Three things to do**:

1. **Copy the script and helper library into the project** (once). The templates come from a checkout of the ccl-skills repository; `$CS` below is its root. (If you installed only the plugin and have no checkout, clone it first as the [contributing guide](CONTRIBUTING.md) describes.)

   ```
   Source: $CS/skills/test-artifact-management/references/
       gen_report.py             → test/scripts/gen_report.py
       tc_helpers/tc.{py,go,ts,dart}  → pick one for your stack, copy to test/tc.{py,go,ts,dart}
       makefile-template.md      → generate the project Makefile from it, or append to it
       bitable-setup.md          → for reference
       ci_templates/gitlab-ci.yml → .gitlab-ci.yml (or include it)
   ```

   The template defaults to `GEN_REPORT ?= test/scripts/gen_report.py`, so it works as is.

2. **Copy the Makefile targets**. If the project already has a `Makefile`, append the `# Report` section following the 5-state matrix in `makefile-template.md`; if it has none, generate the full version.

3. **Install lark-cli and log in to Feishu** (first time, or on a new machine):

   ```bash
   npm install -g @larksuiteoapi/lark-cli
   lark-cli auth login --domain base --scope "base:app:create base:table:read base:table:create base:field:read base:field:create base:field:update base:view:write_only base:record:create base:record:read base:record:update"
   lark-cli auth login --domain docs --scope "docx:document:create docx:document:update"
   ```

**How to pull template updates**: ccl-skills keeps fixing bugs and adding features. To pull them:

```bash
CS=/path/to/ccl-skills          # your local ccl-skills checkout
# See how the new version differs from the project's copy
diff -u test/scripts/gen_report.py "$CS"/skills/test-artifact-management/references/gen_report.py
diff -u test/tc.py "$CS"/skills/test-artifact-management/references/tc_helpers/tc.py
# If you want it: overwrite with cp -i, and say in the commit what you pulled
```

Convention: every 1-2 iterations the test owner runs the diff once and decides whether to pull. CI does not pull automatically (to avoid supply-chain risk).

### 1.1 Decide the path

| Your situation | Path |
| --- | --- |
| Several people work together, cases are managed, and you want a Feishu report | **Bitable mode** |
| You only want a JUnit summary report (no TC management) | **Simple mode** |

### 1.2 Initialize the config

**Simple mode**:
```bash
make report-init                # without BITABLE_URL
```

**Bitable mode**: `test-artifact-management` uses `lark-base` to reuse or set up a test case Base, then you run init. Reuse a Base when you already have its URL or when `.feishu/project.yaml` holds a usable identifier. When there is none, create only the test case resources; do not create a project Wiki or other business tables along the way.

> ⚠️ `make report-init BITABLE_URL=...` only parses the URL and writes `base_token` / `table_id`. It **does not create the Bitable, the fields or the views**.<br>
> Before you use Bitable mode for the first time, set it up as `test-artifact-management/references/bitable-setup.md` describes: reuse or create the test case Base → add 12 fields (`用例ID` case ID, `模块` module, `功能点` feature point, `优先级` priority, `测试层级` test layer, `测试类型` test type, `前置条件` preconditions, `操作步骤` steps, `预期结果` expected result, `状态` status, `跟进人` owner, `信息流转` activity log) → rename the default view → add the grouped views. Then run:
> ```bash
> make report-init BITABLE_URL="https://xxx.feishu.cn/base/BASxxx?table=tblxxx"
> ```

### 1.3 Install the helper library

Copy the `tc_helpers/tc.{py,go,ts,dart}` for your stack into the project.

Python also needs this in `pyproject.toml`:
```toml
[tool.pytest.ini_options]
pythonpath = ["test"]
addopts = ["-p", "tc"]
```

### 1.4 Configure `test_suites`

`test/.report-config.json`:

```json
{
  "base_token": "BAS...",
  "table_id": "tbl...",
  "report_doc_url": "",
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

> ⚠️ **Implicit contract**: `test_suites[].command` must write its JUnit XML to the path in `results_file`. The XML path produced by the `test` target in the Makefile must match it too. Otherwise `make report-run` reports an infrastructure failure (`基础设施失败`).
> `test_suites[].layer` is used to validate the matrix, and `test_suites[].test_type` to group the report's statistics by how the tests run. Write both from the first version of the config, so you do not have to add them later.

**Several stacks in one repository (Python + Go + TS in one unit)**: one suite per stack, each with its own sidecar (`TC_SIDECAR` points to a different file), joined with cat before gen_report.py reads them. Example:

```json
{
  "test_suites": [
    {
      "name": "py-unit",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "TC_SIDECAR=test/results/tc-map.py.jsonl pytest tests/ --junit-xml=test/results/py.xml",
      "results_file": "test/results/py.xml"
    },
    {
      "name": "go-unit",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "TC_SIDECAR=test/results/tc-map.go.jsonl mkdir -p test/results && go test ./... -v 2>&1 | go-junit-report > test/results/go.xml",
      "results_file": "test/results/go.xml"
    },
    {
      "name": "ts-unit",
      "layer": "unit",
      "test_type": "ui-automation",
      "command": "TC_SIDECAR=test/results/tc-map.ts.jsonl npx vitest run --reporter=junit --outputFile=test/results/ts.xml",
      "results_file": "test/results/ts.xml"
    }
  ]
}
```

Add a step to the Makefile that merges the sidecars (gen_report.py reads only one file):

```makefile
test:
	mkdir -p test/results
	rm -f test/results/tc-map.*.jsonl test/results/tc-map.jsonl
	$(MAKE) test-py test-go test-ts
	cat test/results/tc-map.*.jsonl > test/results/tc-map.jsonl

test-py:  ; TC_SIDECAR=test/results/tc-map.py.jsonl pytest ...
test-go:  ; TC_SIDECAR=test/results/tc-map.go.jsonl go test ...
test-ts:  ; TC_SIDECAR=test/results/tc-map.ts.jsonl npx vitest run ...
```

**Several units in one repository** (a monorepo) goes another way: one config, one Bitable and one Feishu report per unit. The root Makefile delegates with `$(MAKE) -C <unit> ...` and does not merge reports.

### 1.5 First run

```bash
make report-run
```

- **Bitable mode**: creates the Feishu report document automatically and writes its URL back into the config
- **Simple mode**: prints the report to stdout (if `report_doc_url` is set, writes it to that Feishu document)

---

## 2. Every day: writing cases

### 2.1 A new feature (from zero)

1. Choose the sources (requirement / Figma / code / API contract)
2. test-artifact-management pulls the sources → writes the case table → stores it in the Bitable and `test/cases/all.md`
3. Write `test/cases/test-matrix.md` at the same time: module × test layer, with case IDs in each cell; a blocked cell states the reason and an owner

> Not sure which classic method fits a case (EP / BVA / decision table / state transition / pairwise / Exploratory+SBTM / Soap Opera / CRUD / Visual Regression / Error Guessing / Checklist / Syntax)? See `test-artifact-management/references/classical-test-design-techniques.md`: 11 classic and common methods, when to use each and when not to, how to apply it in this scheme, and examples.

### 2.2 An iteration (incremental)

> ⚠️ Run `make inventory` first to see the existing cases, or you will write duplicates.

Sort by what the document says:

| The document says | Existing case | Action |
| --- | --- | --- |
| Added | None | NEW: continue the ID sequence and add it to the Bitable |
| Adjusted | Exists | UPDATE: change the steps or expected result, and append to the activity log |
| Taken offline | Exists | DEPRECATE: set the status to `废弃` (retired) and trigger the cascade in the test code |
| Exists, unchanged | Exists | NO-OP: skip |

### 2.3 Bug regression

1. Get an RCA from `defect-diagnosis` first
2. test-artifact-management writes a P0 `[回归]` (regression) case (steps copied from the bug's reproduction, expected result = expected, a link to the RCA in the activity log)
3. Write the test code and mark it `tc("TC-XX")`

### 2.4 Race conditions and bugs that do not reproduce reliably

| Field | Content |
| --- | --- |
| Feature point | `[回归][race]` + a label |
| Preconditions | Trigger envelope (concurrency / cold cache / network latency / db pool) |
| Steps | Stress parameters (M rounds × K concurrent + seed) |
| Expected result | An invariant assertion (not a single output) |
| Activity log | RCA link + flake budget (tolerated retry ratio) + seed that reproduces it |

### 2.5 QA / PM workflow (no code)

You can use this setup without writing test code. Do these 4 things:

1. **Take a requirement → write cases**: follow §2.1, break the feature into cases and fill in the 12 Bitable fields (case ID continues the sequence / module / feature point / priority P0/P1/P2 / test layer / test type / preconditions / steps / expected result; status defaults to `未测试`, not tested; set the owner, and start the activity log with `[姓名 日期] 用例初始化`, that is, `[name date] case created`)
2. **Reserve case IDs**: when you write cases in parallel with development, run `make inventory` first to see each module's highest ID, then continue from it, to avoid clashes
3. **Update the status after a run**: after a manual or automated run, change the status in the Bitable UI (`通过` passed / `失败` failed / `阻塞` blocked / `跳过` skipped), and append `[name date] result` to the activity log
4. **Help development link the tests**: when QA has written the cases, tell development to mark `tc("TC-XX")` in the test code (developers read §3)

What a PM mainly reads: the release recommendation (bottom of the Feishu report, ✅/⚠/❌), the details of P0 cases that did not pass, and "📋 coverage and residual risk".

**The QA / PM "I am done" list** (no need to wait for development to confirm):

- [ ] Every feature point of this requirement has a case ID in the Bitable
- [ ] All 12 fields of each case are filled in (case ID / module / feature point / priority / test layer / test type / preconditions / steps / expected result / status = `未测试` / owner / activity log started)
- [ ] In `test/cases/test-matrix.md`, every module this requirement touches has a case ID in at least one cell; blocked cells state a reason and an owner
- [ ] Development knows which TC IDs to attach in the test code (send a list, or @ them in a PR comment)
- [ ] When the next report comes out, you check the P0 details and "📋 coverage and residual risk" and none of your cases is missing

---

## 3. Every day: writing test code

> Principle: every stack attaches case IDs through the helper library; **do not embed them in function names**.<br>
> The mapping file is written at registration (marking / wrapping), so **a skipped test is not lost when the code runs**.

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
    ...                          # a skip is recorded in the mapping file too
```

### 3.2 Go

```go
// internal/auth/login_test.go
import "yourrepo/internal/testkit/tc"

func TestLoginSuccess(t *testing.T) {
    tc.Mark(t, "TC-SY-001")      // ⚠️ must be the first line
    if runtime.GOOS != "linux" {
        t.Skip("requires linux")  // Skip only after Mark
    }
    // ...
}
```

> ⚠️ **A wrapper uses `MarkAt`**: does the project wrap `Mark` in another layer? Then it must call `tc.MarkAt(t, 1, ids...)`. Otherwise the package name resolves to the wrapper's package and never links to JUnit.<br>
> ```go
> // internal/testkit/tcsmoke/smoke.go
> func Smoke(t *testing.T, ids ...string) {
>     t.Helper()
>     tc.MarkAt(t, 1, ids...)    // 1 = the wrapper itself takes 1 layer
> }
> ```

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

> ⚠️ **You must use the `createTcSuite(test, describe)` factory** (pass describe), not only `createTcTest(test)`; otherwise the path of nested describes is lost.

### 3.4 Dart / Flutter

```dart
// test/login_test.dart
import 'tc.dart';

void main() {
  tcTest(['TC-SY-001'], 'login success', () { /* ... */ });
  tcTest(['TC-SY-002'], 'wip', () { /* ... */ }, skip: 'pending');
}
```

> ⚠️ **`flutter test --machine` prints JSON, not JUnit XML**: install `dart pub global activate junitreport` and convert it through a pipe in the Makefile:<br>
> `flutter test --machine | tojunit --output test/results/flutter.xml`

### 3.5 e2e / browser / real-device tests

e2e tests (Playwright / Cypress / Appium / Espresso / mini-program automation and so on) **attach `tc()` at registration just as above**. Once they produce JUnit XML, they go into the same report and hold up the MR in the same way. The harness does not care about the layer, so e2e needs no separate setup.

All it takes: the test framework can produce JUnit XML (or a pipe can convert it, as for Flutter), and `test_suites` has a suite for it (mark it `blocking`, or run it apart from the fast tests with an opt-in marker).

**How to write e2e, what to assert, smoke tests per client, and what to do about blocking and unavailable** → see the automated e2e part of [writing tests and test cases](testing-handbook.md) and `testing-strategy`. This manual only covers how e2e plugs into the harness.

---

## 4. Running and reading the report

### 4.1 Locally

```bash
make report-run
```

What it does: runs `test_suites` → joins the mapping file → writes the Bitable status and the Feishu report → saves `last-run.json` → sets the exit code (a failure or missing infrastructure → 1)

### 4.2 GitLab CI

Template: `test-artifact-management/references/ci_templates/gitlab-ci.yml`

**Two steps to connect it**:
1. Replace every `<unit>` placeholder with the name of the unit's directory (web / app / services/auth ...)
2. Add the CI/CD variables (masked + protected):
   - `LARK_BOT_APP_ID`
   - `LARK_BOT_APP_SECRET`
   - `GITLAB_API_TOKEN` (scope = api, used to post MR comments)

**Already in the template**:
- `resource_group` serializes runs of the same (unit, branch)
- The cache has a stable key per (unit, branch), with the default branch as fallback
- `after_script` posts an MR comment whether the run is red or green
- `TC_SIDECAR_STRICT=1` is on by default

> ⚠️ **Do not write `report-run` with a prerequisite, as in `report-run: test`**! A red `make test` stops make early, gen_report does not run, and `--fail-on` has no effect. The template writes `-$(MAKE) test` in the body.

### 4.3 What the report contains

1. Overview (including code coverage and a comparison with the last run)
2. Statistics by module
3. Details of P0 cases that did not pass
4. Details of P1 / P2 failures
5. Statistics of tests not linked to a TC (tests without `tc(...)`)
6. Orphan TC IDs (the test carries the ID, but the Bitable has no record or the case is retired)
7. 📋 Coverage and residual risk
8. Release recommendation (✅ / ⚠ / ❌)

### 4.4 Format of the MR comment

`make pr-summary` (`gen_report.py --pr-summary`) produces the comment body: it prints a short summary to stdout with the overview and a comparison with the last run. In CI, post that as the comment; you do not need to build the string yourself.

It posts for both red and green runs. The script writes the comment in Chinese (automated test results, passed / total, failed, coverage, then new failures or blocks in this run):
```
### 🧪 自动化测试结果

通过 45 / 总 48 · ❌ 失败 2 · 📊 覆盖率 82.3% (412/501)

🔴 本次新增失败 / 阻塞（2）：
- `TC-SY-005`
- `TC-AU-003`
```

When the infrastructure fails, a 🚨 banner is added at the top.

---

## 5. Maintenance

### 5.1 Changing the steps of a case

```bash
# Change it directly in the Bitable UI → check whether the local md has drifted
make report-diff-md MD=test/cases/all.md
```

### 5.2 Retiring a case

```
1. Set the Bitable status to `废弃` (retired) and leave the reason in the activity log
2. grep the tests linked to the case:
   grep -rn 'tc(.*"TC-XX-001"\|tc\.Mark.*"TC-XX-001"\|tcTest.*"TC-XX-001"' .
3. Use each stack's import graph command to see whether business code still uses it:
   - Python: grep "from <pkg>" to find callers
   - Go:     go list -f '{{.Imports}}' ./...  to find importers
   - TS:     npx madge --dependents src/path/Module.tsx
   - Dart:   dart analyze + grep imports
4. Business code already deleted → delete the test in the same commit; still in use → leave it
```

### 5.3 Undoing a mistaken retirement (`废弃` retired → `未测试` not tested)

> ⚠️ `废弃` is a permanent final state, and automation never changes it. A mistake can be undone only with `--unfreeze`:

```bash
python test/scripts/gen_report.py \
  --config test/.report-config.json \
  --unfreeze "TC-SY-001,TC-SY-003" \
  --unfreeze-reason "Marked by mistake: the feature is still online"
```

`--unfreeze-reason` is required.

### 5.4 Checking the plan

```bash
make report-validate-matrix MATRIX=test/cases/test-matrix.md
```

It reports 3 kinds of drift: the matrix lists a case the Bitable does not have / the Bitable has a case the matrix does not list / the matrix lists a case marked `废弃` (retired).

**This target only prints, exits with 0, and does not block CI or a merge** (in the template it prints `NOT A GATE` itself). To make CI really block, use the blocking variant; do not grep stdout yourself:

```bash
make report-validate-matrix-gate MATRIX=test/cases/test-matrix.md
```

It runs the tests and a blocking check. Note that its gate has levels: **the existence of cases and the Bitable sync always block; layer coverage blocks only after the test suites carry layer metadata**. `report-validate-matrix-report` is an alias of the non-blocking version and equals the target without a suffix.

### 5.5 Finding orphan cases

```bash
make report-orphans
```

Finds IDs that the test code marks but the Bitable has no record of, or has retired.

### 5.6 Seeing the next free ID

```bash
python test/scripts/gen_report.py --config test/.report-config.json --next-id
```

Prints the next free TC-XX-NNN for each module, so that people adding cases in parallel do not clash.

---

## 6. FAQ

### 6.1 CI behavior

**Q: CI is green, but the tests clearly failed?**

A: Does the Makefile use `report-run: test` (the wrong prerequisite)? `-$(MAKE) test` must be in the body. Otherwise a red test stops make early, gen_report does not run, and `--fail-on` has no effect.

**Q: I want to see the regression difference on the PR, but no comment is posted when CI is red?**

A: Look at the stderr of after_script in the GitLab runner log. A missing tool (python / curl / jq) makes it skip, and an MR token without the `api` scope makes it fail. The template has a `command -v` probe and `|| true`, so it no longer fails, but a missing tool makes it skip.

### 6.2 The first run fails (most frequent first)

**Q: `lark-cli: command not found`?**

A: The third thing in §1.0 was not done. `npm install -g @larksuiteoapi/lark-cli`.

**Q: `lark-cli` reports `missing_scope` / `unauthorized`?**

A: The `auth login` steps in §1.0 were not all run. You need both, base and docs. To verify: `lark-cli auth check --scope "base:record:read"`.

**Q: `make report-run` reports `gen_report.py: No such file`?**

A: The script was not copied into the project in §1.0. Copy `gen_report.py` to `test/scripts/gen_report.py`; the template looks there by default (`GEN_REPORT ?= test/scripts/gen_report.py`).

**Q: The Bitable `+record-upsert` reports `field not found`, or creating a record fails?**

A: `make report-init BITABLE_URL=...` only parses the URL and creates no fields. First add the 12 fields as `bitable-setup.md` describes (`用例ID` / `模块` / `功能点` / `优先级` / `测试层级` / `测试类型` / `前置条件` / `操作步骤` / `预期结果` / `状态` / `跟进人` / `信息流转`), then run init.

**Q: `make report-run` reports `基础设施失败` (infrastructure failure): N test suites produced no JUnit XML?**

A: The XML path that `test_suites[].command` writes does not match `test_suites[].results_file`. Check the output path of `pytest --junit-xml=...` / `go-junit-report > ...` / `tojunit --output ...`.

**Q: Every test is reported as not linked to a TC?**

A: The mapping file did not join with JUnit. Check:
- Python: does `pyproject.toml` have `addopts = ["-p", "tc"]`?
- Go: with a wrapper, use `tc.MarkAt(t, n, ids...)`, where n = how many function layers you put between the test and `MarkAt` (one wrapper function → n=1; one more → n=2)
- Vitest: you must use `createTcSuite(test, describe)` (pass describe), not only `createTcTest(test)`
- All stacks: does the `test` target in the Makefile have `rm -f $(TC_SIDECAR)`? Stale entries from the last run stop this run from joining

### 6.3 Project structure

**Q: What about a monorepo with several units?**

A: One `.report-config.json`, one Bitable and one Feishu report per unit. The root Makefile delegates with `$(MAKE) -C <unit> ...`; do not merge the reports.

**Q: Can a test go without a case ID?**

A: Yes. It does not appear in the Bitable report, but it does appear in the section of tests not linked to a TC. Unit, boundary and internal-invariant tests are like this by default; linking is not required.

### 6.4 Status mapping

**Q: Several tests cover the same case. How is its status computed?**

A: Pessimistically: `失败 > 阻塞 > 跳过 > 通过` (failed > blocked > skipped > passed). If any one test fails, the whole case is marked failed. The same applies across suites.

**Q: Should a pytest `@skip` map to `阻塞` (blocked) or `跳过` (skipped)?**

A: The keywords in the reason decide. A reason containing `requires / needs / no driver / no device / service unavailable / platform / linux / windows / darwin / fixture not ready / environment / credential` → `阻塞` (caused by the environment); anything else → `跳过` (excluded by a person).

**Q: The number of cases keeps growing. Will the activity log field overflow?**
A: By default the latest 100 entries are kept and older ones are dropped. To keep them all, set `TC_INFO_KEEP=0` (still limited by the maximum length of one Bitable field).

**Q: Every failure in the `last-run.json` report is "new"?**

A: The schema was upgraded; it returns to normal after one cold start. When `load_last_run` sees a different schema_version, it treats the run as a cold start.

---

## Related documents

- **Design**: see the [automated testing scheme](auto-test-scheme.md)
- **Template source (for reference; copy it into your project)**: `skills/test-artifact-management/` in the ccl-skills repository. It holds `SKILL.md` (the full rules) and, under `references/`, `tc-marker-conventions.md` (the helper library in detail), `bitable-setup.md` (Bitable setup), `makefile-template.md`, `ci_templates/` (CI templates), `gen_report.py` (the script source) and `tc_helpers/` (helper sources for the 4 stacks)
- Merging several sources, Source A-E, the test matrix, the residual risk section: the matching sections of test-artifact-management's SKILL.md
