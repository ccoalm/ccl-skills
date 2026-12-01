# WP-2b Validation Evidence (`wp2b-doc-release-entrypoints-slim`)

## 1. Status

- **Base**: `origin/main` at `1aa7241f4441b17437361f8242e6205f31ca94ea` (confirmed against remote via `git ls-remote origin refs/heads/main`, `git rev-list --count HEAD..1aa7241f4441b17437361f8242e6205f31ca94ea == 0`).
- **Landing status**: **`interim`**. All local deterministic repository gates, regression fast/heavy lanes, `governing-chain-diff.py` obligation preservation (`c=1` on `222/222` and `149/149`, `0` reference obligation diffs), `verify_wp2b_firing_order.py --self-test` against a fresh `git archive` export (`16/16` checks, `48/48` isolated mutants), `5/5` applied differential killing-mutation probes on `doc-lint.py` / `doc-lint-repo.py`, and `@ccoalm/ccl-skills` pack verification (`11/11`) have passed. Open before PR merge:
  1. Private R0 alias audit (`ALIAS_AUDIT_CMD`) on an authenticated maintainer shell (`check-ccl-skills.sh` currently runs public fallback `r0_status=public-fallback` -> `ccl_skill_check_interim_ok`).
  2. Dual-track external `extraction_review_gate.sh` (`--mode review` and `--mode challenge` over the three `< 160,000B` partitions `p1a-tighten-skill`, `p1b-tighten-ledger`, `p2-release`) from an authenticated host shell (`claude`/`codex`/`kimi`/`opencode` credentials are isolated outside this sandbox; section 7 records the full cascade attempt).
  3. GitHub Actions pull-request CI (`check_review_evidence_present.py` requires the committed host review JSON receipts from item 2).

## 2. Entrypoint size & reference line budgets (`check-size-budget.sh .`)

