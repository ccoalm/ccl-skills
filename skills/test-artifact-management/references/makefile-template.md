# Makefile Template for Test Report Integration

TC management is scoped **per deployable unit**, not per repo. A "unit" is one
shippable artifact: a web frontend, a mini-program, an app, an admin frontend,
one backend service. See `SKILL.md` → "Scope: one config per deployable unit".

## Directory Convention

### Single-unit repo

```
project/
├── Makefile
└── test/
    ├── .report-config.json   # Bitable config (commit; no secrets)
    ├── cases/                # TC markdown mirror
    └── results/              # JUnit XML + tc-map.jsonl (gitignore)
```

### Monorepo (multiple units)

Each unit owns its own `Makefile` (or per-unit target) and its own
`test/.report-config.json`. The root Makefile orchestrates without merging.

```
project-root/
├── Makefile                     # delegates: web-test, app-test, svc-foo-test, ...
├── web/                         # unit: web frontend
│   ├── Makefile                  # the template below
│   └── test/
│       ├── .report-config.json   # this unit's Bitable
│       ├── tc.ts                 # this unit's TC helper (tc.py/tc.go/tc.ts/tc.dart)
│       ├── cases/                # this unit's md mirror
│       └── results/              # JUnit + tc-map.jsonl (gitignored)
├── miniapp/                     # unit: mini-program
│   └── test/...                  # same per-unit layout
├── admin-web/                   # unit: admin frontend
│   └── test/...
├── app/                         # unit: cross-platform app
│   └── test/...
└── services/foo/                # unit: one backend service
    ├── Makefile
    └── test/...
```

Each unit has its own:

- `.report-config.json` (own `base_token` / `table_id` / `report_doc_url`)
- TC helper file (`tc.py`/`tc.go`/`tc.ts`/`tc.dart`)
- Local md mirror (`test/cases/`)
- JUnit + sidecar output (`test/results/`)
- Feishu report doc

Root Makefile example (orchestrator only):

```makefile
.PHONY: web-test app-test svc-foo-test all-test report-web report-app report-svc-foo

web-test:        ; $(MAKE) -C web test
app-test:        ; $(MAKE) -C app test
svc-foo-test:    ; $(MAKE) -C services/foo test
all-test: web-test app-test svc-foo-test

report-web:      ; $(MAKE) -C web report-run
report-app:      ; $(MAKE) -C app report-run
report-svc-foo:  ; $(MAKE) -C services/foo report-run
```

No `report-all` — each unit publishes to its own Feishu doc independently.

CI typically runs only the units changed by the PR (path-filter triggers).
Each unit's Feishu report doc is updated independently; the project-level
README links to each unit's report URL.

### Why per-unit is simpler

