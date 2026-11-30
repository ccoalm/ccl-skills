# WP-2a Validation Evidence (`wp2a-client-entrypoints-slim`)

## 1. Candidate & Scope Summary

- **Worktree / Branch**: `.work/worktrees/wp2a-client-entrypoints-slim` (`feat/wp2a-client-entrypoints-slim`)
- **Base Commit (`origin/main`)**: `719610031763eb4ff1d442a723eb874f75d477eb` (`git ls-remote origin refs/heads/main`, `git rev-list --count HEAD..719610031763eb4ff1d442a723eb874f75d477eb = 0`)
- **Landing Status**: **`interim`** — repository structural gates (`check-ccl-skills.sh`, `shared_git_surface_gate.py`, `check-agent-contract-coverage.sh`, `doc-lint-repo.py`, and link/spec/release/sanitization/hygiene checks), `make test-regressions-fast` (`46/46` suites), heavy regression lane (`test_check_ccl_regressions.sh --heavy-only`, `9/9` suites), `test-code-review` (`19/19` suites), `37/38` `repo_gates` suites (`test_select_affected_tests.py` `25/25`, foreground `SIG_DFL` `test_eval_runtime.py` `27/27`, and `TMPDIR=/private/tmp client-terminal-ansi-check.test.sh` `36/36`), obligation-preservation & historical `065` ledger audit, candidate-bound firing-order + differential mutation self-tests (`verify_wp2a_firing_order.py --rev HEAD --self-test`), and `ccl-skills-npm` build/test/pack suites (`16/16` test files + `11/11` pack checks) pass (`exit 0`). Remaining items keeping landing status `interim` (`plan.md` AC #5 & `dual-track-review-gate.md`): CI/virtualenv `pytest` execution of `skills/test-artifact-management/references/test_gen_report.py` (local Homebrew Python lacks `pluggy`), final unsplit `delta-3` review + challenge closeout, and private `ALIAS_AUDIT_CMD` R0 alias audit (`r0_status=public-fallback`).

## 2. Entrypoint Size & Word Budget Verification (`check-size-budget.sh .`)

| Entrypoint (`SKILL.md`) | Base Bytes | Head Bytes | Delta Bytes | Base Gate Words | Head Gate Words | Delta Words | Lines | Local Target Bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `47,981` | **`23,661`** | `-24,320` | `6,463` | **`3,062`** | `-3,401` | `117` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/miniapp-product-dev/SKILL.md` | `47,688` | **`23,865`** | `-23,823` | `6,294` | **`2,994`** | `-3,300` | `143` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/web-react-dev/SKILL.md` | `28,291` | **`14,965`** | `-13,326` | `3,675` | **`1,807`** | `-1,868` | `90` | `< 15,000B`, `<= 4,800w` (`PASS`) |

- **Repository-Wide Budget Counters**:
  - `entrypoint_word_budget_over_limit_count_base=5 -> head=3` (`delta=-2`)
  - `reference_line_over_limit_count_base=0 -> head=0` (`delta=+0`; max touched `references/*.md` is `skills/web-react-dev/references/web-quality-release.md` at `246L <= 500L`; `0` new `references/*.md` files created)
  - `entrypoint_size_blocking_ok`, `entrypoint_word_budget_blocking_ok`, `reference_line_budget_blocking_ok`
  - YAML frontmatter (`name` + `description`), `eval/routing-tasks.jsonl`, and `agents/openai.yaml` overlays: **`0` bytes changed**

## 3. Zero-Loss Obligation-Preservation, Decision-Stage Firing Order & Historical `065` Ledger Audit

| Audit Target | Derived Rows | `rehosted` | `merged` | `subsumed` | `../ -> ../../` Adjusted | `carrier_count == 1` | Ref Obligation Diffs | Tool Digest (`SHA-256`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-app.md`) | `191` | `186` | `5` | `0` | `0` | `191/191` (`100%`) | `0` | `a3de7208d794099039b4c7f43e7c6663b31525f2ceec71a8e20fab2e39b24e0b` |
| `skills/miniapp-product-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-miniapp.md`) | `166` | `155` | `6` | `5` | `2` | `166/166` (`100%`) | `0` | `fbe18190de515b2fd30ae83641d88bb5c6cc035d96b925a2b966c343c7cde83c` |
| `skills/web-react-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-web.md`) | `123` | `115` | `8` | `0` | `1` | `123/123` (`100%`) | `0` | `1dcbba7d475a3dd267e76cdc65d2868925778081e9ad9b9d7070ea89a537bad1` |
| `specs/065-uiux-evidence-delivery/obligation-preservation.md` (`test_obligation_ledger_repo_audit.sh`) | `1,240` | `20` updated | — | — | — | `audit_ok` (`unresolved=0`) | — | `exact_mechanical=87`, `reviewed_semantic=1153` |

- **Note on Raw Tool Digest Stability**: `governing-chain-diff.py` derives its row set solely by comparing `origin/main` (`71961003`) against `HEAD` on `skills/<slug>/SKILL.md`; changing how relocated rows are classified inside `references/*.md` (e.g., `rehosted` vs `merged`/`subsumed`) leaves `SKILL.md`'s derived row set and raw `governing-chain-diff.py` stdout digest invariant when `SKILL.md`'s surviving/changed obligation set against `71961003` is unchanged.
- **Historical `065` Ledger Re-Render & Scope Boundary**: `obligation-ledger.py render --repo . --base 9e3ede5ee379e99e74507873a80382f2185346a5 --head 5d2b192d2d4ff4787fbf3ef8fa8e090e14dd9226` permanently anchors Spec `065`'s historical diff range while verifying every `carrier_path`, `carrier_chain`, `carrier_text`, and `carrier_sha256` against the current repository working tree (`test_obligation_ledger_repo_audit.sh`). Exactly `20` `065` obligations (`O0003`, `O0026`–`O0035` [`10` rows], `O0039`, `O0043`, `O0045`, `O0048`, `O0049`, `O0909 p1.2`, `O0917 p1.2`, `O0954 p1.1`, `O1231 p1.2`) mechanically followed their relocated carrier lines from `SKILL.md` into `references/*.md` (`19 -> 23` relocation destination files). Spec `065`'s pre-existing `manual_reviewed: true` carrier pairings and `effect` labels on `origin/main` (including `O0039`, `O0909`, and `O0917`) were not authored by `WP-2a` and are preserved without rewriting Spec `065` history, while the live rules (`miniapp` owner loading + rendered-evidence completion gate in `miniapp-product-dev/SKILL.md:83,108,125`, mobile focus order in `app-cross-platform-dev/SKILL.md:70,83`, and keyboard/onscreen control reachability in `web-react-dev/SKILL.md:76` + `product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md`) remain intact in the skill corpus.
- **Candidate-Bound Paired Workflow-Stage Firing-Order & Differential Mutation Verification (`specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py`)**:
  - Historical pre-fix control 1 (`--rev 69f50cb47a99e20486ef0e1d56900d0c2e91b68d`, tree `1ff2fa73243310ef6e53c6c24dd6787ac96d83aa`): `exit 1` (`11/12` checks failed).
  - Historical pre-fix control 2 (`--rev 9702ee522812dd080cd4dd4306c75a7ecc8056c2`, tree `cdf841727bca7f678f32154c13fa98d9fc6d9d01`): `exit 1` (`8/12` checks failed).
  - Candidate-bound `--rev HEAD --self-test`: `exit 0` (`12/12` checks passed on exact committed `HEAD` corpus; `15/15` differential mutants + `2/2` historical pre-fix controls verified).

## 4. Executed Deterministic Gate Matrix & Remaining CI Check

- **Top-level repository & contract gates (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` -> `exit 0` (`ccl_skill_check_interim_ok`, `r0_status=public-fallback`)
  - `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` -> `exit 0` (`shared_git_surface_gate_ok`)
  - `bash skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce`, `python3 scripts/check-markdown-links.py .`, `python3 scripts/check-spec-references.py .`, `python3 scripts/check-release-version.py .`, `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-repo-hygiene.py .`, `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` (`0 ERROR`) -> `exit 0`
  - `bash skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh` (`audit_ok domain=60 rows=1240 unresolved=0`), `bash skills/skill-extraction-workflow/scripts/test_uiux_delivery_contract.sh` (`uiux_delivery_contract_ok`), `bash skills/skill-extraction-workflow/scripts/test_routing_pointer_integrity.sh` (`routing_pointer_integrity_ok`), `python3 specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py --repo . --rev HEAD --self-test` (`12/12` checks + `15/15` mutants + `2/2` historical controls) -> `exit 0`
- **Regression, `code-review`, `repo_gates`, and npm distribution lanes (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-regressions-fast` -> `exit 0` (`regression_fast_lane_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`)
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` -> `exit 0` (`regression_heavy_lane_ok: 9 suites`, `test_check_ccl_regressions_heavy_only_ok`)
  - `test-code-review` (`19/19` suites across `code_review_shard_1` and `code_review_shard_2`, including `test_abort_leak_state_helpers.sh` `14/14`, `test_review_client_compat.py` `48/48`, `test_review_gate.sh`, and all `3` legs of `test_review_gate_abort_leak.sh`) -> `exit 0`
  - `repo_gates` (`37/38` suites verified locally/on host: `test_select_affected_tests.py` `25/25`, foreground `SIG_DFL` `test_eval_runtime.py` `27/27`, `TMPDIR=/private/tmp client-terminal-ansi-check.test.sh` `36/36`, `576` & `532` hook field-read cases, and `173` `eval.*` unittests; only `skills/test-artifact-management/references/test_gen_report.py` awaits CI `requirements-test.txt` `pytest`/`pluggy` environment, keeping status `interim`).
  - `packages/ccl-skills-npm`: `tsc -p ../opencode-plugin/tsconfig.json`, `npm run build`, `node scripts/test-build-modes.mjs`, `node --test test/*.test.mjs` (`16/16` test files), and `npm run test:pack` (`11/11` pack checks) -> `exit 0`

## 5. `< 200,000B` Review Packet Scope (`dual-track-review-gate.md`)

Per `skills/skill-extraction-workflow/references/dual-track-review-gate.md` (`## Reviewer verification scope`), cross-partition file coverage (`27/27` changed paths against `origin/main`) and full-repository `065` ledger integrity (`test_obligation_ledger_repo_audit.sh`) are verified deterministically at repository level, initial base-to-candidate review & challenge partitions (`p1`..`p4b`) and intermediate `delta-2a`..`delta-2c` passes (`--base 9702ee522812dd080cd4dd4306c75a7ecc8056c2`) stayed strictly `<= 200,000B`, and the final closeout delta (`delta-3-review` + `delta-3-challenge`, `--base 62b4304438b37366f11f004468439bf042c6a000`) runs unsplit across the entire candidate worktree (`<= 200,000B`, no `--paths`) and records `.git/ccl-code-review/last-review.json`.
