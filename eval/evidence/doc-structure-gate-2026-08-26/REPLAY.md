# The document structure gate: evidence you can rerun

> **The paths moved in round 059.** The scanner and its tests went from the root `scripts/` directory into the skill, as
> `skills/tighten-doc/scripts/doc-lint-repo.py` and `test_doc_lint_repo.py`.
> The root `scripts/` directory is not part of the npm package, so the capability recorded here **could not be shipped** at the time:
> whoever installed the package got the 17 lines that described the gate and not the gate. The commands below keep the paths
> of that time as a historical record. To rerun them, use the new paths; the acceptance record is in the REPLAY of round 059.

**Something counts as evidence only if others can rerun it.** The frozen review packet contains only the diff, so everything below refers to tracked files in the package that a reviewer can run.

## Three commands and expected results

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `python3 scripts/test_check_doc_structure.py` (absent) | 0 | `Ran 15 tests` + `OK` |
| `python3 scripts/check-doc-structure.py .` (absent) | 0 | `doc_structure_check_ok: <N> tracked doc(s), 0 ERROR, <M> WARN` |
| `CCL_SKILL_BASE_REF=origin/main make test` | 0 | `alias_audit_ok`, `r0_status=private-ok` |

The first two depend **only on files in the package**: the checker, the tests and the linter it calls are all in the diff. The third needs the maintainer's private alias file. It passed locally but **cannot be verified independently from the package**, and it is not counted as verified.

## What the documents looked like before the gate landed

These numbers decided which findings block and which only warn.

| Scope | Documents | ERROR | WARN | Time |
| --- | --- | --- | --- | --- |
| Tracked, fixtures excluded | 481 | 0 | 75 | 0.15s |
| Fixture directory (`skills/tighten-doc/scripts/tests/`) | 13 | 2 | 9 | — |

The 2 ERRORs in the fixtures are there on purpose. Excluding the directory is therefore necessary: otherwise the gate would stay red forever on the inputs that prove the checker works.

## Mutations: 15/15

Each mutation below was applied to `scripts/check-doc-structure.py` (absent). Each must turn the suite red, and each was then reverted and the baseline confirmed green.

1. The exclusion is loosened to a substring match.
2. The exclusion excludes everything.
3. The exclusion does nothing.
4. The file extension is case-sensitive again.
5. The list of files goes back to `git ls-files '*.md'`.
6. The exit code is no longer checked against the summary.
7. That check points the wrong way.
8. An ERROR still returns 0.
9. The range of the exit code is not checked.
10. The guard against an empty scope is removed.
11. The guard on parsing the total line is removed.
12. The ok line does not report the number of documents.
13. The ok line does not report the number of WARNs.
14. A missing linter is let through.
15. A git failure is treated as an empty list.

To repeat one, apply it to that file and run the first command: it should turn red, and green again once the file is restored.

## Three assertions that would have passed without testing anything

1. **The exclusion was tested in one direction only.** The document with the defect was at a path without `tests/`. When the prefix was loosened to a substring match, only a clean document was dropped, so the verdict did not change and the test stayed green, although its comment said it covered both directions. Found by a mutation.
2. **The WARN test looked for fixed text**: `WARN` and `non-blocking`, which are always in the success line. Adding a count showed that the fixture **produced no WARN at all**, so the test had checked nothing. Found by the challenge.
3. **The test for a directory without git looked only for a general token**, so it could not tell a git failure from the empty-scope guard catching an empty list. Found by a mutation, the only one that passed wrongly. It now looks for `git ls-files exited` and turns red.

All three asserted something that is always in the output instead of something that changes with the defect.
