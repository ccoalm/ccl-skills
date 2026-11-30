# WP-1 Validation & Mutation Evidence (`wp1-hazard-cards-and-slim`)

## 1. Pre-Fix RED Baseline Summary

| Suite | Pre-Fix RED Result | Post-Fix GREEN Result |
| --- | --- | --- |
| `T1`: `python3 -B -W error hooks/test_skill_loading.py` | `FAILED (failures=3)` — first-edit `deny` omitted candidate stack owner (`ccl-skills:go-microservice-dev`) and hazard micro-card; post-checkpoint `allow` returned `{}` on hazardous `.py`/`.ts` edits | `OK` (`43` tests passed, `0` warnings under `-B -W error`) |
| `T2`: `python3 -B -W error hooks/test_agy_bridge.py` | `FAILED (failures=1)` — `agy-bridge.py` dropped edit content before invoking `owner-dispatch-guard.sh`, so neither `deny` reason nor `PreInvocation` queued note surfaced hazard micro-cards | `OK` (`69` tests passed, `0` live mid-event or post-event shadow-transcript content leaks) |
| `T3`: `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`) | `fail 2` — `hooks/hazard_cards.py` missing from `dist/assets/release.json` and OpenCode `tool.execute.after` did not receive post-checkpoint hazard `additionalContext` | `PASS` (`npm test` `455` pass / `0` fail, `npm run test:pack` `11/11`, `npm pack --dry-run` `638` files, `npm run smoke:host` `four-host-smoke-passed`) |
| `T4`: `check-size-budget.sh` + `governing-chain-diff.py` | `go-microservice-dev/SKILL.md` `30,535B` (`4,048` body words) and `python-service-dev/SKILL.md` `26,894B` (`3,456` body words), both exceeding `15,000B` and the `24,000B` single-read host truncation threshold | `go-microservice-dev/SKILL.md` `14,993B` (`-15,542B`, `1,827` body words, `113/113` `carrier_count=1`, `sha256=785f9ec21f25498d2865a9c664e1cb24a115b5ab71258afb3f833ab09033ad75`); `python-service-dev/SKILL.md` `14,642B` (`-12,252B`, `1,783` body words, `90/90` `carrier_count=1`, `sha256=f53a8c959b99c07e956f68f0daa7f977895b7b16fe6755faca7b6fe6e6f54dac`); `reference_line_over_limit_count_head=0` |

## 2. Applied Differential Killing-Mutation Walk (`M01`–`M16`)

Executed in isolated `tempfile.TemporaryDirectory` clones with SHA-256 verification of all tracked runtime files before and after (`WORKTREE_SHA256_UNCHANGED=True`, `-B -W error` unmutated controls `rc=0`):

