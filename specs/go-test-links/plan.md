# Links of tests that run in a subfolder

## Problem

`test-artifact-management` gives projects a small helper for each language. A test calls it to say which test case it belongs to. The helper adds a line to one file, and the report script reads that file to update the test cases.

1. **If a test runs in a subfolder, its link goes to the wrong file.** The helpers use the relative path `test/results/tc-map.jsonl`, and that path starts in the folder in which the tests run. `go test` runs the tests of each package in the folder of that package, so a Go test in `internal/auth` writes to `internal/auth/test/results/tc-map.jsonl`, which the script never reads. The same happens in the other languages if the command changes the folder first, as in `cd web && npx vitest run`. The test passes, the report lists it as not linked, and its test case stays "not tested". Nothing warns about it, not even with `TC_SIDECAR_STRICT=1`. The helpers have done this since their first version.
2. **Go can skip a test that it has already run.** It then reuses the old result, and the test writes no link. This happens when the file with the links is outside the Go module, for example when `go.mod` is in a subfolder.
3. **The example for several languages in one unit fails the blocking check of the test matrix.** Each language writes a file of its own, and only `make test` joins them. The blocking check runs the tests without `make test`. In a fresh checkout it finds no links and fails, although all tests pass.

## Rule

All tests of a unit add their links to one file in the folder of the unit. That is the file the script reads. A Go test that cannot find its unit says so, and with `TC_SIDECAR_STRICT=1` it fails.

## Design

**Each helper finds the folder of its unit itself.** It starts in the folder in which the tests run and goes up to the nearest folder that has `test/.report-config.json`. The setup puts this file into every unit. A relative path, also the default one, starts there.

- An absolute path is used as it is. An empty one counts as none.
- A test can change the folder. So the helpers for Go, Python and TypeScript read the folder when they are loaded. In Dart, the link is written when the test is registered, before its body runs.
- If no folder has the file, the Go helper records nothing and says why: a package folder is hardly ever the folder of the unit. The other helpers use the folder in which the tests run, as before.

