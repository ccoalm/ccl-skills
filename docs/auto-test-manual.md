# Automated testing manual

How to use the setup described in the [automated testing scheme](auto-test-scheme.md).

> Some names below are in Chinese because the script writes and matches them literally: the Bitable field names, the status values, the `[回归]` label and the messages of `gen_report.py`. Copy them exactly.

---

## 0 Quick reference

> 8 commands cover 90% of daily work. Read §1 for a first setup, §3 to write code, §4 to run tests.

| Task | Command | When |
| --- | --- | --- |
| Initialize | `make report-init [BITABLE_URL=...]` | First setup, once the project has the Makefile |
| Run tests and produce the report | `make report-run` | For every routine run |
| List existing cases | `make inventory` | Before writing new cases |
| Get the next free ID | `gen_report.py --next-id` | When several people add cases in parallel, to avoid ID clashes |
| Validate the test matrix | `make report-validate-matrix MATRIX=...` | After the matrix changes |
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

> **Copy every script and helper library into the project repository**, and depend on no global path. The copy in the repository is the version that counts, so a CI runner does not need ccl-skills.

**Standard layout** (the default, unless the project overrides it with `GEN_REPORT` / `TC_SIDECAR` / the pytest pythonpath):

```
project root/
├── Makefile                         # contains targets such as report-init / report-run
├── .gitlab-ci.yml                   # CI template
└── test/
    ├── scripts/gen_report.py        # ← copied from ccl-skills
    ├── tc.{py,ts,dart}              # ← copy the one for your stack (Go: internal/testkit/tc/tc.go)
    ├── .report-config.json          # config (commit it)
    ├── cases/all.md                 # md mirror of the cases
    ├── cases/test-matrix.md         # test matrix
    └── results/                     # JUnit + tc-map.jsonl + last-run.json (.gitignore)
```

**Three things to do**:

1. **Copy the script and helper library into the project** (once). The templates come from a checkout of the ccl-skills repository; `$CS` below is its root. (If you installed only the plugin and have no checkout, clone the ccl-skills repository first.)

   ```
   Source: $CS/skills/test-artifact-management/references/
       gen_report.py             → test/scripts/gen_report.py
       tc_helpers/tc.{py,ts,dart} → pick the one for your stack, copy to test/
       tc_helpers/tc.go          → internal/testkit/tc/tc.go (Go needs its own package)
       makefile-template.md      → generate the project Makefile from it, or append to it
       bitable-setup.md          → for reference
       ci_templates/gitlab-ci.yml → .gitlab-ci.yml (or include it)
   ```

   The template defaults to `GEN_REPORT ?= test/scripts/gen_report.py`, so it works as is.

2. **Copy the Makefile targets**. If the project already has a `Makefile`, append the `# Report` section following the table of existing states in `makefile-template.md`; if it has none, generate the full version.

3. **Install lark-cli and log in to Feishu** (first time, or on a new machine):

   ```bash
   npm install -g @larksuite/cli
   lark-cli config init    # first time only: connect the CLI to a Feishu app
   lark-cli auth login --domain base --scope "base:app:create base:table:read base:table:create base:field:read base:field:create base:field:update base:view:write_only base:record:create base:record:read base:record:update"
   lark-cli auth login --domain docs --scope "docx:document:create docx:document:update"
   ```

**Pulling template updates**: ccl-skills will keep fixing bugs and adding features. To pull them:

```bash
CS=/path/to/ccl-skills          # your local ccl-skills checkout
# See how the new version differs from the project's copy
diff -u test/scripts/gen_report.py "$CS"/skills/test-artifact-management/references/gen_report.py
diff -u test/tc.py "$CS"/skills/test-artifact-management/references/tc_helpers/tc.py
# If you want it: overwrite with cp -i, and say in the commit what you pulled
```

Every 1-2 iterations, the test owner runs the diff once and decides whether to pull the update. CI does not pull automatically, to avoid supply-chain risk.

### 1.1 Decide the path