| Mutant | File & Applied Mutation | Unmutated Control | Mutant Verdict & Owning Failing Test |
| --- | --- | --- | --- |
| `M01` | `hooks/skill-loading.py` — Disable pre-import `CCL_DISABLE_HAZARD_CARDS` kill-switch | `rc=0` | `rc=1` — `FAIL: test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import (__main__.SkillLoadingTests.test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import); AssertionError: Lists differ: [1, 1] != []` |
| `M02` | `hooks/hazard_cards.py` — Drop `O_NOFOLLOW` from `_read_from_pinned_root` flags | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds) (unsafe_target='<tmp>/sym_tx.py')` |
| `M03` | `hooks/hazard_cards.py` — Drop `st_nlink != 1` hardlink rejection | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds) (unsafe_target='<tmp>/hard_alias.py')` |
| `M04` | `hooks/skill-loading.py` — Disable `MAX_CARD_BYTES` budget cap in `claim_and_pack_cards` | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds); AssertionError: 1113 not less than or equal to 500` |
| `M05` | `hooks/hazard_cards.py` — Drop `FILE_TYPE_OWNERS` candidate emission | `rc=0` | `rc=1` — `FAIL: test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded (__main__.SkillLoadingTests.test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded); AssertionError: 'ccl-skills:go-microservice-dev' not found` |
| `M06` | `hooks/skill-loading.py` — Disable atomic `hazard-<digest>` per-epoch dedupe | `rc=0` | `rc=1` — `FAIL: test_hazard_micro_card_injects_on_deny_and_once_per_epoch_on_allow; FAIL: test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once` |
| `M07` | `hooks/agy-bridge.py` — Drop in-memory `edit_snippet` forwarding on `PreToolUse:edit` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: '[ccl-hazard-card:concurrency]' not found` |
| `M08` | `hooks/agy-bridge.py` — Disable multi-target `--defer-allow-hazards` hook arg in Antigravity bridge | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: None is not true : denied multi-target edit prematurely consumed hazard claim` |
| `M09` | `hooks/agy-bridge.py` — Disable `commit_multi_target_hazards` on allowed multi-target batch | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: 0 != 1 : expected 1 batched commit subprocess, got []` |
| `M10` | `scripts/install-opencode.sh` — Omit `hazard_cards.py` from OpenCode source installer `sync_runtime` | `rc=0` | `rc=2` — `cmp: <tmp>/runtime/hooks/hazard_cards.py: No such file or directory` |
| `M11` | `packages/opencode-plugin/ccl-skills.ts` — Drop `editNote` append in OpenCode `tool.execute.after` | `rc=0` | `rc=1` — `✖ OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args` |
| `M12` | `packages/opencode-plugin/ccl-skills.ts` — Disable multi-target `--defer-allow-hazards` hook arg in OpenCode plugin | `rc=0` | `rc=1` — `✖ OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args` |
| `M13` | `hooks/hazard_cards.py` — Bypass lexical `cwd` `lstat` replacement check in `open_workspace_root` | `rc=0` | `rc=1` — `FAIL: test_workspace_root_replacement_and_utf8_byte_budgets_hold (__main__.SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold); AssertionError: (3, '<tmp>/ws-moved-same-inode', '<tmp>/ws-live') is not None` |
| `M14` | `hooks/owner-dispatch-guard.sh` — Re-accept inherited `CCL_DEFER_HAZARD_COMMIT=1` on native hook entry | `rc=0` | `rc=1` — `FAIL: test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs (__main__.SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs); AssertionError: '[ccl-hazard-card:tx_money_auth]' not found in ''` |
| `M15` | `hooks/skill-loading.py` — Claim hazard tags during batch scan before checking `scan_deadline` | `rc=0` | `rc=1` — `FAIL: test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs (__main__.SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs); AssertionError: '[ccl-hazard-card:tx_money_auth]' not found in ''` |
| `M16` | `hooks/hazard_cards.py` — Drop edit-plus-separator-plus-disk `<= 64 KiB` UTF-8 budget cap in `detect_hazards` | `rc=0` | `rc=1` — `FAIL: test_workspace_root_replacement_and_utf8_byte_budgets_hold (__main__.SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold); AssertionError: 65537 not less than or equal to 65536` |

## 3. Candidate-Bound Full Repository & Linux Verification Matrix

