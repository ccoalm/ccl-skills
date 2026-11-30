# WP-1 Validation & Mutation Evidence (`wp1-hazard-cards-and-slim`)

## 1. Pre-Fix RED Baseline Summary

| Suite | Pre-Fix RED Result | Post-Fix GREEN Result |
| --- | --- | --- |
| `T1`: `python3 -B -W error hooks/test_skill_loading.py` | `FAILED (failures=3)` — first-edit `deny` omitted candidate stack owner (`ccl-skills:go-microservice-dev`) and hazard micro-card; post-checkpoint `allow` returned `{}` on hazardous `.py`/`.ts` edits | `OK` (`42` tests passed, `0` warnings under `-B -W error`) |
| `T2`: `python3 -B -W error hooks/test_agy_bridge.py` | `FAILED (failures=1)` — `agy-bridge.py` dropped edit content before invoking `owner-dispatch-guard.sh`, so neither `deny` reason nor `PreInvocation` queued note surfaced hazard micro-cards | `OK` (`69` tests passed, `0` live mid-event or post-event shadow-transcript content leaks) |
| `T3`: `node --test test/basic.test.mjs test/opencode-hooks.test.mjs` (`packages/ccl-skills-npm`) | `fail 2` — `hooks/hazard_cards.py` missing from `dist/assets/release.json` and OpenCode `tool.execute.after` did not receive post-checkpoint hazard `additionalContext` | `PASS` (`host-adapters.test.mjs`, `host-smoke.test.mjs`, `opencode-hooks.test.mjs`, `basic.test.mjs`, `npm run test:pack` `11/11`) |
| `T4`: `check-size-budget.sh` + `governing-chain-diff.py` | `go-microservice-dev/SKILL.md` `30,535B` (`4,048` body words) and `python-service-dev/SKILL.md` `26,894B` (`3,456` body words), both exceeding `15,000B` and the `24,000B` single-read host truncation threshold | `go-microservice-dev/SKILL.md` `14,980B` (`-15,555B`, `1,828` body words, `113/113` `carrier_count=1`); `python-service-dev/SKILL.md` `14,615B` (`-12,279B`, `1,779` body words, `89/89` `carrier_count=1`); `reference_line_over_limit_count_head=0` |

## 2. Applied Differential Killing-Mutation Walk (`M01`–`M12`)

Executed in isolated `tempfile.TemporaryDirectory` clones with SHA-256 verification of all tracked runtime files before and after (`WORKTREE_SHA256_UNCHANGED=True`, `-B -W error` unmutated controls `rc=0`):

| Mutant | File & Applied Mutation | Unmutated Control | Mutant Verdict & Owning Failing Test |
| --- | --- | --- | --- |
| `M01` | `hooks/skill-loading.py` — Disable pre-import `CCL_DISABLE_HAZARD_CARDS` kill-switch | `rc=0` | `rc=1` — `FAIL: test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import (__main__.SkillLoadingTests.test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import)` |
| `M02` | `hooks/hazard_cards.py` — Drop `O_NOFOLLOW` from `_read_from_pinned_root` flags | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds)` |
| `M03` | `hooks/hazard_cards.py` — Drop `st_nlink != 1` hardlink rejection | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds)` |
| `M04` | `hooks/skill-loading.py` — Disable `MAX_CARD_BYTES` budget cap in `claim_and_pack_cards` | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds)` |
| `M05` | `hooks/hazard_cards.py` — Drop `FILE_TYPE_OWNERS` candidate emission | `rc=0` | `rc=1` — `FAIL: test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded (__main__.SkillLoadingTests.test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded)` |
| `M06` | `hooks/skill-loading.py` — Disable atomic `hazard-<digest>` per-epoch dedupe | `rc=0` | `rc=1` — `FAIL: test_hazard_micro_card_injects_on_deny_and_once_per_epoch_on_allow; FAIL: test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once` |
| `M07` | `hooks/agy-bridge.py` — Drop in-memory `edit_snippet` forwarding on `PreToolUse:edit` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak)` |
| `M08` | `hooks/agy-bridge.py` — Disable multi-target `defer_allow` atomicity in Antigravity bridge | `rc=0` | `rc=1` — `ERROR: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak)` |
| `M09` | `scripts/install-opencode.sh` — Omit `hazard_cards.py` from OpenCode source installer `sync_runtime` | `rc=0` | `rc=2` — `cmp: <tmp>/runtime/hooks/hazard_cards.py: No such file or directory` |
| `M10` | `packages/opencode-plugin/ccl-skills.ts` — Drop `editNote` append in OpenCode `tool.execute.after` | `rc=0` | `rc=1` — `✖ OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args` |
| `M11` | `packages/opencode-plugin/ccl-skills.ts` — Disable multi-target `defer_allow` atomicity in OpenCode plugin | `rc=0` | `rc=1` — `✖ OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args` |
| `M12` | `hooks/hazard_cards.py` — Bypass workspace root symlink/TOCTOU check in `open_workspace_root` | `rc=0` | `rc=1` — `FAIL: test_workspace_root_replacement_and_utf8_byte_budgets_hold (__main__.SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold)` |

## 3. Linux Verification & Base Freshness Check

- **Landing Base Authority**: `https://github.com/ccoalm/ccl-skills.git` `refs/heads/main` -> `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9` (`git rev-list --count HEAD..888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9 = 0`).
- **Linux Full Suite (`Python 3.12.13`, `Node.js v26.7.0`)**: `hooks/test_skill_loading.py` (`42/42 OK`), `hooks/test_agy_bridge.py` (`69/69 OK`), `scripts/test_select_affected_tests.py` (`25/25 OK`), `npm test` (`pass 0 fail`), `npm run test:pack` (`11/11 pass 0 fail`), `check-ccl-skills.sh` (`rc=0`, `ccl_skill_check_interim_ok`), `check-size-budget.sh` (`rc=0`, `go-microservice-dev/SKILL.md=14,980B`, `python-service-dev/SKILL.md=14,615B`).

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
  - `delta-p2 #1` (P1, `skills/skill-extraction-workflow/references/source-register.md:940`): open — ``
  - `delta-p2 #2` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:6`): open — ``
  - `delta-p2 #3` (P1, `skills/python-service-dev/SKILL.md:98`): open — ``
  - `delta-p2 #4` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:24`): open — ``

## Post-review delta
- Only non-executable `specs/wp1-hazard-cards-and-slim/evidence/` record files (`validation.md` disposition log and `reviews/*.json` controller receipts) were committed after `b833bf536b0d21f98785b0f86ebc1df0a062171f`.

## Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py`, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs`, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md`, and `M01`–`M12` differential mutation table above · Constructed scenarios run against unmodified baseline (`eafc8df1^` = `888c43ea`) and patched candidate (`b833bf53`) · Without change: `T1` failed (`3` failures), `T2` failed (`1` failure), `T3` failed (`2` failures), and `T4` exceeded `24,000B` (`30,535B` Go / `26,894B` Python); with change: `T1` `42/42` OK, `T2` `69/69` OK, `T3` + `test:pack` `11/11` PASS, `T4` `14,980B` Go (`113/113` `c=1`) & `14,615B` Python (`89/89` `c=1`), and `12/12` applied mutants `M01`–`M12` killed.
