# WP-2a Validation Evidence (`wp2a-client-entrypoints-slim`)

## 1. Candidate & Scope Summary

- **Worktree / Branch**: `.work/worktrees/wp2a-client-entrypoints-slim` (`feat/wp2a-client-entrypoints-slim`)
- **Base Commit (`origin/main`)**: `719610031763eb4ff1d442a723eb874f75d477eb` (`git ls-remote origin refs/heads/main`, `git rev-list --count HEAD..719610031763eb4ff1d442a723eb874f75d477eb = 0`)
- **Landing Status**: **`interim`** — repository structural gates (`check-ccl-skills.sh`, `shared_git_surface_gate.py`, `check-agent-contract-coverage.sh`, `doc-lint-repo.py`, and link/spec/release/sanitization/hygiene checks), `make test-regressions-fast` (`46/46` suites), heavy regression lane (`test_check_ccl_regressions.sh --heavy-only`, `9/9` suites), `test-code-review` (`19/19` suites verified across sandbox + macOS host), `36/38` `repo_gates` suites (`test_select_affected_tests.py` on host + `TMPDIR=/private/tmp client-terminal-ansi-check.test.sh` `36/36`), obligation-preservation & historical `065` ledger audit, decision-stage firing-order + differential mutation self-tests (`verify_wp2a_firing_order.py --self-test`), and `ccl-skills-npm` build/test/pack suites (`16/16` test files + `11/11` pack checks) pass (`exit 0`). Remaining items before merge/clean-landing claim per `skills/skill-extraction-workflow/references/dual-track-review-gate.md`: foreground `SIGINT`-enabled `test_eval_runtime.py` + CI `pytest` execution of `test_gen_report.py` (§4), external dual-track model closeout (`p4a-challenge` + unsplit full-worktree `delta-2-review`), and private `ALIAS_AUDIT_CMD` R0 alias audit (`r0_status=public-fallback`).

## 2. Entrypoint Size & Word Budget Verification (`check-size-budget.sh .`)

| Entrypoint (`SKILL.md`) | Base Bytes | Head Bytes | Delta Bytes | Base Gate Words | Head Gate Words | Delta Words | Lines | Local Target Bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `47,981` | **`23,661`** | `-24,320` | `6,463` | **`3,062`** | `-3,401` | `117` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/miniapp-product-dev/SKILL.md` | `47,688` | **`23,841`** | `-23,847` | `6,294` | **`2,990`** | `-3,304` | `143` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/web-react-dev/SKILL.md` | `28,291` | **`14,928`** | `-13,363` | `3,675` | **`1,801`** | `-1,874` | `90` | `< 15,000B`, `<= 4,800w` (`PASS`) |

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

- **Historical `065` Ledger Re-Render Rationale**: `obligation-ledger.py render --repo . --base 9e3ede5ee379e99e74507873a80382f2185346a5 --head 5d2b192d2d4ff4787fbf3ef8fa8e090e14dd9226` permanently anchors `065`'s historical diff range while verifying every `carrier_path`, `carrier_chain`, `carrier_text`, and `carrier_sha256` against the current repository working tree (`test_obligation_ledger_repo_audit.sh`). Exactly `20` `065` obligations (`O0003`, `O0026`–`O0035` [`10` rows], `O0039`, `O0043`, `O0045`, `O0048`, `O0049`, `O0909 p1.2`, `O0917 p1.2`, `O0954 p1.1`, `O1231 p1.2`) updated their carrier paths/chains/digests: five `miniapp-product-dev` rows (`O0026`, `O0030`, `O0045`, `O0048`, `O0049`) changed `disposition` from `merged` (`carrier_path == source_path` in `SKILL.md`) to `rehosted` (`carrier_path != source_path` in `references/source-evidence-map.md` and `references/qa-release.md`), and `4` distinct relocation destination files joined `065`'s relocation set (`19 -> 23`). All historical `effect` / `semantic_rationale` assignments from Spec `065` are unchanged.
- **Candidate-Bound Paired Workflow-Stage Firing-Order & Differential Mutation Verification (`specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py`)**:
  - Historical pre-fix control 1 (`--rev 69f50cb47a99e20486ef0e1d56900d0c2e91b68d`, tree `1ff2fa73243310ef6e53c6c24dd6787ac96d83aa`): `exit 1` (`wp2a_firing_order_failed: 11/11 checks failed`).
  - Historical pre-fix control 2 (`--rev 9702ee522812dd080cd4dd4306c75a7ecc8056c2`, tree `cdf841727bca7f678f32154c13fa98d9fc6d9d01`): `exit 1` (`wp2a_firing_order_failed: 8/11 checks failed`).
  - Differential mutation suite + current candidate (`python3 specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py --repo . --self-test`): `exit 0` (`wp2a_firing_order_self_test_ok: 13/13 differential mutants + historical controls killed`, `wp2a_firing_order_ok: 11/11 checks passed`).

