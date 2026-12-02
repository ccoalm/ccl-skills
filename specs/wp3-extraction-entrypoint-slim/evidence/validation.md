# WP-3 Validation & Behavioral Evidence (`skill-extraction-workflow` Entrypoint Consolidation & Gate Hardening)

- **Base revision (`origin/main`)**: `16bcb6d7c8172b7bff027e05dbd975f282f1eba3` (`PR #248` merged)
- **Plan**: `specs/wp3-extraction-entrypoint-slim/plan.md`
- **Roadmap**: `specs/ci-gate-npm-slimming/plan.md` (`Batch 2c`)
- **Obligation ledger**: `specs/wp3-extraction-entrypoint-slim/evidence/obligation-preservation.md` (`606/606` rows at `carrier_count == 1`, `0` reference obligation diffs, raw `governing-chain-diff.py` stdout SHA-256 `aa6a7c997d262923a636b879fd4620cd6aaa5b93d74f3480e63a5efcd1bca4e4`)
- **Firing-order & budget verifier**: `specs/wp3-extraction-entrypoint-slim/evidence/verify_wp3_firing_order.py` (`14/14` contract checks, `37/37` isolated self-test mutants)

## 1. Size & Attention-Budget Outcomes (`check-size-budget.sh .`)

| Metric | Base (`16bcb6d7`) | Candidate | Delta | Uniform Cap / Target | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| `skills/skill-extraction-workflow/SKILL.md` bytes | `112,846` | **`38,498`** | `-74,348` (`-65.9%`) | `< 50,000` bytes | PASS (`normal` tier) |
| `skills/skill-extraction-workflow/SKILL.md` physical lines | `304` | **`147`** | `-157` | — | PASS |
| `skills/skill-extraction-workflow/SKILL.md` body chars | `111,350` | **`37,380`** | `-73,970` | — | PASS |
| `skills/skill-extraction-workflow/SKILL.md` gate body words | `15,374` | **`4,866`** | `-10,508` (`-68.3%`) | `<= 5,000` words | PASS |
| Repository `entrypoint_size_severe_debt_count` | `1` | **`0`** | **`-1`** | `0` | `entrypoint_size_blocking_ok` |
| Repository `entrypoint_word_budget_over_limit_count` | `1` | **`0`** | **`-1`** | `0` | `entrypoint_word_budget_blocking_ok` |
| Repository `reference_line_over_limit_count` | `0` | **`0`** | `0` | `0` (`<= 500` lines) | `reference_line_budget_blocking_ok` |
| New `references/*.md` files added | — | **`0`** | `0` | `0` | PASS |

### Touched Reference Line Accounting (`17` Existing Topic References, Cap `500L`)

| Reference File | Base Lines | Candidate Lines | Delta | Headroom to `500L` |
| --- | ---: | ---: | ---: | ---: |
| `references/analysis-parse-fix-test-challenge-replay.md` | `47` | `51` | `+4` | `449` |
| `references/attribution-verification.md` | `69` | `73` | `+4` | `427` |
| `references/correction-routing-map.md` | `23` | `35` | `+12` | `465` |
| `references/coverage-exhaustion-traps.md` | `97` | `109` | `+12` | `391` |
| `references/description-authoring.md` | `201` | `205` | `+4` | `295` |
| `references/eval-routing.md` | `118` | `126` | `+8` | `374` |
| `references/example-domain-preselect.md` | `79` | `83` | `+4` | `417` |
| `references/external-practice-controls.md` | `174` | `189` | `+15` | `311` |
| `references/extraction-lifecycle-handoff.md` | `65` | `74` | `+9` | `426` |
| `references/extraction-quickstart.md` | `200` | `259` | `+59` | `241` |
| `references/firing-point-placement.md` | `120` | `126` | `+6` | `374` |
| `references/incident-postmortem-extraction.md` | `198` | `208` | `+10` | `292` |
| `references/l0-l1-l2-routing.md` | `114` | `134` | `+20` | `366` |
| `references/r0-leakage-audit.md` | `192` | `199` | `+7` | `301` |
| `references/resume-paused-delivery.md` | `24` | `29` | `+5` | `471` |
| `references/rule-consolidation.md` | `123` | `129` | `+6` | `371` |
| `references/validation-and-landing.md` | `194` | `265` | `+71` | `235` |

