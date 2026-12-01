# Validation

Candidate: the round commit `2750622` (code, tests, skill text and evidence);
review records and this file are added afterwards as non-executable records.

## Commands on the candidate

| Command | Result |
| --- | --- |
| `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` with the private alias audit | `ccl_skill_check_clean_ok`, `r0_status=private-ok` |
| `python3 -m unittest hooks.test_proposed_next` | 81 tests OK (8 `CodexCodeModeTests`) |
| `python3 -m unittest hooks.test_skill_loading` | 63 tests OK |
| `python3 -m unittest hooks.test_host_input` | 41 tests OK |
| `bash skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` | ok (section 8b pins) |
| `git diff --check` | clean |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main` | ok |

## Local lanes on the candidate

Run with the test virtual environment on `PATH`, `umask 022` and
`CCL_BROAD_TEST_REASON=repo-required`.

| Lane | Result |
| --- | --- |
| `make test-repo-gates` | exit 0 |
| `make test-regressions-fast` | exit 0, `test_check_ccl_regressions_fast_ok` |
| `make test-code-review-1` | exit 0, `code_review_shard_1_ok` |
| `make test-code-review-2` | exit 0, `code_review_shard_2_ok` |
| `make test-code-review-abort-leak-1` (in a user and PID namespace) | exit 0, `review_gate_abort_leak_ok` |
| `make test-code-review-abort-leak-2` (in a user and PID namespace) | exit 0, `review_gate_abort_leak_ok` |
| `test_check_ccl_regressions.sh --heavy-only` | exit 0, `test_check_ccl_regressions_heavy_only_ok` |

The abort-leak segments run inside a namespace because this host's session
manager adopts orphaned processes, which the segment expects PID 1 to do.

## Evidence files

| File | What it shows |
| --- | --- |
| `red-baseline.txt` | new hook cases fail on the base hooks |
| `red-review-fixes.txt` | review-fix cases fail on `ff6c237` |
| `red-challenge-fixes.txt` | challenge-fix cases fail on `8f93eb4` |
| `red-delta-fixes.txt` | delta-fix case and pin fail on `36bd454` |
| `mutation-walk.md` | twenty applied mutations, each failing its owning tests |
| `push-limit-pins.md` | per-file pin sensitivity for the push-limit texts |
| `replay.md` | private replay of four real Codex code-mode stops |

## External passes

| Pass | Reviewed commit | Result | Record |
| --- | --- | --- | --- |
| Review | `ff6c237` | findings: 1 P1, 10 P2 | `reviews/review-1.json`, `reviews/review-1-dispositions.md` |
| Challenge | `8f93eb4` | findings: 1 P1, 4 P2 | `reviews/challenge-1.json`, `reviews/challenge-1-dispositions.md` |
| Delta review | `36bd454` | findings: 5 P2 | `reviews/delta-1.json`, `reviews/delta-1-dispositions.md` |

The reviewed commits are local candidates that were folded into the round
commit before pushing. The delta review was the last external pass. Its findings were settled with
tests that fail on `36bd454`, an extra mutation and source evidence. No P0 or
P1 remains open.

## Not run

- No live Codex session has run the new hook; see `replay.md`.
