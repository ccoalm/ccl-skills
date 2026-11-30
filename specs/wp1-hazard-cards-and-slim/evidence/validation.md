# WP-1 Validation & Mutation Evidence (`wp1-hazard-cards-and-slim`)

## 1. Pre-Fix RED Baseline Summary

| Suite | Pre-Fix RED Result | Post-Fix GREEN Result |
| --- | --- | --- |
| `T1`: `python3 -B -W error hooks/test_skill_loading.py` | `FAILED (failures=3)` — first-edit `deny` omitted candidate stack owner (`ccl-skills:go-microservice-dev`) and hazard micro-card; post-checkpoint `allow` returned `{}` on hazardous `.py`/`.ts` edits | `OK` (`44` tests passed, `0` warnings under `-B -W error`) |
| `T2`: `python3 -B -W error hooks/test_agy_bridge.py` | `FAILED (failures=1)` — `agy-bridge.py` dropped edit content before invoking `owner-dispatch-guard.sh`, so neither `deny` reason nor `PreInvocation` queued note surfaced hazard micro-cards | `OK` (`69` tests passed, `0` live mid-event or post-event shadow-transcript content leaks) |
| `T3`: `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`) | `fail 2` — `hooks/hazard_cards.py` missing from `dist/assets/release.json` and OpenCode `tool.execute.after` did not receive post-checkpoint hazard `additionalContext` | `PASS` (`npm test` `455` pass / `0` fail, `npm run test:pack` `11/11`, `npm pack --dry-run` `638` files, `npm run smoke:host` `four-host-smoke-passed`) |
| `T4`: `check-size-budget.sh` + `governing-chain-diff.py` | `go-microservice-dev/SKILL.md` `30,535B` (`4,048` body words) and `python-service-dev/SKILL.md` `26,894B` (`3,456` body words), both exceeding `15,000B` and the `24,000B` single-read host truncation threshold | `go-microservice-dev/SKILL.md` `14,993B` (`-15,542B`, `1,827` body words, `113/113` `carrier_count=1`, `sha256=785f9ec21f25498d2865a9c664e1cb24a115b5ab71258afb3f833ab09033ad75`); `python-service-dev/SKILL.md` `14,642B` (`-12,252B`, `1,783` body words, `90/90` `carrier_count=1`, `sha256=f53a8c959b99c07e956f68f0daa7f977895b7b16fe6755faca7b6fe6e6f54dac`); `reference_line_over_limit_count_head=0` |

## 2. Applied Differential Killing-Mutation Walk (`M01`–`M22`)

Executed in isolated `tempfile.TemporaryDirectory` clones with SHA-256 verification of all tracked runtime files before and after (`WORKTREE_SHA256_UNCHANGED=True`, `-B -W error` unmutated controls `rc=0`):