Near-cap references `references/source-to-skill-extraction.md` (`492L`) and `references/dual-track-review-gate.md` (`479L`) remain untouched (`0` line delta).

## 2. Pre-Fix RED -> Post-Fix GREEN Evidence (`T1`–`T3`)

| Case ID | Suite / Verifier | Pre-Fix Result at `16bcb6d7` (Observed RED) | Post-Fix Candidate Result (Observed GREEN) |
| --- | --- | --- | --- |
| `T1a` | `skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` (Case 11: decoy `GIT_DIR` on unreviewed `skills/` commit) | `FAIL` — exited `0` (`review_evidence_not_required`) because `git diff` read the clean decoy repository | `PASS` — exits `1` (`review_evidence_missing`) after scrubbing 30 `GIT_*` keys + `GIT_CONFIG_KEY_*` / `GIT_CONFIG_VALUE_*` |
| `T1b` | `skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` (Case 12: flag-shaped `--base=--no-index`) | `FAIL` — lacked `--end-of-options` and `--no-replace-objects` before positional revisions | `PASS` — exits `2` (`review_evidence_unevaluated`) |
| `T1c` | `skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` (Cases 13–15: symlinked JSON leaf, symlinked `evidence/` ancestor directory, oversized `> 2,000,000B` JSON) | `FAIL` — `target.is_file()` followed symlinks outside `--repo-root` (`rc=0`) and read unbounded JSON | `PASS` — `_resolves_without_symlinks_inside()` and `MAX_EVIDENCE_BYTES = 2_000_000` reject all three (`15/15` cases pass) |
| `T1d` | `scripts/test_check_repo_hygiene.py` (`GIT_ENV_TARGETS` 6-way parity) | `FAIL` — `check_review_evidence_present.py` absent from `GIT_ENV_TARGETS` (`5` targets) | `PASS` — enrolled as 6th target; `check-repo-hygiene.py .` and `6/6` unit tests pass |
| `T2a` | `skills/skill-extraction-workflow/scripts/test_check_ccl_register_pending_exclusion.sh` (Case 9: poisoned `GIT_DIR` + `GIT_WORK_TREE`) | `FAIL` — printed `"0"` because `Open3.capture2` inherited ambient `GIT_*` routing variables | `PASS` — prints `"1"` with `unsetenv_others: true` and explicit `SAFE_GIT_ENV` |
| `T2b` | `skills/skill-extraction-workflow/scripts/test_check_ccl_register_pending_exclusion.sh` (Case 10: uncommitted working-tree `pending` row in `source-register.md`) | `FAIL` — printed `"0"` because `git diff` compared `merge_base..HEAD` instead of working tree | `PASS` — prints `"1"` and `check-ccl-skills.sh` emits `register_nonterminal_status_added` before commit |
| `T2c` | `skills/skill-extraction-workflow/scripts/test_check_ccl_register_pending_exclusion.sh` (Case 11: broken `git diff` / invalid revision) | `FAIL` — ignored `status.success?` and printed `"0"` (`rc=0`) | `PASS` — exits `2` fail-closed (`11/11` cases pass) |
| `T3` | `specs/wp3-extraction-entrypoint-slim/evidence/verify_wp3_firing_order.py` | `FAIL` — `SKILL.md` at `112,846B` / `15,374w` exceeded `< 50,000B` and `<= 5,000w` caps | `PASS` — `14/14` contract checks pass (`38,498B`, `4,866w`, `34/34` pins, co-located + workflow-entry 1-hop load triggers, `0` unbalanced delimiters); `--self-test` kills `37/37` mutants on their exact owning check |

## 3. Disposable-Copy Differential Killing-Mutation Walk (`M1`–`M7`)