- No multi-sidecar merge logic (each unit's sidecar is local)
- No cross-table TC ID collisions to worry about
- No "which suite covered which TC" routing — within a unit, it's obvious
- Owners, deploy cadence, auth scopes can differ per unit without coupling
- A failure in `app/` does not block `services/foo/`'s release

If a single unit later splits into smaller services, each new service becomes
its own unit. If a service is merged into another, their Bitables merge
(one-time data migration) — the scheme has no built-in coupling to undo.

## When to Apply

Inspect the existing Makefile (if any) and apply the smallest change needed.
Several rows can apply to one Makefile.
Never rewrite an existing Makefile — only append or surgically edit single lines.

| Existing state | Action |
|---|---|
| No Makefile | Generate from the template below; detect stack and fill in the `test` and `clean-results` targets. |
| Makefile exists, no `# Report` section | Append the full `# Report` section + `TC_SIDECAR` var + `clean-results` target, and make `clean-results` the first prerequisite of `test`. Do not touch other existing targets. |
| Makefile has `# Report` section but no `TC_SIDECAR` var | Add the two `TC_SIDECAR` lines of the template near the top; leave other lines alone. |
| The Go test command has no `-count=1` | Add it, in the Makefile and in `test_suites[].command`. |
| Makefile has `# Report` section but no `clean-results` target | Add the target and fill in its files. Make it the first prerequisite of `test` and a prerequisite of `report-run`. Remove `rm -f $(TC_SIDECAR)` from the `test` recipe if it is there. Without this target, a run whose tests crash reports the results of the run before it. |
| Makefile has `# Report` section but `report-init` lacks the optional-Bitable form | Update `report-init` to the `$(if $(BITABLE_URL),...)` conditional form so minimal-mode init works. |
| Makefile has `report-run: test` (prerequisite chain) | Rewrite to `report-run: clean-results` with `-$(MAKE) test` in the body. With `test` as the prerequisite, make aborts on test failure and gen_report.py never runs — so red CI skips Bitable sync, Feishu update, and the PR comment. The leading `-` lets make continue past test failures; gen_report.py then decides exit code via `--fail-on`. |
| Makefile is fully up to date | No action. |

For any update, diff-and-show before writing; ask the user when an existing
target conflicts with the template's name or recipe.

## Stack Detection → `test` and `clean-results` Targets

| File present | `test` command | Files for `clean-results` |
|---|---|---|
| `pyproject.toml` / `setup.py` | `uv run pytest tests/ --junit-xml=test/results/test.xml -v` | `test/results/test.xml` |
| `go.mod` | `mkdir -p test/results && go test -count=1 ./... -v 2>&1 \| go-junit-report -set-exit-code > test/results/go.xml` | `test/results/go.xml` |
| `package.json` (jest) | `JEST_JUNIT_OUTPUT_DIR=test/results JEST_JUNIT_CLASSNAME="{filepath}" npx jest --reporters=default --reporters=jest-junit` | `test/results/junit.xml` |
| `package.json` (vitest) | `npx vitest run --reporter=junit --outputFile=test/results/test.xml` | `test/results/test.xml` |
| `pubspec.yaml` | First run only: `dart pub global activate junitreport`. Then: `mkdir -p test/results && flutter test --machine \| tojunit --output test/results/flutter.xml`. `flutter test --machine` prints a stream of JSON events, **not** JUnit XML, so `tojunit` has to convert it; redirecting it with `> flutter.xml` makes `gen_report.py` report the suite as damaged and exit nonzero | `test/results/flutter.xml` |
| Multiple stacks | One target per stack, see [Several stacks in one unit](#several-stacks-in-one-unit) | The files of every stack |

If the test command also writes a coverage file, add it to `clean-results`. Do not add
the results of suites that you run with another command, or `last-run.json`: the next run
is compared with it.

Go needs `-count=1`. Without it, Go can reuse the result of an earlier run, and a test that
does not run records no link to its test case.

Jest needs `JEST_JUNIT_CLASSNAME="{filepath}"`, in the Makefile and in `test_suites[].command`.
Without it, the result file does not name the test files, and no test finds its test case.

### Several stacks in one unit

Configure one suite per stack. All stacks add their links to the same sidecar, so do not set
`TC_SIDECAR` in a command. An example for `test/.report-config.json`:

```json
{
  "test_suites": [
    {
      "name": "py-unit",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "pytest tests/ --junit-xml=test/results/py.xml",
      "results_file": "test/results/py.xml"
    },
    {
      "name": "go-unit",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "mkdir -p test/results && go test -count=1 ./... -v 2>&1 | go-junit-report -set-exit-code > test/results/go.xml",
      "results_file": "test/results/go.xml"
    },
    {
      "name": "ts-unit",
      "layer": "unit",
      "test_type": "ui-automation",
      "command": "npx vitest run --reporter=junit --outputFile=test/results/ts.xml",
      "results_file": "test/results/ts.xml"
    }
  ]
}
```

In the Makefile, give each stack a target of its own, with the command from the config:

```makefile
.PHONY: test-py test-go test-ts

clean-results:
	rm -f "$(TC_SIDECAR)" test/results/py.xml test/results/go.xml test/results/ts.xml

test: clean-results
	mkdir -p test/results
	$(MAKE) -k test-py test-go test-ts

test-py:  ; <command of py-unit>
test-go:  ; <command of go-unit>
test-ts:  ; <command of ts-unit>
```

With `-k`, the other stacks still run when one of them fails. Without it, make stops at the
first stack that fails, and the results of the others are missing from the report.

## Template

```makefile
SHELL := /bin/bash
.DEFAULT_GOAL := help

# Defaults to the copy of the script committed in this project (docs/auto-test-manual.md §1.0 puts it there).
# Override with GEN_REPORT=... if you keep the script elsewhere.
GEN_REPORT    ?= test/scripts/gen_report.py
# Keep the config at this path: the test helpers look for it there to find the folder of the unit.
REPORT_CONFIG ?= test/.report-config.json
# The file in which the tests record their links. A relative path starts in the folder of
# this unit. An empty value from the environment counts as none.
TC_SIDECAR    := $(or $(TC_SIDECAR),test/results/tc-map.jsonl)
export TC_SIDECAR

.PHONY: help clean-results test ci report report-run report-init report-orphans

help: ## List the available targets
	@awk 'BEGIN {FS = ":.*## "}; /^[a-zA-Z0-9_.-]+:.*## / {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ── Test ──────────────────────────────────────────────────────────────────────

# List every file that the test command writes. This stays the first prerequisite of `test`:
# the old files must be gone even if the tests, or a build step before them, fail.
clean-results: ## Delete the sidecar and the results of the last run
	rm -f "$(TC_SIDECAR)" <result-files>

test: clean-results ## Run the tests and write JUnit XML to test/results/
	mkdir -p test/results
	<stack-specific-test-command>

ci: test ## Run CI locally in one go (lint + test; add a lint target for your stack)

# ── Report ────────────────────────────────────────────────────────────────────

report: ## Read test/results/ and create or update the report (Bitable mode writes to Feishu; otherwise stdout)
	python $(GEN_REPORT) --config $(REPORT_CONFIG)

report-run: clean-results ## Run the tests + create the report (gen_report.py decides the exit code, --fail-on)
	# Run tests but DON'T abort make on failure — gen_report.py reads the JUnit
	# XML and decides exit code via --fail-on. If we let `test` failures bubble
	# up here, gen_report.py never runs and red CI would skip Bitable sync,
	# Feishu update, last-run.json save, and the PR comment step.
	-$(MAKE) test
	python $(GEN_REPORT) --config $(REPORT_CONFIG)

report-init: ## Initialize the report config (Bitable mode: make report-init BITABLE_URL="https://example.feishu.cn/base/BASxxxxxxxx?table=tblxxxxxxxx"; without a Bitable: make report-init)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --init $(if $(BITABLE_URL),--bitable-url "$(BITABLE_URL)",)

report-orphans: ## Find orphaned TC IDs (Bitable mode only)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --detect-orphans

report-diff-md: ## Check the local md against the Bitable for drift (usage: make report-diff-md MD=test/cases/all.md)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --diff-md "$(MD)"

report-validate-matrix: ## Report drift between test-matrix and the Bitable; never blocks
	@test -n "$(MATRIX)" || { echo "MATRIX is required, e.g. MATRIX=test/cases/test-matrix.md"; exit 1; }
	@test -f "$(MATRIX)" || { echo "MATRIX file not found: $(MATRIX)"; exit 1; }
	@echo "NOT A GATE: report-only MATRIX drift is printed but this target does not block"
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --validate-matrix "$(MATRIX)" --matrix-drift-gate warn

report-validate-matrix-report: report-validate-matrix ## Non-blocking alias of report-validate-matrix

report-validate-matrix-gate: ## Run the tests + blocking check of test-matrix against the Bitable and layer evidence
	@test -n "$(MATRIX)" || { echo "MATRIX is required, e.g. MATRIX=test/cases/test-matrix.md"; exit 1; }
	@echo "GATE NOTE: TC presence/Bitable sync is always gated; layer coverage is gated only after suite layer metadata is configured"
	mkdir -p test/results
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --run-tests --validate-matrix "$(MATRIX)" --matrix-drift-gate fail

inventory: ## Print the existing TC list, grouped by module (always read it before an iteration)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --inventory

inventory-md: ## Print the existing TCs as an md table (pipe it to a file to use with --diff-md)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --inventory-md

pr-summary: ## Print a short PR comment (for CI)
	python $(GEN_REPORT) --config $(REPORT_CONFIG) --pr-summary
```

**Why `clean-results` must run before the tests**:

- **The sidecar** is append-only JSONL. Old entries stay there forever, and gen_report.py merges all entries for one test, so a TC ID you removed from a test would stay linked to it, and a sidecar search would still list tests you deleted.
- **The result files** of the last run stay there if the tests crash before they write new ones, or if a step before the tests fails. gen_report.py cannot tell that they are old. The run would report them as its own results, and it would pass if the last run had passed.

`report-run` continues when `make test` fails. That is why `clean-results` is a prerequisite of `report-run` too: if an old file cannot be deleted, make stops before the report.

## .gitignore

Add this line to the `.gitignore` in the folder of each unit:

```
test/results/
```

This covers JUnit XML output **and** `tc-map.jsonl` (the sidecar). In the root folder of a
monorepo, the line would not cover `web/test/results/`.
`test/.report-config.json` should be committed (resource IDs only, no secrets).
The per-stack `tc.{py,go,ts,dart}` helper file is committed too — it is project source.
