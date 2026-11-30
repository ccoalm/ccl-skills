# WP-2a Validation Evidence (`wp2a-client-entrypoints-slim`)

## 1. Candidate & Scope Summary

- **Worktree / Branch**: `.work/worktrees/wp2a-client-entrypoints-slim` (`feat/wp2a-client-entrypoints-slim`)
- **Base Commit (`origin/main`)**: `719610031763eb4ff1d442a723eb874f75d477eb` (`git ls-remote origin refs/heads/main`, `git rev-list --count HEAD..719610031763eb4ff1d442a723eb874f75d477eb = 0`)
- **Landing Status**: **`interim`** — repository structural gates (`check-ccl-skills.sh`, `shared_git_surface_gate.py`, `check-agent-contract-coverage.sh`, `doc-lint-repo.py`, and link/spec/release/sanitization/hygiene checks), `make test-regressions-fast` (`46/46` suites), heavy regression lane (`test_check_ccl_regressions.sh --heavy-only`, `9/9` suites), obligation-preservation & historical `065` ledger audit, decision-stage firing-order checks (`verify_wp2a_firing_order.py`), `ccl-skills-npm` build/test/pack suites (`16/16` test files + `11/11` pack checks), and all sandbox-compatible `repo_gates` (`35/38`) and `code_review` (`16/19`) suites pass (`exit 0`). Unsandboxed host/CI execution of the remaining sandbox-restricted `make test` suites (`8` suites detailed in §4), external dual-track model closeout (`extraction_review_gate.sh` `--mode review` + `--mode challenge` + post-review delta pass), and private `ALIAS_AUDIT_CMD` R0 alias audit (`r0_status=public-fallback`) remain pending before merge/clean-landing claim per `skills/skill-extraction-workflow/references/dual-track-review-gate.md`.

## 2. Entrypoint Size & Word Budget Verification (`check-size-budget.sh .`)

| Entrypoint (`SKILL.md`) | Base Bytes | Head Bytes | Delta Bytes | Base Gate Words | Head Gate Words | Delta Words | Lines | Local Target Bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `47,981` | **`23,724`** | `-24,257` | `6,463` | **`3,087`** | `-3,376` | `117` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/miniapp-product-dev/SKILL.md` | `47,688` | **`23,614`** | `-24,074` | `6,294` | **`2,963`** | `-3,331` | `143` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/web-react-dev/SKILL.md` | `28,291` | **`14,956`** | `-13,335` | `3,675` | **`1,818`** | `-1,857` | `95` | `< 15,000B`, `<= 4,800w` (`PASS`) |

- **Repository-Wide Budget Counters**:
  - `entrypoint_word_budget_over_limit_count_base=5 -> head=3` (`delta=-2`)
  - `reference_line_over_limit_count_base=0 -> head=0` (`delta=+0`; max touched `references/*.md` is `skills/web-react-dev/references/web-quality-release.md` at `246L <= 500L`; `0` new `references/*.md` files created)
  - `entrypoint_size_blocking_ok`, `entrypoint_word_budget_blocking_ok`, `reference_line_budget_blocking_ok`
  - YAML frontmatter (`name` + `description`), `eval/routing-tasks.jsonl`, and `agents/openai.yaml` overlays: **`0` bytes changed**

## 3. Zero-Loss Obligation-Preservation, Decision-Stage Firing Order & Historical `065` Ledger Audit

| Audit Target | Derived Rows | `rehosted` | `merged` | `subsumed` | `../ -> ../../` Adjusted | `carrier_count == 1` | Ref Obligation Diffs | Tool Digest (`SHA-256`) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-app.md`) | `187` | `187` | `0` | `0` | `0` | `187/187` (`100%`) | `0` | `badc6de40c8fa3333e819f0d91347e6e1f14d2a53bc9d4db9817f844c6a19a79` |
| `skills/miniapp-product-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-miniapp.md`) | `166` | `160` | `2` | `4` | `2` | `166/166` (`100%`) | `0` | `fbe18190de515b2fd30ae83641d88bb5c6cc035d96b925a2b966c343c7cde83c` |
| `skills/web-react-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-web.md`) | `114` | `111` | `3` | `0` | `1` | `114/114` (`100%`) | `0` | `6d8bcbf5a35e6bb06e492fa064c1123ba145569a139ab477684a9b20768355aa` |
| `specs/065-uiux-evidence-delivery/obligation-preservation.md` (`test_obligation_ledger_repo_audit.sh`) | `1,240` | `20` updated | — | — | — | `audit_ok` (`unresolved=0`) | — | `exact_mechanical=87`, `reviewed_semantic=1153` |

- **Historical `065` Ledger Re-Render Rationale**: `obligation-ledger.py render --repo . --base 9e3ede5ee379e99e74507873a80382f2185346a5 --head 5d2b192d2d4ff4787fbf3ef8fa8e090e14dd9226` permanently anchors `065`'s historical diff range while verifying every `carrier_path`, `carrier_chain`, `carrier_text`, and `carrier_sha256` against the current repository working tree (`test_obligation_ledger_repo_audit.sh`). Five `miniapp-product-dev` rows (`L26`, `L30`, `L45`, `L48`, `L49`) changed `disposition` from `merged` (`carrier_path == source_path` in `SKILL.md`) to `rehosted` (`carrier_path != source_path` in `references/source-evidence-map.md` and `references/qa-release.md`), and `4` distinct relocation destination files were added to `065`'s relocation set (`19 -> 23`). All historical `effect` / `semantic_rationale` assignments from Spec `065` are unchanged.
- **Candidate-Bound Paired Workflow-Stage Firing-Order Verification (`specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py`)**:
  - Baseline control (`--rev 69f50cb47a99e20486ef0e1d56900d0c2e91b68d`): `exit 1` (`wp2a_firing_order_failed: 6/6 checks failed` across `app_conformance_routing`, `app_step3_boundary_triggers`, `miniapp_step4_flag_safeguard`, `web_step1_observability_trigger`, `web_step4_all_workbench_trigger`, and `reference_self_pointer_free`).
  - Current candidate (`--rev HEAD`): `exit 0` (`wp2a_firing_order_ok: 6/6 checks passed`).

## 4. Executed Deterministic Gate Matrix & Pending Host Checks

- **Top-level repository & contract gates (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` -> `exit 0` (`ccl_skill_check_interim_ok`, `r0_status=public-fallback`)
  - `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` -> `exit 0` (`shared_git_surface_gate_ok`)
  - `bash skills/product-rd-workflow/scripts/check-agent-contract-coverage.sh --repo . --enforce`, `python3 scripts/check-markdown-links.py .`, `python3 scripts/check-spec-references.py .`, `python3 scripts/check-release-version.py .`, `python3 scripts/check-public-sanitization.py .`, `python3 scripts/check-repo-hygiene.py .`, `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` (`0 ERROR`) -> `exit 0`
  - `bash skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh` (`audit_ok domain=60 rows=1240 unresolved=0`), `bash skills/product-ui-ux-design/scripts/test_uiux_delivery_contract.sh` (`uiux_delivery_contract_ok`), `bash skills/skill-extraction-workflow/scripts/test_routing_pointer_integrity.sh` (`routing_pointer_integrity_ok`), `python3 specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py --repo . --rev HEAD` (`wp2a_firing_order_ok: 6/6 checks passed`) -> `exit 0`
