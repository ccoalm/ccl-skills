# WP-4a (Batch 4) Validation & Benchmark Evidence

## 1. Baseline & Scope

- **Base**: `origin/main` `72306ff3d61281c33bdb4409054d44d099f9dd70` (rechecked with `git ls-remote origin refs/heads/main` at handover, `0` commits behind).
- **Branch**: `feat/wp4a-ci-tail-and-npm-build`, one commit on the base. The first pushed candidate was `c0cf308`; this record covers the Revision 2 candidate (see `specs/wp4a-ci-tail-and-npm-build/plan.md` §Revision 2).
- **Hosts**: Section 2 carries over records from the previous implementer's macOS sandbox. Sections 3–7 were run on a Linux host with authenticated reviewer CLIs, on the Revision 2 candidates named in each section.

## 2. RED-First Baseline (carried over, previous host)

Recorded by the previous implementer against `f9026d37`; not rerun here except where Section 4 says so. The focused commands select the new fixture-reuse tests only; full-suite results are in Section 4.

| ID | Focused command | Pre-fix result on `f9026d37` |
| --- | --- | --- |
| `T1` | `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | `rc=1` (`0/5` checks passed) |
| `T2` | `python3 -m unittest hooks.test_proposed_next.FixtureReuseAndParityTests` | `rc=1` (`FAILED (failures=2)`: no shell/in-process split; symlinked `TMPDIR` path mismatch) |
| `T3` | `python3 -m unittest hooks.test_agy_bridge.FixtureReuseTests` | `rc=1` (`FAILED (failures=2)`: no runtime-only hook copy; `4` `git` spawns per `protected_repo()` call) |

The Revision 1 `T4` record and mutants `M10`–`M12` exercised the build-reuse test and reuse script that Revision 2 withdrew, so they are historical only and support no claim about this candidate. The Revision 2 npm checks are `npm test` and `npm run test:pack` in Sections 4 and 7.

## 3. Wall-Clock Benchmarks

The previous host's `N=5` table is superseded by this host's interleaved runs (`main` checkout at `72306ff` vs the candidate worktree, same venv; load average about `9`–`13`). Command per cell: `python3 -m pytest -q -p no:cacheprovider hooks/<suite>.py`, every run `rc=0`.

| Suite | `main` runs (s) | Candidate runs (s) | Result |
| --- | --- | --- | --- |
| `hooks/test_proposed_next.py` | `144.354`, `114.616`, `113.556` | `9.584`, `9.581`, `14.523` | medians `114.616` vs `9.584`, about `12x` faster |
| `hooks/test_agy_bridge.py` | `52.480`, `52.675`, `52.706` | `51.367`, `51.326`, `52.406` | medians `52.675` vs `51.367`, about `1.03x` (dominated by the fixed `10s` lock-wait case and real hook runs) |

`test_review_gate.sh` took `275s` for `311/311` checks on the candidate (single run under load, no paired baseline here). The Revision 1 npm timing row measured the withdrawn reuse path and is dropped.

## 4. Candidate Verification (this host)

These ran on the challenged candidate `112b061`; Section 7 reruns the affected ones on the final candidate. All commands ran from the candidate worktree with `umask 022`, the repository test venv first on `PATH`, `ALIAS_AUDIT_CMD` set to the private alias audit, and `R0_BASE=origin/main`.

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | `rc=0`, `6/6` checks |
| `python3 -m pytest -q hooks/test_proposed_next.py` | `rc=0`, `89 passed, 306 subtests` |
| `python3 -m pytest -q hooks/test_agy_bridge.py` | `rc=0`, `73 passed, 48 subtests` |
| `bash skills/code-review/scripts/test_review_gate.sh` | `rc=0`, `311/311` checks, unmodified candidate |
| `unshare --user --map-current-user --pid --fork --mount-proc make test-code-review-abort-leak-1` | `rc=0` |
| `unshare --user --map-current-user --pid --fork --mount-proc make test-code-review-abort-leak-2` | `rc=0` |
| `npm test` (in `packages/ccl-skills-npm`) | `rc=0` |
| `npm run test:pack` (in `packages/ccl-skills-npm`) | `rc=0`; one `npm pack`, no build step |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast` | `rc=0` |
| `python3 scripts/check-spec-references.py .` | `rc=0` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` | `rc=0` |
| `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-repo-hygiene.py .`, `python3 scripts/test_lane_isolation.py`, `python3 skills/tighten-doc/scripts/doc-lint-repo.py .`, `python3 scripts/check-markdown-links.py .` | all `rc=0` |

The abort-leak legs need a PID namespace on this host because the session's subreaper is not PID 1; the `unshare` form gives the legs a real PID 1. Section 7 records the final gate runs on the committed candidate, including `check-ccl-skills.sh` and `test_check_ccl_regressions.sh --heavy-only`.

## 5. Review-Fix RED/GREEN Evidence (this host)

Each fix was checked against the code before it: the new assertion fails on the old code (RED) and passes on the fix (GREEN). Shell-helper mutants ran from a disposable copy of the two scripts in the session scratch directory; the Python mutants edited the worktree file, ran one focused test, and restored the file from a backup copy before anything else ran.

| Fix | Command | RED (old code or mutant) | GREEN |
| --- | --- | --- | --- |
| `json_fields` / `json_lacks` accept exactly one JSON document | `bash test_review_gate_fixture_reuse.sh` next to a copy of `test_review_gate.sh` from `c0cf308` | `FAIL` on the parity check, suite `rc=1` | `ok`, suite `rc=0` |
| Same helpers, first-document-only mutant (`length >= 1`) | same disposable copy with the mutant helpers | `FAIL` on the parity check, suite `rc=1` | `ok`, suite `rc=0` |
| `prune_dead_pgid_records` keeps records when `ps` fails | same disposable copy with the `112b061` helpers | `FAIL` on case 3b, suite `rc=1` | `ok`, suite `rc=0` |
| Same, status-masking mutant (`\|\| true` restored, failing `ps` prints a partial list) | same disposable copy with the mutant helper | `FAIL` on case 3b, suite `rc=1` | `ok`, suite `rc=0` |
| Same, mutant without the empty-snapshot guard | same disposable copy with the mutant helper | `FAIL` on case 3b, suite `rc=1` | `ok`, suite `rc=0` |
| `_fixture_is_clean()` rejects a symlinked skill directory | `python3 -m pytest -q hooks/test_proposed_next.py -k shell_parity`, directory check removed | `AssertionError: True is not false`, `rc=1` | `1 passed`, `rc=0` |
| Clone worktree enumeration names its own linked checkout | `python3 -m pytest -q hooks/test_agy_bridge.py -k zero_per_call`, `gitdir` rewrite removed | `1 failed`, `rc=1` | `1 passed`, `rc=0` |
| Fixture Git ignores hostile host config | same command with `HOME` holding a gitconfig that forces commit signing with a failing signer; RED used the `112b061` test file | `1 failed`, `rc=1` | `2 passed` (`-k 'zero_per_call or Worktree'`), `rc=0` |

The intermediate `build-assets.mjs` output-path checks were withdrawn with the alternate output (Section 6), so their RED/GREEN runs support no claim about the final candidate.

## 6. Dual-Track Review & Challenge

All passes selected Codex (`openai`, `native_skill_binding=established`); Claude was excluded as the implementer family. Receipts are stored as issued in `evidence/reviews/`.

- **Review** on `c0cf308` (`bash skills/skill-extraction-workflow/scripts/extraction_review_gate.sh --mode review --base 72306ff3d61281c33bdb4409054d44d099f9dd70 --implementer-family claude --stage build --risk-tag shared-gate --review-harness`): `rc=0`, `status=findings`, `4` P1 + `7` P2, packet `34cefebc2460`, receipt `reviews/review.json`. All four P1s and two P2s targeted the npm reuse mechanism, which Revision 2 withdrew instead of patching (plan §Revision 2). Other P2s: multi-document `jq` parity fixed (Section 5); the in-process hook path now propagates exceptions, and `test_internal_errors_warn_without_leaking_inputs`, `test_oversized_or_malformed_input_fails_soft_without_transcript_echo` and `test_long_optional_lists_and_wraps_finish_within_hook_timeout` call `run_shell_hook` (the real wrapper, with its `5s` timeout and empty-stderr assertion); RED/GREEN attribution and the blocked abort-leak run fixed in this record (Sections 2 and 4).
- **Challenge** on `112b061` (same script, `--mode challenge` with a focus on cache poisoning, symlink/TOCTOU races, `GIT_*` leakage, the alternate-output guard, single-pack provenance, hook fallback, `jq` parity, PGID tracking, and bypass-by-omission): `rc=0`, `status=findings`, `2` P1 + `6` P2, packet `c63ea2fafb9a`, receipt `reviews/challenge.json`. Dispositions: alternate-output race fixed, then withdrawn with the output (below); failed `ps` snapshot fixed (present on `main` too); hook-fixture Git config, symlinked skill directory, worktree enumeration, and weak multi-document cases fixed (Section 5); missing pack/publish context is an input gap, answered below; stale `T4`/`M10`–`M12` evidence fixed (Section 2).
- **Delta review** of the post-challenge fixes, `112b061..bf49ab7` without the receipts (`bash skills/code-review/scripts/review_gate.sh --mode review --base 112b061 --paths <changed files> --implementer-family claude --stage build --risk-tag shared-gate --review-harness --review-chain-id wp4a-delta-1 --autonomous-review-index 1 --challenge-budget 1`): `rc=0`, `status=findings`, `1` P1 + `8` P2, packet `a0d855d0f41f`, receipt `reviews/delta.json`. A first attempt with `--challenge-budget 0` returned `rc=2`, `reason_code=invalid_input` (`shared-gate` needs a challenge budget) and reviewed nothing. Dispositions, settled with tests or source evidence because this was the last external pass:
  - P1 path replacement after the exclusive claim, and P2 claim-before-Git-preflight and empty-argument RED isolation: third finding on the alternate-output path. Removed at the root: `build-assets.mjs` and `test-build-modes.mjs` are back to `main` (plan §Revision 2), so the final candidate adds no npm filesystem write path.
  - P2 failing `ps` shim printed nothing: the shim now prints a non-matching PGID before failing, and an empty successful snapshot has its own case; both mutants are killed (Section 5).
  - P2 retained PGID records could signal a recycled group: source evidence. Group signalling (`kill -KILL -<pgid>`) iterates only `review_owned_pgids verified`, which skips leaderless records and requires the leader's recorded start time plus a command line naming this run's private `WORK` path; retaining a record never bypasses that check. Both abort-leak legs pass (Section 7).
  - P2 shell-wrapper dispatch not shown: the three tests named in the Review bullet call `run_shell_hook` directly; `test_long_permission_lines_finish_within_hook_timeout` already runs `host-input.py` as a subprocess.
  - P2 publish provenance not shown: `git diff origin/main -- .github/workflows/npm-publish.yml` is empty, so publish still runs `npm test`, an explicit `npm run build`, then `npm run test:pack`, whose `check-pack-suite.mjs` `before()` packs once and asserts exit `0`; publish uploads the artifact named in `artifacts/pack-metadata.json`.
  - P2 `AC-5` and evidence rows: Section 7 now records the final candidate gates; Section 5 rows now carry exit status and where each mutant ran. A full `make test` run is not a local requirement for this change (CI runs every lane); the lanes the change touches ran locally.

## 7. Final Gates

Final candidate code `43fc910` (single commit on `72306ff`), same environment as Section 4. The landing commit differs from it only in `plan.md` and this record; the `check-ccl-skills.sh`, review-evidence, spec-reference, shared-surface, sanitization, doc-lint, link and both regression-lane rows below were rerun on the landing commit with the same results.

| Command | Result |
| --- | --- |
| `bash skills/code-review/scripts/test_review_gate_fixture_reuse.sh` | `rc=0`, `6/6` checks |
| `npm test` and `npm run test:pack` (in `packages/ccl-skills-npm`) | both `rc=0` |
| `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | `rc=0`, `alias_audit_ok`, `r0_status=private-ok` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base origin/main` | `rc=0` |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast` | `rc=0` |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `rc=0` |
| `python3 scripts/check-spec-references.py .`, `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main`, `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-repo-hygiene.py .`, `python3 scripts/test_lane_isolation.py`, `python3 skills/tighten-doc/scripts/doc-lint-repo.py .`, `python3 scripts/check-markdown-links.py .`, `python3 scripts/check-skill-count.py .` | all `rc=0` |

`hooks/test_proposed_next.py`, `hooks/test_agy_bridge.py` and `test_review_gate.sh` are byte-identical between `bf49ab7` and `43fc910`. On `bf49ab7` they passed (`89` and `73` tests, `311/311` checks), as did both `unshare` abort-leak legs (`rc=0`).