- **Landing Base Authority**: `https://github.com/ccoalm/ccl-skills.git` `refs/heads/main` -> `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9` (`git rev-list --count HEAD..888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9 = 0`).
- **In-Process Latency Benchmark (`hooks/hazard_cards.py` on Python 3.11)**: `detect_hazards` + `pack_micro_cards` over a `16 KiB` `.go` workspace file + `new_string` snippet matching 3 hazard tags (`n=100` warm iterations): `p50=0.690 ms`, `p95=0.760 ms`, `max=0.781 ms` (within `< 2 ms` target).
- **Linux Full Repository Lanes (`Debian 6.1.180-1 x86_64`, `Python 3.12.13`, `Node.js v26.7.0`, `Ruby 3.1.2`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-repo-gates`: `rc=0` (`check-ccl-skills.sh` `ccl_skill_check_interim_ok`, `shared_git_surface_gate_ok`, `agent contract coverage ok`, `markdown_link_check_ok`, `spec_reference_check_ok`, `release_version_ok: 0.18.18`, `public_sanitization_ok`, `repo_hygiene_ok`, `doc_structure_check_ok: 0 ERROR`, `38/38` `repo_gates` parallel suites including `hooks/test_skill_loading.py` `43/43`, `hooks/test_agy_bridge.py` `69/69`, `scripts/test_install_status.py` `32/32`, `scripts/test_select_affected_tests.py` `25/25`, `hooks/test_hook_field_reads.py` `576/576`, `hooks/test_hook_remaining_field_reads.py` `532/532`, `pytest` & `eval` unittest suites).
  - `make test-regressions-fast`: `rc=0` (all fast-lane regression suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `rc=0` (all heavy-lane impact-chain, catalog, and firing-path suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-code-review`: `rc=0` (`code_review_shard_1_ok: 10 suites`, `code_review_shard_2_ok: 9 suites`, and all `3` `test_review_gate_abort_leak.sh` legs passed).
  - `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`): `rc=0` (`npm test` `455` passed / `0` failed / `3` Darwin-only skipped on Linux, `npm run test:pack` `11/11` passed, `npm pack --dry-run` `ccoalm-ccl-skills-0.18.18.tgz` `638` files, `npm run smoke:host` `{"status":"four-host-smoke-passed","codexHooks":"native-plugin-registered","openCodeHooks":"plugin-registered","openCodeSharedFiles":"retained","antigravityPlugin":"native-plugin-registered"}`; Claude Code & Codex CLI protocol boundaries exercised via `PreToolUse` JSON contract tests, OpenCode via plugin callback harness + host smoke, Antigravity via `agy-bridge.py` protojson harness + host smoke).
  - `python3 scripts/check_review_evidence_present.py --base origin/main`: `rc=0`.
  - **Standing Gate Note**: Private R0 alias audit (`ALIAS_AUDIT_CMD`) is not configured in this public-fallback environment (`r0_status=public-fallback` / `ccl_skill_check_interim_ok`).

## Review pass
- Reviewed commit: `eafc8df1e10965f1d3361edb41ab1c70afab750e` (`reviews/p1-review.json` + `reviews/p2-review.json`, `selected_client: codex` after primary `claude` weekly quota fallback)
- Findings: `17` total (`0` P0 / `5` P1 / `12` P2) across `p1-review` (`3` P1 / `7` P2) and `p2-review` (`2` P1 / `5` P2)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 not run; interim checkpoint status)
- Dispositions:
  - `p1-review #1` (P1, `validation.md:10`): `source-refuted` — `p1` (`98,485B`, `18` files) and `p2` (`133,424B`, `21` files) partitioned the same candidate commit `eafc8df1e109` under `review_gate.py`'s `200,000B` single-packet limit; `skills/go-microservice-dev/SKILL.md`, `skills/python-service-dev/SKILL.md`, and `obligation-preservation.md` were present at `eafc8df1e109` and reviewed in `p2-review.json`.
  - `p1-review #2` (P1, `hooks/skill-loading.py:351`): `fixed` in `b833bf536b0d` — `hazard_cards_disabled()` is checked before `get_hazards()` and all optional helper import/scan/claim paths are isolated inside `try...except Exception` so core checkpoint `deny` decisions never degrade.
  - `p1-review #3` (P1, `hooks/hazard_cards.py:233`): `fixed` in `b833bf536b0d` — `open_workspace_root()` pins the workspace root directory descriptor with `O_NOFOLLOW | O_DIRECTORY` and pre/post ancestor `lstat` `(st_dev, st_ino)` checks before walking relative segments.
  - `p2-review #1` (P1, `source-register.md:939`): `source-refuted` — symmetric partition-scope mirror of `p1-review #1`; the 18 hook/adapter/test files were present on `eafc8df1e109` and reviewed in `p1-review.json`.
  - `p2-review #2` (P1, `skills/go-microservice-dev/references/protobuf-contract-patterns.md:77`): `fixed` in `b833bf536b0d` — updated all 9 relocated cross-skill relative links (`5` in Go `protobuf-contract-patterns.md`, `4` in Python `schema-and-validation-patterns.md`) from `../platform-service-connectivity/...` to `../../platform-service-connectivity/...` and verified target resolution on disk.
  - All `12` P2 items (`p1-review #4–#10`, `p2-review #3–#7`): `fixed` in `b833bf536b0d` (shared `claim_and_pack_cards`, `CCL_HAZARD_CLAIM_MODE` multi-target atomicity, UTF-8 byte caps, ordinary advisory preservation, live shadow inspection before `clear_shadow`, explicit Go/Python reference load triggers, pipe-escaped `obligation-preservation.md`, and synchronized counts/host-UI scope in `plan.md`, `source-register.md`, and `validation.md`).

