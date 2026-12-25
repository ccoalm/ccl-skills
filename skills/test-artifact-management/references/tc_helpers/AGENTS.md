# skills/test-artifact-management/references/tc_helpers Agent Contract

Helpers here map automated test results to testcase IDs and report artifacts.

Rules:

- Preserve collection-time testcase mapping so skipped/blocked/fixture-failed
  tests still report to the right case.
- Do not collapse failed, skipped, blocked, unlinked, and deprecated cases into
  one status.
- Keep helpers dependency-light and portable across target repos.
- A change to the set-up in `../tc-marker-conventions.md` must also reach the header of the helper,
  and the other way round, because projects copy the helper without the page.
- All helpers must find the sidecar by the same rule: a relative path starts in the
  nearest folder that has `test/.report-config.json`, going up from the folder in
  which the tests start. Change that rule in all of them, or in none.
- Test files can run at the same time and write to the same file. A helper must append each
  line whole, without overwriting the line of another process.
- A test must not write more links to a case than it gets results, even if it runs again or names the
  case twice, once as `TC_SY_001` and once as `TC-SY-001`. `gen_report.py` compares the two numbers, so
  an extra link would hide that another test with the same name has none.
- The Dart helper must write exactly one link for each test. For `gen_report.py`, two links with the
  same name are two tests there, and in the other languages they can belong to one.
- Add focused tests for marker parsing or report-shape changes.
- Target repos copy `tc.ts` into their own source, so it must pass a strict
  consumer type-check: `strict`, `noUncheckedIndexedAccess`,
  `exactOptionalPropertyTypes`, and both `nodenext` and `bundler` module
  settings (see `typescript-dev`).

Validation:

- `python3 -m pytest -q skills/test-artifact-management/references/test_gen_report.py`
- After editing `tc.ts`, in a scratch directory with `typescript`,
  `@types/node`, and `"type": "module"`:
  `npx tsc --noEmit --types node --skipLibCheck --strict --noUncheckedIndexedAccess --exactOptionalPropertyTypes --verbatimModuleSyntax --module nodenext --moduleResolution nodenext tc.ts`,
  then again with `--module esnext --moduleResolution bundler`.
- After editing a helper, you must record the results of its test tools again with
  `skills/test-artifact-management/references/record_results.py`, and run the tests with them. CI does not have
  Vitest, Jest, Dart, Flutter or Playwright, so it only checks the recorded results.
