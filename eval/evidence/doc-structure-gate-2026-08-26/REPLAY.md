# The document structure gate: evidence you can rerun

> **The paths moved in round 059.** The scanner and its tests went from the root `scripts/` directory into the skill, as
> `skills/tighten-doc/scripts/doc-lint-repo.py` and `test_doc_lint_repo.py`.
> The root `scripts/` directory is not part of the npm package, so the gate recorded here **was not shipped** at the time:
> whoever installed the package got the 17 lines that described the gate and not the gate. The commands below keep the paths
> of that time as a historical record, and "(absent)" marks a path that no longer exists. To rerun them, use the new paths; the acceptance record is in
> the [REPLAY of round 059](../doc-lint-repo-ship-2026-08-26/REPLAY.md).

**Something counts as evidence only if others can rerun it.** A reviewer receives only the diff, so everything below refers to tracked files in that diff that they can run.

## Three commands and expected results

| Command | Expected exit code | Expected lines |
| --- | --- | --- |
| `python3 scripts/test_check_doc_structure.py` (absent) | 0 | `Ran 15 tests` + `OK` |
| `python3 scripts/check-doc-structure.py .` (absent) | 0 | `doc_structure_check_ok: <N> tracked doc(s), 0 ERROR, <M> WARN` |
| `CCL_SKILL_BASE_REF=origin/main make test` | 0 | `alias_audit_ok`, `r0_status=private-ok` |

The first two depend **only on files in the reviewed diff**: the checker, the tests and the linter it calls. The third needs the maintainer's private alias file, a list of private names that must not appear in the repository. Its two expected lines mean that the search for those names ran and found none. It passed locally, but **a reviewer cannot verify it independently**, and it is not counted as verified.

## What the documents looked like before the gate landed

These numbers decided which findings block and which only warn.

| Scope | Documents | ERROR | WARN | Time |
| --- | --- | --- | --- | --- |
| Tracked, fixtures excluded | 481 | 0 | 75 | 0.15s |
| Fixture directory (`skills/tighten-doc/scripts/tests/`) | 13 | 2 | 9 | — |

The 2 ERRORs in the fixtures are there on purpose. Excluding the directory is therefore necessary: otherwise the gate would stay red forever on the inputs that prove the checker works.

## Mutations: 15/15

Each mutation below was applied to `scripts/check-doc-structure.py` (absent). Each must turn the suite red, and each was then reverted and the baseline confirmed green. The checker reads the linter's closing line, `Total: <n> ERROR, <n> WARN`, and compares it with the linter's exit code, which may be 0, 1 or 2.

1. The exclusion is loosened to a substring match.
2. The exclusion excludes everything.
3. The exclusion does nothing.
4. The file extension is case-sensitive again.
5. The list of files goes back to `git ls-files '*.md'`.
6. The exit code is no longer compared with the `Total` line.
7. That comparison is inverted.
8. An ERROR still returns 0.
9. An exit code other than 0, 1 or 2 is accepted.
10. The guard against an empty scope is removed.
11. A missing `Total` line is no longer an error.
12. The success line omits the number of documents.
13. The success line omits the number of WARNs.
14. A missing linter does not fail the check.
15. A git failure is treated as an empty list.

To repeat one, make the change in that file and run the first command: it should fail, and pass again once the file is restored.

## Three assertions that would have passed without testing anything

1. **The exclusion was tested in one direction only.** The document with the defect was at a path without `tests/`. When the prefix was loosened to a substring match, only a clean document was dropped, so the verdict did not change and the test stayed green, although its comment said it covered both directions. Found by a mutation.
2. **The WARN test looked for fixed text**: `WARN` and `non-blocking`, which are always in the success line. Adding a count showed that the fixture **produced no WARN at all**, so the test had checked nothing. Found by the challenge, a second review that tries to break the change.
3. **The test for a directory without git looked only for a general word**, so it could not tell a git failure from the empty-scope guard catching an empty list. Found by the only mutation that the suite did not catch. The test now looks for `git ls-files exited`, and the mutation turns it red.

All three asserted something that is always in the output instead of something that changes with the defect.
