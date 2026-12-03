# WP-4b PR 2 validation: `review_gate.py` part 1

Base: `origin/main` at `5e67998`. Every row records a command that was actually run and its exit status. The test virtual environment comes from `requirements-test.txt`. Scratch scripts named here were not committed.

## 1. Measurement (on `5e67998`)

| Command | Result |
| --- | --- |
| `wc -l` and `wc -c` on `skills/code-review/scripts/review_gate.py` | 5,356 lines, 222,125 bytes, rc=0 |
| an AST walk over `review_gate.py` listing each top-level name, its line range, its size and the controller names it uses (scratch script, not committed) | the boundaries in the plan's PR 2 section, rc=0 |

## 2. Baseline (on `5e67998`)

The suites ran from a `git archive` copy of `5e67998`, committed into a fresh repository outside the worktree, by a scratch runner (not committed).

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate.sh` | rc=0, 311 ok |
| `bash skills/code-review/scripts/test_review_client_order.sh` | rc=0, 19 ok |
| `bash skills/code-review/scripts/test_review_diff.sh` | rc=0 |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | rc=0, 6 ok |
| `bash skills/code-review/scripts/test_update_review_plan_intent.sh` | rc=0 |
| `bash skills/code-review/scripts/test_code_review_identity.sh` | rc=0, 25 ok |
| `python3 skills/code-review/scripts/test_review_client_compat.py` | rc=0 |
| `python3 skills/code-review/scripts/test_abort_leak_readiness.py` | rc=0 |
| `python3 -m pytest -q hooks/test_skill_loading.py -k HazardHelper` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | rc=0 |

## 3. RED before the move

The three new or widened probes in `test_review_gate.sh` (the split-boundary probe, the partial-install probe and the open-once probe over the parts) were extracted by a scratch runner (not committed) and run against the unchanged controller. All three failed, rc=1:

- split boundary: `AttributeError: module 'review_gate' has no attribute 'CONTROLLER_PARTS'`;
- partial install: `FileNotFoundError` for `review_gate_egress.py`, which the harness copy did not have;
- open-once: `FileNotFoundError` for `review_gate_egress.py`.

After the move the same runner gave rc=0 for all three.

## 4. Candidate parity

The same runner ran the same ten suites on a copy of the candidate. The copy predates only comment-wording edits and the rename of one new check's label.

| Suite | `5e67998` | Candidate |
| --- | --- | --- |
| `test_review_gate.sh` | rc=0, 311 ok | rc=0, 313 ok: the two added checks, "each moved controller name is defined only in its part and bound from there" and the partial-install check |
| `test_review_client_order.sh` | rc=0, 19 ok | rc=0, 19 ok |
| `test_review_diff.sh` | rc=0 | rc=0 |
| `test_review_gate_fixture_reuse.sh` | rc=0, 6 ok | rc=0, 6 ok |
| `test_update_review_plan_intent.sh` | rc=0 | rc=0 |
| `test_code_review_identity.sh` | rc=0, 25 ok | rc=0, 25 ok |
| `test_review_client_compat.py` | rc=0 | rc=0 |
| `test_abort_leak_readiness.py` | rc=0 | rc=0 |
| `hooks/test_skill_loading.py -k HazardHelper` | rc=0, 4 passed | rc=0, 4 passed |
| `test_extraction_review_gate.sh` | rc=0 | rc=0 |

A scratch check (not committed) compared the moved ranges of `review_gate.py` at `5e67998` (lines 78–173, 1031–1097, 1121–1198, 1238–1588 and 1786–1923) with the part files: each range appears unchanged in its part and no longer in `review_gate.py`.

## 5. Plan review finding: `--help`

The first draft gave each part a module docstring. Running a part in the controller's namespace replaced `review_gate.__doc__`, so `python3 -I review_gate.py --help` printed the packet part's docstring instead of "Freeze one review packet and run the bounded provider fallback state machine." The parts now open with comments, the loader rejects any binding a part does not own, and the split-boundary probe asserts that `review_gate.__doc__` equals the controller's own docstring and is the parser description. After the fix, `--help` prints the original description.

## 6. Killing-mutation walk

A scratch script (not committed) applied each mutation to a fresh copy of `skills/code-review/scripts` outside the worktree and ran the three probes. The unmutated control passed all three. Every mutation turned a named probe RED, rc=1:

| Mutation | Probe that failed |
| --- | --- |
| M1: `verify_packet` copied back into `review_gate.py` | split boundary (`['verify_packet']`) |
| M2: the packet part gains `_EXTRA_PART_NAME` | split boundary |
| M3: a `read_bytes` call inside `freeze_packet` | open-once |
| M4: the missing-name check removed (empty part) | partial install |
| M5: the ownership check removed (part docstring) | partial install |
| M6: `main()` no longer raises the stored load error | partial install |
| M7: a docstring in the egress part | split boundary and partial install |

## 7. Package and static checks

| Command | Result |
| --- | --- |
| `npm ci`, then `npm run build` in `packages/ccl-skills-npm` | rc=0 |
| `npm pack --dry-run` | lists `review_gate_egress.py` and `review_gate_packet.py` beside `review_gate.py` |
| from the extracted `npm pack` tarball: `python3 -I review_gate.py --help`; loading `review_gate.py` and `review_diff.py` | rc=0; `scan_egress_secrets` reports `aws_access_key_id`, `freeze_packet` comes from `review_gate_packet.py`, `redact` redacts a password assignment, and no part bytecode is written |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | 13 passed, rc=0 |
| `python3 scripts/check-repo-hygiene.py .` | `repo_hygiene_ok`, rc=0 |
| `check-ccl-skills.sh` with the private R0 audit | `ccl_skill_check_clean_ok`, rc=0 |

The package build lists tracked files only, so the first `npm pack --dry-run`, run before the parts were staged, left them out. Staging them fixed that; the dry run above is from after staging.

## 8. External review of `7405527`

`extraction_review_gate.sh --mode review` (`--implementer-family claude --stage build --risk-tag shared-gate --review-harness`, base `5e67998`) returned `findings` from `codex`, rc=0, packet `1c98290f9dda`. The receipt is `reviews/pr2-review.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P1 | A part rejected by the ownership check has already run, so its names stay in the controller; `review_diff.py` would redact with patterns from a rejected egress part. | Accepted. The loader restores the namespace when a part fails. The partial-install probe now also runs `review_diff.redact` against an egress part rejected for a foreign binding. On `7405527` that case printed `redacted`, rc=1; after the fix the probe passes, rc=0. |
| P2 | The ownership check compares identities, so rebinding a name to the same object passes; `-OO` strips a part docstring; the probe exempts any binding named `annotations`. | Partly accepted. The probe now allows exactly one import, `from __future__ import annotations`, and no other binding of `annotations`. Rejected for the rest: a same-object rebinding or a docstring stripped under `-OO` leaves the controller's observable state unchanged, which is what the check protects. |
| P2 | The digest rereads the parts after they ran. | Rejected as out of scope. The gap is recorded in the plan and already exists for `review_gate.py` and `git_env.py`; closing it is a change to receipt binding, not to this split. |
| P2 | The evidence lacks the exact package-smoke commands and the lane results. | Accepted. Section 9 records the smoke commands; the final-candidate section records the lanes. |