| What you need | Path |
| --- | --- |
| Several people work together, and you need case management and a Feishu report | **Bitable mode** |
| Only a JUnit summary report (no TC management) | **Simple mode** |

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
```
and this in `conftest.py` next to it:
```python
pytest_plugins = ["tc"]
```

If the project already has pytest settings in another file, or already loads plugins, read [the details](../skills/test-artifact-management/references/tc-marker-conventions.md#python-pytest) first.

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

**Several stacks in one unit** (Python + Go + TS): configure one suite per stack, and give each stack a target of its own in the Makefile. All stacks add their links to the same mapping file. The Makefile page has an [example](../skills/test-artifact-management/references/makefile-template.md#several-stacks-in-one-unit).

**Several units in one repository** (a monorepo) work differently: each unit has its own config, Bitable and Feishu report. The root Makefile delegates with `$(MAKE) -C <unit> ...` and does not merge reports.

### 1.5 First run

```bash
make report-run
```

- **Bitable mode** creates the Feishu report document automatically and writes its URL back into the config.
- **Simple mode** prints the report to stdout, or writes it to a Feishu document if you set `report_doc_url`.

---

## 2. Every day: writing cases

### 2.1 A new feature (from zero)

1. Choose the sources (requirement / Figma / code / API contract)
2. test-artifact-management pulls the sources → writes the case table → stores it in the Bitable and `test/cases/all.md`
3. Write `test/cases/test-matrix.md` at the same time: module × test layer, with case IDs in each cell; a blocked cell states the reason and an owner

> Not sure which classic method fits a case (EP / BVA / decision table / state transition / pairwise / Exploratory+SBTM / Soap Opera / CRUD / Visual Regression / Error Guessing / Checklist / Syntax)? See `test-artifact-management/references/classical-test-design-techniques.md`: 11 classic and common methods, when to use each and when not to, how to apply it in this scheme, and examples.

### 2.2 An iteration (incremental)

> ⚠️ Run `make inventory` first to see the existing cases, or you will write duplicates.

What the document says about a feature decides what you do with its case:

| The document says | Existing case | Action |
| --- | --- | --- |
| Added | None | NEW: continue the ID sequence and add it to the Bitable |
| Adjusted | Exists | UPDATE: change the steps or expected result, and append to the activity log |
| Removed | Exists | DEPRECATE: set the status to `废弃` (retired) and trigger the cascade in the test code |
| Exists, unchanged | Exists | NO-OP: skip |

### 2.3 Bug regression

1. Get an RCA from `defect-diagnosis` first
2. test-artifact-management writes a P0 `[回归]` (regression) case (steps copied from the bug's reproduction, expected result = the correct behavior from the bug report, a link to the RCA in the activity log)
3. Write the test code and mark it `tc("TC-XX")`

### 2.4 Race conditions and bugs that do not reproduce reliably

| Field | Content |
| --- | --- |
| Feature point | `[回归][race]` + a label |
| Preconditions | The conditions that trigger it (concurrency / cold cache / network latency / db pool) |
| Steps | Stress parameters (M rounds × K concurrent + seed) |
| Expected result | An assertion on an invariant (not on a single output) |
| Activity log | RCA link + flake budget (the ratio of retries you tolerate) + the seed that reproduces it |

### 2.5 QA / PM workflow (no code)

You can use this setup even if you do not write test code. Do these 4 things:

1. **Take a requirement → write cases**: follow §2.1, break the feature into cases and fill in the 12 Bitable fields (case ID continues the sequence / module / feature point / priority P0/P1/P2 / test layer / test type / preconditions / steps / expected result; status defaults to `未测试`, not tested; set the owner, and start the activity log with `[姓名 日期] 用例初始化`, that is, `[name date] case created`)
2. **Reserve case IDs**: when you write cases in parallel with development, run `make inventory` first to see each module's highest ID, then continue from it, to avoid clashes
3. **Update the status after a run**: after a manual run, change the status in the Bitable UI (`通过` passed / `失败` failed / `阻塞` blocked / `跳过` skipped), and append `[name date] result` to the activity log
4. **Help development link the tests**: once QA has written the cases, tell the developers to mark `tc("TC-XX")` in the test code (they read §3)

A PM mainly reads three parts of the Feishu report: the release recommendation at the bottom (`发布建议`, ✅/⚠/❌), the P0 cases that did not pass (`P0 未通过明细`), and coverage and residual risk (`📋 覆盖与残余风险`).

**QA / PM: how you know you are done** (you do not have to wait for development to confirm):

- [ ] Every feature point of this requirement has a case ID in the Bitable
- [ ] All 12 fields of each case are filled in (listed in §1.2); the status is `未测试` and the activity log is started
- [ ] In `test/cases/test-matrix.md`, every module this requirement touches has a case ID in at least one cell; blocked cells state a reason and an owner
- [ ] Development knows which TC IDs to attach in the test code (send a list, or @ them in a PR comment)
- [ ] When the next report came out, you checked `P0 未通过明细` and `📋 覆盖与残余风险`, and none of your cases was missing

---

## 3. Every day: writing test code

> In every stack, attach case IDs through the helper library; **do not embed them in function names**.<br>
> The library writes the mapping file when a test is registered (marked / wrapped), so **a test that is skipped at run time is still recorded**.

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

> A helper function of your project can call `tc.Mark(t, ids...)` too. The case is linked to the test that `t` belongs to.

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

> ⚠️ **You must use the `createTcSuite(test, describe)` factory** (pass describe), not only `createTcTest(test)`, and write `tcDescribe` instead of `describe`. Otherwise the helper does not know the full name of the test, and the link finds no test.<br>
> ⚠️ **Jest** needs `JEST_JUNIT_CLASSNAME="{filepath}"` in the test command.

### 3.4 Dart / Flutter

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

> ⚠️ **`flutter test --machine` prints JSON, not JUnit XML**: install `dart pub global activate junitreport` and convert it through a pipe in the Makefile:<br>
> `flutter test --machine | tojunit --output test/results/flutter.xml`

### 3.5 e2e / browser / real-device tests

e2e tests go into the same report and gate the MR in the same way once they produce JUnit XML. The harness does not care about the layer. How a test names its case depends on the tool:

- **A tool from §3.1 to §3.4** (for example pytest with Appium): as above.
- **Playwright**: with an annotation, not with `tc.ts`: `test('login', { annotation: { type: 'tc', description: 'TC-SY-001' } }, async ({ page }) => { /* ... */ })`
- **Other tools** (Cypress, Espresso, mini-program automation and so on): there is no helper. [How to link their tests](../skills/test-artifact-management/references/tc-marker-conventions.md#other-tools)

You need two things. The test framework must produce JUnit XML, or output that a pipe can convert, as with Flutter. And `test_suites` must have a suite for it, which you can mark `blocking` or run apart from the fast tests with an opt-in marker.

For **how to write e2e tests, what to assert, the smoke tests for each client, and what to do about blocking and unavailable**, see the automated e2e part of [writing tests and test cases](testing-handbook.md) and `testing-strategy`. This manual only covers how e2e plugs into the harness.

---

## 4. Running and reading the report

### 4.1 Locally

```bash
make report-run
```

It deletes the results of the last run → runs `make test` → joins the mapping file → writes the Bitable status and the Feishu report → saves `last-run.json` → sets the exit code (1 if a test failed or the infrastructure is missing; with `TC_SIDECAR_STRICT=1`, also if a TC link has no test).

### 4.2 GitLab CI

Template: `test-artifact-management/references/ci_templates/gitlab-ci.yml`

**Two steps to connect it**:
1. Replace every `<unit>` placeholder with the name of the unit's directory (web / app / services/auth ...)
2. Add the CI/CD variables (masked + protected):
   - `LARK_BOT_APP_ID`
   - `LARK_BOT_APP_SECRET`
   - `GITLAB_API_TOKEN` (scope = api, used to post MR comments)

**The template already does this**:
- `resource_group` makes runs of the same (unit, branch) wait for each other
- The cache key is stable per (unit, branch) and falls back to the default branch
- `after_script` posts an MR comment whether the run is red or green
- `TC_SIDECAR_STRICT=1` is on by default

> ⚠️ **Do not make `test` a prerequisite, as in `report-run: test`**. A red `make test` would stop make early, so gen_report would not run and `--fail-on` would have no effect. The template writes `-$(MAKE) test` in the body.

### 4.3 What the report contains

1. Overview (`总览`) (including code coverage and a comparison with the last run)
2. Statistics by module (`按模块统计`)
3. Details of P0 cases that did not pass (`P0 未通过明细`)
4. Details of P1 / P2 failures (`失败 / 阻塞明细（P1/P2）`)
5. Statistics of tests not linked to a TC (`未链接 TC 的测试`) (tests without `tc(...)`)
6. TC links without a test (`未生效的 TC 关联`) (the case kept its old status)
7. Orphan TC IDs (`孤儿 TC ID`) (the test carries the ID, but the Bitable has no record or the case is retired)
8. Coverage and residual risk (`📋 覆盖与残余风险`)
9. Release recommendation (`发布建议`) (✅ / ⚠ / ❌)

### 4.4 Format of the MR comment

`make pr-summary` (`gen_report.py --pr-summary`) produces the comment body. It prints a short summary to stdout, with the overview and a comparison with the last run. CI only has to post that as the comment; you do not build the string yourself.

CI posts the comment for both red and green runs. The script writes the comment in Chinese (automated test results, passed / total, failed, coverage, then new failures or blocks in this run):
```
### 🧪 自动化测试结果

