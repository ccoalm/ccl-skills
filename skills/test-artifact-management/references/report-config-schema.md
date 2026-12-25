# The config, the case file and the report

`gen_report.py` reads two files that people write, `test/.report-config.json` and `test/cases/all.md`, and the results of the tests. It writes `test/results/report.html`. Commit the first two. Put `test/results/` into `.gitignore`.

All paths start in the folder in which the script runs, the folder of the unit.

## The config

```json
{
  "test_suites": [
    {
      "name": "API tests",
      "layer": "contract",
      "test_type": "api-automation",
      "command": "pytest tests/api/ --junit-xml=test/results/api.xml --cov --cov-report=xml:test/results/api-cov.xml -q",
      "results_file": "test/results/api.xml",
      "coverage_file": "test/results/api-cov.xml"
    },
    {
      "name": "Go service",
      "layer": "unit",
      "test_type": "api-automation",
      "command": "mkdir -p test/results && go test -count=1 ./... -v 2>&1 | go-junit-report -set-exit-code > test/results/go.xml",
      "results_file": "test/results/go.xml"
    }
  ]
}
```

| Key | Needed | Meaning |
|---|---|---|
| `cases_file` | no | The case file, if it is not `test/cases/all.md`. A file that you name here has to exist |
| `test_suites` | for a report about tests | One entry for each test command |
| `test_suites[].name` | recommended | The name in the report. The comparison with the last run uses it, so a new name makes all its tests new |
| `test_suites[].command` | for `--run-tests` | The command that runs the tests, and writes the result files |
| `test_suites[].results_file` | yes | The JUnit XML that the command writes |
| `test_suites[].coverage_file` | no | Coverage in the Cobertura format (pytest-cov, Vitest, Jest). The report adds up the lines of all suites |
| `test_suites[].layer` | no | The test layer of the suite. Needed for [the matrix check](#the-matrix-check) |
| `test_suites[].test_type` | no | How the suite tests: one of the words for the column `Type`. The report shows it next to the name of the suite |
| `test_suites[].matrix_gate` | no | `false` keeps a suite out of the gate: see [suites outside the gate](#suites-outside-the-gate). The default is `true` |

The config is trusted like a Makefile: the script runs its commands, and deletes the result files that it names. Never put a secret into it.

## The case file

`test/cases/all.md` holds one table, or one table for each module. There can be other text around the tables, and other tables, such as a legend.

| Column | Needed | Content |
|---|---|---|
| `ID` | yes | `TC-<module>-<number>`. The short name of the module has capital letters and digits, and starts with a letter |
| `Module`, `Feature` | yes | Any text |
| `Priority` | yes | `P` and one digit. Only `P0` means something to the script |
| `Layer`, `Type`, `Preconditions`, `Steps`, `Expected result` | no | Any text; `SKILL.md` has the words for `Layer` and `Type` |
| `Status` | no | See below |
| Others, such as `Notes` | no | The script ignores them |

`Status` holds only what a person decides:

| In `Status` | Meaning |
|---|---|
| Empty | The result comes from the linked tests. Without one, the case is "not tested" |
| `passed (Alex, 2026-12-20, 1.4.2)` | Tested by hand. Also `failed`, `blocked` and `skipped`. The parentheses must contain the date as `YYYY-MM-DD`; by convention, also the person and the version |
| `retired (feature removed in 1.4)` | No longer valid. The row stays, so that nobody uses its ID again |

In a cell, write `<br>` for a new line and `\|` for a vertical bar.

**If something is wrong with the file, the script stops before it runs a test**, and names every line. Otherwise a typing error could drop a case without a word. It stops for a row with the wrong number of cells, an ID that appears twice or has another form, a column that is missing, a priority or status that it does not know, a table with cases but without the column `ID`, and a file without a single case.

**Without a case file, the report covers only the tests**, and says so.

## The result of a case

**The worst result counts**, of all linked tests and of the result by hand: `failed`, then `blocked`, then `skipped`, then `passed`.

So nobody can turn a failed or skipped test into a passed case by hand. But if a case has only a result by hand, this result counts, however old it is; the report shows its age. So leave `Status` empty for an automated case: then the report says "not tested" if its test is gone. If a case needs both a test and a check by hand, with a result for each, split it into two.

A skipped test counts as `blocked`, and fails the run like a failed one, if its reason contains one of these words, in capital or small letters: `environment`, `platform`, `windows`, `linux`, `darwin`, `ci only`, `requires `, `needs `, `no driver`, `no device`, `service unavailable`, `credential`, `fixture not ready`. So avoid them in the reason if somebody left the test out on purpose, for example "needs a decision".

## The report

```bash
python3 test/scripts/gen_report.py --run-tests    # run the tests first
python3 test/scripts/gen_report.py                # use the results that are there
```

The page is one file. It has no script, loads nothing, and opens without a network. `--version` and `--author` replace what the script takes from Git.

`--run-tests` first deletes the links and the `results_file` and `coverage_file` of every suite, and then runs all commands. A suite that crashes is therefore reported without results, never with those of the last run. If something else ran the tests, such as `make test` or an earlier step in CI, leave `--run-tests` out. If that command failed, add `--tests-failed`, as `make report-run` does; the results alone do not show it if every test passed.

A report run deletes the old page before it does anything else. If it stops with an error, there is no page that could look like the new one.

### The verdict

Everything that applies is a reason, and the strictest one decides:

| What the script finds | Verdict |
| --- | --- |
| No result at all, neither from a test nor by hand | Not ready for release |
| A suite without readable results, except one with `matrix_gate: false` | Not ready for release |
| A test command that failed, but none of its tests did | Not ready for release |
| A failed or blocked test that belongs to no active case, so nobody has said how important it is | Not ready for release |
| A P0 case that failed, is blocked, was skipped or is not tested | Not ready for release |
| A suite with `matrix_gate: false` without readable results | Check before release |
| A suite whose results contain no test | Check before release |
| Another active case that failed, is blocked, was skipped or is not tested | Check before release |
| A link between a test and a case that was not used, or that names an unknown or retired case | Check before release |
| Tests that name cases, but no case file | Check before release |
| Nothing of the above | Ready for release |

Without an active case, nobody has said what has to be tested. Then the best verdict is "All tests passed", or "No test failed" if some were skipped, and not "Ready for release".

The verdict is for people. The [exit code](../SKILL.md#exit-code) looks only at the tests, so that a case that waits for a person does not stop a pipeline. The other way round, the verdict is never good if the script ends with an error.

### What changed since the last run

The report lists the tests that fail now and did not before, those that are fixed, those whose status changed in another way, and those that are gone. A test is known by its suite, its class name and its name.

The results for the comparison are in `test/results/last-run.json`. The script does not replace them if a suite of the gate has no readable results, if a suite that had tests has none any more, or if there is no result at all. The matrix check never writes them. If you want the comparison in CI, keep this file from one run to the next, for each branch and unit, also when the run failed.

## The matrix check

`--validate-matrix test/cases/test-matrix.md` compares the matrix with the case file, and writes no report.

**The cases.** Every ID in the matrix has to be an active case, and every active case has to be in the matrix. List each ID; a range such as `TC-PY-001..005` is not read.

**The layers.** They are checked only if a suite has a `layer`. The words are:

| Layer | Meaning |
| --- | --- |
| `unit` | Fast tests of a unit or component that do not cross a runtime boundary |
| `contract` | API, schema, and client/server contracts |
| `integration` | With a database, a cache, a queue, another service or a container |
| `e2e` | The real flow in a browser, on a device, in a host, or through the deployed API |

In the config, `api`, `api-contract`, `browser`, `host-smoke` and `device` are other names for one of these. In the header of the matrix, only `unit`, `contract`, `integration`, `e2e`, `manual` and `blocked` count. A project can add columns, for example for mutation, fuzz, property or chaos tests: their layer is not checked, but their IDs are compared with the case file. A matrix without any of the six columns is an error.

Once one suite has a layer, an ID in the column of an automated layer needs a **passed** test in a suite of that layer. So give a layer to every suite that has linked tests, and run the suites first. Empty columns do not matter. `manual` and `blocked` are never checked: those cells belong to a person.

### Report only, or a gate

| Target | What it does | Exit code |
|---|---|---|
| `make report-validate-matrix`, and its other name `report-validate-matrix-report` | Compares with the results that are there | Always 0 for differences and missing results. **Never use it as a merge gate** |
| `make report-validate-matrix-gate` | Runs the suites of the gate itself, then compares | Not 0 for a difference, and then for everything that `--fail-on` names |

The gate is `--validate-matrix <file> --run-tests --matrix-drift-gate=fail`. It needs a case file and at least one suite in the gate.

- It moves the result files of these suites away first, to `<file>.pre-gate-bak-<time>`. So an old result cannot count as a new one.
- Each command has to write exactly its `results_file`. If it does not, the old file comes back, but the gate fails.
- It counts only the links that its own run writes. The older links come back afterwards, because the suites outside the gate did not run. An ID that you removed from a test therefore appears in the report until the next `make test` or `--run-tests` of the report, but it does not help the gate to pass.
- It cannot see whether a command really runs the tests or only copies an old file. That is up to the command.

### Suites outside the gate

Set `matrix_gate: false` for a suite that is too slow, or needs a device or a live system. The gate does not run it, and missing results do not fail anything. If `make test` runs it too, put a `-` before its command in the Makefile. Otherwise its crash makes `make test` fail, and then `make report-run` fails as well: the script cannot tell this from a coverage that is too low. In the matrix, put its cases into `manual` or `blocked`, with an owner, and not into the column of an automated layer: the gate fails if a layer in the matrix has only suites outside the gate.
