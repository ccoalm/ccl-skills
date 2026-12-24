# Automated testing scheme

> Cases live in a Feishu Bitable. Test code marks them with `tc("TC-XX")` through a helper library. CI produces the Feishu report automatically and exits non-zero when something fails.<br>
> One command: `make report-run`.

## Find your part by role

| Who you are | What to read |
| --- | --- |
| Product people and case writers | Input sources → the six components |
| Test code writers | Helper libraries for 4 stacks + §3 of the [manual](auto-test-manual.md) |
| CI maintainers | How CI differs from local runs + hard rules |
| Newcomers | Everything, start to end, about 5 minutes |

## When it applies

| Applies | Does not apply |
| --- | --- |
| Projects that need a case library, automated tests and reports (web / mini-program / app / operations console / backend service) | One-off scripts / research spikes / fewer than 10 tests in total / personal projects with nobody else working on them |

---

## The six components

> Case data sits in 6 places. Each has one job, so that nobody edits the wrong one.

| Component | Purpose | Who decides |
| --- | --- | --- |
| Feishu Bitable | Case library (status, activity log, owner) | **The only authority on case status** |
| `test/cases/all.md` | Local mirror of the Bitable (definition fields only) | No authority: a readable copy for review and comparison |
| `test/cases/test-matrix.md` | Module × test layer (unit / contract / integration / end-to-end / manual / blocked) | The plan |
| `test/results/tc-map.jsonl` | Mapping file from test code to case IDs | Used to join with JUnit |
| `test/results/last-run.json` | Snapshot of the last run | Compared with the last run |
| Feishu report document | The generated report | Presentation |

> The test case Base, the meaning of its fields, its content and writing records back all belong to `test-artifact-management`; the table operations themselves use `lark-base`. Reuse a Base that exists. Use `lark-wiki` / `lark-base` for a general Wiki or other business tables when needed; do not set up a whole project space along the way.

---

## Input sources (5 kinds)

> Cases can come from any combination of these sources. If you use several, settle conflicts by the rule below.

| Source | Used for | What to extract |
| --- | --- | --- |
| **A Requirement document** (Feishu) | Product intent, scope, priority | Feature list, acceptance, roles and permissions |
| **B Figma design** | Visible states, interaction paths | State families, design tokens, hints about recovery |
| **C Repository code** | What the system does now | API contracts, business rules, error paths |
| **D API contract** (OpenAPI / proto / GraphQL / IDL) | Service interfaces | Interface → feature point; required field → negative case; oneOf branches; streaming RPC |
| **E Bug report** (RCA from defect-diagnosis first) | Regression cases | Report fields → case fields (marked `[回归]`, regression, + P0) |

> ⚠️ **Settling conflicts between sources**<br>
> Code wins on "current behavior". Figma wins on "visible states". The document wins on "business intent". The contract wins on "published contract". A bug report beats every source (for the content of a regression case). **Record the conflict; do not resolve it silently.**

---

## Data flow

```
Sources (A/B/C/D/E)
   │
   ▼  test-artifact-management
Bitable + test/cases/all.md + test/cases/test-matrix.md
   │
   ▼  each stack's dev skill writes test code (marked tc("TC-XX") through the helper library)
JUnit XML + test/results/tc-map.jsonl
   │
   ▼  make report-run → gen_report.py
   ├─ syncs the Bitable status
   ├─ writes the Feishu report document
   ├─ saves last-run.json
   └─ exit code (non-zero on failure)
```

---

## How CI differs from local runs

> The command and the report are the same. CI adds three things: strict mode, one run at a time for the same (unit, branch), and automatic MR comments.

| Aspect | Local | GitLab CI |
| --- | --- | --- |
| Command | `make report-run` | `make report-run` (same) |
| lark-cli identity | user | bot (detected automatically in CI) |
| A link that cannot be written, or that finds no test | The run goes on; the report lists links without a test | `TC_SIDECAR_STRICT=1`, the run fails |
| MR comment | None | Posted by `after_script` (red and green) |
| last-run | Local file | GitLab cache with a stable key per (unit, branch), falling back to the default branch |
| Test failure | The developer decides | Blocks the MR from merging |
| Concurrent runs of the same (unit, branch) | One process | `resource_group` runs them one at a time |

---

