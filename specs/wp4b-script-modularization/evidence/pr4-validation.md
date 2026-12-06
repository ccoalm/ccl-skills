# WP-4b PR 4 validation: `review_gate.py` part 3

Base: `origin/main` at `6cd9f1e`. Every row records a command that was actually run and its exit status. The Python 3.12 test virtual environment and the Python 3.14 one both come from `requirements-test.txt`. Scratch scripts named here were not committed.

Commits: `0a86d74` retires the controller's `--review-lane extraction`; `8fea012` moves the code into the two parts. Both are on the branch before squashing; the squashed commit's tree is the one the final sections cite.

## 1. Measurement (on `6cd9f1e`)

| Command | Result |
| --- | --- |
| `wc -l` and `wc -c` on `skills/code-review/scripts/review_gate.py` | 4,318 lines, 183,610 bytes, rc=0 |
| an AST walk over `review_gate.py` listing each top-level name, its line range and size, and the controller and part names each moved function reads (scratch script, not committed) | the boundaries and the "names used" headers of the plan's PR 4 section, rc=0 |
| the same walk over the default arguments and decorators of the moved functions and over every top-level statement of `review_gate.py` (scratch script, not committed) | no moved name is read at import time and every default is a literal, rc=0 |

After `0a86d74` `review_gate.py` is 182,162 bytes. After `8fea012` it is 3,312 lines and 138,095 bytes, `review_gate_plan.py` 699 lines and 31,606 bytes, and `review_gate_result.py` 344 lines and 14,828 bytes.

## 2. Baseline (on `6cd9f1e`)

A scratch suite runner (not committed) ran the suites on a `git archive` copy of `6cd9f1e` committed into a fresh repository outside the worktree. "ok lines" counts the lines a suite prints for passing checks, by the same pattern on both revisions.

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate.sh` | rc=0, 340 ok lines |
| `bash skills/code-review/scripts/test_review_client_order.sh` | rc=0, 92 ok lines |
| `bash skills/code-review/scripts/test_review_diff.sh` | rc=0, 1 ok line |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | rc=0, 5 ok lines |
| `bash skills/code-review/scripts/test_update_review_plan_intent.sh` | rc=0, 1 ok line |
| `bash skills/code-review/scripts/test_code_review_identity.sh` | rc=0, 25 ok lines |
| `python3 skills/code-review/scripts/test_review_client_compat.py` | rc=0, 24 tests |
| `python3 skills/code-review/scripts/test_review_receipt.py` | rc=0, 27 tests |
| `python3 skills/code-review/scripts/test_abort_leak_readiness.py` | rc=0, 2 tests |
| `python3 skills/code-review/scripts/test_codex_packet.py` | rc=0, 65 tests |
| `python3 -m pytest -q hooks/test_skill_loading.py -k HazardHelper` | rc=0, 4 passed |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | rc=0, 1 ok line |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | rc=0, 15 passed |

## 3. Plan review

`review_diff.py --mode review` on `9b084de` against `6cd9f1e` returned `findings` from `codex`, rc=1 (findings), 254 s. The receipt is `reviews/pr4-plan-review.json`. The plan's PR 4 section records each finding and its disposition; the two that changed the work were the retired extraction lane (retired first instead of moved) and the redact cases (widened to every part).

## 4. Lane retirement, RED then GREEN

| Command | Result |
| --- | --- |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` with the new refusal cases, on the unchanged controller | rc=1: the controller ran the lane to reviewer selection (`no_independent_reviewer_available`) instead of refusing it |
| `bash skills/code-review/scripts/test_review_gate.sh` with the new refusal check, on a copy of the same tree | rc=1, 339 ok lines and one failure: the refusal check |
| the same two suites on a `git archive` copy of `0a86d74` | recorded in section 10 |

## 5. Move, RED then GREEN

A scratch probe runner (not committed) extracts one Python probe from `test_review_gate.sh` and runs it against a copy of `skills/code-review/scripts`, as the suite does.

| Command | Result |
| --- | --- |
| the split-boundary probe (`controller_parts_probe`) with the two new parts in `EXPECTED_PARTS`, on `0a86d74` | rc=1: `CONTROLLER_PARTS` lacks the new parts |
| the scratch move script (not committed), which cuts each region by its AST names and the comment lines directly above, and refuses a region with any other top-level name | rc=0 |
| the split-boundary, partial-install (`controller_part_install_probe`) and open-once (`file_input_race_probe`) probes on the moved tree | rc=0 each, under Python 3.12.13 and 3.14.5 |
| `python3 skills/code-review/scripts/test_review_receipt.py` | rc=0, 27 tests |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | rc=0, 15 passed |
| `python3 scripts/check-repo-hygiene.py .` | `repo_hygiene_ok`, rc=0 |