## 9. Package smoke commands

Run from `packages/ccl-skills-npm` on the candidate: `npm pack --pack-destination <scratch>`, then `tar -xzf` into an empty scratch directory. From that directory, with `P` set to `package/dist/assets/marketplace/plugins/ccl-skills/skills/code-review/scripts`:

- `review_gate.py --help` under `python3 -I`, from the extracted copy of that directory: rc=0.
- `python3 -I -c` with a driver (not committed) that loads the extracted `review_gate.py` and `review_diff.py` through `importlib.util.spec_from_file_location`: `_CONTROLLER_PART_ERROR` is `None`; `scan_egress_secrets` on an AWS-style key prints `['aws_access_key_id']`; `freeze_packet.__code__.co_filename` ends in `review_gate_packet.py`; `redact` on a password assignment replaces the quoted value with the redaction marker and reports a change.
- The extracted tree's `__pycache__` held only `review_gate`, `review_diff` and `review_diff_clients` bytecode, written by the driver's `importlib` loads; there was none for either part.

## 10. Adversarial challenge of `3b6207e`

`3b6207e` is the review fixes squashed into one commit; its tree equals the fixed candidate. The first challenge run returned `inconclusive`, `egress_denied`: the packet's secret scan matched a line in section 9 that quoted `redact` output. That line was reworded, a scan of `git diff origin/main` with `scan_egress_secrets` returned `[]`, and the challenge was rerun.