| Mutant | File & Exact Applied Mutation (`old -> new`) | Unmutated Control | Mutant Verdict & Owning Failing Test / Assertion |
| --- | --- | --- | --- |
| `M01` | `hooks/skill-loading.py` — `hazard_cards_disabled()` returns `False` instead of checking `CCL_DISABLE_HAZARD_CARDS` | `rc=0` | `rc=1` — `SkillLoadingTests.test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import`; `AssertionError: Lists differ: [1, 1] != []` |
| `M02` | `hooks/hazard_cards.py` — `file_flags = os.O_RDONLY \| os.O_NOFOLLOW \| os.O_NONBLOCK` -> `os.O_RDONLY \| os.O_NONBLOCK` | `rc=0` | `rc=1` — `SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (unsafe_target='<tmp>/sym_tx.py')`; `AssertionError: {...} != {}` |
| `M03` | `hooks/hazard_cards.py` — `not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size <= 0` -> drop `info.st_nlink != 1` | `rc=0` | `rc=1` — `SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (unsafe_target='<tmp>/hard_alias.py')`; `AssertionError: {...} != {}` |
| `M04` | `hooks/skill-loading.py` — `if max_bytes is None: max_bytes = hazards.MAX_CARD_BYTES` -> `max_bytes = 999999` | `rc=0` | `rc=1` — `SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds`; `AssertionError: 1113 not less than or equal to 500` |
| `M05` | `hooks/hazard_cards.py` — `for slug in FILE_TYPE_OWNERS.get(ext, ()):` -> `for slug in ():` | `rc=0` | `rc=1` — `SkillLoadingTests.test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded`; `AssertionError: 'ccl-skills:go-microservice-dev' not found` |
| `M06` | `hooks/skill-loading.py` — `State.claim_hazard(self, tag, epoch)` returns `True` without `os.mkdir('hazard-' + digest(...))` | `rc=0` | `rc=1` — `SkillLoadingTests.test_hazard_micro_card_injects_on_deny_and_once_per_epoch_on_allow` + `test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once` |
| `M07` | `hooks/agy-bridge.py` — `snippet = '' if name == 'delete_file' else edit_snippet(args)` -> `snippet = ''` | `rc=0` | `rc=1` — `HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak`; `AssertionError: '[ccl-hazard-card:concurrency]' not found` |
| `M08` | `hooks/agy-bridge.py` — `defer_args = {'owner-dispatch-guard.sh': ('--defer-allow-hazards',)} if multi else None` -> `defer_args = None` | `rc=0` | `rc=1` — `HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak`; `AssertionError: None is not true : denied multi-target edit prematurely consumed hazard claim` |
| `M09` | `hooks/agy-bridge.py` — `batch_haz, ack_paths = commit_multi_target_hazards(...)` -> `batch_haz, ack_paths = [], []` | `rc=0` | `rc=1` — `HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak`; `AssertionError: 0 != 1 : expected 1 batched commit subprocess, got []` |
| `M10` | `scripts/install-opencode.sh` — `"$REPO_ROOT/hooks/skill-loading.py" "$REPO_ROOT/hooks/hazard_cards.py"` -> omit `hazard_cards.py` | `rc=0` | `rc=2` — `scripts/test_install_opencode_skill_migration.sh`; `cmp: <tmp>/runtime/hooks/hazard_cards.py: No such file or directory` |
| `M11` | `packages/opencode-plugin/ccl-skills.ts` — `const editEntry = takePendingEditNote(...)` -> drop `output.output` append in `tool.execute.after` | `rc=0` | `rc=1` — `test/opencode-hooks.test.mjs` (`OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args`) |
| `M12` | `packages/opencode-plugin/ccl-skills.ts` — `multiTarget ? ["--defer-allow-hazards"] : undefined` -> `undefined` | `rc=0` | `rc=1` — `test/opencode-hooks.test.mjs` (`OpenCode surfaces candidate stack owner and hazard micro-cards on deny and post-checkpoint allow without mutating edit args`) |
| `M13` | `hooks/hazard_cards.py` — replace `for lpref, want_lex in zip(lex_prefixes, lex_pre): ...` lexical `lstat` check with `pass` | `rc=0` | `rc=1` — `SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold`; `AssertionError: (3, '<tmp>/ws-moved-same-inode', '<tmp>/ws-live') is not None` |
| `M14` | `hooks/owner-dispatch-guard.sh` — `[ "${1:-}" = "--defer-allow-hazards" ]` -> also accept `CCL_DEFER_HAZARD_COMMIT=1` from env | `rc=0` | `rc=1` — `SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs`; `AssertionError: '[ccl-hazard-card:tx_money_auth]' not found in '' : poisoned ambient deferral env must not suppress native post-checkpoint hazard card` |
| `M15` | `hooks/skill-loading.py` — `scan_deadline = time.monotonic() + max(0.0, float(scan_budget_sec))` -> `+ 999999.0` | `rc=0` | `rc=1` — `SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs`; `AssertionError: '[ccl-hazard-card:retry_idempotency]' unexpectedly found ... : scan_budget_sec deadline must stop before slow later target` |
| `M16` | `hooks/hazard_cards.py` — `trimmed_disk = _truncate_utf8(disk_text, (2 * MAX_SCAN_BYTES) - 1 - ...)` -> `combined = f'{edit_text}\n{disk_text}'` | `rc=0` | `rc=1` — `SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold`; `AssertionError: 65537 not less than or equal to 65536` |
| `M17` | `hooks/skill-loading.py` — reorder `state.claim_hazard(tag, epoch)` BEFORE `state.save_delivery_journal(...)` | `rc=0` | `rc=1` — `SkillLoadingTests.test_batch_delivery_journal_faults_stale_acks_and_interruptible_deadline`; `AssertionError: '[ccl-hazard-card:concurrency]' not found in '' : receipt write failure must not persist hazard claim` |
| `M18` | `hooks/skill-loading.py` — `target_name = 'pending-delivery-' + delivery_id + '.json'` -> `'pending-hazard-delivery.json'` | `rc=0` | `rc=1` — `SkillLoadingTests.test_batch_delivery_journal_faults_stale_acks_and_interruptible_deadline`; `AssertionError: ... : each batch delivery must have an immutable distinct receipt path` |
| `M19` | `hooks/skill-loading.py` — unlink recovered pending receipt inside `handle()` before `detect_hazards` / `stdout.flush()` | `rc=0` | `rc=1` — `SkillLoadingTests.test_batch_delivery_journal_faults_stale_acks_and_interruptible_deadline`; `AssertionError: False is not true : interrupted recovery edit must preserve pending delivery receipt` |
| `M20` | `hooks/skill-loading.py` — disable `signal.setitimer(signal.ITIMER_REAL, ...)` in `_interruptible_scan_deadline` | `rc=0` | `rc=1` — `SkillLoadingTests.test_batch_delivery_journal_faults_stale_acks_and_interruptible_deadline`; `subprocess.TimeoutExpired: ... timed out after 3.0 seconds` |
| `M21` | `packages/opencode-plugin/ccl-skills.ts` — `truncateUtf8Bytes(val, budget)` -> UTF-16 `val.slice(0, budget)` | `rc=0` | `rc=1` — `test/opencode-hooks.test.mjs` (`expected batch snippet <= 32768 UTF-8 bytes, got 98304`) |
| `M22` | `packages/opencode-plugin/ccl-skills.ts` — run `ackHazardDeliveries(batchAckPaths)` in `tool.execute.before` before `tool.execute.after` appends `editEntry.note` | `rc=0` | `rc=1` — `test/opencode-hooks.test.mjs` (`batch delivery receipt must remain on disk until tool.execute.after appends note`) |