## 6. Byte identity

A scratch check (not committed) took each moved range of `review_gate.py` at `0a86d74` (lines 1133–1484 and 3242–3570 for the plan part; 338–353, 934–1130, 3129–3140 and 3148–3239 for the result part), confirmed that each appears once, unchanged, in its part, and that the controller equals the `0a86d74` file minus those ranges plus 31 added lines, all of them `CONTROLLER_PARTS` entries: `byte_check_ok`.

## 7. Killing-mutation walk

A scratch mutation runner (not committed) copied `skills/code-review/scripts` into a fresh directory per case, applied one mutation, and ran the named checks there through the probe runner from section 5. Each cell is the exit status and, for a failure, the last assertion line.

| Case | Check | Result |
| --- | --- | --- |
| control (unmutated) | split boundary, partial install, open-once, `test_review_receipt.py OneWriter` | rc=0 each |
| M1: `record_local_review` copied back into `review_gate.py` | split boundary | rc=1, `AssertionError: ['record_local_review']` |
| M2: `_validate_chain_succession` copied back | split boundary | rc=1, `AssertionError: ['_validate_chain_succession']` |
| M3: the plan part gains `_EXTRA_PART_NAME` | split boundary; partial install | rc=1, the load rolled back (`scan_egress_secrets` missing); rc=1, the reason names a binding the plan part does not own |
| M4: a `read_text` call in the result part | open-once | rc=1, `('review_gate_result.py', [('read_text', 140)])` |
| M5: the result part dropped from `CONTROLLER_PARTS` | split boundary | rc=1, the table differs from `EXPECTED_PARTS` |
| M6: `emit` moved into the result part, with the table and `EXPECTED_PARTS` updated to match | split boundary; partial install | rc=0; rc=1, a missing part ends in a traceback with exit 1 |
| M7: `def write_receipt` added to the result part | `OneWriter` | rc=1, `write_receipt` found in `review_gate_result.py` |
| M8: `local_review_anchor` binds `git_output` as a default argument | split boundary | rc=1, `moved code did not reach the replaced git_output` |
| restoring `--review-lane` | both refusal checks | the RED runs in section 4 are this case: the option is present on `6cd9f1e` |

The first M1 and M2 attempts produced a syntax error in the mutated copy, because the scratch extractor cut a function at its multi-line signature. The extractor now uses AST line ranges; the rows above are the reruns.

## 8. Package

| Command | Result |
| --- | --- |
| in a committed `git archive` copy of `8fea012`: `npm ci`, `npm run build` and `npm pack` in `packages/ccl-skills-npm`, then `tar -xzf` into an empty scratch directory | rc=0 each; the extracted `skills/code-review/scripts` holds all six `review_gate` parts; tarball sha256 prefix `d1672bb375c1ce40` |
| a `python3 -I -B -c` driver (not committed) loading the extracted `review_gate.py` through `importlib.util.spec_from_file_location` | Python 3.12.13 and 3.14.5: `_CONTROLLER_PART_ERROR` is `None`, 6 parts, 113 listed names all bound, functions from the six part files, and `--help`'s description equals the controller's docstring |

## 9. External review of `8fea012`

`extraction_review_gate.sh --mode review` (`--implementer-family claude`, base `6cd9f1e`) returned `findings` from `codex`, rc=1 (findings), 183 s. The candidate was committed with no untracked file; `git diff --binary 6cd9f1e` measured 147,985 bytes. The receipt is `reviews/pr4-review.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | With `review_gate_result.py` missing, the egress names roll back and `review_diff.py` fails while redacting a finding, with no result. | Not adopted: this is the all-or-nothing loading the PR 2 section records ("an importer that reads a moved name gets an `AttributeError`"). `review_diff.py` `entry()` maps any unexpected error to exit 2, never a verdict, so a broken install never passes; the redact cases now cover every part. |
| P2 | A part may bind a listed name to a non-callable (`resolve_challenge_index = None`). | Not adopted here: the loader gap recorded under the PR 3 Follow-ups, which needs a per-name kind rule in `CONTROLLER_PARTS`. The new parts inherit it unchanged. |
| P2 | The register rows point to this file, which did not exist, and no review receipt was committed. | Accepted: this file and the receipts. |
| P2 | Measuring `git diff --binary` misses untracked files the runner sends. | Accepted: the plan now requires a committed candidate with no untracked file before measuring. |
| P3 | `staged-review-contract.md` said every controller run needs a challenge, hiding the wording-only waiver. | Accepted: it now names the wording-only single review as the one exception; the register row says the same. |
| P3 | The `--help` check passes if `--help` exits 2 with usage. | Accepted: the check requires exit 0 and the controller's description. |

## 10. Lane retirement GREEN (on `0a86d74`)

The scratch runner ran both suites on a `git archive` copy of `0a86d74` committed into a fresh repository.

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate.sh` | rc=0, 340 ok lines (the refusal check replaced the lane probe one for one) |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | rc=0 |

