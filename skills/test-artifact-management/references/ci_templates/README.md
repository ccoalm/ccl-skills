# CI Integration Templates

Templates for running tests, syncing Bitable, publishing the Feishu report,
and posting a PR/MR comment with the regression delta.

| File | Use when |
|---|---|
| `github-actions.yml` | GitHub repo |
| `gitlab-ci.yml` | GitLab repo |
| `jenkins.Jenkinsfile` | Jenkins pipeline |

## What each does

1. **Stack setup** — keep or add the runtime setup required by the unit
2. **lark-cli auth** — initializes the Feishu bot identity from CI secrets
3. **Restore and save `last-run.json`** — keeps one snapshot per branch and unit,
   also after a failed run, so that each run can be compared with the one before it
4. **`make report-run`** — runs tests, writes JUnit + sidecar, syncs Bitable,
   publishes / updates the Feishu report doc (exits non-zero on failure)
5. **PR/MR comment — runs even when tests fail** — pipes `--pr-summary --fail-on=never`
   to the platform comment API; shows overview line +
   🔴 new failures + 🟢 fixed since the last run. Uses `if: always()` (GitHub) / `after_script`
   (GitLab) / `post { always {} }` (Jenkins) so red CI still gets the summary
   posted when developers need it most.
6. **Artifact upload** — `test/results/` for debugging (7-day retention)
7. **`TC_SIDECAR_STRICT=1`** is exported in every template — a link that
   cannot be written or has no test fails the run (instead of silently leaving
   Bitable stale).

## Adapting to your project

1. Pick the template matching your CI
2. Replace every `<unit>` placeholder with your deployable-unit directory
   (e.g. `web`, `app`, `services/auth`)
3. Add CI secrets:
   - `LARK_BOT_APP_ID`
   - `LARK_BOT_APP_SECRET`
4. If the jobs run without containers, as on a GitLab shell runner, projects with different Feishu apps must not share a CI machine, unless each has its own user account there. `lark-cli` keeps one login per account, so a job could go on with the bot of another project
5. Keep or add the stack setup that matches your unit; remove unrelated setup
6. Adjust `path:` filters so the workflow only runs when this unit's files change
7. Never install `@larksuiteoapi/lark-cli`. Earlier versions of these templates did, but npm has no such package, so the job fails and anyone could register the name. `lark-cli` comes from `@larksuite/cli`

These are CI-provider scaffolds, not per-stack test adapters. They do not create
the project's test command, JUnit reporter, or TC sidecar wiring. Before use,
make `make report-run` produce the configured JUnit XML and `tc-map.jsonl` for
the target stack. The bundled TC helpers cover Python, Go, TypeScript, and
Dart/Flutter; other stacks need an equivalent sidecar integration. Vite/vitest
also needs its repository's actual test command and JUnit flags rather than the
Node placeholder in a template.

## Multi-unit monorepo

Each unit gets **one workflow file** (`test-web.yml`, `test-app.yml`,
`test-svc-auth.yml`, ...). Do **not** unify into one mega-workflow — the whole
point of deployable-unit scope is independent failure / report / cadence.

GitHub example structure:

```
.github/workflows/
├── test-web.yml          # path: web/**
├── test-app.yml          # path: app/**
└── test-svc-auth.yml     # path: services/auth/**
```

A PR that only touches `web/` triggers only `test-web.yml`; its PR comment is
the web unit's report. Other units stay quiet.

## `--pr-summary` output format

The `--pr-summary` flag emits short Markdown suitable for a PR/MR comment. The text is in Chinese; this example says 45 of 48 passed, 2 failed, 1 blocked, 82.3% coverage, and lists the 2 cases that newly failed or were newly blocked:

```
### 🧪 自动化测试结果

通过 **45** / 总 **48** · ❌ 失败 **2** · ⚠ 阻塞 **1** · 📊 覆盖率 82.3% (412/501)

**🔴 本次新增失败 / 阻塞（2）**：

- `TC-SY-005`
- `TC-AU-003`
```

What follows the overview line depends on the comparison with the last run:

| Situation | The comment adds |
|---|---|
| Tests newly failed, were newly blocked, or were fixed | The lists `🔴 本次新增失败 / 阻塞` (new) and `🟢 本次修复` (fixed) |
| None of these, and everything could be compared | `✅ 相比上次运行，无新增失败或修复。` (nothing new, nothing fixed) |
| Something could not be compared | `⚠ 与上次运行的对比不完整，没有参与对比的有：…` (the comparison is incomplete), followed by the number of suites that count toward the gate and have no valid XML, of tests that had a result last time and have none now, and, in Bitable mode, of failing or blocked tests without a TC |
| A suite with `matrix_gate: false` has no valid XML | In addition, `另有 N 个不计入门禁的套件未产出 XML，未参与对比。` (N such suites were not compared). This is no warning, because such a suite may be left out on purpose |
| There are no earlier results | Only the totals |

Always under ~30 lines (long ID lists truncated to 20/10 with "另外 N 个", meaning "N more").
Safe to paste verbatim into a PR comment.

## Last-run snapshot persistence

The `test/results/last-run.json` snapshot drives the vs-last-run diff. A fresh
runner does not have it, so the templates store it after every run and restore it
before the next one. They store it after a failed run too: without those results,
the next run could not tell which tests were fixed.

- **GitHub Actions**: `actions/cache/restore` before the tests and
  `actions/cache/save` with `if: always()` after the comment. The combined
  `actions/cache` saves only when the job succeeds. A saved entry never changes, so
  the key ends in the run ID and the attempt; `restore-keys` finds the latest entry
  of the branch, then of main