通过 45 / 总 48 · ❌ 失败 2 · 📊 覆盖率 82.3% (412/501)

🔴 本次新增失败 / 阻塞（2）：
- `TC-SY-005`
- `TC-AU-003`
```

When the infrastructure fails, the comment starts with a 🚨 banner.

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
2. Search for the tests linked to the case, in the links of the last run and in the code:
   grep -rn '"TC-XX-001"' test/results/tc-map.jsonl
   grep -rnw 'TC-XX-001' --exclude-dir=node_modules --exclude-dir=results --exclude='*.md' .
3. Use each stack's import graph command to see whether business code still uses it:
   - Python: grep "from <pkg>" to find callers
   - Go:     go list -f '{{.Imports}}' ./...  to find importers
   - TS:     npx madge --dependents src/path/Module.tsx
   - Dart:   dart analyze + grep imports
4. Business code already deleted → delete the test in the same commit; still in use → leave it
```

### 5.3 Undoing a mistaken retirement (`废弃` retired → `未测试` not tested)

> ⚠️ `废弃` is a permanent final state, and automation never changes it. If you set it by mistake, only `--unfreeze` can undo it:

```bash
python test/scripts/gen_report.py \
  --config test/.report-config.json \
  --unfreeze "TC-SY-001,TC-SY-003" \
  --unfreeze-reason "Marked by mistake: the feature is still online"
```

