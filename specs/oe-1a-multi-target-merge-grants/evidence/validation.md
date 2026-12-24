# Checks of `oe-1a-multi-target-merge-grants`

Baseline: `main` `82855f45`. The first version was based on `dc4279a8` and rebased without conflicts before the push. What changed and why: [plan.md](../plan.md), which also explains the terms. `(absent)` marks a file that has since been removed from the repository, `(external)` a tool that is not part of it.

## 1. Failing first, then passing, and mutations

- **The gap on the baseline (`dc4279a8`):** `'完成并合并 PR #123'` arms and allows the merge. With a second number, `'完成并合并 PR #123 #124'` writes no sentinel and the merge is refused.
- **RED, tests added and implementation unchanged:**
  - Several numbers: `bash hooks/test_merge_authorization_prompt.sh` (absent) printed `FAIL pass=137 fail=14` (`rc=1`), `bash hooks/test_guard_merge_authorization.sh` printed `FAIL pass=538 fail=28` (`rc=1`).
  - Short instructions, and choosing `gh` or `glab` without looking at `PR`/`MR`: `FAIL pass=206 fail=23` (`rc=1`) and `FAIL pass=581 fail=5` (`rc=1`) from the same two commands.
- **GREEN, with the implementation:** `test_merge_authorization_prompt_ok pass=229` (`rc=0`) and `test_guard_merge_authorization_ok pass=586` (`rc=0`).
- **Mutations:** 15 changes that break the code were made one at a time in temporary copies outside the repository, and the suites went red (`rc=1`) for every one.
  - Using up a number: leave it in the list; refresh `mtime` when writing back; skip `epoch_is_current` afterwards.
  - Locking: go back to `[ -f "$sentinel" ]` before the lock; drop `acquire_lock`.
  - Checking the command: skip the check that the number is authorized, or the check of `--repo`.
  - The stored list: allow more than 10 numbers; exit early (`exit 0`) on a repeated number; drop the lower or the upper length limit of the schema; replace `\A...\z` by `^...$`.
  - Reading the instruction: allow bare numbers after a half-width comma without a space; let the short form start at 1 number, which takes over instructions that should store the single `armed <id>`; allow the mixed prefixes of `#12 3`.

## 2. Local gates and full lanes

All commands exited with `rc=0`:

| Command | Key output |
| --- | --- |
| `python3 hooks/test_hook_field_reads.py` | `576 cases, 0 failures` |
| `REQUIRE_BASELINE=1 python3 hooks/test_hook_remaining_field_reads.py` | `532 remaining-hook differential cases match baseline`; `merge-prompt-target-goal` still starts `2` `jq` processes |
| `python3 hooks/test_agy_bridge.py` | `Ran 74 tests OK` |
| `make test-repo-gates` with `CCL_SKILL_BASE_REF=origin/main` | `repo_gates_ok: 41 suites` |
| `make test-regressions-fast` | `regression_fast_lane_ok: 48 suites` |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `regression_heavy_lane_ok: 9 suites` |
| `make test-code-review-1`, `make test-code-review-2` | `code_review_shard_1_ok`, `code_review_shard_2_ok: 10 suites` |
| `make test-code-review-abort-leak-1`, `make test-code-review-abort-leak-2`, in a PID namespace made with `unshare` `(external)` | `review_gate_abort_leak_ok` for all three runs (leg 1, and leg 2 with two clients) |
| `npm --prefix packages/ccl-skills-npm test` | `483 pass, 0 fail` |
| `npm --prefix packages/ccl-skills-npm run test:pack` | `26 pass, 0 fail` |
| `python3 scripts/check-skill-count.py .` | `skill_count_ok: READMEs agree with skills/ (33)` |
| `python3 scripts/check-public-sanitization.py .` | `public_sanitization_ok` |
| `python3 scripts/check-spec-references.py .` | `spec_reference_check_ok` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --base-ref origin/main` | `shared_git_surface_gate_ok` |
| `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py` | `review_evidence_present_ok` |
| Private R0 audit, the check for leaked private names | `alias_audit_ok`, `r0_status=private-ok`, `ccl_skill_check_clean_ok` |

## 3. Security screening and external reviews

**Security review (`security-review`): `pending-dedicated-review`.** A read-only threat screening and the cases `TC-SEC-01` to `03` and `TC-1A-EDGE-01` to `02` were done. The repository has no dedicated security reviewer to sign off, so under `skills/feature-risk-router/references/security-review-gate.md` the state stays pending, and the maintainer decides when merging.

**Reviews by another model family** (`extraction_review_gate.sh`, reviewer `claude`, implementer family `gemini`). Where the table says "then", the second commit is the same candidate after the rebase from `dc4279a8` to `82855f45`; "against" names the commit it was compared with. A challenge is a second review that tries to break the fixed candidate.

| Receipt | Candidate | Findings and what was done |
| --- | --- | --- |
| [review-1.json](reviews/review-1.json) | `62d0f7dc`, then `6a9a8a8c` | 3 P3: the wording of the message when writing back fails halfway, and boundary tests for the schema length and `\A...\z`. All fixed |
| [challenge-1.json](reviews/challenge-1.json) | `cc24f503`, then `321f1201` | 1 P2: `#1,234` was split at the thousands separator. A half-width `,` now needs whitespace or a `[!#]` prefix after it |
| [delta-1.json](reviews/delta-1.json), incremental | `08cf8cf2`, then `cf21ed5c` | 2 P3: allow the full-width list `123，124` without a space again, and run the negative cases under `LC_ALL=C`. All fixed |
| [delta-2.json](reviews/delta-2.json), incremental | `521cee1b`, then `623d4bff` | 1 P3, the mirror image of the first finding of `delta-1`: `#1，234` typed with a Chinese input method cannot be told from a list like `123，124`. Kept as it is: the natural list with a full-width comma stays allowed, and only `#1,234` with a half-width comma is refused as a thousands separator |
| [delta-3.json](reviews/delta-3.json), incremental | `4d0ad82a`, against `ce51298e`: shorter plan and validation documents | 2 P3: the output lines of the gates and the `touch`/`find` handshake of `TC-1A-EDGE-02` were missing. Added to this file and to `plan.md` |
| [review-2.json](reviews/review-2.json) | `ee2002ee`, against `a4ba62e5`: short instructions, and choosing the CLI without looking at `PR`/`MR` | `passed`, no findings |
| [challenge-2.json](reviews/challenge-2.json) | `ee2002ee`, against `a4ba62e5` | 1 P2 and 1 P3: the French thousands separator in `merge 1 234` and the full-width one in `合并 12，345` can be read as several numbers. **Accepted risk:** the user explicitly chose to keep the short form without a prefix (`合并 101 102`) and natural lists with a full-width comma. Only the half-width `#1,234` is refused as a thousands separator, and mixed prefixes such as `#12 3` stay refused |

After `challenge-2`, only `review-2.json`, `challenge-2.json` and this record were committed.
