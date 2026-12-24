# Step 2: checks and results

Step 2 of `specs/architecture-skill-consolidation/plan.md` merged two architecture skills into one. Baseline `origin/main` 2126c9d. Commands ran from the root of the candidate worktree unless stated otherwise.

## Zero loss

| Check | Command | Result |
| --- | --- | --- |
| Moved references | `python3 specs/architecture-skill-consolidation/evidence/migrate_refs.py . origin/main verify` | `VERIFY_OK files=46`: the 3 merged files are byte-identical to what the script rebuilds from the two old files, 30 files are byte-identical to the old ones, and 13 changed only a file-name citation or one phrase |
| Old entry text | `python3 specs/architecture-skill-consolidation/evidence/entry_rules.py . origin/main verify` | `entry_rules verbatim=123 hand_merged=13 lost=0`, and the rules file equals the script's output |
| Entry index | Files in `references/` compared with the file names in the entry | All 48 are in the index, and the index names no missing file |
| Shared regions of the merged files | The command under `## Shared-region grep gate` in each file | No hits in any of the three |

The scripts prove that the content is the same and that no block was dropped. Whether the 7 groups of hand-merged rules keep the meaning of both originals is a human judgment; `specs/architecture-skill-consolidation/zero-loss-map.md` lists each group.

## Failing first, then passing

| Change | Red | Green |
| --- | --- | --- |
| The locator gate resolves files that moved | 7 new cases written first; on the unchanged gate the suite stops at the first one (expected rc=0, got rc=1) | `register_firing_path_resolution_tests_ok (66 assertions)` |
| The installer moves the two old architecture directories to a backup | Test extended first; on the unchanged script it stops at the assertion that the old Go directory is gone from OpenCode's own skill directory | `install_opencode_skill_migration_tests_ok` |
| Routing pointers | The candidate's suite on an export of the baseline (`POINTER_ROOT`): 15 assertions fail, 10 added in this round and 5 repointed to new paths | On the candidate, `routing_pointer_integrity_ok` |

Each of the five protections of the migration table has a case that goes red: the rule text is rewritten after the move, the new path does not exist, the old path comes back, nothing cites the entry, and the target is outside the repository.

## Source register

The source register is the log of skill changes and their evidence. A locator in it names a file and an anchor, a phrase that must occur in that file.

`ruby skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb .` printed `register_firing_path_moved_paths_used: 12` and `register_firing_path_resolution_ok (671 locators resolved)`.

- 12 locators to old skill files resolve to the new paths, and every anchor still matches.
- 1 locator to the retired parity script and 3 to the rewritten "Node.js has no architecture skill" wording are exempted by the existing mechanism, each bound to the digest of its row. Rows added in this round point to the new wording.
- The routing-existence check now exempts 15 historical rows and 1 row in the register of `platform-observability`, all by digest. The Markdown citation check exempts 4 historical citations. In the routing-drift test, one case puts a routing word on every scanned line. Its comment said that it filtered by the exemption table, but the code did not. That had been harmless because the names exempted earlier were no longer in the register. The filter was added, with an assertion for each entry of the table.
- The obligation ledger in `specs/065-uiux-evidence-delivery` is a frozen list of rules, each with its carrier, the place that now states it. One row named the old Python entry. As in cff2e76 and 748037c, only the carrier was updated: it now names the same obligation in the Routing section of the new entry. The readable index was regenerated and `test_obligation_ledger_repo_audit.sh` passes.
- **Resolved later:** the new rows briefly took `source-register.md` to 1,053,439 bytes, above the review gate's limit of 1,048,576 for a single skill file, so no review that touches `skill-extraction-workflow` could start. Shortening the new rows brought it to 1,046,980, a margin of about 1.6 KB. One or two more rounds of normal additions would hit the limit again, which needed a decision of its own: the change described in `specs/review-skill-file-bound/plan.md` then removed the limit per file.

## Routing

Static analysis, `ruby skills/skill-extraction-workflow/scripts/eval-routing.rb .`: `blocking: none`, `advisory (0)`.

Bank structure, `bash skills/skill-extraction-workflow/scripts/test_routing_bank_integrity.sh`: `routing_bank_integrity_ok rows=163`.

## Measured routing

`eval-routing-bank.rb --model sonnet --replicas 10`. The baseline `origin/main` 2126c9d ran only the 15 affected cases; the candidate also ran 4 new ones. A case fails if any of its 10 runs picks the wrong skill. The default haiku tier is only for screening, so the conclusions use the sonnet tier.

Each result cell gives the verdict and how often each skill was chosen. "First run" used an earlier version of the candidate. After it, the only routing text that changed was one phrase in the description of `product-rd-workflow` ("no matching stack owner" became "no stack owner") and the wording of one pointer in the bodies of `python-service-dev` and `go-microservice-dev`. "Retest" ran all 19 cases again on e1f7eca. No `SKILL.md`, routing-bank or `agent-context/` file changed after that, so the retest also holds for the final commit. `error` means that the judging call itself failed. It is not counted as a wrong choice, so two cases passed on 9 and 8 valid runs.

In the table, *architecture* stands for `software-architecture`. On the baseline, *go-arch* and *py-arch* stand for the two old skills `go-microservice-architecture` and `python-service-architecture`.

