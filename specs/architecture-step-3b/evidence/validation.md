# Step 3b: checks and results

Section 11.12 of `specs/architecture-skill-consolidation/plan.md` ("the plan") measured a `product-rd-workflow` entry of 26,909 bytes. After that, the skill text changed in one place: a trigger was restored in the entry's summary of the technical design gate (+85 bytes, end of 11.12). The hook and the scripts did not change. The first eight checks below ran on the final commit. The last three compare behavior, and each says which text it measured.

| Check | Environment | Result |
| --- | --- | --- |
| `CCL_BROAD_TEST_REASON=repo-required CCL_SKILL_BASE_REF=origin/main make test` | Linux, full-history clone with the release tags | Passed (exit code 0) |
| `test_check_ccl_regressions.sh --heavy-only` | Same | One suite was stopped by SIGPIPE and passed twice when run alone; see "Final commit" |
| `make eval-routing` | macOS | Passed, with no blocking or advisory item |
| `check-ccl-skills.sh`, including the size gate and the register-anchor gate | macOS | `ccl_skill_check_clean_ok` |
| `python3 -m pytest hooks/test_skill_loading.py hooks/test_task_entry.py` | macOS | 37 passed |
| `python3 scripts/check-public-sanitization.py .` | macOS | `public_sanitization_ok` |
| `check_review_evidence_present.py`, after fetching the target branch | macOS | `review_evidence_present_ok: 6 review, 4 challenge` |
| `shared_git_surface_gate.py --base-ref origin/main`, with the intended PR title and body | macOS | Passed |
| Design-task comparison, on the 26,909-byte entry | Plan 11.12 | 36 runs, 33 valid; meets the pass criteria of plan 10.6 |
| Strictest task again, on the final text | End of plan 11.12, `retest-strictest-task.md` | 6 runs, 6 valid, 100,008 bytes loaded, below the baseline of 100,135 |
| Implementation probe, on the 26,909-byte entry. The entry later regained only one trigger of the technical design gate; the loading instructions and the hook did not change | Plan 11.12 | 8 runs, 8 valid. All 6 that loaded `product-rd-workflow` read both stage references before writing code. The other 2 went straight to `python-service-dev` |

## Final commit

The first eight rows ran on commit e1865f5, against origin/main 65956e3.

In the heavy lane, `test_impact_chain_gate_verdict_differential.sh` ended with exit code 141 and every other suite passed. The differences it printed before stopping are all among the ten it lists as expected. The cause is in the suite: line 305 runs `printf '%s\n' "$candidate_out" | head -8` under `set -o pipefail`. When the gate prints more than 8 lines, `head` can exit first and `printf` receives SIGPIPE. This branch did not change that script. Run alone twice on the same checkout, it ended both times with `impact_chain_gate_verdict_differential: ok (64 integration points, 10 named expected divergences, ...)`.

**Open:** that race condition is outside this change and is left to the next change that edits the script.

## Reviews

Plan 11.7 summarizes the reviews of the first two versions. A challenge is a second review that tries to break the version fixed after the first. In this directory:

- `review.json` and `challenge.json`: the first version.
- `review-2.json`, `challenge-2.json`, `delta-2.json`: what the second version added.
- `review3a.json`, `review3b.json`: independent reviews of the third version, which led to the changes in plan 11.10.
- `challenge-3a.json`, `challenge-3b.json`: challenges of the third version; what was done is in the `-dispositions.md` file of the same name.
- `delta-3.json`: the incremental review after the challenge.