## 4. Executed Deterministic Gate Matrix & Remaining Host/CI Checks

- **Top-level repository & contract gates (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` -> `exit 0` (`ccl_skill_check_interim_ok`, `r0_status=public-fallback`)
  - `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` -> `exit 0` (`shared_git_surface_gate_ok`)
  - `bash skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce`, `python3 scripts/check-markdown-links.py .`, `python3 scripts/check-spec-references.py .`, `python3 scripts/check-release-version.py .`, `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-repo-hygiene.py .`, `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` (`0 ERROR`) -> `exit 0`
  - `bash skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh` (`audit_ok domain=60 rows=1240 unresolved=0`), `bash skills/product-ui-ux-design/scripts/test_uiux_delivery_contract.sh` (`uiux_delivery_contract_ok`), `bash skills/skill-extraction-workflow/scripts/test_routing_pointer_integrity.sh` (`routing_pointer_integrity_ok`), `python3 specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py --repo . --self-test` (`11/11` checks + `13/13` mutants) -> `exit 0`
- **Regression, `code-review`, and npm distribution lanes (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-regressions-fast` -> `exit 0` (`regression_fast_lane_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`)
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` -> `exit 0` (`regression_heavy_lane_ok: 9 suites`, `test_check_ccl_regressions_heavy_only_ok`)
  - `test-code-review` (`19/19` suites across `code_review_shard_1` and `code_review_shard_2`, including host verification of `test_abort_leak_state_helpers.sh` `14/14`, `test_review_client_compat.py` `48/48`, `test_review_gate.sh`, and all `3` legs of `test_review_gate_abort_leak.sh`) -> `exit 0`
  - `packages/ccl-skills-npm`: `tsc -p ../opencode-plugin/tsconfig.json`, `npm run build`, `node scripts/test-build-modes.mjs`, `node --test test/*.test.mjs` (`16/16` test files), and `npm run test:pack` (`11/11` pack checks) -> `exit 0`
- **Remaining `repo_gates` host / CI items (`36/38` verified locally/on host)**:
  - Verified on host / non-symlink `TMPDIR`: `python3 scripts/test_select_affected_tests.py` (`25/25` `OK`), `TMPDIR=/private/tmp bash skills/testing-strategy/scripts/client-terminal-ansi-check.test.sh` (`passed=36 failed=0`), `576` & `532` hook field-read cases, and `173` `eval.*` unittests.
  - Remaining: `skills/skill-extraction-workflow/scripts/test_eval_runtime.py` (`26/27` passed inside background subshell where POSIX `SIG_IGN` masked `SIGINT`; foreground `SIG_DFL` host run queued alongside `round3`) and `skills/test-artifact-management/references/test_gen_report.py` (local Homebrew Python lacks `pluggy` for `pytest`; covered by CI `requirements-test.txt`).

## 5. `< 200,000B` Review Packet Scope (`dual-track-review-gate.md`)

Per `skills/skill-extraction-workflow/references/dual-track-review-gate.md` (`## Reviewer verification scope`), cross-partition file coverage (`27/27` changed paths against `origin/main`) and full-repository `065` ledger integrity (`test_obligation_ledger_repo_audit.sh`) are verified deterministically at repository level, initial base-to-candidate partitions (`p1`..`p4b`) stay strictly `<= 200,000B` (`MAX_PACKET_BYTES` in `skills/code-review/scripts/review_gate.py`), and post-`9702ee52` incremental delta passes (`delta-2a`..`delta-2c`, `--base 9702ee522812dd080cd4dd4306c75a7ecc8056c2`) include all three skill directories plus shared register/spec/verifier files in every packet (`19/19` changed-path union, each `<= 200,000B`):

- **Initial snapshot `69f50cb47a99e20486ef0e1d56900d0c2e91b68d` controller-frozen byte counts**: `p1-app` `146,409B` candidate / `155,244B` frozen (`9` paths); `p2-miniapp` `137,770B` candidate / `146,605B` frozen (`10` paths); `p3-web` `106,223B` candidate / `115,058B` frozen (`10` paths); `p4a-065-mapping` `170,408B` candidate / `179,243B` frozen (`1` path); `p4b-065-ledger` `56,903B` candidate / `65,738B` frozen (`1` path) — union `25/25` changed paths at `69f50cb47a99`.
- **Snapshot `9702ee522812dd080cd4dd4306c75a7ecc8056c2` challenge & delta-1 coverage**: `p1..p4b` (`27/27` changed paths, each `<= 200,000B`), followed by all-skills-included `delta-2a`..`delta-2c` (`--base 9702ee522812dd080cd4dd4306c75a7ecc8056c2`, `19/19` union, each `<= 200,000B`) + `p4a-challenge` retry (`182,763B <= 200,000B`).