- **Regression & npm distribution lanes (`exit 0`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-regressions-fast` -> `exit 0` (`regression_fast_lane_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`)
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` -> `exit 0` (`regression_heavy_lane_ok: 9 suites`, `test_check_ccl_regressions_heavy_only_ok`)
  - `packages/ccl-skills-npm`: `tsc -p ../opencode-plugin/tsconfig.json`, `npm run build`, `node scripts/test-build-modes.mjs`, `node --test test/*.test.mjs` (`16/16` test files, `2` concurrency-sensitive cases verified at `--test-concurrency=1`), and `npm run test:pack` (`11/11` pack checks) -> `exit 0`
- **Make shard coverage & pending unsandboxed host verification (`plan.md` AC #5)**:
  - Passed inside local sandbox: `35/38` `repo_gates` suites + `576` & `532` hook field-read cases + `173` `eval.*` unittests; `9/10` `code_review_shard_1` suites; `7/9` `code_review_shard_2` suites (`47/48` in `test_review_client_compat.py`).
  - Pending unsandboxed host / CI `make test` execution (blocked in the local sandbox by process-table `ps`/`setpgid` restrictions, sandbox temporary-symlink resolution, or missing host `pytest`/`pluggy` plugin): `scripts/test_select_affected_tests.py`, `skills/skill-extraction-workflow/scripts/test_eval_runtime.py`, `skills/testing-strategy/scripts/client-terminal-ansi-check.test.sh`, `skills/test-artifact-management/references/test_gen_report.py`, `skills/code-review/scripts/test_abort_leak_state_helpers.sh`, `skills/code-review/scripts/test_review_gate.sh`, `skills/code-review/scripts/test_review_client_compat.py`, and `skills/code-review/scripts/test_review_gate_abort_leak.sh`.

## 5. `< 200,000B` Partitioned Review Packet Scope (`dual-track-review-gate.md`)

Per `skills/skill-extraction-workflow/references/dual-track-review-gate.md` (`## Reviewer verification scope`), cross-partition file coverage and full-repository `065` ledger integrity are verified deterministically at repository level (`git diff --name-only origin/main..HEAD` union check + `test_obligation_ledger_repo_audit.sh`), while each bounded reviewer packet (`p1..p4b`) stays strictly `<= 200,000B` (`MAX_PACKET_BYTES` in `skills/code-review/scripts/review_gate.py`):

- **Initial snapshot `69f50cb47a99e20486ef0e1d56900d0c2e91b68d` controller-frozen byte counts**: `p1-app` `146,409B` candidate / `155,244B` frozen (`9` paths); `p2-miniapp` `137,770B` candidate / `146,605B` frozen (`10` paths); `p3-web` `106,223B` candidate / `115,058B` frozen (`10` paths); `p4a-065-mapping` `170,408B` candidate / `179,243B` frozen (`1` path); `p4b-065-ledger` `56,903B` candidate / `65,738B` frozen (`1` path) — union `25/25` changed paths at `69f50cb47a99`.
- **Current candidate partition paths** (`27/27` changed paths including `specs/wp2a-client-entrypoints-slim/evidence/AGENTS.md` and `specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py`, each `<= 200,000B`): `p1-app` (`11` paths), `p2-miniapp` (`12` paths), `p3-web` (`12` paths), `p4a-065-mapping` (`1` path), `p4b-065-ledger` (`1` path).
