# Checks of the evolution plan

The candidate merged into `main` was PR #310, branch head `b8c022e2`, merge commit `dc4279a8`. It changed only documents under `specs/oss-evolution-plan/`.

## External review receipts

`skills/code-review/scripts/review_diff.py` produced every receipt, and each is stored unchanged. The reviewer was Codex; the implementer's model family was claude.

| Receipt | Mode | Candidate head | Baseline | First 12 digits of the candidate digest | Findings |
| --- | --- | --- | --- | --- | --- |
| [review-1.json](review-1.json) | review | `5ad28934` | `bc158a94` | `26bdf15441a1` | 20 (7 P1, 10 P2, 3 P3) |
| [challenge-1.json](challenge-1.json) | challenge | `25d93b3e` | `bc158a94` | `d4674c5362a1` | 10 (2 P1, 7 P2, 1 P3) |
| [delta-1.json](delta-1.json) | review, incremental | `0b306c5f` | `25d93b3e` | `1434667f660b` | 11 (9 P2, 2 P3) |
| [review-2.json](review-2.json) | review of section 9 | `d3064266` | `0b2a159c` | see receipt | 8 (5 P2, 3 P3) |
| [challenge-2.json](challenge-2.json) | challenge of section 9 | `4e13dc64` | `0b2a159c` | see receipt | 5 (4 P2, 1 P3) |
| [delta-2.json](delta-2.json) | review of section 9, incremental | `9f634012` | `4e13dc64` | see receipt | 8 (6 P2, 2 P3) |

[plan-review.md](plan-review.md) says what was done about the findings. Commit `b8c022e2`, made after the last incremental review, has no external receipt; the same file says what it rests on.

## Local checks of `b8c022e2`

Command: `CCL_BROAD_TEST_REASON=repo-required make -k test` (`-k` goes on after a failure), under umask 022, with a local test virtualenv that has pytest first in `PATH`.

- The regression-fast lane passed (`regression_fast_lane_ok: 48 suites`), and so did the code-review lane (`review_gate_tests_ok`, `review_client_order_tests_ok`, `code_review_identity_tests_ok`, and both legs of the abort-leak suite, which checks that stopping a review leaves no process behind).
- `test-repo-gates` failed in one test. `test_bridge_never_spawns_a_process_or_opens_a_socket` in `eval.test_skill_effectiveness_bridge` expects mode `0o644` on `eval/skill-effectiveness/bridge.py` and found `0o600`. The working copy had been checked out under umask 0077, while Git records `100644`.
- As a control, `git archive HEAD` unpacked under umask 022 gives mode 644, and `python3 -m unittest eval.test_skill_effectiveness_bridge` passes all 24 tests there.
- With the mode set back to `0644` (same content, no change in `git status`), `make test-repo-gates` ran again and exited with 0.

## Other checks

- `scripts/check-spec-references.py`, `scripts/check-public-sanitization.py`, `skills/skill-extraction-workflow/scripts/check-ccl-skills.sh` and `git diff --check` passed.
- The private R0 audit, a check for leaked private names run through `check-ccl-skills.sh`, printed `r0_status=private-ok` and said that the range had no new lines. It does not scan `specs/`, so it is not a leak audit of these documents.
- The scan for secrets in text sent to a reviewer (`review_gate.scan_egress_secrets` on `git diff origin/main`) found none.
- `skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py` on the commits, the branch name and the PR title and body, which must not contain session or model metadata: `shared_git_surface_gate_ok`.

## CI

All 8 checks of PR #310 passed: `repository-gates`, `regression-fast`, `regression-heavy`, `code-review-regressions-1/2`, `code-review-abort-leak-1/2`, `npm-packages`.
