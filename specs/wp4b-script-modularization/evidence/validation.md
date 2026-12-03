# WP-4b PR 1 validation: shared Git environment scrub helper

Base: `origin/main` at `59d6c03`. Every row records a command that was actually run in this worktree and its exit status. The test virtual environment comes from `requirements-test.txt`.

## 1. Baseline facts (measured on `59d6c03`)

| Command | Result |
| --- | --- |
| `wc -l` and `wc -c` over the five Batch 3 files | the table in `specs/wp4b-script-modularization/plan.md`, rc=0; the handoff counts for `hooks/host-input.py` and `hooks/guard-merge-authorization.sh` were stale |
| `grep -n "GIT_REPOSITORY_ROUTING_ENV\|GIT_CONFIG_ROUTING_ENV\|def git_environment\|def _clean_git_env"` over the 7 `GIT_ENV_TARGETS`, then reading each tuple | 23 routing keys, 7 config keys and 2 prefixes in every target, rc=0 |
| `python3 scripts/check-repo-hygiene.py .` | `repo_hygiene_ok`, rc=0 |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | 6 passed, rc=0 |

The scrub functions differed per caller:

- `review_gate.py` also isolates global/system config.
- `select-affected-tests.py` also strips trace variables.
- Three callers take `base_env`.

## 2. Behavior pinned before the change

The behavioral class `GitEnvScrubBehaviorTest` was added first. It runs each target in an isolated interpreter under an environment carrying all 30 keys, both prefixes and the trace keys, and compares the result with the per-caller option table.

Its result on the unchanged `59d6c03` code, with `python3 -m pytest -q scripts/test_check_repo_hygiene.py -k GitEnvScrub`: 3 passed, 10 subtests passed, rc=0. Today's behavior is now pinned.

## 3. RED before the checker change

The static fixtures were rewritten to the delegation model, and parity cases were added for the helper and the targets.

Against the old `check_git_env_parity`, `python3 -m pytest -q scripts/test_check_repo_hygiene.py` gave 13 failed, 9 passed, rc=1. Failing cases:

- `missing helper`
- `missing config key`
- `extra routing key`
- `duplicate key`
- `prefix mismatch`
- `unscrubbed tuple`
- `test_git_env_symlinked_helper_is_rejected`
- `local routing tuple`
- `local prefix tuple`
- `local scrub_git_env`
- `not delegated`
- `missing function`
- the minimal clean fixture

## 4. GREEN after the change

| Command | Result |
| --- | --- |
| `python3 scripts/check-repo-hygiene.py .` | `repo_hygiene_ok`, rc=0 |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | 12 passed, 45 subtests passed, rc=0 (after the review fixes in section 6) |
| `bash skills/code-review/scripts/test_review_gate.sh` | 311 ok, rc=0 |
| `bash skills/code-review/scripts/test_review_diff.sh` | rc=0 |
| `bash skills/code-review/scripts/test_review_client_order.sh` | rc=0 |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_shared_git_surface_gate.sh` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh` | rc=0 |
| `python3 -m pytest -q scripts/test_select_affected_tests.py` | 25 passed, rc=0 |

The first run of the integration suites failed in two places. Both were fixed before the GREEN runs above:

- `test_review_gate.sh` failed one check, rc=1. Its probe bans `read_bytes`/`read_text` in `review_gate.py` (the open-once rule). `review_gate.py` now reads the helper through `read_bounded_regular_file`.
- `test_select_affected_tests.py` failed one test, rc=1. Its fixture repository copied only the selector. The fixture now also copies `git_env.py`.

## 5. Killing-mutation walk

The walk was run by a scratch script (not committed). Each mutation ran in a fresh disposable copy of the worktree, outside it, and ran `python3 -m pytest -q scripts/test_check_repo_hygiene.py`. The unmutated control copy gave 12 passed, rc=0. Every mutation turned the suite RED:

| Mutation | Result |
| --- | --- |
| M1: helper drops `GIT_DIR` | rc=1, 11 failed |
| M2: `check_evidence_claims.py` keeps a local `GIT_CONFIG_ROUTING_ENV` | rc=1 |
| M3: `check_evidence_claims.py` returns `dict(os.environ)` | rc=1 |
| M4: `review_gate.py` loses `isolate_config=True` | rc=1 |
| M5: the selector loses `strip_trace=True` | rc=1 |
| M6: `strip_trace` broadened to every `GIT_TRACE` prefix | rc=1 |
| M7: `review_gate.py` no longer loads the helper first in `main()` | rc=1 |
| M8: `shared_git_surface_gate.py` re-raises the load error (exit 1) | rc=1 |
| M9: a caller loads through `importlib` and writes bytecode | rc=1 |
| M10: the checker accepts a function with an earlier non-return statement | rc=1 |
| M11: `check_evidence_claims.py` scrubs through a local object that strips every `GIT_*` name | rc=1 |
| M11b: `check_evidence_claims.py` scrubs through a local object holding its own exact copy of the keys | rc=1 |
| M12: `shared_git_surface_gate.py`'s loader drops the `scrub_git_env` export check | rc=1 |
| M13: `check_review_evidence_present.py`'s loader drops the regular-file check (FIFO helper) | rc=1 |