`--unfreeze-reason` is required.

### 5.4 Validating the test matrix

```bash
make report-validate-matrix MATRIX=test/cases/test-matrix.md
```

It reports 4 kinds of drift:

- The matrix lists a case that the Bitable does not have.
- The Bitable has a case that the matrix does not list.
- The matrix lists a case marked `废弃` (retired).
- The matrix puts a case in a layer, but the case did not pass in a suite of that layer. A case that ran there and failed, was blocked or was skipped counts too. This covers only layers that some suite sets as its `layer`; a layer without a suite is listed as unverified instead.

**This target only prints. It exits with 0 and does not block CI or a merge** (in the template it even prints `NOT A GATE`). If you want CI to block, use the blocking variant; do not grep stdout yourself:

```bash
make report-validate-matrix-gate MATRIX=test/cases/test-matrix.md
```

It runs the tests and a check that blocks. Not every part of the check blocks from the start: **a case that does not exist or a Bitable that is out of sync always blocks; layer coverage blocks only after you give the test suites layer metadata**. `report-validate-matrix-report` is an alias of the non-blocking version, the target without a suffix.

### 5.5 Finding orphan cases

```bash
make report-orphans
```

It finds IDs that the test code marks but that the Bitable has no record of or has retired.

### 5.6 Seeing the next free ID

```bash
python test/scripts/gen_report.py --config test/.report-config.json --next-id
```

It prints the next free TC-XX-NNN for each module, so that people adding cases in parallel do not clash.

---

## 6. FAQ

### 6.1 CI behavior

**Q: CI is green, but the tests clearly failed?**

A: Check whether the Makefile says `report-run: test`. That prerequisite is wrong; §4.2 says why and what to write instead.

**Q: I want to see on the PR what regressed, but why is no comment posted when CI is red?**

A: Look at the stderr of after_script in the GitLab runner log. If a tool is missing (python / curl / jq), the comment is skipped. If the MR token lacks the `api` scope, posting fails. The template has a `command -v` probe and `|| true`, so the job itself no longer fails, but a missing tool still means no comment.

### 6.2 The first run fails (most frequent first)

**Q: `lark-cli: command not found`?**

A: You skipped the third step in §1.0. Run `npm install -g @larksuite/cli`.

**Q: `lark-cli` reports `missing_scope` / `unauthorized`?**