- **GitLab CI**: one cache per branch and unit with `when: always`, and the cache of
  the default branch as fallback
- **Jenkins**: `copyArtifacts` from the last build of the same job that has artifacts
  (`lastWithArtifacts()`, Copy Artifact plugin 1.42 or later)

Each run is compared with the last *other* run that wrote a snapshot. The report and
the comment are two commands of the same run, so the snapshot records which run
wrote it and what that run was compared with. A retried job on GitHub or GitLab
keeps its run ID, so its earlier attempt is not another run. A Jenkins rebuild is a
new build, and so it is another run. On any other CI system the script does not know
the run ID, and a retried job counts as another run.

A run leaves the last snapshot as it was if a suite that counts toward the gate has no
valid XML, or if the run has no results to compare, for example because the setup
failed.

If there is no snapshot yet, the report shows no vs-last-run section — correct
behavior, not an error. This happens in the very first run, and also:

- **Jenkins**: in the first build of every branch and pull request, because a
  multibranch pipeline makes each of them a job of its own
- **GitLab CI**: in the first pipeline of a merge request, if the default branch is
  protected and a Developer starts the pipeline. GitLab keeps the caches of protected
  branches apart, and only pipelines that a Maintainer or Owner starts can read them
  (GitLab 18.4.5 or later). `unprotect: true` in the cache settings would share them.
  But then everyone who can push a branch can put files into the jobs of the protected
  branch, which can read its secrets. Leave it off unless you trust all of these people
  with that

## Updating a project that copied these files earlier

Older copies can report wrong results:

| What you see | Why |
|---|---|
| The comment says that nothing is new although a test has just begun to fail | The script compared each run with itself |
| The comment never lists a fixed test | The CI file did not keep the snapshot of a failed run |
| The tests crash or do not start, but the run shows the results of the run before it, and may even pass | `make test` did not delete the old result files |
| A pull request gets the comment of another build (Jenkins, GitLab) | Both builds ran on one machine and wrote their comments to the same file in `/tmp` |
| Go tests, or tests that a command starts in a subfolder (`cd web && …`), name their test case, but the report lists them as not linked (`未链接 TC 的测试`) | The helper wrote the links into the folder in which the tests ran. For Go, that is the folder of each package |
| The blocking matrix check of a unit with several stacks fails in a fresh checkout, although all tests pass | Each stack had a sidecar of its own, and only `make test` joined them |

Change these files together:

1. **`test/scripts/gen_report.py`**: replace it with the current `gen_report.py`. It reads
   the snapshots that the old one saved.
2. **`Makefile`**: the table "When to Apply" in `../makefile-template.md` lists what an older
   Makefile can lack. Follow every row that fits yours. You need at least the target
   `clean-results`: list the files that your test command writes, and make the target the
   first prerequisite of `test` and a prerequisite of `report-run`.
3. **The CI file**: take over these parts of the current template.
   - GitHub: instead of the single `actions/cache` step, the restore step before the tests
     and the save step after the comment, with their `id`, `key` and `if`
   - GitLab: `when: always` in the cache settings, and the paths of `mr-summary.md` and
     `mr-summary.err`, which are now in the unit directory
   - Jenkins: `rm -rf test/results pr-summary.md` at the start of the setup stage, inside
     `dir("${UNIT}")`; `selector: lastWithArtifacts()`; and the path of `pr-summary.md`,
     which is now in the unit directory
4. **The test helper** (`tc.py`, `tc.go`, `tc.ts` or `tc.dart`): replace your copy with the
   current one from `../tc_helpers/`. Keep changes of your own, such as the wrapper for widget
   tests in `tc.dart`.
   - The current helper looks for `test/.report-config.json` to find the folder of the unit. If
     your config is elsewhere, or if the unit runs tests from outside its folder, read
     "Overriding the sidecar path" in `../tc-marker-conventions.md`
   - The old helper left files in the folders in which the tests ran. Run
     `find . -path '*/test/results/tc-map*.jsonl' -not -path './test/results/*'` in the unit's
     folder to list them, and delete them
5. **Commands that set `TC_SIDECAR`**, in the Makefile or in `test/.report-config.json`: remove
   the variable from them. All tests of the unit now write to one file, and a relative path
   starts in the unit's folder. If the unit has several stacks, also remove the step that joins
   their files. "Several stacks in one unit" in `../makefile-template.md` has an example.
6. **Go commands**, in the Makefile and in `test/.report-config.json`: add `-count=1`. Without
   it, Go can reuse the result of an earlier run, and the test records no link.

## Concurrent runs

`gen_report.py` reads Bitable, mutates in memory, writes back — there is **no
CAS / ETag**. Two simultaneous runs writing to the same unit's Bitable can
overwrite each other's `状态` (status) / `信息流转` (activity log) entries. The templates serialize
same-(unit, branch) runs:

- **GitHub Actions**: `concurrency: { group: tc-report-<unit>-${{ github.ref }}, cancel-in-progress: false }`
- **GitLab CI**: `resource_group: "tc-report-<unit>-${ref_slug}"`

A failed run inside the serialized group still releases the lock, so retries
proceed cleanly. Cross-branch parallelism is intentionally allowed (each
branch's results are independent).

## Secret handling

Bot secrets are piped to `lark-cli config init --app-secret-stdin` via
`printf '%s' "$SECRET" | …` — they never appear in process argv, so `ps aux`
on a shared runner does not leak them. Resource IDs (base_token, table_id,
report_doc_url) live in the committed `test/.report-config.json` and are not
secrets.
