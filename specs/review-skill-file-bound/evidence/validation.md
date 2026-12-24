# Checks

These checks ran on the tree of commit 82651fb. This file is the only content added after it.

| Check | Environment | Result |
| --- | --- | --- |
| `CCL_BROAD_TEST_REASON=repo-required CCL_SKILL_BASE_REF=origin/main make test` | Linux, full-history clone with the release tags | Passed |
| `test_check_ccl_regressions.sh --heavy-only` | Same | Passed, 9 suites |
| `bash skills/code-review/scripts/test_review_gate.sh` | macOS | 310 passed |
| `python3 scripts/check-public-sanitization.py .` | macOS | Passed |
| `check_review_evidence_present.py`, after fetching the target branch | macOS | Passed: 2 reviews, 1 challenge |
| `shared_git_surface_gate.py --base-ref origin/main` | macOS | Passed |
| Mutation: every read is given the whole package limit instead of what is left of it | A copy of the controller | The new case fails: it records the package limit three times, and the oversized package gets a hash |

Three runs were invalid because of the environment and are not counted. The full lane (`make test`) stopped twice in suites unrelated to this change, once because the clone had no release tags and once because it was a shallow clone. The first `--heavy-only` run failed in a suite that clones the repository again and found no merge base, because the clone had no local `main` branch. After the clone was fixed, both commands were run again and passed.

The full lane could not pass on macOS then, for a reason that was already on the unchanged `main` and had nothing to do with this change (this record does not name it), so it ran on Linux.
