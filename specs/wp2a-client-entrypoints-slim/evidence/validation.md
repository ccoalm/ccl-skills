# WP-2a Validation Evidence (`wp2a-client-entrypoints-slim`)

## 1. Candidate & Scope Summary

- **Worktree / Branch**: `.work/worktrees/wp2a-client-entrypoints-slim` (`feat/wp2a-client-entrypoints-slim`)
- **Base Commit (`origin/main`)**: `719610031763eb4ff1d442a723eb874f75d477eb`
- **Landing Status**: **`interim`** — all deterministic local repository, obligation-preservation, UI/UX contract, routing-pointer, fast/heavy regression, commit-range (`impact-chain-gate.rb` + `shared_git_surface_gate.py`), and `ccl-skills-npm` build/test/pack gates pass (`exit 0`). External dual-track model review (`extraction_review_gate.sh` `--mode review` + `--mode challenge` + delta pass) and private `ALIAS_AUDIT_CMD` R0 alias audit (`r0_status=public-fallback`) remain pending before merge/clean-landing claim per `skills/skill-extraction-workflow/references/dual-track-review-gate.md`.

## 2. Entrypoint Size & Word Budget Verification (`check-size-budget.sh .`)

| Entrypoint (`SKILL.md`) | Base Bytes | Head Bytes | Delta Bytes | Base Gate Words | Head Gate Words | Delta Words | Lines | Target Bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `47,981` | **`23,931`** | `-24,050` | `6,463` | **`3,125`** | `-3,338` | `118` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/miniapp-product-dev/SKILL.md` | `47,688` | **`23,804`** | `-23,884` | `6,294` | **`3,000`** | `-3,294` | `142` | `< 24,000B`, `<= 4,800w` (`PASS`) |
| `skills/web-react-dev/SKILL.md` | `28,291` | **`14,852`** | `-13,439` | `3,675` | **`1,813`** | `-1,862` | `96` | `< 15,000B`, `<= 4,800w` (`PASS`) |

- **Repository-Wide Budget Counters**:
  - `entrypoint_word_budget_over_limit_count_base=5 -> head=3` (`delta=-2`)
  - `reference_line_over_limit_count_base=0 -> head=0` (`delta=+0`; max touched `references/*.md` is `skills/web-react-dev/references/web-quality-release.md` at `246L <= 500L`; `0` new `references/*.md` files created)
  - `entrypoint_size_blocking_ok`, `entrypoint_word_budget_blocking_ok`, `reference_line_budget_blocking_ok`
  - YAML frontmatter (`name` + `description`), `eval/routing-tasks.jsonl`, and `agents/openai.yaml` overlays: **`0` bytes changed**

## 3. Zero-Loss Obligation-Preservation & Historical Ledger Audit

| Audit Target | Derived Rows | `rehosted` | `subsumed` | `../ -> ../../` Adjusted | `carrier_count == 1` | Ref Obligation Diffs | Tool Digest (`SHA-256`) |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-app.md`) | `183` | `183` | `0` | `0` | `183/183` (`100%`) | `0` | `5ed0129f0e16aced7fdb754d3f9ad6a110f78729afa045fcb2b8bfe57e056e2a` |
| `skills/miniapp-product-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-miniapp.md`) | `162` | `161` | `1` | `2` | `162/162` (`100%`) | `0` | `161cad2d8ace22c0b9814dd08fb0e8e0248e9b580be75fa772dd9978d20e8e49` |
| `skills/web-react-dev/SKILL.md` (`specs/wp2a-client-entrypoints-slim/evidence/obligation-preservation-web.md`) | `108` | `108` | `0` | `1` | `108/108` (`100%`) | `0` | `6846f94f49761b20b31df1bacefec86a236b25defdd57c00cdb92fbc687b8413` |
| `specs/065-uiux-evidence-delivery/obligation-preservation.md` (`test_obligation_ledger_repo_audit.sh`) | `1,240` | `20` updated | — | — | `audit_ok` (`unresolved=0`) | — | `exact_mechanical=87`, `reviewed_semantic=1153` |

## 4. Executed Deterministic Gate Matrix

- `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` -> `exit 0` (`ccl_skill_check_ok`, `ccl_skill_check_interim_ok`, `r0_status=public-fallback`)
- `ruby skills/skill-extraction-workflow/scripts/register-firing-path-resolution.rb .` -> `exit 0` (`register_firing_path_resolution_ok (781 locators resolved)`)
- `bash skills/skill-extraction-workflow/scripts/test_uiux_delivery_contract.sh` -> `exit 0` (`uiux_delivery_contract_ok`)
- `bash skills/skill-extraction-workflow/scripts/test_routing_pointer_integrity.sh` -> `exit 0` (`routing_pointer_integrity_ok`)
- `bash skills/skill-extraction-workflow/scripts/test_obligation_ledger_repo_audit.sh` -> `exit 0` (`test_obligation_ledger_repo_audit_ok`)
- `ruby -Ku skills/skill-extraction-workflow/scripts/eval-routing.rb .` -> `exit 0` (`scanned 33 skills, blocking: none, advisory (0)`)
- `python3 scripts/check-markdown-links.py .` -> `exit 0` (`markdown_link_check_ok`)
- `python3 scripts/check-spec-references.py .` -> `exit 0` (`spec_reference_check_ok`)
- `python3 scripts/check-public-sanitization.py .` -> `exit 0` (`public_sanitization_ok`)
- `python3 scripts/check-repo-hygiene.py .` -> `exit 0` (`repo_hygiene_ok`)
- `python3 scripts/check-skill-count.py` -> `exit 0` (`skill_count_ok: READMEs agree with skills/ (33)`)
- `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` -> `exit 0` (`doc_structure_check_ok: 792 tracked doc(s), 0 ERROR`)
- `python3 scripts/select-affected-tests.py --repo . --base origin/main` -> `exit 0` (`select_affected_tests_done`)
- `make test-regressions-fast` -> `exit 0` (`regression_fast_lane_ok: 46 suites`, `test_check_ccl_regressions_fast_ok`)
- `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` -> `exit 0` (`regression_heavy_lane_ok: 9 suites`, `test_check_ccl_regressions_heavy_only_ok`)
- `npm --prefix packages/ccl-skills-npm test` & `npm --prefix packages/ccl-skills-npm run test:pack` -> `exit 0`

## 5. `< 200,000B` Partitioned Review Packet Manifest (Verified via `review_gate.py::freeze_packet`)

Every `--paths` review packet stays strictly under `MAX_PACKET_BYTES = 200,000` in `skills/code-review/scripts/review_gate.py` (`egress_secrets=[]`), carries `skills/skill-extraction-workflow/references/source-register.md` for `extraction` lane ownership (`p1..p3`), and covers `25/25` (`100%`) of candidate paths across `p1..p4b`:

| Packet | Mode / Runner | Candidate Bytes | Frozen Packet Bytes (`<= 200,000B`) | Paths |
| --- | --- | ---: | ---: | ---: |
| `p1-app` | `extraction_review_gate.sh` (`review` + `challenge`) | `147,125B` | `155,960B` | `9` |
| `p2-miniapp` | `extraction_review_gate.sh` (`review` + `challenge`) | `138,404B` | `147,239B` | `10` |
| `p3-web` | `extraction_review_gate.sh` (`review` + `challenge`) | `106,951B` | `115,786B` | `10` |
| `p4a-065-mapping` | `review_gate.py` (`delta pass`) | `170,408B` | `179,243B` | `1` |
| `p4b-065-ledger` | `review_gate.py` (`delta pass`) | `56,903B` | `65,738B` | `1` |