M1 to M10 were rerun after the review fixes (12 passed in the control copy; all 10 rc=1). The first M11 run survived: no assertion pinned that callers keep unrelated Git variables. `GIT_TERMINAL_PROMPT` is now asserted kept, and M11 and M11b were run against that suite.

## 6. External review of `96ae67d`

`extraction_review_gate.sh --mode review` (`--implementer-family claude --stage build --risk-tag shared-gate --review-harness`, base `59d6c03`) returned `findings` from `codex`, rc=0, packet `db64c69b156c`. The receipt is `reviews/review.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The checker accepts any receiver with a `scrub_git_env` attribute, so a separate copy that matches today's output passes. | Accepted. The behavioral test runs each target from a sandbox copy whose helper lists an extra sentinel key; only a target that scrubs through that file strips it (M11b). |
| P2 | An empty helper compiles and fails later; a FIFO at the helper path blocks the read. | Accepted. Each loader requires a regular file and a callable `scrub_git_env`; `review_gate.py` already reads through `read_bounded_regular_file` and now checks the export too. Empty and FIFO cases are added for every entry point (M12, M13). |
| P2 | Nothing shows the helper is bound into the controller digest. | Rejected with source evidence. The digest in `review_gate.py` walks every non-test `.py`/`.sh` file in the scripts directory through `_walk_selected_regular_files`, and `git_env.py` is one of them. |
| P2 | The bytecode assertion ran against the real tree, where loading the targets writes caches. | Accepted. The check now runs in the sandbox copy. |
| P2 | No package smoke and no lane results were recorded. | Accepted. See section 7 and section 8. |
| P2 | The baseline rows lacked commands and exit status. | Accepted. Section 1 now records them. |

## 7. Package smoke

Run from `packages/ccl-skills-npm`:

| Command | Result |
| --- | --- |
| `npm run build` | rc=0 |
| `npm pack` | rc=0; the tarball lists `dist/assets/marketplace/plugins/ccl-skills/skills/code-review/scripts/git_env.py` |

From the extracted tarball, outside any checkout, each of these ran `--help` under `python3 -I` with rc=0:

- `check_evidence_claims.py`
- `check_review_evidence_present.py`
- `shared_git_surface_gate.py`
- `review_diff.py`
- `review_gate.py`

Loading `review_gate.py` and `shared_git_surface_gate.py` from the tarball and calling `git_environment()` with `GIT_DIR` set returned an environment without it. No `git_env` bytecode was written in the extracted tree.

## 8. Adversarial challenge of `5c4a8b1`

`extraction_review_gate.sh --mode challenge` (same flags as the review, with a `--focus` on scrub bypasses, loader failure modes, parity-rule false negatives, per-caller drift, single-file fixtures, bytecode and vacuous assertions) returned `findings` from `codex`, rc=0, packet `5ee36eddce05`. The receipt is `reviews/challenge.json`.

The loader class came back a second time: the review asked for empty/FIFO handling, and the challenge asked for symlink, TOCTOU, size and signature checks. Before adding more, the trust model was checked. `git_env.py` ships in the same installed tree as every script that loads it. Anyone able to replace or link it can replace the gate script itself, so loader checks beyond a broken install add no protection. The `review_gate.py` open-once reads guard candidate repository content, not its own installation.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The loaders follow a symlinked helper, can race a FIFO swap, and read an oversized helper uncapped. | Rejected on the trust model above. A missing, empty or FIFO helper (the partial-install cases) is already an exit 2 for every entry point. |
| P2 | A mixed-version helper without `strip_trace`, or one raising `SystemExit` at import, slips past the startup guard. | Rejected on the same model: one install ships one helper with its callers. |
| P2 | `Path(__file__).resolve().parents[2]` raises `IndexError` before the guard for a flat copy. | Accepted. All four module-level loaders derive the path inside the guarded block. `test_helper_path_from_a_flat_copy_fails_inside_the_guard` runs each one with `__file__` set to a file directly under the root. On `5c4a8b1` it gave 4 failed, rc=1; on the fix it gave 4 subtests passed, rc=0. |
| P2 | The parity rule does not check which object the call goes through. | Rejected with test evidence. The static rule is a fast prefilter for copied lists. Delegation is proven by the sentinel-key behavioral test (M11, M11b). |
| P2 | Nothing proves a real gate run under a polluted environment still judges the named repository. | Rejected with test evidence. Existing end-to-end decoy cases run each gate through its entry point with ambient `GIT_DIR` set, and they pass after the change: `test_shared_git_surface_gate.sh` ("ambient GIT_DIR must not redirect the candidate scan"), `test_check_review_evidence_present.sh` (T1a) and `test_check_evidence_claims.sh` (decoy `GIT_DIR`). |
| P2 | The controller digest reads the helper from disk, not the bytes already loaded. | Narrowed. The receipt binds the on-disk runtime at digest time, the same way it binds `review_gate.py` itself. A helper replaced mid-run would not be caught; that existing runtime-binding gap is shared with every controller file, and this change does not close it. |

The `test-repo-gates` lane run on `96ae67d` and on `5c4a8b1` stopped at the impact-chain check, rc=2. The first stop was one register row citing two owner packages; the row was split into one row per owner. The second stop was the result-class value `success` instead of `stable-success`; the value was corrected. Both lane runs were stopped and rerun on the final candidate (section 10).

## 9. Delta review of `10477a2` (base `5c4a8b1`)

`extraction_review_gate.sh --mode review --base 5c4a8b1` (same flags) returned `findings` from `codex`, rc=0, packet `0da7b16335ae`. This was the last external pass. The receipt is `reviews/delta.json`. Its findings were closed with tests or evidence:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | No final-candidate lane record. | Accepted. See section 10. |
| P2 | The flat-copy fix rested on the source alone. | Accepted. Covered by the RED-then-GREEN test recorded in section 8. |
| P2 | The register row claimed every broken helper exits 2, but a helper raising `SystemExit(1)` at import would not. | Accepted. Both rows now name the covered cases (missing, empty, non-regular, underivable path) and the trusted-helper assumption. |
| P2 | The decoy end-to-end runs were cited without output. | Accepted. Section 10 records them on the final candidate. |
| P2 | The digest disposition claimed more than the receipt shows. | Accepted. The section 8 row is narrowed to the on-disk binding and names the shared runtime gap. |

## 10. Final candidate

The candidate is the single commit on `origin/main` that carries this record. It was first run as `87b22ba`. Before this record was added, the run covered `9abc8f2`, which differs from `87b22ba` only by the `test_register_firing_path_wiring.sh` fixture fix below. After this record was added, the trailing blank line at the end of `git_env.py` was removed (`git diff --check`); `python3 -m pytest -q scripts/test_check_repo_hygiene.py` and `make test-repo-gates` then ran on the final commit. All commands ran with `CCL_BROAD_TEST_REASON=repo-required`.

| Command | Candidate | Result |
| --- | --- | --- |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | `87b22ba` | rc=0 |
| `python3 -m pytest -q scripts/test_select_affected_tests.py` | `87b22ba` | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_shared_git_surface_gate.sh` | `87b22ba` | rc=0, including "ambient GIT_DIR must not redirect the candidate scan" |
| `bash skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` | `87b22ba` | rc=0, including "ambient GIT_DIR/GIT_WORK_TREE cannot bypass review evidence check" |
| `bash skills/skill-extraction-workflow/scripts/test_check_evidence_claims.sh` | `87b22ba` | rc=0, including "decoy GIT_DIR does not hide findings" |
| `bash skills/code-review/scripts/test_review_diff.sh` | `87b22ba` | rc=0 |
| `bash skills/code-review/scripts/test_review_client_order.sh` | `87b22ba` | rc=0 |
| `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .` | `87b22ba` | rc=0 |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base origin/main` | `87b22ba` | rc=0 |
| `check-ccl-skills.sh` with the private R0 audit | `87b22ba` | `ccl_skill_check_clean_ok`, rc=0 |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main` | `87b22ba` | rc=0 |
| `make test-code-review-1` | `87b22ba` | rc=0 |
| `make test-code-review-abort-leak-1` and `make test-code-review-abort-leak-2` (each under `unshare --user --map-current-user --pid --fork --mount-proc`) | `87b22ba` | rc=0 each |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `9abc8f2` | rc=0 |
| `make test-code-review-2` | `9abc8f2` | rc=0 |
| `make test-repo-gates` | `9abc8f2` | rc=0 |
| `make test-regressions-fast` | `9abc8f2` | rc=0, 47 suites (after the repack below) |

