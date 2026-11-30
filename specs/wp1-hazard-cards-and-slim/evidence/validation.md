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
