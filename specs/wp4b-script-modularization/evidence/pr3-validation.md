# WP-4b PR 3 validation: `review_gate.py` part 2

Base: `origin/main` at `4f72ccf`. Every row records a command that was actually run and its exit status. The Python 3.12 test virtual environment and the Python 3.14 one both come from `requirements-test.txt`. Scratch scripts named here were not committed.

## 1. Measurement (on `4f72ccf`)

| Command | Result |
| --- | --- |
| `wc -l` and `wc -c` on `skills/code-review/scripts/review_gate.py` | 4,729 lines, 198,162 bytes, rc=0 |
| an AST walk over `review_gate.py` listing each top-level name, its line range, its size and which top-level names use it (scratch script, not committed) | the boundaries in the plan's PR 3 section, rc=0 |

After the move, `review_gate.py` is 4,196 lines and 178,135 bytes, `review_gate_clients.py` 410 lines and 16,169 bytes, and `review_gate_process.py` 188 lines and 6,185 bytes.

## 2. Baseline (on `4f72ccf`)

The suites ran from a `git archive` copy of `4f72ccf`, committed into a fresh repository outside the worktree, by a scratch runner (not committed).

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate.sh` | rc=0, 313 ok |
| `bash skills/code-review/scripts/test_review_client_order.sh` | rc=0, 19 ok |
| `bash skills/code-review/scripts/test_review_diff.sh` | rc=0 |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | rc=0, 6 ok |
| `bash skills/code-review/scripts/test_update_review_plan_intent.sh` | rc=0 |
| `bash skills/code-review/scripts/test_code_review_identity.sh` | rc=0, 25 ok |
| `python3 skills/code-review/scripts/test_review_client_compat.py` | rc=0, 48 tests |
| `python3 skills/code-review/scripts/test_abort_leak_readiness.py` | rc=0, 2 tests |
| `python3 -m pytest -q hooks/test_skill_loading.py -k HazardHelper` | rc=0, 4 passed |
| `bash skills/skill-extraction-workflow/scripts/test_extraction_review_gate.sh` | rc=0 |
| `python3 -m pytest -q scripts/test_check_repo_hygiene.py` | rc=0, 13 passed |

## 3. RED before the move

The probe edits in `test_review_gate.sh` were extracted by a scratch runner (not committed) and run against the unchanged controller.

- First draft (literal part lists in all three probes): split boundary, partial install and open-once each failed, rc=1. The split-boundary probe failed on the `CONTROLLER_PARTS` table, which lacked the new parts; the other two failed with `FileNotFoundError` for `review_gate_clients.py`.
- Final probes (after the plan review, see section 5): the open-once and partial-install probes now take their part lists from `CONTROLLER_PARTS`, so on the unchanged controller they check the two registered parts and pass. The split-boundary probe still fails there, rc=1, on the table. It is the RED pin for the move.

After the move all three probes pass, rc=0, under Python 3.12.13 and 3.14.5.

## 4. Byte identity

A scratch check (not committed) took each moved range of `review_gate.py` at `4f72ccf` (lines 55–76, 229–239, 335–435, 3319–3381, 3398–3494, 3596–3606, 3905–3981 for the clients part; 496–595 and 661–730 for the process part) and confirmed that it appears unchanged in its part and no longer in `review_gate.py`: `byte_check_ok`. The only lines `git diff` adds to `review_gate.py` are the `CONTROLLER_PARTS` entries and the rewritten comment above the table.

## 5. Plan review

An independent read-only reviewer (a Claude subagent with `code-review` and `python-service-dev` loaded) reviewed the PR 3 section against `4f72ccf` and simulated the move under Python 3.12 and 3.14. It found no P1. The P2 and both P3 findings were accepted; the plan's PR 3 section records them. The P2 was that a hand-written part list in the open-once probe lets a dropped part weaken the probe silently, so that probe and the partial-install probe now read `CONTROLLER_PARTS`.

## 6. Killing-mutation walk

A scratch mutation runner (not committed), invoked once per case as the runner script followed by the repository path and the scratch path, copied `skills/code-review/scripts` and the final `test_review_gate.sh` into a fresh directory outside the worktree for each case, applied the mutation, and ran the three probes there through the scratch probe runner from section 3 (not committed), one `python3` process per probe. Each cell is that process's exit status and, for a failure, the probe's last assertion line.

| Case | Split boundary | Partial install | Open-once |
| --- | --- | --- | --- |
| control (unmutated) | rc=0 | rc=0 | rc=0 |
| M1: `run` copied back into `review_gate.py` | rc=1, `AssertionError: ['run']` | rc=0 | rc=0 |
| M2: `client_order` copied back into `review_gate.py` | rc=1, `AssertionError: ['client_order']` | rc=0 | rc=0 |
| M3: the clients part gains `_EXTRA_PART_NAME` | rc=1, the egress names are missing because the load rolled back | rc=1, the reason names `_EXTRA_PART_NAME` as a binding the part does not own | rc=0 |
| M4: a `read_text` call inside `run` | rc=0 | rc=0 | rc=1, `('review_gate_process.py', [('read_text', 60)])` |
| M5: `emit` moved into the process part, with the table and the probe's list updated to match | rc=0 | rc=1, a missing part ends in a traceback with exit 1 | rc=0 |
| M6: the process part dropped from `CONTROLLER_PARTS` | rc=1, the table differs from `EXPECTED_PARTS` | rc=0 | rc=0 |
| M7: the loader rolls back only the failing part (added for the challenge, section 12) | rc=0 | rc=1, the redact case `packet-raises` prints `redacted` | rc=0 |
| M7b: M7, with the redact cases `packet-missing` and `packet-raises` removed from the probe copy | rc=0 | rc=1, the last-part check finds every earlier part's names still bound | rc=0 |
| M7b control: the same reduced probe copy, loader unmutated | rc=0 | rc=0 | rc=0 |
| M8b: M7, plus a loader that rejects the last part before running it and restores the namespace fully on that path, with the same redact cases removed (added for the delta review, section 13) | rc=0 | before the delta fix rc=0; after it rc=1, the last part's marker line is missing | rc=0 |

The first M1 attempt produced a syntax error in the mutated copy, because the scratch extractor cut `run` at its column-0 signature line. The extractor was fixed and M1 rerun; the row above is the rerun.

## 7. Candidate parity

The same runner ran the same eleven suites on a committed copy of the candidate tree (the staged index after the plan-review fixes).

| Suite | `4f72ccf` | Candidate |
| --- | --- | --- |
| `test_review_gate.sh` | rc=0, 313 ok | rc=0, 313 ok |
| `test_review_client_order.sh` | rc=0, 19 ok | rc=0, 19 ok |
| `test_review_diff.sh` | rc=0 | rc=0 |
| `test_review_gate_fixture_reuse.sh` | rc=0, 6 ok | rc=0, 6 ok |
| `test_update_review_plan_intent.sh` | rc=0 | rc=0 |
| `test_code_review_identity.sh` | rc=0, 25 ok | rc=0, 25 ok |
| `test_review_client_compat.py` | rc=0, 48 tests | rc=0, 48 tests |
| `test_abort_leak_readiness.py` | rc=0, 2 tests | rc=0, 2 tests |
| `hooks/test_skill_loading.py -k HazardHelper` | rc=0, 4 passed | rc=0, 4 passed |
| `test_extraction_review_gate.sh` | rc=0 | rc=0 |
| `scripts/test_check_repo_hygiene.py` | rc=0, 13 passed | rc=0, 13 passed |

`test_review_gate.sh` keeps 313 checks: the PR widens its existing probes and adds none. `test_review_diff.sh`, `test_update_review_plan_intent.sh` and `test_extraction_review_gate.sh` print no check totals: each log is one line, the suite name followed by `: ok`, on both revisions.

## 8. Package and static checks

| Command | Result |
| --- | --- |
| in a committed copy of the staged tree, `npm ci` and `npm run build` in `packages/ccl-skills-npm` | rc=0; that copy differs from `042ca3f` only in this evidence file (sha256 comparison over `git ls-files`) |
| `npm pack` there, then `tar -xzf` into an empty scratch directory | rc=0; the extracted `skills/code-review/scripts` holds `review_gate_clients.py` and `review_gate_process.py` beside the PR 2 parts |
| `review_gate.py --help` under `python3 -I` from the extracted copy, run by a driver (not committed) that compares the output with the controller's docstring | Python 3.12.13: rc=0, description present. Python 3.14.5: rc=0, description present. |
| a `python3 -I -c` driver (not committed) loading the extracted `review_gate.py` through `importlib.util.spec_from_file_location` | `_CONTROLLER_PART_ERROR` is `None`; `run` comes from `review_gate_process.py` and `client_order` from `review_gate_clients.py`; the extracted `__pycache__` holds only the driver's `review_gate` bytecode, none for a part |
| the driver below, importing the extracted `review_gate.py`, under Python 3.12.13 and 3.14.5 | rc=0 under both: `_CONTROLLER_PART_ERROR` is `None`, all four parts registered, all 39 listed names bound, and the functions come from the four part files |
| `npm test` and `npm run test:pack` in the same copy (the CI `npm-packages` steps) | rc=0 and rc=0 |
| `git diff --cached --check` | rc=0 |
| `python3 scripts/check-repo-hygiene.py .` | `repo_hygiene_ok`, rc=0 |
| `python3 scripts/test_check_skill_count.py` and `python3 scripts/check-skill-count.py .` | rc=0, `skill_count_ok` |
| `git diff --cached origin/main` piped into a `python3 -c` driver (not committed) that loads the candidate `review_gate.py` with `importlib.util.spec_from_file_location` and prints `scan_egress_secrets` of its standard input | rc=0, `[]` |

The tarball has sha256 prefix `5c82994d0af7a1a8`. No shipped file changed after `042ca3f`: the later commits change only `test_review_gate.sh`, which the package excludes, and this plan and evidence. The import driver was run as `python3 -I -B -c` with this program, with `P` set to the extracted `skills/code-review/scripts` directory:

```python
import importlib.util, sys
spec = importlib.util.spec_from_file_location("rg", P + "/review_gate.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
names = {n for v in m.CONTROLLER_PARTS.values() for n in v}
sources = sorted({getattr(m, n).__code__.co_filename.rsplit("/", 1)[1]
                  for n in names if hasattr(getattr(m, n), "__code__")})
missing = [n for n in names if not hasattr(m, n)]
print(sys.version.split()[0], m._CONTROLLER_PART_ERROR, len(m.CONTROLLER_PARTS), len(names), missing, sources)
```

Output under both interpreters: `None 4 39 [] ['review_gate_clients.py', 'review_gate_egress.py', 'review_gate_packet.py', 'review_gate_process.py']`.

## 9. Partial-install faults for the new parts

The review packet showed the probe's loop but not the unchanged loader, so the faults were also run directly. A scratch fault runner (not committed) took `skills/code-review/scripts` from a `git archive` of `042ca3f`. For each new part and each fault it built a copy holding `review_gate.py`, `git_env.py` and every part, broke the one part, and ran `review_gate.py --mode review` under `python3 -I`.

| Part | Faults | Python 3.12.13 | Python 3.14.5 |
| --- | --- | --- | --- |
| `review_gate_clients.py` | missing, empty, FIFO, symlink, docstring, foreign name, `SystemExit` under a main guard, `GateError` raised, `SystemExit` rebound, one byte over `MAX_BOUND_SOURCE_FILE_BYTES` | 10 of 10: rc=2, `local_tool_failure`, the reason names the part, no traceback | 10 of 10, same |
| `review_gate_process.py` | the same ten | 10 of 10, same | 10 of 10, same |

The runner exited rc=0 under each interpreter, with `faults_failed=0`.

## 10. Local lanes on `042ca3f`

A scratch lane runner (not committed) ran each lane from the worktree with `CCL_BROAD_TEST_REASON=repo-required`. The worktree was clean and `HEAD` stayed `042ca3f` from start to end.

| Lane | Python 3.12.13 test venv | Python 3.14.5 venv from `requirements-test.txt` |
| --- | --- | --- |
| `make test-repo-gates` | rc=0 | covered by the CI `repository-gates` job |
| `make test-regressions-fast` | rc=0, `regression_fast_lane_ok: 47 suites` | rc=0, `regression_fast_lane_ok: 47 suites` |
| `make test-code-review-1` | rc=0, `code_review_shard_1_ok: 10 suites` | rc=0, `code_review_shard_1_ok: 10 suites` |
| `make test-code-review-2` | rc=0, `code_review_shard_2_ok: 10 suites` | rc=0, `code_review_shard_2_ok: 10 suites` |
| `make test-code-review-abort-leak-1` under `unshare --user --map-current-user --pid --fork --mount-proc` | rc=0 | rc=0 |
| `make test-code-review-abort-leak-2` under the same `unshare` | rc=0 | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0, `regression_heavy_lane_ok: 9 suites` | covered by the CI `regression-heavy` job |
| `check-ccl-skills.sh` with the private R0 audit | `ccl_skill_check_clean_ok`, rc=0 | — |

## 11. External review of `042ca3f`

`extraction_review_gate.sh --mode review` (`--implementer-family claude --stage build --risk-tag shared-gate --review-harness`, base `4f72ccf`) returned `findings` from `codex`, rc=0, packet `e7bfed531a53`. The receipt is `reviews/pr3-review.json`. Every finding asked for evidence; none found a code defect.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The packet held the probe's loop but not the unchanged reader, loader and `main()` failure branch, so D5 was unverified for the new parts. | Accepted. Section 9 records candidate-bound fault results for both new parts under both interpreters. |
| P2 | Three suites in the parity table showed only an exit status, which cannot prove count parity. | Accepted. Section 7 records that they print no totals and that each log is the same single line on both revisions. |
| P2 | The package smoke ran `--help` under one unnamed interpreter. | Accepted. Section 8 records Python 3.12.13 and 3.14.5 runs from the same extracted copy. |
| P2 | The log ended at a placeholder, with no lanes or challenge. | Accepted. Section 10 records the lanes; section 12 records the challenge. |
| P2 | The mutation table and the egress scan lacked invocations and exit statuses. | Accepted. Sections 6 and 8 now carry them. |

The challenge in section 12 ran on the candidate that carries these fixes.

## 12. Adversarial challenge of `8e3268f`

`8e3268f` is the review's evidence fixes squashed into the single commit; its code equals `042ca3f`. `extraction_review_gate.sh --mode challenge` (same flags as the review, with a `--focus` on name resolution, partial installs, patched helpers, probe false negatives, fixtures, packaging and Python 3.14) returned `findings` from `codex`, rc=0, packet `84977bec0815`. The receipt is `reviews/pr3-challenge.json`.

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The process part loads last. If it fails, an importer could still see names from the parts loaded before it; the fault results cover only the CLI result. | Accepted. The partial-install probe now breaks the last part in `CONTROLLER_PARTS` so it raises while running, imports the controller with `python3 -I -B`, and asserts that no listed name from any part is bound and that `_CONTROLLER_PART_ERROR` is a `local_tool_failure` naming that part. It passes on the candidate under Python 3.12.13 and 3.14.5. Mutation M7b in section 6 shows it fails on its own when the loader rolls back only the failing part. |
| P2 | With derived part lists, a part dropped from `CONTROLLER_PARTS` escapes both derived probes unless the literal list is compared with the live table and the failure reaches the suite result. | Accepted, answered from source. `test_review_gate.sh` line 2126 asserts that `review_gate.CONTROLLER_PARTS` equals the literal `EXPECTED_PARTS`; the probe's exit status feeds `check` (line 2160), which counts a failure, and the suite exits non-zero when the count is above zero. Line 2155 asserts each moved function's `__globals__` is the controller's namespace; lines 4481 and 4708 replace `run` and `signal_reviewer_process_group` on the module and reach moved code. Mutation M6 is the candidate-bound run for a dropped entry; section 7 is the suite comparison. |
| P2 | The package import check named no interpreter, and `--help` exits before a stored part failure would be reported. | Accepted. Section 8 records the extracted-package import under Python 3.12.13 and 3.14.5. |

The first finding changed `test_review_gate.sh`, so the delta review in section 13 covers it.

## 13. Delta review of `d4f7e60` (base `8e3268f`)

The delta covers only files the extraction lane does not own, so it ran through the generic controller: `review_gate.sh --mode review --stage build --risk-tag shared-gate --base 8e3268f --challenge-budget 1 --review-chain-id wp4b-pr3-delta --autonomous-review-index 1 --review-harness`. It returned `findings` from `codex`, rc=0, packet `cff2532d7562`. The receipt is `reviews/pr3-delta.json`. This was the last external pass. Each finding was closed with a test that failed first, or with source or run evidence:

| Sev | Finding | Disposition |
| --- | --- | --- |
| P2 | The last-part check passes whenever the namespace ends up clean, even if the loader rejected the part before running it, so a broken rollback on the run-time path could pass. | Accepted. The injected code now prints a marker only when every earlier part's names are bound, and the check requires that marker before the result line. Mutation M8b (section 6) has a broken run-time rollback behind an early rejection that restores the namespace fully: the check before this fix passed it, rc=0; the fixed check fails it, rc=1. |
| P2 | The dispositions cite probe and loader lines outside the frozen packet. | Answered from source. The cited lines are in `test_review_gate.sh` and `review_gate.py` at the candidate; the packet's contents are chosen by the controller, not by the author. Mutations M6 and M7b are the candidate-bound runs for the cited assertions. |
| P2 | After the test change, suite parity and the full lanes were recorded only for earlier trees. | Accepted. Section 14 records the suite comparison and the lanes on the final commit. |
| P2 | M7b changes the loader and the probe's cases together, with no matched control. | Accepted. Section 6 adds the M7b control: the same reduced probe with the loader unmutated passes all three probes. |
| P2 | The package import row omitted the driver program and the tarball identity. | Accepted. Section 8 records the program, the tarball hash and the output under both interpreters. |

## 14. Final candidate

`main` advanced to `ff23c52` (PR #256) after the delta review, so the single commit was rebased onto it. The only conflict was the `_SIBLINGS` table in `scripts/test_check_repo_hygiene.py`, resolved as the union of both sides; `review_gate.py` and the parts are unchanged by the rebase. Every run in this section is on the rebased commit, `c5cb781`, and only this section and the plan's follow-up list changed after them.

The suite runner from section 2 ran the eleven suites on a `git archive` copy of the new base `ff23c52` and of `c5cb781`. Each suite gave the same exit status and counts on both: `test_review_gate.sh` 313 ok, `test_review_client_order.sh` 19 ok, fixture reuse 6 ok, identity 25 ok, client compatibility 48 tests, abort-leak readiness 2 tests, `HazardHelper` 4 passed, `test_check_repo_hygiene.py` 13 passed, and the three suites without totals each one `: ok` line, all rc=0.

After the rebase `review_diff.py` also loads `review_diff_orca.py`. A copy holding only `review_diff.py` and `review_diff_clients.py`, as the redact probe builds it, still redacts when every controller part is present, so the probe's `redact_failed` under a fault still comes from the fault.

The lane runner from section 10 ran from the worktree with `CCL_BROAD_TEST_REASON=repo-required`; the worktree was clean and `HEAD` stayed `c5cb781` from start to end.

| Lane | Python 3.12.13 test venv | Python 3.14.5 venv from `requirements-test.txt` |
| --- | --- | --- |
| `make test-repo-gates` | rc=0 | covered by the CI `repository-gates` job |
| `make test-regressions-fast` | rc=0 | rc=0 |
| `make test-code-review-1` | rc=0 | rc=0 |
| `make test-code-review-2` (includes `test_review_gate.sh`) | rc=0 | rc=0 |
| `make test-code-review-abort-leak-1` under `unshare --user --map-current-user --pid --fork --mount-proc` | rc=0 | rc=0 |
| `make test-code-review-abort-leak-2` under the same `unshare` | rc=0 | rc=0 |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | rc=0 | covered by the CI `regression-heavy` job |

The package steps ran in a committed copy of `c5cb781`: `npm ci`, `npm run build`, `npm pack`, `npm test` (456 pass, 0 fail) and `npm run test:pack` (11 pass, 0 fail), rc=0. The tarball (sha256 prefix `8cebf7d9be657ac8`) ships the four `review_gate` parts beside the `review_diff` modules, and the section 8 import driver gave the same output from it under Python 3.12.13 and 3.14.5.

The delta fixes were not reviewed again externally; the delta pass was the last external pass, and its findings were closed with the M8b test that failed first and the evidence above.
