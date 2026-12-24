# The document scanner now ships with the package: evidence you can rerun

## Background

Round 058, the batch of work before this one ([record](../doc-structure-gate-2026-08-26/REPLAY.md)), added a scan of every document in the repository to the repository's checks, but put the script that lists them in the root `scripts/` directory. The npm package is built from `.claude-plugin / .codex-plugin / agent-context / skills / hooks / packages/opencode-plugin / scripts/owner-dispatch`, so **the root `scripts/` directory is not in it**.

Since v0.5.0, the content that ships had therefore grown by only 18 lines: 17 describing the gate and 1 row in the source register, the table that lists every change to a shared skill. The gate itself, a 180-line checker with 338 lines of tests, was missing. Someone who installed the package read the path in §10 of `skills/tighten-doc/references/figure-and-table-craft.md` and found nothing there.

`doc-lint.py` and `figure-lint.py` already lived in `skills/tighten-doc/scripts/` and were shipped. The scanner was in the wrong place; there was no reason to leave it out.

## What changed

| Item | Before | After |
| --- | --- | --- |
| Scanner | `scripts/check-doc-structure.py` (absent; not shipped) | `skills/tighten-doc/scripts/doc-lint-repo.py` (shipped) |
| Tests | `scripts/test_check_doc_structure.py` (absent; not shipped) | `skills/tighten-doc/scripts/test_doc_lint_repo.py` |
| Finding the linter | Assumed to be in `skills/tighten-doc/scripts/` of the scanned repository | The file next to the script itself |
| Excluding fixtures | Fixed path `skills/tighten-doc/scripts/tests/` | Derived from the linter's location, and applied only when the linter is inside the scanned repository |

"Absent" marks a path that no longer exists in the repository.

The last two rows are two halves of one rule: the script no longer assumes that the scanned repository contains this skill. In this repository the exclusion applies. In another one it resolves to nothing and excludes nothing. A fixed path would do harm there, because it would skip a real document that happens to have the same path.

## Commands and expected results

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `python3 skills/tighten-doc/scripts/test_doc_lint_repo.py` | 0 | `Ran 16 tests` + `OK` |
| `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` | 0 | `doc_structure_check_ok: <N> tracked doc(s), 0 ERROR, <M> WARN` |
| `CCL_SKILL_BASE_REF=origin/main make test` | 0 | `alias_audit_ok`, `r0_status=private-ok` |
| `cd packages/ccl-skills-npm && npm ci && npm test` | 0 | `shipped-doc-lint-repo.test.mjs` 5 pass |

The counts are from the recorded run and grow as tests are added.

The first two depend only on files in the reviewed diff, so anyone can rerun them. The third needs the maintainer's private alias file, a list of private names that must not appear in the repository, so **a reviewer cannot verify it independently**. Its two expected lines mean that the search for those names ran and found none.

## A test that the package contains the scanner

The review and the challenge (a second review that tries to break the change) both asked for this. Running a build by hand and pasting the result into an evidence file cannot be repeated: if packaging drops the file again tomorrow, every test and gate stays green. That is exactly what happened in 058, where the checks showed that the script was correct and nothing showed whether it was shipped.

`packages/ccl-skills-npm/test/shipped-doc-lint-repo.test.mjs` closes the gap. It is part of `npm test`, whose first step is `npm run build`, so `dist/` exists when it runs. The `npm-packages` job runs it in CI. It has five assertions: both required files are in dist, and **the copy of the script in dist** handles a clean repository, a repository with an ERROR, a consumer's own `tests/` directory that must not be skipped, and an upper-case file extension.

**Proof that it can fail:** deleting `dist/.../doc-lint-repo.py` turned all 5 red; restoring it turned them green.

## Tried on repositories without the skill

This was the purpose of the change. The moved script ran on three new `git init` repositories that do not contain the skill:

| Scenario | Expected | Observed |
| --- | --- | --- |
| Clean, including one `.MD` file | rc=0 | rc=0, `2 tracked doc(s), 0 ERROR` |
| With an ERROR | rc=1 | rc=1, naming `WCAG-131-TABLE` |
| Defect in a file with an upper-case extension | rc=1 | rc=1, naming `WCAG-131-TABLE` |

## Mutations: 17/17

All fifteen mutations of 058 ([listed there](../doc-structure-gate-2026-08-26/REPLAY.md)) were kept and checked again. Two are new: **the exclusion is hard-coded to this repository's path**, and **the linter is again looked up in the scanned repository**. Each one turned the suite red. After each, the script was restored and the baseline was confirmed green.

The new test `test_consuming_repo_excludes_nothing_and_still_works` puts a **real document** at `skills/tighten-doc/scripts/tests/their-own-doc.md` (not committed; the test creates it) in the scanned repository. With a hard-coded exclusion the document is skipped and the check wrongly passes. With the derived one it is scanned and the check fails with rc=1, as it should.