Two failures came up on the way, and both were fixed:

- **regression-heavy on `87b22ba` failed in `test_register_firing_path_wiring.sh`, rc=1.**
  - Cause: its fixture copied `skill-extraction-workflow/scripts/` on its own, so `check_evidence_claims.py` found no helper and exited 2.
  - Fix: the fixture now keeps the `skills/<skill>/scripts` layout and copies `git_env.py` beside it. The suite then gave 21 assertions passed, rc=0.
- **`make test-regressions-fast` failed in `test_check_ccl_register_pending_exclusion.sh`, rc=1, after its assertions printed `ok`.**
  - Cause: the suite clones the local repository. Its commits pushed the clone over Git's auto-gc threshold: 27 loose objects in the sampled `objects/17` directory of the shared object store, where more than 27 triggers gc. The detached `git gc --auto` then failed with `unable to read <sha>` and wrote `gc.log` while the exit trap was removing the clone.
  - Proof: with `gc.auto=0` the same command gave rc=0. On a `59d6c03` worktree it gave rc=0 three times; on this branch it gave rc=1 three times, because whether a new object lands in `objects/17` depends on content hashes.
  - Fix: `git repack -d` on the local object store (loose objects 6,412 to 2,164) made the suite and the lane pass. CI uses fresh clones and is not affected.

`make test-code-review-2` also ran once on `87b22ba` (rc=0), but the worktree was switched to `59d6c03` for a moment during that run, so that result is not counted; the `9abc8f2` run above replaces it.