## 3. Candidate-Bound Full Repository & Linux Verification Matrix

- **Landing Base Authority**: `https://github.com/ccoalm/ccl-skills.git` `refs/heads/main` -> `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9` (`git rev-list --count HEAD..888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9 = 0`).
- **In-Process Latency Benchmark (`hooks/hazard_cards.py` on Python 3.11)**: `detect_hazards` + `pack_micro_cards` over a `16 KiB` `.go` workspace file + `new_string` snippet matching 3 hazard tags (`n=100` warm iterations): `p50=0.690 ms`, `p95=0.760 ms`, `max=0.781 ms` (within `< 2 ms` target).
- **Linux Full Repository Lanes (`Debian 6.1.180-1 x86_64`, `Python 3.12.13`, `Node.js v26.7.0`, `Ruby 3.1.2`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-repo-gates`: `rc=0` (`check-ccl-skills.sh` `ccl_skill_check_interim_ok`, `shared_git_surface_gate_ok`, `agent contract coverage ok`, `markdown_link_check_ok`, `spec_reference_check_ok`, `release_version_ok: 0.18.18`, `public_sanitization_ok`, `repo_hygiene_ok`, `doc_structure_check_ok: 0 ERROR`, `38/38` `repo_gates` parallel suites including `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py` `69/69`, `scripts/test_install_status.py` `32/32`, `scripts/test_select_affected_tests.py` `25/25`, `hooks/test_hook_field_reads.py` `576/576`, `hooks/test_hook_remaining_field_reads.py` `532/532`, `pytest` & `eval` unittest suites).
  - `make test-regressions-fast`: `rc=0` (`46` fast-lane regression suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `rc=0` (`9` heavy-lane impact-chain, catalog, and firing-path suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-code-review`: `rc=0` (`code_review_shard_1_ok: 10 suites`, `code_review_shard_2_ok: 9 suites`, and all `3` `test_review_gate_abort_leak.sh` legs passed).
  - `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`): `rc=0` (`npm test` `455` passed / `0` failed / `3` Darwin-only skipped on Linux, `npm run test:pack` `11/11` passed, `npm pack --dry-run` `ccoalm-ccl-skills-0.18.18.tgz` `638` files, `npm run smoke:host` `{"status":"four-host-smoke-passed","codexHooks":"native-plugin-registered","openCodeHooks":"plugin-registered","openCodeSharedFiles":"retained","antigravityPlugin":"native-plugin-registered"}`; Claude Code & Codex CLI protocol boundaries exercised via `PreToolUse` JSON contract tests, OpenCode via plugin callback harness + host smoke, Antigravity via `agy-bridge.py` protojson harness + host smoke).
  - `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --base origin/main`: `rc=0`.
  - **Standing Gate Note**: Private R0 alias audit (`ALIAS_AUDIT_CMD`) is not configured in this public-fallback environment (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim checkpoint status until private R0 runs).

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
  - `p1-challenge #2` (P1, `hooks/agy-bridge.py:1435`): `fixed` in `b833bf536b0d` — multi-target edits in `agy-bridge.py` and `ccl-skills.ts` defer post-checkpoint hazard claims until every target passes `deny`/`ask`.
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
  - `delta-p1 #1` (P1, `hooks/skill-loading.py:350`): `fixed` in `2ffc7b5c95c2` & `dfdfce62132b` — removed ambient environment-variable claim-mode bypass; `owner-dispatch-guard.sh`, `agy-bridge.py`, and `ccl-skills.ts` scrub `CCL_HAZARD_CLAIM_MODE` and `CCL_DEFER_HAZARD_COMMIT`, passing `--defer-allow-hazards` solely via CLI and committing via `--commit-allow-hazards-batch`.
  - `delta-p1 #2` (P1, `hooks/hazard_cards.py:234`): `fixed` in `2ffc7b5c95c2` — `open_workspace_root()` checks pre/post `os.lstat` `(S_IFMT(st_mode), st_dev, st_ino)` across every lexical `cwd` prefix in addition to canonical prefixes (`M13` killed).
  - `delta-p1 #3` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:10`): `source-refuted` — partition-scope boundary per `dual-track-review-gate.md` `## Reviewer verification scope` (`skills/go-microservice-dev/SKILL.md` and `skills/python-service-dev/SKILL.md` were in `delta-p2` and verified by repository gates).
  - `delta-p1 #4` (P2, `packages/opencode-plugin/ccl-skills.ts:809`): `fixed` in `2ffc7b5c95c2` — `extractHazardCards()` stashes only `[ccl-hazard-card:...]` blocks for `tool.execute.after`, preserving `origin/main` ordinary edit-note behavior.
  - `delta-p1 #5` (P2, `hooks/agy-bridge.py:1540`): `fixed` in `2ffc7b5c95c2` — `split_hazard_notes()` queues ordinary advisories immediately per `origin/main` while holding `[ccl-hazard-card:...]` blocks until batch approval.
  - `delta-p1 #6` (P2, `hooks/agy-bridge.py:1453`): `fixed` in `2ffc7b5c95c2` — removed bridge-local extension list and delegated source-extension eligibility (including `.mts`, `.cts`, `.cjs`, `.proto`) to `skill-loading.py`.
  - `delta-p1 #7` (P2, `hooks/hazard_cards.py:350`): `fixed` in `2ffc7b5c95c2` — bounded both raw `os.read` bytes (`<= 32 KiB`), decoded UTF-8 disk text (`<= 32 KiB`), and combined scanner input with separators (`<= 64 KiB`, `M16` killed).
  - `delta-p1 #8` (P2, `packages/opencode-plugin/ccl-skills.ts:189`): `fixed` in `2ffc7b5c95c2` — replaced per-target subprocess loop with single-subprocess `--commit-allow-hazards-batch` (`5_000ms` total deadline).
  - `delta-p1 #9` (P2, `hooks/test_agy_bridge.py:1909`): `fixed` in `2ffc7b5c95c2` — added dedicated allowed multi-target batch assertion (`M09` killed).
  - `delta-p1 #10` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:9`): `fixed` in `2ffc7b5c95c2` — recorded full Linux repository gate matrix (`test-repo-gates`, `test-regressions-fast`, `--heavy-only`, `test-code-review`, `npm-publish-dry`, `smoke:host`).
  - `delta-p2 #1` (P1, `skills/skill-extraction-workflow/references/source-register.md:940`): `source-refuted` — symmetric partition-scope mirror of `delta-p1 #3` (`hooks/*` and `packages/*` were in `delta-p1`).
  - `delta-p2 #2` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:6`): `source-refuted` — `governing-chain-diff.py` hashes and carrier counts are deterministic repository-gate properties per `dual-track-review-gate.md` `## Reviewer verification scope`; exact SHA-256 digests recorded in `obligation-preservation.md`.
  - `delta-p2 #3` (P1, `skills/python-service-dev/SKILL.md:98`): `fixed` in `2ffc7b5c95c2` — expanded `SKILL.md` load trigger for `references/schema-and-validation-patterns.md` to cover server-side protobuf/gRPC handlers/adapters and manual DTO population (`90/90` `carrier_count=1`).
  - `delta-p2 #4` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:24`): `fixed` in `2ffc7b5c95c2` — recorded candidate-bound Linux gate results and explicit `r0_status=public-fallback` interim status.
  - `delta-p2 #5` (P2, `skills/python-service-dev/SKILL.md:88`): `fixed` in `2ffc7b5c95c2` — routed high-risk user-visible operations explicitly to `references/state-machine-task-patterns.md`.
  - `delta-p2 #6` (P2, `skills/go-microservice-dev/SKILL.md:65`): `fixed` in `2ffc7b5c95c2` — separated Go TC traceability trigger from symbol/method/test/package import-graph deprecation trigger in `skills/go-microservice-dev/SKILL.md`.
  - `delta-p2 #7` (P2, `specs/wp1-hazard-cards-and-slim/plan.md:57`): `fixed` in `2ffc7b5c95c2` — recorded warm candidate benchmark (`p50=0.690 ms`, `p95=0.760 ms`, `max=0.781 ms`).