Executed in a disposable clone outside the live worktree against a `4`-suite control matrix (`test_check_review_evidence_present.sh`, `test_check_repo_hygiene.py`, `test_check_ccl_register_pending_exclusion.sh`, `verify_wp3_firing_order.py`). Pristine control ran `4/4` GREEN before and after the walk; live worktree SHA-256 digests remained byte-identical.

| Mutant | Mutated File & Single Applied Change | Failed Suite(s) | Surviving Suites | Attribution |
| --- | --- | --- | --- | --- |
| `M1` | `check_review_evidence_present.py`: bypass `git_environment()` (`return dict(os.environ)`) | `test_check_review_evidence_present.sh` (`rc=1`, decoy `GIT_DIR` Case 11) | `3/3` GREEN | Exact single-suite kill |
| `M2` | `check_review_evidence_present.py`: bypass `_resolves_without_symlinks_inside` (`return True`) | `test_check_review_evidence_present.sh` (`rc=1`, symlink Case 13) | `3/3` GREEN | Exact single-suite kill |
| `M3` | `check_review_evidence_present.py`: remove `"GIT_ALTERNATE_OBJECT_DIRECTORIES"` from `GIT_REPOSITORY_ROUTING_ENV` | `test_check_repo_hygiene.py` (`rc=1`, `git_env_parity`) | `3/3` GREEN | Exact single-suite kill |
| `M4` | `source-register-pending-status.rb`: restore `#{merge_base}..HEAD` diff target | `test_check_ccl_register_pending_exclusion.sh` (`rc=1`, uncommitted working-tree Case 10) | `3/3` GREEN | Exact single-suite kill |
| `M5` | `source-register-pending-status.rb`: pass `ENV.to_h` instead of scrubbed `SAFE_GIT_ENV` | `test_check_ccl_register_pending_exclusion.sh` (`rc=1`, decoy `GIT_DIR` Case 9) | `3/3` GREEN | Exact single-suite kill |
| `M6` | `source-register-pending-status.rb`: print `"0"` and exit `0` when `git diff` exits non-zero | `test_check_ccl_register_pending_exclusion.sh` (`rc=1`, fail-closed Case 11) | `3/3` GREEN | Exact single-suite kill |
| `M7` | `skills/skill-extraction-workflow/SKILL.md`: remove `"within the 800-char cap"` anchor | `verify_wp3_firing_order.py` (`rc=1`, `external_pins`) | `3/3` GREEN | Exact single-suite kill |

## 4. Obligation Preservation & Cross-Spec Sync

- **`governing-chain-diff.py` (`skills/skill-extraction-workflow/SKILL.md`)**: `606` derived obligation clauses (`576` `rehosted` verbatim, `18` `retained` verbatim in `SKILL.md`, `12` `relpath_adjusted` for intra-package pointer paths); `100%` resolve at `carrier_count == 1` (`0` missing, `0` duplicated).
- **Reference package diff audit**: `governing-chain-diff.py` across all `35` non-ledger `skills/skill-extraction-workflow/references/*.md` files returned **`0` removed/unmapped obligations** (`append-only` consolidation into `17` existing `< 500L` topic references).
- **Cross-spec locator sync**: Re-rendered `specs/065-uiux-evidence-delivery/obligation-preservation.md` from `specs/065-uiux-evidence-delivery/obligation-mapping.jsonl` via `obligation-ledger.py render` so row `O0160` updates cleanly from `SKILL.md:190-190` to `SKILL.md:114-114` (`1,240/1,240` rows `unresolved=0`, verified by `test_obligation_ledger_repo_audit.sh`).

## 5. Deterministic Gate & Regression Suite Matrix

