# Makefile Template for the Test Report

Test cases, config and report belong to a **deployable unit**, not to a repository. A unit is one thing that ships on its own: a web frontend, a mini-program, an app, an admin frontend, one backend service. See "Scope: one config per deployable unit" in `SKILL.md`.

## Folders

### One unit in the repository

```
project/
├── Makefile
└── test/
    ├── .report-config.json   # the suites; no secrets
    ├── scripts/gen_report.py # the copy of the script
    ├── cases/                # all.md and test-matrix.md
    └── results/              # results, links and report.html (in .gitignore)
```

### Several units (monorepo)

Each unit has a folder as above, with its own Makefile, helper (`tc.py` / `tc.go` / `tc.ts` / `tc.dart`), cases and report:

```
project-root/
├── Makefile              # only calls the units
├── web/                  # a web frontend
│   ├── Makefile          # the template below
│   └── test/
├── miniapp/              # a mini-program
├── admin-web/            # an admin frontend
├── app/                  # a mobile app
└── services/foo/         # one backend service
```

The Makefile in the root folder only passes the call on:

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

There is no `report-all`: each unit has its own report. In CI, run only the units that a change touches, with a path filter.

This keeps the units independent. No results have to be joined, IDs of different units cannot collide, and a failure in `app/` does not block the release of `services/foo/`. If a service is split, each part becomes a unit. If two are merged, join their case files, and renumber the IDs that both have.

## When to Apply

Look at the existing Makefile, and make the smallest change. Several rows can apply. Never rewrite an existing Makefile; only append to it, or edit single lines.

| What you find | What to do |
|---|---|
| No Makefile | Create it from the template below. Find out the stack, and fill in `test` and `clean-results`. |
| A Makefile without a `# Report` section | Append the whole `# Report` section, the variables of the template from `GEN_REPORT` to `TC_SIDECAR`, and `clean-results`. Keep the project's own `SHELL` and default target. Make `clean-results` the first prerequisite of `test`. If the command of `test` does not write JUnit XML yet, add the options that do so (see the next table). Do not touch other targets. |
| No `REPORT_PAGE` variable | Add its line, and add `$(REPORT_PAGE)` to `clean-results`. |
| No `TC_SIDECAR` variable | Add the two `TC_SIDECAR` lines of the template near the top. |
| The Go test command has no `-count=1` | Add it, in the Makefile and in `test_suites[].command`. |
| No `clean-results` target | Add it, and fill in its files. Make it the first prerequisite of `test`, and a prerequisite of `report-run`. If the recipe of `test` has `rm -f $(TC_SIDECAR)`, remove that line. Without this target, a run whose tests crash reports the results of the run before it. |
| `report-run` differs from the template | Take the one from the template. If `test` is a prerequisite, make stops when a test fails, and there is no report just when you need it. With `-$(MAKE) test`, a test command that fails although every test passed, for example because of a low coverage, goes unnoticed. |
| Targets or options that the script no longer has, such as `report-init`, `report-orphans`, `report-diff-md`, `inventory`, `pr-summary`, `--as`, `--dry-run` | Delete them, here and in CI. The script refuses them. |
| Everything is there | Nothing. |

Show the diff before you write it. If an existing target has the name of one in the template but another recipe, ask the user.

## Stack Detection → `test` and `clean-results` Targets

| File present | `test` command | Files for `clean-results` |
|---|---|---|
| `pyproject.toml` / `setup.py` | `uv run pytest tests/ --junit-xml=test/results/test.xml -v` | `test/results/test.xml` |
| `go.mod` | `mkdir -p test/results && go test -count=1 ./... -v 2>&1 \| go-junit-report -set-exit-code > test/results/go.xml` | `test/results/go.xml` |
| `package.json` (jest) | `JEST_JUNIT_OUTPUT_DIR=test/results JEST_JUNIT_CLASSNAME="{filepath}" npx jest --reporters=default --reporters=jest-junit` | `test/results/junit.xml` |
| `package.json` (vitest) | `npx vitest run --reporter=junit --outputFile=test/results/test.xml` | `test/results/test.xml` |
| `pubspec.yaml` | First run only: `dart pub global activate junitreport`. Then: `mkdir -p test/results && flutter test --machine \| tojunit --output test/results/flutter.xml`. `flutter test --machine` prints JSON events, **not** JUnit XML, so `tojunit` has to convert them. If you only redirect them with `> flutter.xml`, the script reports the suite as damaged, and fails | `test/results/flutter.xml` |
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
	rm -f "$(TC_SIDECAR)" $(REPORT_PAGE) test/results/py.xml test/results/go.xml test/results/ts.xml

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