| Entrypoint | Base bytes | Head bytes | Delta bytes | Base gate words | Head gate words | Delta words | Lines | Local bound |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/tighten-doc/SKILL.md` | `46,742` | `23,057` | `-23,685` | `9,332` | `4,382` | `-4,950` | `120` | `< 24,000B`, `<= 4,800w` |
| `skills/platform-release-engineering/SKILL.md` | `39,445` | `23,909` | `-15,536` | `5,270` | `3,050` | `-2,220` | `255` | `< 24,000B`, `<= 4,800w` |

- `entrypoint_word_budget_over_limit_count_base=3 -> head=1` (`delta=-2`, leaving only `skills/skill-extraction-workflow/SKILL.md` for `WP-3`).
- `entrypoint_size_severe_debt_count_base=1 -> head=1` (`delta=0`).
- `reference_line_over_limit_count_base=0 -> head=0` (`delta=0`; max touched reference is `deploy-cli-concrete-recipe.md` at `314L <= 500L`).
- `0` new `references/*.md` files. YAML frontmatter (`name` + `description`), `eval/routing-tasks.jsonl`, and `agents/openai.yaml` overlays are `100%` byte-identical to `origin/main`.

## 3. Obligation preservation (`governing-chain-diff.py`)

`python3 skills/skill-extraction-workflow/scripts/governing-chain-diff.py --repo . --rev 1aa7241f4441b17437361f8242e6205f31ca94ea HEAD <entrypoint>` derives the row sets; every row resolves at `carrier_count == 1` in the companion maps, and all `25` `references/*.md` files across both packages produce `0` obligation diffs against `origin/main`.

| Entrypoint | Derived rows | Breakdown | Tool stdout SHA-256 |
| --- | ---: | ---: | --- |
| `skills/tighten-doc/SKILL.md` | `222` | `rehosted=206`, `retained=12`, `merged=4` (`relpath_adjusted=2`, `c=1` on `222/222`) | `1e1dd4f22434d52f00dcff6ded67ea5bec9bf4433aafd709142c085444d99052` |
| `skills/platform-release-engineering/SKILL.md` | `149` | `rehosted=149`, `retained=0`, `merged=0` (`c=1` on `149/149`) | `990b45c6191b8dc98a5979fc5797932808b677cb7023733bc90ef56b35e4a367` |

## 4. Pre-fix RED & post-fix GREEN evidence (`T1`–`T4`)

| ID | Suite / Verifier | Observed Pre-Fix RED (`origin/main` `1aa7241f`) | Post-Fix GREEN |
| --- | --- | --- | --- |
| `T1` | `skills/tighten-doc/scripts/test_figure_and_doc_lint.sh` + `mutation_probe.sh` | `FAIL 四反引号示例块失步或误计示例 mermaid`, `FAIL 退出码契约：反引号围栏内含 ~~~ 后仍应检出无表头表 期望 1 实得 0`, `FAIL 退出码契约：行首行内三反引号不得吞没后续表格 ERROR 期望 1 实得 0`, `FAIL 退出码契约：根级 4 空格缩进反引号不得开启未闭合围栏 期望 1 实得 0` | `OK: figure-lint / doc-lint 逐谓词差分与契约五态全部符合预期`; `mutation_probe_ok` (`differential_sensitivity=38/38`) |
| `T2` | `skills/tighten-doc/scripts/test_doc_lint_repo.py` | `FAILED (failures=2)` on `test_leading_double_dash_markdown_filename_is_scanned` (`0 != 1`) and `test_poisoned_git_env_does_not_redirect_enumeration` (`git ls-files` redirected to decoy repo) | `Ran 18 tests ... OK` (including `RealRepo.test_gate_is_green_and_states_its_coverage`) |
| `T3` | `python3 specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py` (`compile.sh` + `build.sh`) | `FAIL[deploy_cli_compile_recipe_safe]: compile.sh failed on leading-dash/dotfile output (rc=1)` and `FAIL[deploy_cli_build_recipe_safe]: build.sh lacks pipefail` (plus `echo "-e"` sending empty stdin) | `deploy_cli_compile_recipe_safe` + `deploy_cli_build_recipe_safe` pass (`COPYFILE_DISABLE=1 tar -czf ... -C output .`, empty-dir and symlinked-`output` fail-closed, `printf '%s\n'` `-e` intact) |
| `T4` | `python3 specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py --repo <export> --self-test` | `14/16` checks failed against `origin/main` (`12` decision-stage load triggers + `2` recipe checks) | `wp2b_firing_order_self_test_ok: 48/48 mutants failed only their owning check` + `wp2b_firing_order_ok: 16/16 checks passed` |

## 5. Applied differential killing-mutation walk (`doc-lint.py` & `doc-lint-repo.py`)

Executed in a disposable `/tmp` copy outside the worktree (worktree files verified byte-identical before and after):

| Mutant | Mutated File & Property | Expected Owning Failure | Observed Result |
| --- | --- | --- | --- |
| `M1` | `doc-lint.py`: relax closing fence length from `{min_len},` to `3,` | `test_figure_and_doc_lint.sh` 4-backtick outer fence case | Killed (`rc=1`, `四反引号外层块后紧跟无表头表应报 ERROR`) |
| `M2` | `doc-lint.py`: count `n_mermaid` on all lines instead of unfenced outer fences | `test_figure_and_doc_lint.sh` 4-backtick `figures == 0` check | Killed (`rc=1`, `四反引号示例块失步或误计示例 mermaid`) |
| `M3` | `doc-lint.py`: remove `--` end-of-options handling and restore `[a for a in argv if not a.startswith("--")]` | `test_figure_and_doc_lint.sh` relative `--dash-bad.md` & `--unknown-flag` checks | Killed (`rc=1`, `--dash-bad.md` & `--unknown-flag` assertions) |
| `M4` | `doc-lint-repo.py`: pass raw `os.environ` instead of `_git_clean_env()` | `test_doc_lint_repo.py` `test_poisoned_git_env_does_not_redirect_enumeration` | Killed (`FAILED (failures=1)` on `test_poisoned_git_env_does_not_redirect_enumeration` only) |
| `M5` | `doc-lint-repo.py`: omit `"--"` before `*files` when invoking `doc-lint.py` | `test_doc_lint_repo.py` `test_leading_double_dash_markdown_filename_is_scanned` | Killed (`FAILED (failures=1)` on `test_leading_double_dash_markdown_filename_is_scanned` only) |

## 6. Local gates

| Gate / Suite | Result |
| --- | --- |
| `CCL_SKILL_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .` | `ccl_skill_check_interim_ok` (`r0_status=public-fallback`, `size_budget_blocking_ok`, `impact-chain-gate.rb` green, `register-firing-path-resolution.rb` green, `check-sync-pointers.sh` green, `validate-skill.sh` green) |
| `make test-regressions-fast` | `regression_fast_lane_ok: 46 suites, jobs=8` (`test_check_ccl_regressions_fast_ok`, including `test_obligation_ledger_repo_audit.sh`: `audit_ok domain=60 rows=1240 unresolved=0`, `test_routing_pointer_integrity.sh`, `test_ai_coding_implementation_gates.sh`) |
| `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | `regression_heavy_lane_ok: 9 suites, jobs=8` (`test_check_ccl_regressions_heavy_only_ok`) |
| `python3 skills/tighten-doc/scripts/doc-lint-repo.py .` + `test_doc_lint_repo.py` + `test_figure_and_doc_lint.sh` + `mutation_probe.sh` | `doc_structure_check_ok: 821 tracked doc(s), 0 ERROR, 196 WARN`; `18/18` unit tests pass; `differential_sensitivity=38/38` (`mutation_probe_ok`) |
| `python3 scripts/check-skill-count.py`, `check-spec-references.py .`, `check-markdown-links.py .`, `check-release-version.py .`, `check-public-sanitization.py .`, `check-repo-hygiene.py .` | `33`, `spec_reference_check_ok`, `markdown_link_check_ok`, `0.18.18`, `public_sanitization_ok`, `repo_hygiene_ok` |
| `python3 skills/skill-extraction-workflow/scripts/shared_git_surface_gate.py --repo . --default-base-ref origin/main` | `shared_git_surface_gate_ok` |
| `hooks/test_hook_field_reads.py` + `hooks/test_hook_remaining_field_reads.py` + `eval.*` unittests | `576 cases, 0 failures`; `532 remaining-hook differential cases match baseline`; `173` `eval.*` unit tests pass |
| `packages/ccl-skills-npm`: `npm ci`, `npm test`, `npm run test:pack` | `npm run test:pack`: `11/11` pass (`596` packed files verified, including shipped `tighten-doc` scanner suite `5/5` pass); `npm test`: `458/459` pass (`1` sandbox-only Seatbelt process-group `setpgid` failure in untouched `test/auto-update.test.mjs:357`) |

## 7. Dual-track review & challenge status (`interim` — sandbox credential boundary)

- **Sandbox remediation ladder executed** (`dual-track-review-gate.md` §`Primary Reviewer Unavailable`):
  - Packet partitions verified strictly `<= 200,000B` against `1aa7241f4441b17437361f8242e6205f31ca94ea` (`p1a-tighten-skill`: `150,873B`; `p1b-tighten-ledger`: `159,745B`; `p2-release`: `158,708B`; `23/23` changed files covered).
  - First pass (`extraction_review_gate.sh --mode review --implementer-family gemini --stage build --review-harness`) returned `status=inconclusive`, `reason_code=auth_path_unavailable` (`claude` Keychain/auth isolated inside sandbox `$HOME`).
  - Documented host-retry cascade (`--host-remediation-attempted`) probed all four configured clients in `client_order=["claude","codex","kimi","opencode"]` and exhausted the ladder inside the sandbox:
    - `claude`: `auth_unavailable_after_host_retry`
    - `codex`: `client_unavailable` (`codex_not_installed` on sandbox `PATH`)
    - `kimi`: `client_unavailable` (`kimi_client_not_found`)
    - `opencode`: `timeout` (`credential_binding=absent`, `session_id_observed=false`)
- **Required host closeout before PR creation**:
  - **Review pass**: `pending` (run `extraction_review_gate.sh --mode review` on `p1a-tighten-skill`, `p1b-tighten-ledger`, and `p2-release` from an authenticated host shell and commit verbatim receipts under `evidence/reviews/` in this round's spec directory).
  - **Challenge pass**: `pending` (`Gate-fireability applicability: yes` — consolidates normative `SKILL.md` rules/load-triggers and hardens `doc-lint.py` / `doc-lint-repo.py`; `Item 9 exercised`: required on host `--mode challenge` runs across `p1a-tighten-skill`, `p1b-tighten-ledger`, and `p2-release`).
  - **R0 evidence**: `generic_r0_leak_scan_ok` / `alias_audit_unavailable` (`r0_status=public-fallback` -> `interim`; run private `ALIAS_AUDIT_CMD` on host for `ccl_skill_check_clean_ok`).