## Delta pass 2 (post-review delta `5052c4a8ab65..2ffc7b5c95c2`)
- Reviewed commit: `2ffc7b5c95c2eea5be4fb2c6f6b5b23aaa2716a6`; packet: `reviews/delta-2-review.json` (`packet_sha256=28efe9d522eec1c6fc19d23bf9aa5e8491d7dc47475cb728a0afa6846f891bf6`, `candidate_sha256=01f48e6523af88cb948dd5760486dbd5b68f1b77a641094a998aac45bc94efe4`, unpartitioned `14/14` changed files)
- Selected reviewer: `codex` (`status=findings`)
- Findings: `6` total (`0` P0 / `6` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 alias profile absent on both local host and review host; interim public-fallback only)
- Dispositions:
  - `delta-2 #1` (P1, `hooks/skill-loading.py:308`): `fixed` in `dfdfce62132b` — split `--commit-allow-hazards-batch` into read-only Phase 1 target scan before Phase 2 claim + recoverable delivery receipt (`M15` killed).
  - `delta-2 #2` (P1, `hooks/skill-loading.py:266`): `fixed` in `dfdfce62132b` — replaced 64-item per-target payload list with compact `{base, targets}` batch envelope supporting >64 targets without snippet duplication (`70`-target regression test).
  - `delta-2 #3` (P1, `hooks/owner-dispatch-guard.sh:12`): `fixed` in `dfdfce62132b` — `owner-dispatch-guard.sh` accepts `--defer-allow-hazards` solely via explicit CLI `$1` and scrubs inherited `CCL_DEFER_HAZARD_COMMIT` / `CCL_HAZARD_CLAIM_MODE` unconditionally (`M14` killed).
  - `delta-2 #4` (P1, `hooks/hazard_cards.py:430`): `source-refuted` (packet-context gap) — canonical `lstat`, `O_NOFOLLOW | O_DIRECTORY` segment walk, and `_read_from_pinned_root` were unchanged outside the delta hunk; attached in full in read-only packet Context A (`0` findings on `hazard_cards.py` in `delta-3-review.json`).
  - `delta-2 #5` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:5`): `source-refuted` — governed by `dual-track-review-gate.md` `## Reviewer verification scope` (`0` findings on `obligation-preservation.md` in `delta-3-review.json`).
  - `delta-2 #6` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:26`): `fixed` in `dfdfce62132b` — synchronized mutation IDs and exact unittest/node test method names with isolated execution output.

## Delta pass 3 (post-review delta `2ffc7b5c95c2..dfdfce62132b`)
- Reviewed commit: `dfdfce62132b1b73c364aba491cfdf2799b1879e`; packet: `reviews/delta-3-review.json` (`packet_sha256=0dbf796a22065c3da25d918289ebdd730da15e11683e7d36d4bc2e04b4bf1ae3`, `candidate_sha256=981c7d56dfc84406143dd3bcba02db006963b51cca38161aa480be48526e594c`, unpartitioned `11/11` changed files)
- Selected reviewer: `codex` (`status=findings`)
- Findings: `8` total (`0` P0 / `8` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 alias profile absent on both local host and review host; interim public-fallback only)
- Dispositions:
  - `delta-3 #1` (P1, `hooks/skill-loading.py:469`): open — ``
  - `delta-3 #2` (P1, `hooks/skill-loading.py:478`): open — ``
  - `delta-3 #3` (P1, `hooks/skill-loading.py:653`): open — ``
  - `delta-3 #4` (P1, `hooks/skill-loading.py:436`): open — ``
  - `delta-3 #5` (P1, `packages/opencode-plugin/ccl-skills.ts:196`): open — ``
  - `delta-3 #6` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:32`): open — ``
  - `delta-3 #7` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:23`): open — ``
  - `delta-3 #8` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:114`): open — ``

## Post-review delta
- Scope under Delta Pass 4 (`git diff --stat dfdfce62132b1b73c364aba491cfdf2799b1879e..HEAD`): `hooks/AGENTS.md`, `hooks/agy-bridge.py`, `hooks/skill-loading.py`, `hooks/test_agy_bridge.py`, `hooks/test_skill_loading.py`, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs`, `packages/opencode-plugin/ccl-skills.ts`, `skills/skill-extraction-workflow/references/source-register.md`, `specs/wp1-hazard-cards-and-slim/plan.md`, `specs/wp1-hazard-cards-and-slim/evidence/validation.md`, and `specs/wp1-hazard-cards-and-slim/evidence/reviews/delta-3-review.json` (release readiness stays `interim` on `r0_status=public-fallback` until private `ALIAS_AUDIT_CMD` runs and Delta Pass 4 dispositions are recorded).

## Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py`, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs`, `scripts/test_install_status.py`, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md`, and `M01`–`M22` differential mutation table above · Constructed scenarios run against unmodified baseline (`888c43ea`) and candidate · Without change: `T1` failed (`3` failures), `T2` failed (`1` failure), `T3` failed (`2` failures), and `T4` exceeded `24,000B` (`30,535B` Go / `26,894B` Python); with change: `T1` `44/44` OK, `T2` `69/69` OK, `T3` `455` pass + `11/11` `test:pack` + `four-host-smoke-passed`, `T4` `14,993B` Go (`113/113` `c=1`) & `14,642B` Python (`90/90` `c=1`), and `22/22` applied mutants (`M01`–`M22`) killed.