## Helper libraries for 4 stacks

> One helper library per stack. The APIs look different but do the same thing: write the case ID to the mapping file **when the test is registered**.<br>
> The ID has to be recorded before the test can be skipped, so that a skipped test keeps its case too. In Python, TypeScript and Dart that means at registration. In Go it means `tc.Mark` on the first line, before `t.Skip`.

| Stack | API | When it registers | Records a skip |
| --- | --- | --- | --- |
| Python (pytest) | `@pytest.mark.tc("TC-XX")` | Collection | ✅ |
| Go | `tc.Mark(t, "TC-XX")` on the first line | Run time (before `t.Skip`) | ✅ (by the first-line convention) |
| Vitest / Jest | the `createTcSuite(test, describe)` factory, with `tcTest` / `tcDescribe` | Registration | ✅ (including `.skip` / `.skipIf` / `.todo` / `.each` / `.concurrent`) |
| Dart / Flutter | the `tcTest([...], desc, fn, skip: '...')` and `tcGroup` wrappers | Registration | ✅ |

Playwright needs no helper: an annotation in the test names the case. Details: `test-artifact-management/references/tc-marker-conventions.md`.

---

## Which skill does what

| Skill | Responsibility |
| --- | --- |
| `test-artifact-management` | Sources → cases → Bitable → test matrix → report (the main part of this scheme) |
| `testing-strategy` | Which layer a case belongs to / how to verify it / fixtures and test doubles |
| Each stack's dev skill | The test code itself (pytest / go test / vitest / flutter test) |

---

## Hard rules

> ⚠️ These are not suggestions. If you break one, the report or the CI verdict will be wrong.

**Design premises**
- A case ID is unique within one Bitable; it does not have to be unique across deployment units
- Each deployment unit is configured separately (web / mini-program / app / operations console / each backend service), with its own config, Bitable and Feishu report
- `废弃` (retired) is a permanent final state that automation does not change; undo a mistake with `--unfreeze` plus the required `--unfreeze-reason`

**Rules of use**
- Do not embed a case ID in a test function name; register it through the helper library and keep the function name clean
- CI must set `TC_SIDECAR_STRICT=1`. The run then fails if a link cannot be written or finds no test, so the Bitable cannot go stale silently
- Never make `test` a prerequisite of `report-run` (`report-run: test`), because a red test stops make early; write `-$(MAKE) test` in the body
- The activity log keeps the latest 100 entries by default (`TC_INFO_KEEP=0` makes it unlimited)

---

## What the report contains (in order)

1. **Overview** (`总览`): passed / failed / blocked / skipped / code coverage / comparison with the last run
2. **Statistics by module** (`按模块统计`)
3. **Details of P0 cases that did not pass** (`P0 未通过明细`)
4. **Details of P1 / P2 failures** (`失败 / 阻塞明细（P1/P2）`)
5. **Statistics of tests not linked to a TC** (`未链接 TC 的测试`): tests without `tc(...)`
6. **TC links without a test** (`未生效的 TC 关联`): the link found no test, or several, so the case kept its old status
7. **Orphan case IDs** (`孤儿 TC ID`): the test carries the ID, but the Bitable has no record or the case is retired
8. **Coverage and residual risk** (`📋 覆盖与残余风险`): weak modules / untested P0 / infrastructure failures / unlinked tests that failed
9. **Release recommendation** (`发布建议`): ✅ all passed / ⚠ only non-P0 failures / ❌ a P0 did not pass or was not tested

---

## Related documents

> This scheme covers **automated test cases and the report harness**. To find out which layer a test belongs to and how to do automated e2e, see [writing tests and test cases](testing-handbook.md) (an overview of the three kinds of automation) and `testing-strategy`.

- **Daily use**: see the [automated testing manual](auto-test-manual.md)
- **Template source (for reference; copy it into your project)**: `skills/test-artifact-management/` in the ccl-skills repository: `SKILL.md` (the full rules), `references/tc-marker-conventions.md` (connecting the helper library), `references/ci_templates/gitlab-ci.yml` (GitLab CI example)
- In a real project, **copy every script and helper library into the repository** (`test/scripts/` and `test/tc.{py,ts,dart}` recommended; for Go, `internal/testkit/tc/tc.go`); CI depends on no global path
