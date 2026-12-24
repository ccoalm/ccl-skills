# 022: Repair the wiring test and run the heavy lane in CI

The regression runner `test_check_ccl_regressions.sh` has two sets of suites: a fast lane, which every `make test` runs, and a heavy lane, which needs `--full`.

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`. A security review does not apply, because the security posture is unchanged. No existing check changes its rules. The heavy lane can now block a merge. Status: done; PR #5 was merged on the maintainer's explicit instruction, as `95f06b2` on 2026-08-15.

## The two problems

- **`test_register_firing_path_wiring.sh` failed on every run.** Its fixture pointed at a heading in the README, and that heading no longer existed. The suite depended on wording that it does not own.
- **No CI job ran the heavy lane.** A comment in the script assumed a job that `ci.yml` never had, so nobody saw the failure. It came to light only when someone ran `--full` during `specs/021-impact-chain-gate-date-require/plan.md`.

Each made the other worse, so they were fixed together. The maintainer wanted both fixed before PR #5 was merged.

## What changed

**The wiring test brings its own anchor.** The fixture writes and commits its own note, `wiring-fixture-note.md`, and points at its heading. The README is not involved, and the old heading was not put back into it, because that would tie the README to a test.

**The test checks how many assertions it has.** The suite claimed 16 assertions but ran 13, and nobody could tell where 16 came from. A new self-test requires three numbers to agree: the assertions listed in the script, the expected number, and the number that ran. The total was then 14: the 13 existing cases plus this self-test.

**CI has a new parallel job, `regression-heavy`.** It ran `--full` at the time. `specs/036-ci-parallel-shards/plan.md` later limited it to the heavy lane.

### A new CI job must copy the base-ref guard

The first run of the new job failed. `test_check_ccl_skill_catalog.sh` clones the CI checkout and runs the checker in the clone, and the clone has neither local branches nor `origin/main`. The impact-chain gate stopped with `impact_chain_merge_base_missing: origin/main`.

The `repository-gates` job avoids this by exporting `CCL_SKILL_BASE_REF`. The new job had copied its installation steps but not that step. It now has the same block word for word. A local simulation gave the same error without the variable and passed with it.

### Rejected: finding a heading in the README automatically

The first version searched the README for a suitable heading at run time. It had to recognize fenced code blocks to skip fake headings, and reviews found three ways to fool it: a heading inside a fence, mixed fence markers, and a closing fence followed by text. Every fix refined a Markdown parser the test did not need. All the suite needs is one anchor that can be found and altered, so the parser was removed.

## Results

| # | Check | Result |
| --- | --- | --- |
| 1 | The wiring test on the current README, where the old anchor is gone | passes: `register_firing_path_wiring_tests_ok (14 assertions)` |
| 2 | Anchor fixed, expected count not yet fixed | failed with `expected 16 assertions, saw 13`, which shows that the count check works |
| 3 | Listed, expected and executed assertions | all 14 |
| 4 | `--full` on the final candidate `9119e81` | passes, with all heavy suites green; the wiring test took 141 s. `make test` exited 0 |
| 5 | First CI run (31895063645 on `19a04b6`) | `regression-heavy` failed for the reason above; the other jobs passed |
| 6 | CI run after the fix (31896468755 on `0fd26e7`) | all four jobs passed: `repository-gates` 16m0s, `regression-heavy` 7m9s, and `npm-packages` once for each of the two npm packages of the time |

A failing suite does fail the command that CI runs. While the wiring test was still broken, the runner recorded `status=1` for it and exited with 1.

The new job adds about 10 minutes of runner time to each push. It was not on the critical path.

## Reviews

By `codex`. A challenge is a second review of the same candidate that tries to break the change. The budget of five reviews and challenges was used up, and no P0 or P1 was left open.

| Chain | Candidate | Findings and what was done |
| --- | --- | --- |
| `heavy-lane-r1` | `26f50106…` (commit 6efaec9) | Review 3 × P2, challenge 3 × P1: the fake heading in a code fence, no test for "no heading found", an unverifiable count, missing CI evidence, unfilled results. All handled as above, except two requests. Running the whole suite a second time with one case deliberately dropped would add 144 s to every run, and the observed 16-versus-13 failure already shows the same thing. A tool that injects faults into CI is not worth its cost, because the broken wiring test had already shown that a failing suite makes the whole command fail |
| `heavy-lane-r2-probe` | commit ab3b91a | P1: the count contradicted the acceptance text; the text given to the reviewer was outdated, and the code was right. P2: mixed fence markers. P1: final results still missing. (`heavy-lane-r2` failed at startup without reaching a model) |
| `heavy-lane-r3` | `f0503dc5…` (commit 2eb2739) | Review 2 × P1 and 1 × P2, challenge 2 × P1. Both found the closing-fence problem, the third of its kind, which led to removing the parser. The rest repeated earlier points: final results still missing (then filled in), no run with a dropped case, and no CI run yet (rows 5 and 6 above) |

**Accepted limit:** two changes came after the last review: the removal of the parser, and the base-ref block in `ci.yml`. All deterministic checks passed on the first and CI passed with the second. The merge decision was made with this disclosed.