## Challenge pass
- Reviewed commit: `eafc8df1e10965f1d3361edb41ab1c70afab750e` (`reviews/p1-challenge.json` + `reviews/p2-challenge.json`, `selected_client: codex`)
- Findings: `13` total (`0` P0 / `8` P1 / `5` P2) across `p1-challenge` (`5` P1 / `2` P2) and `p2-challenge` (`3` P1 / `3` P2)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 not run; interim checkpoint status)
- Gate-fireability applicability: `yes` — change adds deterministic edit-time hazard micro-card injection and slims two shared skill entrypoints; Item 9 exercised: `specs/wp1-hazard-cards-and-slim/evidence/reviews/p1-challenge.json` and `specs/wp1-hazard-cards-and-slim/evidence/reviews/p2-challenge.json` (`mode: "challenge"`, `challenge_index: 1`)
- Dispositions:
  - `p1-challenge #1` (P1, `hooks/skill-loading.py:400`): `fixed` in `b833bf536b0d` — unified `claim_and_pack_cards()` across `deny` and `allow` so a parallel race emits a contested hazard tag at most once (`test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once`).
  - `p1-challenge #2` (P1, `hooks/agy-bridge.py:1435`): `fixed` in `b833bf536b0d` — multi-target edits in `agy-bridge.py` and `ccl-skills.ts` run `PreToolUse` under `CCL_HAZARD_CLAIM_MODE=defer_allow` and commit per-epoch hazard tags via `commit_allow` only after every target passes `deny`/`ask`.
  - `p1-challenge #3` (P1, `hooks/hazard_cards.py:233`): `fixed` in `b833bf536b0d` — same root-cause fix as `p1-review #3` (`open_workspace_root` `O_NOFOLLOW | O_DIRECTORY` + ancestor inode verification).
  - `p1-challenge #4` (P1, `hooks/skill-loading.py:351`): `fixed` in `b833bf536b0d` — same root-cause fix as `p1-review #2` (pre-import kill-switch + isolated optional helper boundary).
  - `p1-challenge #5` (P1, `validation.md:10`): `source-refuted` — same partition-scope false positive as `p1-review #1`.
  - `p2-challenge #1` (P1, `source-register.md:939`): `source-refuted` — same partition-scope false positive as `p2-review #1`.
  - `p2-challenge #2` (P1, `skills/go-microservice-dev/references/protobuf-contract-patterns.md:77`): `fixed` in `b833bf536b0d` — same cross-skill relative path fix (`../../platform-service-connectivity/...`) as `p2-review #2`.
  - `p2-challenge #3` (P1, `skills/go-microservice-dev/references/release-ops-patterns.md:119`): `fixed` in `b833bf536b0d` — added explicit `SKILL.md` load trigger to `references/release-ops-patterns.md` for shared-dependency bumps, release readiness, and multi-module `replace => ../sibling` release tagging.
  - All `5` P2 items (`p1-challenge #6–#7`, `p2-challenge #4–#6`): `fixed` in `b833bf536b0d`.