A first GREEN attempt copied the worktree while the move's test edits were being written, so its copy held the new `EXPECTED_PARTS` beside the unmoved controller and failed the split-boundary probe; the archive run above replaced it.

## 11. Adversarial challenge of `f9facb3`

`f9facb3` carries the review fixes. `extraction_review_gate.sh --mode challenge` (`--implementer-family claude`, base `6cd9f1e`, a `--focus` on call-time name resolution, partial installs, the lane removal, probe false negatives, the receipt write and bounded reads, packaging and Python 3.14) returned `findings` from `codex`, rc=1 (findings), 202 s. The candidate was committed with no untracked file (`git status --porcelain --untracked-files=all` empty). The receipt is `reviews/pr4-challenge.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A missing `review_gate_result.py` stops `review_diff.py` from redacting a finding. | Not adopted, as in section 9: a run with a finding exits 2 without recording it, never a pass, by the all-or-nothing rule; a clean answer never redacts and still passes, since the diff-first runner uses no other controller code. The decoupling it points at (read the patterns from the egress part alone) changes `review_diff.py`; it is recorded under the plan's PR 4 Follow-ups. |
| P2 | A part may bind a listed name to a non-callable. | Not adopted, as in section 9: the recorded PR 3 follow-up. |
| P2 | The controller digest rereads the part files rather than hashing the bytes that ran, so a part replaced mid-run is hashed as the new code. | Not adopted: the gap the PR 2 section records for every controller file ("the digest reads the files again rather than hashing the bytes that ran"). Each new part is one more file an installer can replace on its own, so the split adds ways to reach the race, not a new race. |
| P3 | `git status --porcelain` hides untracked files under `status.showUntrackedFiles=no`. | Accepted: the plan now measures with `--untracked-files=all`. |

The accepted fix changes the plan only; the delta pass in section 12 covers it.

## 12. Delta review of `4b7acb2` (base `f9facb3`)

`extraction_review_gate.sh --mode review` (`--implementer-family claude`, base `f9facb3`, the fixed challenge finding quoted in `--intent`) returned `findings` from `codex`, rc=1 (findings), 80 s, over three changed files. The receipt is `reviews/pr4-delta.json`. This was the last external pass; each finding was settled from the source and the text below, with no code change.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P3 | The exit-2 claim for a missing part holds only for runs with a finding; a clean answer passes. | Accepted: `review_diff.py` `redact()` is the one reader of the patterns and runs only on findings (`_secret_patterns` is called from `redact`). The plan's follow-up and section 11 now say both outcomes. |
| P3 | Replacing only one part file is a new way to reach the digest race. | Accepted as wording: section 11 says the split adds ways to reach the recorded race, not a new race. |
| P3 | Section 12 was cited but absent. | Accepted: this section. |

## 13. Candidate parity, and a regression the review passes missed

The suite runner from section 2 ran on a copy of the worktree after the move (code equal to `8fea012`).

| Suite | `6cd9f1e` | Candidate |
| --- | --- | --- |
| `test_review_gate.sh` | rc=0, 340 ok lines | rc=0, 340 ok lines |
| `test_review_client_order.sh` | rc=0, 92 | rc=0, 92 |
| `test_review_diff.sh` | rc=0, 1 | rc=0, 1 |
| `test_review_gate_fixture_reuse.sh` | rc=0, 5 | rc=0, 5 |
| `test_update_review_plan_intent.sh` | rc=0, 1 | rc=0, 1 |
| `test_code_review_identity.sh` | rc=0, 25 | rc=1, 24: "client order uses the provider-neutral local variable" |
| `test_review_client_compat.py` | rc=0, 24 tests | rc=0, 24 tests |
| `test_review_receipt.py` | rc=0, 27 tests | rc=0, 27 tests |
| `test_abort_leak_readiness.py` | rc=0, 2 tests | rc=0, 2 tests |
| `test_codex_packet.py` | rc=0, 65 tests | rc=0, 65 tests |
| `hooks/test_skill_loading.py -k HazardHelper` | rc=0, 4 passed | rc=0, 4 passed |
| `test_extraction_review_gate.sh` | rc=0, 1 | rc=0, 1 |
| `scripts/test_check_repo_hygiene.py` | rc=0, 15 passed | rc=0, 15 passed |

The identity check grepped `review_gate.py` alone for `CODE_REVIEW_CLIENT_ORDER`; its last occurrence there was in `composite_base`, which moved to `review_gate_result.py`. The fix (`49a0426`, then `070e978` after the delta in section 14) reads the controller plus exactly the files `CONTROLLER_PARTS` names, and fails when any of them cannot be read. In a scratch copy (not committed): the legacy name added to a part, rc=1 on the check; a part made unreadable, rc=1; an unregistered `review_gate_backup.py` holding the legacy name, the check passes. After the fix the suite gives rc=0, 25 ok lines. The plan's 4b notes now list the two remaining checks that read `review_gate.py` alone.

## 14. Second delta review of `49a0426` (base `45fd179`)

The identity fix is a test change after the first delta, so it got its own pass: `extraction_review_gate.sh --mode review` (`--implementer-family claude`, base `45fd179`) returned `findings` from `codex`, rc=1 (findings), 82 s. The receipt is `reviews/pr4-delta2.json`. Both findings were fixed in `070e978` and closed with the scratch cases in section 13, each failing before the fix and behaving as stated after it:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P3 | A glob over `review_gate_*.py` reads files the controller never loads. | Accepted: the list comes from `CONTROLLER_PARTS`; the unregistered backup case now passes. |
| P3 | An unreadable part makes the negative grep exit 2, which `!` counts as success. | Accepted: the check requires grep's exit 1 for the legacy name; the unreadable case now fails. |

## 15. Local failures that are baseline

| Check | Base `6cd9f1e` | Candidate | Reading |
| --- | --- | --- | --- |
| `bash skills/code-review/scripts/test_review_diff.sh` under the Python 3.14 venv | attempted: `bash skills/code-review/scripts/test_review_diff.sh` rc=1, 51 failures, all in the dsh cases | rc=1, the same 51 | identical on both trees; under the 3.12 venv the suite passes on both (section 13); the CI jobs run it on main green |
| `python3 -m unittest eval.test_skill_effectiveness_trial.TrialFoundationTest.test_trial_artifact_is_hash_bound_atomic_and_resumable` (session umask 0077) | attempted: the same command, rc=1, "ValueError not raised" | rc=1, the same failure inside `make test-repo-gates` | a known host-environment failure under umask 0077; a fresh CI checkout does not hit it |

## 16. Candidate before the rebase

Before the rebase in section 17 the branch was two commits on `6cd9f1e`: `04ef844` (code, tests, docs, register rows and plans) and `b26990c` (this evidence). Their tree equals the unsquashed branch's last commit plus one change made after the second delta: the identity check's helper was renamed because the private R0 audit matched a word in its name. The renamed suite gives rc=0, 25 ok lines.

A scratch lane runner (not committed) ran each lane in a separate worktree of `b26990c` with `CCL_BROAD_TEST_REASON=repo-required` and `CCL_SKILL_BASE_REF=origin/main`; `HEAD` stayed `b26990c` and the worktree stayed clean from start to end.

| Lane | Python 3.12.13 test venv | Python 3.14.5 venv from `requirements-test.txt` |
| --- | --- | --- |
| `make test-repo-gates` | umask 0077: rc=2, the one failure is the eval permission test of section 15; rerun under umask 022: rc=0 | covered by the CI `repository-gates` job |
| `make test-regressions-fast` | rc=0 | rc=0 |
| `make test-code-review-1` | rc=0, 11 suites | rc=2: the one failing suite is `test_review_diff.sh`, its 51 dsh cases, the base failure of section 15; the other 10 suites pass |
| `make test-code-review-2` | rc=0, 10 suites | rc=0, 10 suites |
| `make test-code-review-abort-leak-1` under `unshare --user --map-current-user --pid --fork --mount-proc` | rc=0 | rc=0 |
| `make test-code-review-abort-leak-2` under the same `unshare` | rc=0 | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0 | covered by the CI `regression-heavy` job |

From the branch worktree on `b26990c`:

| Command | Result |
| --- | --- |
| `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .` | rc=0, `skill_count_ok` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base "$(git merge-base origin/main HEAD)"` after `git fetch` | rc=0, `review_evidence_present_ok: 4 review, 1 challenge` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main --pr-text-file` with the exact PR text | rc=0 |
| `check-ccl-skills.sh` with the private R0 audit | rc=0, `ccl_skill_check_clean_ok` |
| `git diff --check origin/main HEAD` | rc=0 |

## 17. Rebase onto `802af4d` and the final passes

`main` advanced to `802af4d` (#280, slice 8f, specs only). The branch was rebased onto it; the one conflict was the slice table in `specs/review-runner-convergence/plan.md`, where #280 added the 8f row above the slice 9 row this PR rewrites, resolved by keeping both rows. #280 changed a file this diff touches, so the earlier passes no longer covered the result.

`extraction_review_gate.sh --mode review` over the whole rebased candidate (base `origin/main`, `--implementer-family claude`) returned `findings` from `codex`, rc=1 (findings), 258 s; `git diff --binary origin/main` measured 193,058 bytes with no untracked file. The receipt is `reviews/pr4-final-review.json`. It was the sixth conclusive pass, so the review continuation checkpoint applies: three of its findings repeat sections 9 and 11 (redaction with a missing part, a non-callable binding, the digest rereading part files). They are pre-existing loader gaps that hold for every part since PR 2 and are recorded follow-ups; they are kept out of this move rather than patched again here.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A missing `review_gate_result.py` stops `review_diff.py` redacting a finding. | Not adopted: as sections 9 and 11. |
| P2 | A part may bind `resolve_challenge_index` to a non-callable. | Not adopted: as sections 9 and 11. |
| P2 | `mapfile` is absent from the macOS system Bash 3.2. | Accepted: the identity test reads the part list with a `while read` loop. |
| P3 | The digest rereads part files rather than the bytes that ran. | Not adopted: as section 11. |
| P3 | An external diff driver can shrink `git diff --binary`. | Accepted, then narrowed by the delta below. |
| P3 | No validation for the conflict-resolved candidate. | Accepted: this section. |

The delta pass over those fixes (base `d3a1877`, the two fixed findings quoted in `--intent`) returned `findings` from `codex`, rc=1 (findings), 124 s; the receipt is `reviews/pr4-delta3.json`. It was the last external pass. Both findings were settled from source and a run:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P3 | An exported `TMOUT` can time the `read` loop out. | Accepted: the test unsets `TMOUT`; with `TMOUT=1` exported the suite gives `code_review_identity_tests_ok`. |
| P3 | `--binary --no-textconv` counts bytes the runner never sends. | Accepted: the plan measures `git diff --no-ext-diff --no-textconv <base>`, the command `review_diff.py` sends its reviewer (`review_diff.py` line 251); for this candidate that is 193,401 bytes. |

In a scratch copy (not committed), the rewritten identity check passes on the tree and fails with the legacy name in a part, with a part unreadable, and with `CONTROLLER_PARTS` renamed away; an unregistered `review_gate_backup.py` is ignored.

Packet sizes: every external pass above read under 200,000 bytes, the largest 193,401 (section 17). After the last receipts were added the pull request's whole diff is 203,383 bytes: 152,165 for the code commit and 51,218 for this evidence commit. A later review of the whole pull request leaves the receipts in `reviews/` out of its input.

## 18. Lanes on the rebased candidate

The lane runner from section 16 ran in separate worktrees of `af8c2ff`, whose code commit equals the pushed one; only this file changed after it. `HEAD` stayed put and the worktrees stayed clean.

| Lane | Python 3.12.13, umask 022 | Python 3.14.5 |
| --- | --- | --- |
| `make test-repo-gates` | rc=0 | covered by the CI `repository-gates` job |
| `make test-regressions-fast` | rc=0 | rc=0 in section 16, code unchanged since except the identity test |
| `make test-code-review-2` | rc=2: one check of `test_review_gate.sh`, "a fallback receives only the remaining cumulative budget" (a 25 s total budget; load average about 19). Rerun alone: `bash skills/code-review/scripts/test_review_gate.sh` rc=0, 340 ok lines | rc=0, 10 suites |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0 | covered by the CI `regression-heavy` job |

`test-code-review-1` and both abort-leak lanes ran in section 16; nothing they run changed after that. The extraction suite, `test_extraction_review_gate.sh`, is listed in `test_check_ccl_regressions.sh`, whose fast and heavy lanes both pass above.