# The copy of the script that is committed in this project.
# Override with GEN_REPORT=... if you keep the script elsewhere.
GEN_REPORT    ?= test/scripts/gen_report.py
PYTHON        ?= python3
# Keep the config at this path: the test helpers look for it there to find the folder of the unit.
REPORT_CONFIG ?= test/.report-config.json
# The script always writes the report here.
REPORT_PAGE   := test/results/report.html
# The file in which the tests record their links. A relative path starts in the folder of
# this unit. An empty value from the environment counts as none.
TC_SIDECAR    := $(or $(TC_SIDECAR),test/results/tc-map.jsonl)
export TC_SIDECAR

.PHONY: help clean-results test ci report report-run \
        report-validate-matrix report-validate-matrix-report report-validate-matrix-gate

help: ## List the available targets
	@awk 'BEGIN {FS = ":.*## "}; /^[a-zA-Z0-9_.-]+:.*## / {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ── Test ──────────────────────────────────────────────────────────────────────

# List every file that the test command writes. This stays the first prerequisite of `test`:
# the old files must be gone even if the tests, or a build step before them, fail.
clean-results: ## Delete the links, the results and the report of the last run
	rm -f "$(TC_SIDECAR)" $(REPORT_PAGE) <result-files>

test: clean-results ## Run the tests and write JUnit XML to test/results/
	mkdir -p test/results
	<stack-specific-test-command>

ci: test ## Run CI locally in one go (lint + test; add a lint target for your stack)

# ── Report ────────────────────────────────────────────────────────────────────

report: ## Write the report test/results/report.html from the results that are there
	$(PYTHON) $(GEN_REPORT) --config $(REPORT_CONFIG)

report-run: clean-results ## Run the tests and write the report
	# Goes on when the tests fail, because the report is most useful then. The exit code of the
	# script says whether they passed (--fail-on).
	failed=; $(MAKE) test || failed=--tests-failed; \
	$(PYTHON) $(GEN_REPORT) --config $(REPORT_CONFIG) $$failed

report-validate-matrix: ## Report where the matrix and the case file differ; never blocks
	@test -n "$(MATRIX)" || { echo "MATRIX is required, e.g. MATRIX=test/cases/test-matrix.md"; exit 1; }
	@test -f "$(MATRIX)" || { echo "MATRIX file not found: $(MATRIX)"; exit 1; }
	@echo "NOT A GATE: report-only MATRIX drift is printed but this target does not block"
	$(PYTHON) $(GEN_REPORT) --config $(REPORT_CONFIG) --validate-matrix "$(MATRIX)" --matrix-drift-gate warn

report-validate-matrix-report: report-validate-matrix ## Non-blocking alias of report-validate-matrix

report-validate-matrix-gate: ## Run the tests, and fail if the matrix does not fit the case file or the results
	@test -n "$(MATRIX)" || { echo "MATRIX is required, e.g. MATRIX=test/cases/test-matrix.md"; exit 1; }
	@echo "The cases in the matrix are always checked. If a suite in the config has a layer, every ID in the column of an automated layer needs a passed test in a suite of that layer."
	mkdir -p test/results
	$(PYTHON) $(GEN_REPORT) --config $(REPORT_CONFIG) --run-tests --validate-matrix "$(MATRIX)" --matrix-drift-gate fail
```

**Why `clean-results` must run before the tests**:

- **The links** (`tc-map.jsonl`) are only ever appended. An ID that you removed from a test would stay linked to it, and a test that you deleted would still show up in a search.
- **The result files** stay there if the tests crash before they write new ones, or if a build step before them fails. `gen_report.py` cannot tell that they are old. The run would report them as its own, and pass if the last one had passed.
- **The report** would stay there too if the run stops before the script starts, and look like the new one.

`report-run` goes on when `make test` fails. That is why `clean-results` is a prerequisite of `report-run` too: if an old file cannot be deleted, make stops before the report.

## .gitignore

Add this line to the `.gitignore` in the folder of each unit:

```
test/results/
```

It covers the results, the links and the report. In the root folder of a monorepo, it would not cover `web/test/results/`. Commit everything else under `test/`: the config, the cases, the script and the helper.