| Place | Before | Now |
| --- | --- | --- |
| Helpers for Go, Python, TypeScript and Dart | A relative path starts in the folder in which the tests run | It starts in the folder of the unit |
| Makefile template | An empty `TC_SIDECAR` from the environment stays empty, and the old links are not deleted | An empty value counts as none |
| `gen_report.py` | With an empty `TC_SIDECAR` it finds no links | An empty value counts as none |
| `go test` in the templates and examples | May reuse an old result | Has `-count=1`, which [Go recommends](https://pkg.go.dev/cmd/go#hdr-Testing_flags) for switching this off |
| Example for several languages in one unit | One file per language, joined in `make test`. It is in `docs/auto-test-manual.md`, and the skill does not point to it | All languages add to the one file. The example is on the page with the Makefile template, which agents read, and the guide links to it |

## The first version was replaced

In the first version, the Makefile template exported an absolute path, and the Go helper refused a relative one. Three reviews in a row found the same kind of problem with it:

- An exported path reaches every command below it. If one unit started the tests of another, both could write into the file of the first one. Two units can use the same test case ID, so a failing test of one unit could then mark a test case of the other as failed.
- The path in the Makefile and a path set in the CI system could differ. The tests then used one, and the command that writes the comment on the pull request the other.

Each finding needed one more rule in the pages, and no rule helped a project that had not read it. With the search for the folder of the unit, these cases work without a rule. It also repairs the helpers for the other languages, where the cause is the same.

The first version had rejected the search as a guess. It is not one: the file it looks for is what makes a folder a unit. The [record](evidence/validation.md) compares both versions.

Also rejected:

- **`go.mod` as the mark of a unit.** One `go.mod` can serve several units, and a unit can have its module in a subfolder.
- **Also accept `.report-config.json` directly in the folder of the unit**, where the script finds it too. Then the folder `test/` itself would look like a unit.

## Known limits

- The helper cannot find the unit of a test that is outside the unit's folder, as in `go test ../../pkg/...`, or of a unit whose config is elsewhere. Such a unit sets an absolute path in its Makefile. The page on the helpers has the line and says how this unit starts the tests of another one. Without the line, the Go test fails in strict mode. The exception is a folder further up that is a unit too: the link then goes into the file of that unit, and the report lists the test as not linked, as before.
- CI does not test the helpers for TypeScript and Dart, because it has no Vitest, Jest or Dart. They were checked with the real tools.

## Runs that end differently

| Run | Before | Now |
| --- | --- | --- |
| The blocking check of the test matrix, for Go tests in a suite with a `layer` | Fails: the test cases have no result | Passes if the tests pass |
| The same check with several languages, in a fresh checkout | Fails | Passes if the tests pass |
| Go tests with `TC_SIDECAR_STRICT=1` that belong to no unit | Pass without a link | Fail and say what to set |

The exit code of `make report-run` does not change: a failing test without a link already made it fail. But the release advice in the report does. P0 cases that only Go tests check now have a result.

## Quality checks

- **Business rule:** test case IDs are unique only within a unit, so a link must not get into the file of another unit.
- **Observability:** a Go test without a unit names the reason in its output. With `TC_SIDECAR_STRICT=1`, which all CI templates set, it fails.
- **User experience:** `go test` in one package folder links its tests too. No stray files appear in the source folders any more.
- **Performance:** `make test` runs all Go tests every time. Before, Go could reuse the results of packages that had not changed. The search only asks each folder on the way whether the file exists.
- **Security:** no new input.

## Acceptance

- In four layouts of Go modules, `make test` run twice in a row writes the link into the one file, and no other such file appears.
- A test in a subfolder is linked, in Go and Python, with make and without it, with no path, an empty one and a relative one in the environment. The command that writes the comment finds the link too. This holds if the folder above is a unit as well.
- If one unit starts the tests of another, with make or without it, each unit has its own links. The same is true if one `go test` command runs the tests of both, and if the first unit has an absolute path and starts the other one as the page on the helpers says.
- A Go test that belongs to no unit: with `TC_SIDECAR_STRICT=1` it fails and names the reason; without it, the test passes and `-v` shows the reason. With the line from the page on the helpers, it is linked, and a path in the environment still counts.
- A Python test that belongs to no unit is linked as before.
- The example for several languages: the links of all languages are found, by `make report-run` and by the blocking check in a fresh checkout.

Each test must fail when the behavior it names is broken. The tests need Go and pytest. They may skip only outside CI; in CI, a missing tool makes them fail.

**Review:** one independent review and one challenge of the version that stays, and another pass over every later change.

## What projects have to do

They have copies of these files. The steps are in the [README of the CI templates](https://github.com/ccoalm/ccl-skills/blob/d60a0633b30e86a5bdaa81386d9e6919f715b397/skills/test-artifact-management/references/ci_templates/README.md#updating-a-project-that-copied-these-files-earlier): replace the helper, remove `TC_SIDECAR` from the commands, and add `-count=1` to the Go commands.

## Also in this change

Three corrections in the pages for projects, in a commit of their own:

- Projects with different Feishu apps must not share a CI machine whose jobs run without containers, unless each has its own user account there. `lark-cli` keeps one login per account, so one project could go on with the login of another.
- The line for `.gitignore` belongs in the folder of each unit. In the root folder of a repository with several units, it does not cover the results of the units.
- The Jenkins template needs two more plugins than its header listed: JUnit and Copy Artifact.

## Not in this change

The script finds the test of a link by its name in the result file. For some kinds of tests, the helper writes another name than the result file has, so they are still listed as not linked. Examples are Go tests in a package like `auth_test` or in a suite, and Python tests in a class. That is a different cause, and its fix is a change of its own.
