# Checks

The code candidate is the tree of commit 82651fb. This file is the only content added after it.

| Check | Environment | Result |
| --- | --- | --- |
| `CCL_BROAD_TEST_REASON=repo-required CCL_SKILL_BASE_REF=origin/main make test` | Linux, full-history clone with the release tags | Passed |
| `test_check_ccl_regressions.sh --heavy-only` | Same | Passed, 9 suites |
| `bash skills/code-review/scripts/test_review_gate.sh` | macOS | 310 passed |
| `python3 scripts/check-public-sanitization.py .` | macOS | Passed |
| `check_review_evidence_present.py`, after fetching the target branch | macOS | Passed: 2 reviews, 1 challenge |
| `shared_git_surface_gate.py --base-ref origin/main` | macOS | Passed |
| Mutation: every read uses the whole package limit | A copy of the controller | The new case fails: it records the package limit three times, and the oversized package gets a hash |

Three runs were invalid because of the environment and are not counted. The full lane stopped twice in suites unrelated to this change, once because the clone had no release tags and once because its history was shallow. The first heavy run found no merge base in a suite that clones again, because the clone had no local `main` branch. After fixing all three, each was run again once and passed.

The full lane could not pass on macOS then. The reason was already on the unchanged `main` and had nothing to do with this change, so it ran on Linux.