`extraction_review_gate.sh --mode challenge` (same flags as the review, with a `--focus` on part loading, partial installs, probe false negatives, fixtures and packaging) returned `findings` from `codex`, rc=0, packet `fa0488cf449a`. The receipt is `reviews/pr2-challenge.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A part that raises `SystemExit` (a direct-execution guard sees `__name__ == "__main__"`) exits before `main()` emits a result; a part that raises its own `GateError` keeps its own reason code. | Accepted. Read failures keep the reader's `local_tool_failure`; any failure while a part compiles or runs, `SystemExit` included, becomes a part-named `local_tool_failure`. Probe faults `system-exit` and `gate-error` were added. On `3b6207e`, `system-exit` gave rc=1 with no JSON and `gate-error` returned `binding_mismatch`; both pass after the fix. |
| P2 | When the egress part loads and the packet part fails, the egress names stay bound, so `review_diff.py` redacts on a partial install. | Accepted. Loading is all or nothing: any part failure restores the namespace to its state before the first part. The redact probe gained `packet-missing`, which printed `redacted` on `3b6207e` and passes after the fix. |
| P2 | The packet cannot show the reader, the digest walk or npm file selection, and the smoke had no candidate-bound output. | Partly accepted. Section 9 gives the smoke commands and outputs; the final-candidate section reruns it. The reader, digest walk and npm selection are unchanged by this PR, and section 7 records their package results. |

## 11. Delta review of `083e532` (base `3b6207e`)

The delta covers only the code-review files, which the extraction lane does not accept, so it ran through the generic controller: `review_gate.sh --mode review --stage build --risk-tag shared-gate --base 3b6207e --challenge-budget 1 --review-chain-id wp4b-pr2-delta --autonomous-review-index 1 --review-harness`. It returned `findings` from `codex`, rc=0, packet `501054a82b90`. This was the last external pass. The receipt is `reviews/pr2-delta.json`. Each finding was closed with a test that failed first, or with source evidence:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | A part that binds `SystemExit` to a non-exception turns the handler's tuple into a `TypeError`, so rollback never runs. | Accepted. The loader captures `GateError` and its exception tuple before any part runs. Probe fault `shadow-system-exit` reproduced the finding on `083e532` (rc=1, `TypeError: catching classes that do not inherit from BaseException is not allowed`) and passes on `2689ce90`. |
| P2 | Moving the read into a `GateError`-only handler dropped the mapping for other reader exceptions. | Accepted. A non-`GateError` reader exception rolls back and becomes a part-named `local_tool_failure`. `read_bounded_regular_file` turns `OSError` into `GateError` itself, so this branch has no fault a test can inject without patching the reader; the fix is source-only. An `oversized` fault (a part one byte over `MAX_BOUND_SOURCE_FILE_BYTES`) pins the reader's own message, which names the part. |
| P2 | A regression that rolls back only the failing part would still pass the redact probe. | Accepted. The redact probe gained `packet-raises`, a packet part that raises while running. Mutation M10 (roll back only the failing part) passes every other case and fails on `packet-raises` (`redacted`, rc=1). |
| P2 | No `make test` record for the candidate. | Accepted. The final-candidate section records the lanes. |

Mutation M8 (rollback removed) and M10 were run as in section 6. M8 failed the partial-install probe on the `foreign-name` redact case.

## 12. Final candidate

The lanes and the package smoke in this section ran on `c696a8f`. Section 13 records the Python 3.14 fix that followed and the lanes on the commit that carries it. Every lane ran with `CCL_BROAD_TEST_REASON=repo-required`.

| Command | Result |
| --- | --- |
| `make test-repo-gates` | rc=0 |
| `make test-regressions-fast` | rc=0, `regression_fast_lane_ok: 47 suites` |
| `make test-code-review-1` | rc=0, `code_review_shard_1_ok: 10 suites` |
| `make test-code-review-2` | rc=0, `code_review_shard_2_ok: 10 suites` |
| `make test-code-review-abort-leak-1` under `unshare --user --map-current-user --pid --fork --mount-proc` | rc=0 |
| `make test-code-review-abort-leak-2` under the same `unshare` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0, `regression_heavy_lane_ok: 9 suites` |
| `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .` | rc=0, `skill_count_ok` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base origin/main` | rc=0, `review_evidence_present_ok: 2 review, 1 challenge` |
| `check-ccl-skills.sh` with the private R0 audit | `ccl_skill_check_clean_ok`, rc=0 |
| package smoke from a `git archive` copy of `c696a8f` (`npm ci`, `npm run build`, `npm pack`, then the section 9 checks) | rc=0; the tarball lists both parts; `--help` prints the controller's description; `_CONTROLLER_PART_ERROR` is `None`; `redact` removes the assigned value; no part bytecode is written |