## Delta pass 1 (post-review delta `eafc8df1e109..b833bf536b0d`)
- Reviewed commit: `b833bf536b0d21f98785b0f86ebc1df0a062171f`; packet: `git diff eafc8df1e10965f1d3361edb41ab1c70afab750e..b833bf536b0d21f98785b0f86ebc1df0a062171f` (partitioned `< 200,000B` across `reviews/delta-p1-review.json` `119,829B` and `reviews/delta-p2-review.json` `139,456B`, union `16/16` changed files)
- Selected reviewer: `delta-p1` `codex` (`status=findings`), `delta-p2` `codex` (`status=findings`)
- Findings: `delta-p1` 10 total (0 P0 / 3 P1 / 7 P2 / 0 P3); `delta-p2` 7 total (0 P0 / 4 P1 / 3 P2 / 0 P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 alias profile absent on both local host and review host; interim public-fallback only)
- Dispositions:
  - `delta-p1 #1` (P1, `hooks/skill-loading.py:350`): open — ``
  - `delta-p1 #2` (P1, `hooks/hazard_cards.py:234`): open — ``
  - `delta-p1 #3` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:10`): open — ``
  - `delta-p1 #4` (P2, `packages/opencode-plugin/ccl-skills.ts:809`): open — ``
  - `delta-p1 #5` (P2, `hooks/agy-bridge.py:1540`): open — ``
  - `delta-p1 #6` (P2, `hooks/agy-bridge.py:1453`): open — ``
  - `delta-p1 #7` (P2, `hooks/hazard_cards.py:350`): open — ``
  - `delta-p1 #8` (P2, `packages/opencode-plugin/ccl-skills.ts:189`): open — ``
  - `delta-p1 #9` (P2, `hooks/test_agy_bridge.py:1909`): open — ``
  - `delta-p1 #10` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:9`): open — ``
  - `delta-p2 #1` (P1, `skills/skill-extraction-workflow/references/source-register.md:940`): open — ``
  - `delta-p2 #2` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:6`): open — ``
  - `delta-p2 #3` (P1, `skills/python-service-dev/SKILL.md:98`): open — ``
  - `delta-p2 #4` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:24`): open — ``
  - `delta-p2 #5` (P2, `skills/python-service-dev/SKILL.md:88`): open — ``
  - `delta-p2 #6` (P2, `skills/go-microservice-dev/SKILL.md:65`): open — ``
  - `delta-p2 #7` (P2, `specs/wp1-hazard-cards-and-slim/plan.md:57`): open — ``

## Delta pass 2 (post-review delta `5052c4a8ab65..2ffc7b5c95c2`)
- Reviewed commit: `2ffc7b5c95c2eea5be4fb2c6f6b5b23aaa2716a6`; packet: `reviews/delta-2-review.json` (`packet_sha256=28efe9d522eec1c6fc19d23bf9aa5e8491d7dc47475cb728a0afa6846f891bf6`, `candidate_sha256=01f48e6523af88cb948dd5760486dbd5b68f1b77a641094a998aac45bc94efe4`, unpartitioned `14/14` changed files)
- Selected reviewer: `codex` (`status=findings`)
- Findings: `6` total (`0` P0 / `6` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 alias profile absent on both local host and review host; interim public-fallback only)
- Dispositions:
  - `delta-2 #1` (P1, `hooks/skill-loading.py:308`): open — ``
  - `delta-2 #2` (P1, `hooks/skill-loading.py:266`): open — ``
  - `delta-2 #3` (P1, `hooks/owner-dispatch-guard.sh:12`): open — ``
  - `delta-2 #4` (P1, `hooks/hazard_cards.py:430`): open — ``
  - `delta-2 #5` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:5`): open — ``
  - `delta-2 #6` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:26`): open — ``

## Post-review delta
- Pending unpartitioned Delta Pass 3 review over `2ffc7b5c95c2eea5be4fb2c6f6b5b23aaa2716a6..HEAD`.

## Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py`, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs`, `scripts/test_install_status.py`, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md`, and `M01`–`M16` differential mutation table above · Constructed scenarios run against unmodified baseline (`888c43ea`) and candidate · Without change: `T1` failed (`3` failures), `T2` failed (`1` failure), `T3` failed (`2` failures), and `T4` exceeded `24,000B` (`30,535B` Go / `26,894B` Python); with change: `T1` `43/43` OK, `T2` `69/69` OK, `T3` `455` pass + `11/11` `test:pack` + `four-host-smoke-passed`, `T4` `14,993B` Go (`113/113` `c=1`) & `14,642B` Python (`90/90` `c=1`), and `16/16` applied mutants (`M01`–`M16`) killed.