A: Run both `auth login` commands in §1.0, the one for base and the one for docs. To verify: `lark-cli auth check --scope "base:record:read"`.

**Q: `make report-run` reports `gen_report.py: No such file`?**

A: The script was not copied into the project in §1.0. Copy `gen_report.py` to `test/scripts/gen_report.py`; the template looks there by default (`GEN_REPORT ?= test/scripts/gen_report.py`).

**Q: The Bitable `+record-upsert` reports `field not found`, or creating a record fails?**

A: `make report-init BITABLE_URL=...` only parses the URL and creates no fields. First add the 12 fields listed in §1.2, as `bitable-setup.md` describes, then run init.

**Q: `make report-run` reports `基础设施失败` (infrastructure failure): N test suites produced no JUnit XML?**

A: The tests stopped before they wrote their results, for example because of a build error. The output of `make test` shows where. Or the XML path that the Makefile's `test` target writes does not match `test_suites[].results_file`. Check the output path of `pytest --junit-xml=...` / `go-junit-report > ...` / `tojunit --output ...`.

**Q: The report has a section `未生效的 TC 关联`?**

A: These links found no test in the results, or several, so their cases kept their old status. The section names the test of each link and the usual causes. [More about them](../skills/test-artifact-management/references/tc-marker-conventions.md#links-without-a-test)

**Q: Every test is reported as not linked to a TC, and there is no section `未生效的 TC 关联`?**

A: The script found no links. Check:
- Python: does the `conftest.py` next to `pyproject.toml` have `pytest_plugins = ["tc"]`?
- Go, and tests that a command starts in a subfolder (`cd web && …`): is your helper the current one? Older copies wrote the links into the folder in which the tests ran. [How to update](../skills/test-artifact-management/references/ci_templates/README.md#updating-a-project-that-copied-these-files-earlier)
- Is the config of the unit at `test/.report-config.json`? The helper looks for that file to find the folder of the unit. If yours is elsewhere, [set `TC_SIDECAR`](../skills/test-artifact-management/references/tc-marker-conventions.md#overriding-the-sidecar-path)
- All stacks: does a command set a `TC_SIDECAR` of its own? The script reads only one mapping file, so all stacks must write to that one

### 6.3 Project structure

**Q: What about a monorepo with several units?**

A: One `.report-config.json`, one Bitable and one Feishu report per unit. See "Several units in one repository" in §1.4.

**Q: Can a test go without a case ID?**

A: Yes. It does not appear in the Bitable report, but it does appear in the section of tests not linked to a TC. Unit, boundary and internal-invariant tests work this way by default; you do not have to link them.

### 6.4 Status mapping

**Q: Several tests cover the same case. How is its status computed?**

A: The worst result wins: `失败 > 阻塞 > 跳过 > 通过` (failed > blocked > skipped > passed). If any one test fails, the whole case is marked failed. The same applies across suites.

**Q: Should a pytest `@skip` map to `阻塞` (blocked) or `跳过` (skipped)?**

A: That depends on keywords in the reason. A reason containing `requires / needs / no driver / no device / service unavailable / ci only / platform / linux / windows / darwin / fixture not ready / environment / credential` → `阻塞` (caused by the environment); anything else → `跳过` (excluded by a person).

**Q: The number of cases keeps growing. Will the activity log field overflow?**
A: By default the latest 100 entries are kept and older ones are dropped. To keep them all, set `TC_INFO_KEEP=0` (still limited by the maximum length of one Bitable field).

**Q: Why does the `last-run.json` report call every failure "new"?**

A: The schema was upgraded. When `load_last_run` sees a different schema_version, it treats the run as a cold start. The next run is back to normal.

---

## Related documents

- **Design**: see the [automated testing scheme](auto-test-scheme.md)
- **Template source (for reference; copy it into your project)**: `skills/test-artifact-management/` in the ccl-skills repository. It holds `SKILL.md` (the full rules) and, under `references/`, `tc-marker-conventions.md` (the helper library in detail), `bitable-setup.md` (Bitable setup), `makefile-template.md`, `ci_templates/` (CI templates), `gen_report.py` (the script source) and `tc_helpers/` (helper sources for the 4 stacks)
- For merging several sources, Source A-E, the test matrix and the residual risk section, read the matching sections of test-artifact-management's SKILL.md