One `check-ccl-skills.sh` run on the previous squash failed in `evidence_claims` (rc=1): section 9 named the extracted scripts through a shell variable, which the checker cannot resolve to a repository file. Section 9 was reworded, and the run above passed.

## 13. First CI run: Python 3.14

The first CI run on PR #258 (head `a0f3dcb`) failed in `regression-fast`, `code-review-regressions-1`, `code-review-regressions-2`, `code-review-abort-leak-1` and `code-review-abort-leak-2`; `repository-gates`, `regression-heavy` and `npm-packages` passed. Every failure carried the same result reason: `review_gate_egress.py binds names it does not own: __conditional_annotations__`.

- Cause: CI runs Python 3.14 and the local lanes ran 3.12. Running a part that has a module-level annotated assignment makes Python 3.14 bind `__conditional_annotations__`, its annotation bookkeeping set; 3.12 binds nothing extra. A scratch script (not committed) that runs each part the way the loader does printed the extra names: `[]` for both parts on 3.12.13, and `['__conditional_annotations__']` for the egress part on 3.14.5.
- Reproduction: under a 3.14.5 interpreter (`uv python install 3.14`), the probe runner gave rc=1 for the split-boundary and partial-install probes on `a0f3dcb`.
- Fix: the ownership check exempts exactly `__conditional_annotations__`. Every other foreign binding, `__doc__` included, is still rejected; the `docstring` and `foreign-name` faults still pass on both interpreters.
- After the fix, the probe runner gave rc=0 for all three probes on 3.14.5 and on 3.12.13.

The plan review had listed the 3.13+ annotation behavior under `cannot_verify`; the local lanes ran only 3.12, so the gap reached CI.

Lanes on `329c19d` (the fix squashed into the single commit), with `CCL_BROAD_TEST_REASON=repo-required`, each rc=0:

| Lane | Python 3.14.5 venv from `requirements-test.txt` | Python 3.12.13 venv |
| --- | --- | --- |
| `make test-repo-gates` | covered by the CI `repository-gates` job, which passed | rc=0 |
| `make test-regressions-fast` | rc=0 | rc=0 |
| `make test-code-review-1` | rc=0 | rc=0 |
| `make test-code-review-2` | rc=0 | rc=0 |
| `make test-code-review-abort-leak-1` under `unshare` | rc=0 | rc=0 |
| `make test-code-review-abort-leak-2` under `unshare` | rc=0 | rc=0 |
| `test_check_ccl_regressions.sh --heavy-only` | covered by the CI `regression-heavy` job, which passed | rc=0 |

CI on PR #258 at `329c19d` passed all eight checks: `repository-gates`, `regression-fast`, `regression-heavy`, `code-review-regressions-1`, `code-review-regressions-2`, `code-review-abort-leak-1`, `code-review-abort-leak-2` and `npm-packages`.
