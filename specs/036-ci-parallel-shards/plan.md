# 036: Split the code-review and regression jobs again

**Classification:** `gate implementation`, risk tags `shared-gate` and `release-ops`, as for `specs/035-ci-critical-path-split/plan.md`. Security posture is unchanged. Status: done, landed through PR #25.

## The problem

After 035, the slowest job was `code-review-regressions` at 12m11s, with 15 suites one after another. `regression-heavy` came next at 7m39s to 9m33s, because `--full` ran the fast lane and then the heavy lane in one job. The runner had no way to run the heavy lane alone.

## What changed

- **`test-code-review` is split into `test-code-review-1` and `test-code-review-2`,** each with its own CI job. The suites are divided by their measured times, so that both jobs take about as long. A comment in the Makefile records the times. Use it to rebalance when a suite is added.
- **The runner has a new mode, `--heavy-only`.** `regression-heavy` uses it, and a new job, `regression-fast`, runs `--fast`. CI no longer calls `--full`; locally it still runs both regression lanes. `--fast` and `--full` each run the same suites as before.
- **A suite that is not registered in a lane stops every lane.** It used to be only a warning, backed by a test that was itself registered in the fast lane. If that test had been removed from the list, nothing would have failed. Whoever adds a `test_*.sh` file must now register it before any lane passes.
- **A new test, `test_regression_runner_lanes.sh`,** uses stub suites to check that each mode runs exactly its own lane, that no suite is listed twice, within a lane or across both, that a failing suite fails the whole run, and that an unregistered suite is refused.

Three or more shards were not worth it: the longest single suite, `init_policy_matrix`, took 251 s, which seemed to limit any split to about five minutes. `specs/037-ci-intra-job-parallel/plan.md` showed that this limit was wrong, because that suite could itself run in parallel.

## Changing the names of required checks

Splitting a job removes its old name, and branch protection lists jobs by name. The final list for `main` is `repository-gates`, `npm-packages`, `regression-heavy`, `regression-fast`, `code-review-regressions-1` and `code-review-regressions-2`; `code-review-regressions` goes away.

**Replace the whole list in one PATCH request and read it back before `dev` is merged into `main`.** Adding and removing names in separate steps leaves a window in which a red shard could be merged. If an old name stays in the list by mistake, the merge waits forever, which is inconvenient but safe. The change to the repository setting was left to the user. On 2026-12-24, `gh api repos/ccoalm/ccl-skills/branches/main/protection/required_status_checks` listed all six. PR #25 went into `dev`, which was not protected, so it did not depend on the setting.

A temporary job under the old name was suggested twice and rejected. A stale name can only block a merge, and the extra job would have to wait for both shards and be removed again later.

## Results

| # | Check | Result |
| --- | --- | --- |
| 1 | The output of `make -n test` compared with 035 | the same 38 lines |
| 2 | The two shards | no overlap; together exactly the 15 suites |
| 3 | `--heavy-only` | before the change: usage text and exit 2. After it: 4 heavy suites, 4 timing lines, `test_check_ccl_regressions_heavy_only_ok`, exit 0 in 4m06s |
| 3c | The new lane test on stub suites | passes and is registered in the fast lane |
| 4 | Exit codes of `--list-unregistered`, `--bogus` and `-h` | the same as before |
| 5 | How often CI runs each suite | once |
| 6 | CI run 32597617633 on `3706216` | all six jobs passed: `regression-fast` **7m11s**, shard 2 6m14s, shard 1 5m45s, `regression-heavy` **3m35s**, `repository-gates` 2m11s, `npm-packages` 52s. The whole run went from about 12 to **about 7.2 minutes**. The target for the slowest job was about 6.5 minutes, which the final run in row 7 met |
| 7 | Final CI run 32598355246 on `1d773f2` | all six jobs passed: shard 1 6m11s (the slowest), `regression-fast` 5m53s, shard 2 5m13s, `regression-heavy` 2m57s, `repository-gates` 1m57s, `npm-packages` 54s |

The total runner time stays about the same: two more jobs cost about 80 s of setup.

## Reviews

Eight chains by `codex`. Each chain covers one fixed candidate with a review and then a challenge, a second review that tries to break the change. Several were repeats, because `dev` moved twice or the package sent to the reviewer (the diff and its context) was faulty. The last challenge, on `1d773f2`, was clean. The last review raised only the change of the required checks, which the PATCH procedure above had already dealt with, so no P0 or P1 was left open. That point came up in almost every chain, because a diff cannot prove a repository setting.

This verdict holds only for `1d773f2`: after it only this plan could change, to record evidence, and a change to any code file would have meant running the whole review again.

| Chain | Candidate | New findings and what was done |
| --- | --- | --- |
| `spec036-shards-r1` | `e34fb165…` (6f62428) | P1 from review and challenge: the order of changing the required checks → one PATCH request. P2: `--heavy-only` had no test → the lane test |
| `spec036-shards-r2` | `429d9138…` (b998c31) | P1: add a job under the old name → rejected, as above. P1: the check for unregistered suites could be switched off by removing its own test → it now fails every lane |
| `spec036-shards-r3` | `d373543a…` (5f5b141) | Nothing new |
| `spec036-shards-r4` | `e4725a0f…` (73a62ca) | P2: `make help` did not list targets with a digit → fixed. P2: a suite in two lanes was not noticed → checked now |
| `spec036-shards-r5` | `d796363d…` (3706216) | Challenge clean |
| `spec036-shards-r6` | `201253ab…` (merge 17db43b) | P1: the package did not show that merging `dev` had dropped no row from the source register, the table where both branches had added a row for their changes → shown by comparing with both parents: base 190 rows, one new on each side, 192 after the merge |
| `spec036-shards-r7` | `8247f057…` | P1: extra lines beginning with `+` and `-` broke the patch in the package; a fault in the package, not in the change |
| `spec036-shards-r8` | `716c5662…` (1d773f2) | Challenge clean |