| Case | Expected on baseline | Baseline | Expected on candidate | First run | Retest |
| --- | --- | --- | --- | --- | --- |
| `new-arch-vs-dev` | go-arch | PASS: go-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `new-py-arch` | py-arch | PASS: py-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `new-go-dev` | `go-microservice-dev` | PASS: 10 | `go-microservice-dev` | PASS: 10 | PASS: 10 |
| `p-go-scale` | go-arch | PASS: go-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `p-go-errgroup` | `go-microservice-dev` | PASS: 10 | `go-microservice-dev` | PASS: 10 | PASS: 10 |
| `miss-refactor-python-unqualified` | py-arch | FAIL: py-arch 8, `python-service-dev` 2 | architecture | PASS: 10 | FAIL: architecture 7, `python-service-dev` 3 |
| `route-python-multitenant-arch` | py-arch | PASS: py-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `route-python-eventdriven-arch` | py-arch | PASS: py-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `route-python-dataplatform-arch` | py-arch | PASS: py-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `route-go-multitenant-arch` | go-arch | PASS: go-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `route-go-eventdriven-arch` | go-arch | PASS: go-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `route-go-dataplatform-arch` | go-arch | PASS: go-arch 10 | architecture | PASS: 10 | PASS: 10 |
| `gap-rust-service` | `product-rd-workflow` | FAIL: `go-microservice-dev` 8, `product-rd-workflow` 1, none 1 | `product-rd-workflow` | FAIL: `go-microservice-dev` 6, none 4 | FAIL: `go-microservice-dev` 7, architecture 3 |
| `route-nodejs-multistage-to-product-rd` | `product-rd-workflow` | FAIL: `product-rd-workflow` 8, `nodejs-service-dev` 2 | `product-rd-workflow` | PASS: 10 | PASS: 9, error 1 |
| `route-nodejs-architecture-not-go-python` | `product-rd-workflow` | FAIL: `nodejs-service-dev` 4, `product-rd-workflow` 3, none 3 | architecture | PASS: 10 | PASS: 8, error 2 |
| `route-cross-stack-domain-model` | — | new case | architecture | PASS: 10 | PASS: 10 |
| `route-typescript-service-architecture` | — | new case | architecture | PASS: 10 | PASS: 10 |
| `route-local-dto-field-not-architecture` | — | new case | `go-microservice-dev` | PASS: 10 | PASS: 10 |
| `route-add-trace-existing-path-not-architecture` | — | new case | `platform-observability` | PASS: 10 | PASS: 10 |

Of the 15 shared cases, 4 failed on the baseline. The first run failed 1, `gap-rust-service`, which also fails on the baseline, and no case got worse. All 4 new cases passed, including two that check that a request is not sent to the architecture skill.

The retest failed 2. `gap-rust-service` failed as before. `miss-refactor-python-unqualified` asks to "refactor this Python user service" without saying whether to refactor part of it or all of it. It scored 8/2 on the baseline, 10/0 in the first run and 7/3 in the retest. The request is ambiguous and the difference is within sampling noise, so it is not judged a regression. It was left as it is; getting it to 10/10 would be a routing question for the behavior evaluation, step 3a of the plan.

## Repository lanes

These results are for candidate commit `318237e`, the parent of the commit that holds this record.

A first local round on `9cc1a4a` failed 3 Kimi timing cases in `test-code-review`, and the other 4 lanes passed. `review-dispositions.md` has the diagnosis and fix under "A fourth timing failure, found on 9cc1a4a". With the fix in, every lane ran again on `318237e` at a load of about 17–35:

| Lane | Command | rc | Key lines |
| --- | --- | --- | --- |
| repository-gates | `make test-repo-gates` | 0 | `ccl_skill_check_clean_ok`, `r0_status=private-ok` |
| regression-fast | `make test-regressions-fast` | 0 | `regression_fast_lane_ok: 45 suites, jobs=8` |
| code-review shards | `make test-code-review` | 2 | `code_review_shard_1_ok: 10 suites`, `code_review_shard_2_ok: 8 suites`; the repaired Kimi cases all pass. Leg 1 of abort-leak failed, see below |
| code-review abort-leak | `make test-code-review-abort-leak-1` and `make test-code-review-abort-leak-2` in a PID namespace | 0, 0 | `review_gate_abort_leak_ok leg=1 client=claude`, `leg=2 client=fallback`, `leg=2 client=claude` |
| regression-heavy | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | 0 | `regression_heavy_lane_ok: 9 suites, jobs=8` |
| public sanitization | `python3 scripts/check-public-sanitization.py .` | 0 | `public_sanitization_ok` |

The abort-leak suite checks that stopping a review run leaves no abandoned wrapper process. The rc=2 comes from its leg 1: `could not build the scenario in 3 attempts` (`wrapper ... was never reparented`). The leg needs process 1 to adopt the abandoned wrapper (ppid=1). On this machine sessions run under `systemd --user`, a child subreaper, which adopts orphans instead; the ppid of a real orphan was the pid of `systemd --user`, not 1. So the scenario cannot be built here, whether the code is right or wrong, and `make` stopped at that first error before leg 2. In a PID namespace where process 1 does adopt orphans (`unshare --user --map-current-user --pid --fork --mount-proc`, same checkout and environment), leg 1 and both clients of leg 2 pass. The suite and the `review_gate` it tests are identical to `origin/main`; on the CI runner process 1 adopts orphans, and the last 3 CI runs of `main` were green.

For the PR, after fetching `origin/main` (`2126c9d`), `check_review_evidence_present.py --base "$(git merge-base origin/main HEAD)"` printed `review_evidence_present_ok: 18 review, 6 challenge`.

The first CI run on the PR failed `repository-gates` in `python3 scripts/test_check_skill_count.py`: both READMEs still said 33 skills, and `skills/` had 32 after the merge. That check runs only in the CI job and not in `make test-repo-gates`, so the local lanes missed it. The fix changed both to 32. Then every check step of the CI job ran locally and passed: the sanitization tests and gate, Markdown links, spec citations, and the skill-count tests and gate. `check-skill-count.py` printed `skill_count_ok: READMEs agree with skills/ (32)`. `make test-repo-gates` ran again on the fix commit.