- `bash skills/skill-extraction-workflow/scripts/check-size-budget.sh .` -> **PASS** (`rc=0`, `severe_debt=0`, `word_over_limit=0`, `ref_over_limit=0`).
- `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` -> **PASS** (`rc=0`, `ccl_skill_check_ok`, `ccl_skill_check_interim_ok`, `811` register locators resolved, `33` skills valid).
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --fast` -> **PASS** (`46/46` suites, `test_check_ccl_regressions_fast_ok`).
- `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` -> **PASS** (`9/9` suites, `test_check_ccl_regressions_heavy_only_ok`).
- `python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles` & `python3 skills/skill-extraction-workflow/scripts/test_skill_paired_eval.py` -> **PASS** (`paired_eval_oracles_ok`, `67/67` unit tests).
- `ruby skills/skill-extraction-workflow/scripts/eval-routing.rb .` -> **PASS** (`blocking_findings=0`, `0` frontmatter delta).
- Repository & hook gates:
  - `python3 scripts/check-skill-count.py .` -> **PASS** (`33` skills).
  - `python3 scripts/doc-lint-repo.py .` -> **PASS** (`821+` Markdown files, `0 ERROR`).
  - `python3 scripts/check-spec-references.py .` & `python3 scripts/test_check_spec_references.py` -> **PASS** (`spec_reference_check_ok`, `80/80` tests).
  - `python3 scripts/check-markdown-links.py .` -> **PASS** (`markdown_link_check_ok`).
  - `python3 scripts/check-release-version.py .` -> **PASS** (`0.18.18`).
  - `python3 scripts/check-public-sanitization.py .` -> **PASS** (`public_sanitization_ok`).
  - `python3 scripts/check-repo-hygiene.py .` -> **PASS** (`repo_hygiene_ok`).
  - `python3 scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` -> **PASS** (`shared_git_surface_ok`).
  - `bash scripts/check-agent-contract-coverage.sh --enforce` -> **PASS**.
  - `python3 -m unittest discover -s eval -p 'test_*.py'` (`173/173`), `python3 scripts/test_hook_field_reads.py` (`576/576`), `TMPDIR=/private/tmp python3 hooks/test_proposed_next.py` (`81/81`), `python3 hooks/test_agy_bridge.py` (`71/71`), `python3 hooks/test_host_input.py` (`41/41`), `python3 hooks/test_skill_loading.py` (`63/63`), `python3 hooks/test_task_entry.py` (`8/8`), `bash scripts/owner-dispatch/test.sh` (`98/98`), `bash scripts/control-plane/test.sh` (`48/48`), `bash skills/tighten-doc/scripts/test_figure_and_doc_lint.sh`, `bash skills/testing-strategy/scripts/lang-basics-ast-check.test.sh` (`19/19`), `bash scripts/test_install_antigravity.sh` (`13/13`) -> **ALL PASS**.

## 6. Bounded Review Packet Accounting (`<= 200,000B` Cap) & Host Closeout Items

To respect `MAX_PACKET_BYTES = 200_000` in `skills/code-review/scripts/review_gate.py`, the candidate diff is partitioned into four disjoint review/challenge packets (`wp3-p1-entrypoint`, `wp3-p2-references`, `wp3-p3-gates-and-spec`, `wp3-p4-obligation-ledger`), each strictly under `200,000` bytes.

Remaining host-authenticated closeout steps (unrunnable inside a network-disabled Seatbelt sandbox without host credentials or `node_modules`):

1. **Partitioned Dual-Track Independent Review + Adversarial Challenge**: run `skills/skill-extraction-workflow/scripts/extraction_review_gate.sh` (`--mode review` and `--mode challenge`) across the four `< 200,000B` path sets, persist the JSON receipts, and verify `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --repo-root . --base 16bcb6d7c8172b7bff027e05dbd975f282f1eba3` (`rc=0`).
2. **Private R0 Alias Audit**: run `ALIAS_AUDIT_CMD` via `check-ccl-skills.sh .` to upgrade `ccl_skill_check_interim_ok` to `ccl_skill_check_clean_ok`.
3. **NPM Package Build & Pack Smoke**: run `npm --prefix packages/ccl-skills-npm ci && npm --prefix packages/ccl-skills-npm test && npm --prefix packages/ccl-skills-npm run test:pack`.
