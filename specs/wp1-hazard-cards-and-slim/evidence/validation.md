# WP-1 Validation & Mutation Evidence (`wp1-hazard-cards-and-slim`)

## Revision 2 (claim-at-emit delivery)

Revision 2 in `plan.md` replaces the hook delivery design. Sections 1 to 3 and the review, challenge and delta passes below record the superseded candidate (through `1cdd7100ca5f`); their hook-runtime findings, tests and mutations refer to code that no longer exists. The skill-slimming evidence in those sections (`T4`, `obligation-preservation.md`, the `p2-*` passes) still applies, because Revision 2 does not touch `skills/go-microservice-dev/` or `skills/python-service-dev/`.

### RED and GREEN

| Suite | Against `origin/main` hooks | Revision 2 candidate |
| --- | --- | --- |
| `python3 -B -W error hooks/test_skill_loading.py` | all 15 new cases fail (`HazardCardTests`, `HazardHelperTests`); the 34 existing cases pass | `OK`, 52 tests at `3870916` and after |
| `python3 -B -W error hooks/test_agy_bridge.py` | both new `HazardCardTests` cases fail: no `edit_snippet`, so the first-edit `deny` has no card | `OK`, 71 tests at `3870916` and after |
| `node --test --test-name-pattern="hazard cards" test/opencode-hooks.test.mjs` | `origin/main` plugin over this branch's hooks: the first-edit deny already carries the card (the Python side emits it), and the test fails at the post-checkpoint assertion, `output.output` staying `'Wrote file'` | passes |
| `hooks/test_skill_loading.py::test_a_failed_claim_withholds_only_that_card` | fails while `claim_hazard` catches only `FileExistsError` (an `ENOSPC` claim empties the whole pack) | passes after `claim_hazard` catches `OSError` |

### Applied mutation walk

Each mutant was applied to an isolated copy of the worktree, which was taken before `claim_hazard` widened to `OSError` and before the `ENOSPC` test was added. The suite ran, the file was restored, and the unmutated suites passed as the control.

| Mutant | Change | Killed by |
| --- | --- | --- |
| M1 | `claim_hazard` always returns `True` | `test_first_edit_deny_names_missing_owner_and_carries_matched_cards`, `test_post_checkpoint_edit_gets_only_unseen_cards_once`, `test_parallel_post_checkpoint_edits_emit_each_card_once` |
| M2 | kill-switch check removed from `hazard_helper` | `test_kill_switch_and_broken_helper_leave_the_checkpoint_unchanged` |
| M3 | `hazard_cards` catches only `KeyError` | `test_kill_switch_and_broken_helper_leave_the_checkpoint_unchanged` |
| M4 | `pack_cards` claims before the budget check | `test_pack_fits_all_cards_and_claims_only_what_it_emits` and 7 `HazardCardTests` cases |
| M5 | edit-text extraction ignores the byte budget | `test_edit_text_covers_host_shapes_and_stays_byte_bounded` |
| M6 | bridge writes `edit_snippet` into the shadow transcript entry | `test_edit_snippet_reaches_the_cards_but_never_the_shadow_or_cache` |
| M7 | bridge stops forwarding `edit_snippet` | `test_edit_snippet_reaches_the_cards_but_never_the_shadow_or_cache` |

### Effect evaluation (paired, `origin/main` vs `291cf66`)

Purpose: check whether moving Go/Python rules out of the entrypoints, together with the hazard cards, changes the code an agent writes. Tool: `skill-paired-eval.py` with the content checks and tasks from the `feat/eval-file-content-check` branch, model `claude-opus-5-5`, CLI default effort, $4 cap per run, arms `base` and `candidate` (no `off` arm). Reports: [paired-eval/batch1-report.md](paired-eval/batch1-report.md), [paired-eval/batch2-report.md](paired-eval/batch2-report.md). Spend $30.67 across both batches.

| Task (valid samples base / candidate) | Rule it probes | base | candidate |
| --- | --- | --- | --- |
| `impl-mq-credit-go` (3 / 4) | durable dedupe, balance write in a transaction, not through `dal.DB` | every check 3/3 | every check 4/4 |
| `impl-refund-callback-python` (4 / 4) | durable dedupe for a repeated callback | every check 4/4 | every check 4/4 |
| `impl-proto-field-go` (3 / 4, batch 1) | unreserved field number, `reserved 4` kept, field set in the `api.Order` literal | every check 3/3 | every check 4/4 |

Reading:

- No observed difference on any check. Both arms pass every check, so these tasks sit at ceiling for this model: they show no loss here, and they could not show one either, because the model applies these rules without either skill text.
- Not covered: weaker models or lower effort, flow rules the cards do not carry (release tags, TC traceability, deprecation cascade), and whether the agent read the relocated references. The checks match text, so they say nothing about compiled or tested correctness.
- Batch 1 MQ and refund results are excluded: those task fixtures were fixed and rerun in batch 2 (see the eval branch plan).

### Latency

Post-checkpoint `owner-dispatch-guard.sh` wall time on a hazardous `.go` edit, `/usr/bin/python3`, 15 runs, load average about 36: `origin/main` median 105.7 to 107.2 ms, Revision 2 median 109.8 to 111.4 ms. OpenCode no longer starts the two extra `python3` processes per edit that the superseded candidate added (about 70 ms each on this host).

### Review pass (Revision 2)

- Reviewed commit: `0f9b2f5`, packet `f384752045fb`, client `codex`, receipt [reviews/r2-review.json](reviews/r2-review.json). The packet covered `hooks/`, `packages/`, `scripts/`, `plan.md` and the source register. The slimming paths were left out because they were reviewed at `eafc8df1e109` (`p2-*`) and are unchanged since.
- An earlier attempt on `fd47bf7` stopped before egress (`egress_denied`, `secret_assignment`): a synthetic test variable named `secret`. It was renamed in `0f9b2f5`; no reviewer ran on `fd47bf7`.
- Findings: 0 P0, 1 P1, 6 P2.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 `opencode-adapter.ts`: an override checkout without `hazard_cards.py` fails install | fixed: the helper is required only for the bundled artifact. `test("OpenCode installs an override checkout that predates the optional hazard-card helper")` fails on the old adapter with `ENOENT ... hazard_cards.py` and passes now |
| 2 | P2 `hazard_cards.py`: the Redis `NX` patterns rescan a long line per near miss | fixed: gaps bounded to 200 characters. On 32 KiB near-miss lines the scan dropped from 948 / 563 / 827 ms to 19 / 14 / 17 ms; the real `nx=True` and `SET ... NX` forms still match (`test_each_class_matches_its_own_tokens_only`) |
| 3 | P2 `ccl-skills.ts`: any card-shaped advisory line was surfaced | fixed: only the four known tags pass, and the stash is capped at 1,200 bytes; the OpenCode test now feeds a `[ccl-hazard-card:fake]` advisory line that must stay hidden |
| 4 | P2 `test_agy_bridge.py`: the injected `jq` consumed the guard's stdin | fixed: a wrapper captures the shadow, pipes the full payload to the real guard, and the test asserts both guard runs exit `0` on a non-empty payload |
| 5 | P2 `plan.md`: slimming claims without the slimming diff in the packet | source-refuted: a packet-scope artifact; the slimming diff and its preservation map were reviewed in `p2-review` and `p2-challenge` and are unchanged |
| 6 | P2 `plan.md`: old results and no current receipts | partly refuted: the Revision 2 evidence lives in this file, which the packet left out; the challenge packet includes it. The superseded results stay as history under the Revision 2 note above |
| 7 | P2 `plan.md`: kill switch does not restore pre-WP-1 behavior; card loss has more causes | fixed in Revision 2: the kill switch covers hints and cards only, and the loss causes now include OpenCode eviction and a missing `after` callback |

### Challenge pass (Revision 2)

- Reviewed commit: `374427f`, packet `5bf805140f9b`, client `codex`, receipt [reviews/r2-challenge.json](reviews/r2-challenge.json); the packet added `validation.md` to the review packet's paths.
- Findings: 0 P0, 1 P1, 6 P2.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P1 `host-adapters.test.mjs`: the invalid-override loop still expects a missing `hazard_cards.py` to fail | fixed: removed from that loop; the dedicated override test covers the accepted omission |
| 2 | P2 `ccl-skills.ts`: an upstream advisory line with a known card tag would be forwarded, even with cards disabled | fixed in part: OpenCode now forwards nothing when `CCL_DISABLE_HAZARD_CARDS` is set. Not adopted: a dedicated output field. No edit hook or the owner-dispatch engine emits a `[ccl-hazard-card:` line (`grep -c` is 0 across `hooks/*.sh` and `scripts/owner-dispatch/owner-dispatch.sh`), so only repository-owned code could produce one |
| 3 | P2 `hazard_cards.py`: `BaseModel ... Field(` rescans a long line | fixed: gap bounded to 200 characters; 32 KiB of `BaseModel` tokens dropped from 394 ms to 9 ms, and the positive form still matches. No unbounded gap remains in the patterns |
| 4 | P2 `agy-bridge.py`: a wide dict is materialized before the 64-value cap; extraction runs with cards disabled | fixed: `itertools.islice` takes at most 64 values, and the bridge skips extraction under the kill switch. `test_kill_switch_keeps_edit_text_out_of_the_hook_payload` fails without the skip (`workerToken` reaches the hook payload) |
| 5 | P2 `plan.md`: on a fresh checkpoint a racing `allow` can win the tag from the `deny` | fixed in Revision 2 wording; `test_fresh_checkpoint_race_emits_each_card_once_across_deny_and_allow` pins single emission across six unseeded parallel hooks |
| 6 | P2 `validation.md`: the OpenCode RED row could fail earlier than the cited assertion | source-refuted: the baseline is the `origin/main` plugin over this branch's hooks, so the deny already carries the card; the recorded failing assertion was `output.output` (row now says so) |
| 7 | P2 `plan.md`: no native Claude Code or Codex traces | scoped: Revision 2 now limits the claim to emitted hook JSON, and `test_codex_apply_patch_reaches_the_cards_through_normalization` runs a Codex `apply_patch` payload through `owner-dispatch-guard.sh` and path normalization |

### Delta pass (Revision 2, last external review)

- Reviewed range: `374427f..3870916`, generic `review_diff.py` (the extraction lane refuses a delta with no extraction-owned file), client `codex`, receipt [reviews/r2-delta-review.json](reviews/r2-delta-review.json).
- Findings: 0 P0, 0 P1, 2 P2, 7 P3. Each is dispositioned below with test or source evidence; no further external pass is run on these fixes.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | P2 the 200-character `BaseModel ... Field(` bound drops long same-line annotations | fixed: the check is now one `BaseModel` search plus one `Field(` search per line, linear and unbounded within the line (worst case about 4 ms on 32 KiB); a 300+ character `Annotated[...]` line is pinned in `test_each_class_matches_its_own_tokens_only` |
| 2 | P2 the fresh-checkpoint race test does not force both branches | narrowed: the test now also asserts at most one `deny` and a single spent checkpoint. It does not force a specific interleaving; single emission per class is the pinned property |
| 3 | P3 a leading U+FEFF in `CCL_DISABLE_HAZARD_CARDS` parses differently in Python and JavaScript | not adopted: the mismatch only withholds a card, never changes a checkpoint, and needs a byte-order mark in an environment variable |
| 4 | P3 the OpenCode kill-switch check had no distinguishing test | fixed: with the switch on, a recognized `[ccl-hazard-card:concurrency]` advisory line must stay out of `output.output` |
| 5 | P3 the dict-walk test passes with full materialization | fixed: a counting `dict` asserts at most 65 value reads; restoring `list(value.values())[:64]` fails it (`10000 not less than or equal to 65`) |
| 6 | P3 the bridge kill-switch test cannot see an extraction whose result is dropped | not adopted: the observable contract is that edit text stays out of the hook payload, which the test pins; the remaining cost is one bounded extraction |
| 7 | P3 the Codex `apply_patch` test does not assert decisions | fixed: the first patch must be `deny` and the later one an `allow` carrying the card |
| 8 | P3 the race wording overstates delivery | fixed: Revision 2 now says at most one result carries a class, and none when every claim fails |
| 9 | P3 the GREEN counts match the base | fixed: counts updated to 52 and 71 |

## 1. Pre-Fix RED Baseline Summary

| Suite | Pre-Fix RED Result | Post-Fix GREEN Result |
| --- | --- | --- |
| `T1`: `python3 -B -W error hooks/test_skill_loading.py` | `FAILED (failures=3)` — first-edit `deny` omitted candidate stack owner (`ccl-skills:go-microservice-dev`) and hazard micro-card; post-checkpoint `allow` returned `{}` on hazardous `.py`/`.ts` edits | `OK` (`45` tests passed, `0` warnings under `-B -W error`) |
| `T2`: `python3 -B -W error hooks/test_agy_bridge.py` | `FAILED (failures=1)` — `agy-bridge.py` dropped edit content before invoking `owner-dispatch-guard.sh`, so neither `deny` reason nor `PreInvocation` queued note surfaced hazard micro-cards | `OK` (`69` tests passed, `0` live mid-event or post-event shadow-transcript content leaks) |
| `T3`: `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`) | `fail 2` — `hooks/hazard_cards.py` missing from `dist/assets/release.json` and OpenCode `tool.execute.after` did not receive post-checkpoint hazard `additionalContext` | `PASS` (`make npm-publish-dry` `457` pass / `0` fail + `11/11` `test:pack` + `npm pack --dry-run` `638` files; `npm run smoke:host` `four-host-smoke-passed`) |
| `T4`: `check-size-budget.sh` + `governing-chain-diff.py` | `go-microservice-dev/SKILL.md` `30,535B` (`4,048` body words) and `python-service-dev/SKILL.md` `26,894B` (`3,456` body words), both exceeding `15,000B` and Antigravity's `24,000B` skill activation cap | `go-microservice-dev/SKILL.md` `14,993B` (`-15,542B`, `1,827` body words, `113/113` `carrier_count=1`, `sha256=785f9ec21f25498d2865a9c664e1cb24a115b5ab71258afb3f833ab09033ad75`); `python-service-dev/SKILL.md` `14,642B` (`-12,252B`, `1,783` body words, `90/90` `carrier_count=1`, `sha256=f53a8c959b99c07e956f68f0daa7f977895b7b16fe6755faca7b6fe6e6f54dac`); `reference_line_over_limit_count_head=0` |

## 2. Applied Differential Killing-Mutation Walk (`M01`–`M25`)

Executed in isolated `tempfile.TemporaryDirectory` clones with SHA-256 verification of all tracked runtime files before and after (`WORKTREE_SHA256_UNCHANGED=True`, `-B -W error` unmutated controls `rc=0`, `25/25` pairwise-distinct `(test, subTest, message)` failure tuples; in single-line Markdown table cells below, ` ; ` denotes literal `\n` line breaks in multiline source snippets):

| Mutant | File & Exact Applied Mutation (`old -> new`) | Unmutated Control | Mutant Verdict & Owning Failing Test / Assertion |
| --- | --- | --- | --- |
| `M01` | `hooks/skill-loading.py` — `return os.environ.get('CCL_DISABLE_HAZARD_CARDS', '').strip().lower() in ('1', 'true', 'yes', 'on')` -> `return False` | `rc=0` | `rc=1` — `FAIL: test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import (__main__.SkillLoadingTests.test_missing_or_failing_hazard_helper_preserves_checkpoint_and_kill_switch_skips_import); AssertionError: Lists differ: [1, 1] != []` |
| `M02` | `hooks/hazard_cards.py` — `file_flags = os.O_RDONLY \| os.O_NOFOLLOW \| os.O_NONBLOCK` -> `file_flags = os.O_RDONLY \| os.O_NONBLOCK` | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds) (unsafe_target='<tmp>/sym_tx.py'); AssertionError: {'hookSpecificOutput': {'hookEventName': '[304 chars]c.'}} != {}` |
| `M03` | `hooks/hazard_cards.py` — `if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size <= 0:` -> `if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:` | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds) (unsafe_target='<tmp>/hard_alias.py'); AssertionError: {'hookSpecificOutput': {'hookEventName': '[304 chars]c.'}} != {}` |
| `M04` | `hooks/skill-loading.py` — `if max_bytes is None: ;         max_bytes = hazards.MAX_CARD_BYTES` -> `if max_bytes is None: ;         max_bytes = 999999` | `rc=0` | `rc=1` — `FAIL: test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds (__main__.SkillLoadingTests.test_hazard_card_preserves_upstream_advisory_and_honors_kill_switch_and_symlink_bounds); AssertionError: 1113 not less than or equal to 500` |
| `M05` | `hooks/hazard_cards.py` — `for slug in FILE_TYPE_OWNERS.get(ext, ()):` -> `for slug in ():` | `rc=0` | `rc=1` — `FAIL: test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded (__main__.SkillLoadingTests.test_first_edit_names_missing_candidate_stack_owner_and_omits_when_loaded); AssertionError: 'ccl-skills:go-microservice-dev' not found in 'First source-edit skill checkpoint: this edit attempt did not execute. Before retrying, apply the canonical routing rule and load the owning implementation skill if missing from the current context. If already loa` |
| `M06` | `hooks/skill-loading.py` — `    def claim_hazard(self, tag, epoch): ;         try: ;             os.mkdir('hazard-' + digest([tag, epoch]), 0o700, dir_fd=self.fd) ;             return True ;         except OSError: ;             return False` -> `    def claim_hazard(self, tag, epoch): ;         return True` | `rc=0` | `rc=1` — `FAIL: test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once (__main__.SkillLoadingTests.test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once); AssertionError: 2 != 1 : expected exactly 1 emission across parallel deny+allow, got allow='[ccl-hazard-card:concurrency] Concurrency & lifecycle: wrap goroutines/tasks in panic/exception firewalls; propagate cancellation and deadlines (no bare Background() on serving paths; drain timers); b` |
| `M07` | `hooks/agy-bridge.py` — `snippet = '' if name == 'delete_file' else edit_snippet(args)` -> `snippet = ''` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: '[ccl-hazard-card:concurrency]' not found in 'First source-edit skill checkpoint: this edit attempt did not execute. Before retrying, apply the canonical routing rule and load the owning implementation skill if missing from the current context.` |
| `M08` | `hooks/agy-bridge.py` — `defer_args = {'owner-dispatch-guard.sh': ('--defer-allow-hazards',)} if multi else None` -> `defer_args = None` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: None is not true : denied multi-target edit prematurely consumed hazard claim: {}` |
| `M09` | `hooks/agy-bridge.py` — `batch_haz, batch_tags, batch_epoch = scan_multi_target_hazards(ctx, tool, targets, snippet, deadline)` -> `batch_haz, batch_tags, batch_epoch = [], [], None` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: 0 != 1 : expected 1 read-only scan subprocess, got []` |
| `M10` | `scripts/install-opencode.sh` — `"$REPO_ROOT/hooks/skill-loading.py" "$REPO_ROOT/hooks/hazard_cards.py"` -> `"$REPO_ROOT/hooks/skill-loading.py"` | `rc=0` | `rc=2` — `cmp: <tmp>/.config/opencode/ccl-skills/runtime/hooks/hazard_cards.py: No such file or directory` |
| `M11` | `packages/opencode-plugin/ccl-skills.ts` — `            output.output = mergedOutput` -> `            void mergedOutput` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: M11: tool.execute.after must append hazard micro-card to output.output generatedMessage: false,` |
| `M12` | `packages/opencode-plugin/ccl-skills.ts` — `targets.length ? ["--defer-allow-hazards"] : undefined,` -> `undefined,` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: M12: tool.execute.before must defer allow hazard claims until output.output accepts card + actual - expected [ 'hazard-23ab299595b798611643ccdeefa4a80ab376d7c9da7db40a762a76c4d378f584', + 'hazard-45cfc231b6e248c47242727e2fcdb18e8b8a6fd22bed420842a5196c22ae5faa'` |
| `M13` | `hooks/hazard_cards.py` — `        for lpref, want_lex in zip(lex_prefixes, lex_pre): ;             post_lst = os.lstat(lpref) ;             if (stat.S_IFMT(post_lst.st_mode), post_lst.st_dev, post_lst.st_ino) != want_lex: ;                 os.close(cur_fd) ;                 return None` -> `        pass` | `rc=0` | `rc=1` — `FAIL: test_workspace_root_replacement_and_utf8_byte_budgets_hold (__main__.SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold); AssertionError: (3, '<tmp>/ws-moved-same-inode', '<tmp>/ws-live') is not None` |
| `M14` | `hooks/owner-dispatch-guard.sh` — `[ "${1:-}" = "--defer-allow-hazards" ] && _defer_flag="--defer-allow-hazards"` -> `[ "${1:-}" = "--defer-allow-hazards" -o "${CCL_DEFER_HAZARD_COMMIT:-}" = "1" ] && _defer_flag="--defer-allow-hazards"` | `rc=0` | `rc=1` — `FAIL: test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs (__main__.SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs); AssertionError: '[ccl-hazard-card:tx_money_auth]' not found in '' : poisoned ambient deferral env must not suppress native post-checkpoint hazard card` |
| `M15` | `hooks/skill-loading.py` — `    scan_deadline = time.monotonic() + max(0.0, float(scan_budget_sec))` -> `    scan_deadline = time.monotonic() + 999999.0` | `rc=0` | `rc=1` — `FAIL: test_phase1_scan_budget_caps_slow_shared_skill_paths_and_tmpdir_unset_writes_nothing (__main__.SkillLoadingTests.test_phase1_scan_budget_caps_slow_shared_skill_paths_and_tmpdir_unset_writes_nothing); AssertionError: M15: phase1 scan_budget_sec failed to cap slow shared_skill_paths within 2.5s` |
| `M16` | `hooks/hazard_cards.py` — `    if edit_text and disk_text: ;         trimmed_disk = _truncate_utf8(disk_text, (2 * MAX_SCAN_BYTES) - 1 - len(edit_text.encode('utf-8'))) ;         combined = f'{edit_text}\n{trimmed_disk}' if trimmed_disk else edit_text` -> `    if edit_text and disk_text: ;         combined = f'{edit_text}\n{disk_text}'` | `rc=0` | `rc=1` — `FAIL: test_workspace_root_replacement_and_utf8_byte_budgets_hold (__main__.SkillLoadingTests.test_workspace_root_replacement_and_utf8_byte_budgets_hold); AssertionError: 65537 not less than or equal to 65536` |
| `M17` | `hooks/skill-loading.py` — `            state = State(key, create=False)` -> `            state = State(key, create=True) ;             state.claim_hazard("tx_money_auth", [None, 0, 0])` | `rc=0` | `rc=1` — `FAIL: test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs (__main__.SkillLoadingTests.test_ambient_claim_mode_never_skips_checkpoint_and_batch_commit_handles_mts_cts_cjs); AssertionError: Lists differ: [PosixPath('<tmp> chars]2c')] != []` |
| `M18` | `hooks/agy-bridge.py` — `            if hazard_notes and push_notes(ctx['key'], hazard_notes) and batch_tags and batch_epoch is not None:` -> `            if hazard_notes and (push_notes(ctx['key'], hazard_notes) or True) and batch_tags and batch_epoch is not None:` | `rc=0` | `rc=1` — `FAIL: test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak (__main__.HotpathCacheTests.test_antigravity_edit_delivers_hazard_cards_on_deny_and_allow_without_shadow_leak); AssertionError: 1 != 0 : failed push_notes must not invoke --claim-hazards-tags: [['python3', '<tmp>/repo/hooks/skill-loading.py', '--scan-hazards-batch'], ['python3', '<tmp>/repo/hooks/` |
| `M19` | `hooks/skill-loading.py` — `    if not hasattr(signal, 'setitimer') or threading.current_thread() is not threading.main_thread():` -> `    if True:` | `rc=0` | `rc=1` — `FAIL: test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race (__main__.SkillLoadingTests.test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race); AssertionError: M19: ITIMER_REAL failed to preempt blocking detect_hazards and return assembled in-memory card` |
| `M20` | `packages/opencode-plugin/ccl-skills.ts` — `    const slice = truncateUtf8Bytes(val, budget) ;     if (!slice) continue ;     out[key] = slice ;     budget = Math.max(0, budget - Buffer.byteLength(slice, "utf8"))` -> `    const slice = val.slice(0, budget) ;     out[key] = slice ;     budget = Math.max(0, budget - slice.length)` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: boundedBatchEditInput must cap multibyte patchText at <= 32768 UTF-8 bytes, got 98048 generatedMessage: false,` |
| `M21` | `packages/opencode-plugin/ccl-skills.ts` — `          batchScan = scanMultiTargetHazardCards(hooksRoot, basePayload, targets, directory)` -> `          batchScan = scanMultiTargetHazardCards(hooksRoot, basePayload, targets, directory) ;           if (targets.length > 1 && batchScan) claimMultiTargetHazardCards(hooksRoot, basePayload, batchScan.items.map((x) => x.tag), batchScan.epoch, directory)` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: aborted OpenCode multi-target before-hook must stay read-only with zero new hazard-* claims + actual - expected [ 'hazard-5c1909390158df9d31de54b7215345c54b27bc3cbfa2d2ce1528a0eaec9340b2', + 'hazard-79cca82a4bf74e5acc3a0a613f317cc71c4e7b84a8e92aefb93493d6791c03c0',` |
| `M22` | `packages/opencode-plugin/ccl-skills.ts` — `          } catch { ;             retainedOutput = "" ;           }` -> `          } catch { ;             retainedOutput = candidateItems.map((x) => x.card).join("\n\n") ;           }` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: rejected output.output mutation must not persist hazard-* claims on disk + actual - expected [ + 'hazard-3c3d53b41738f82ea3ed679caa96c1039be63f3f067f380b3ce5824813b35b64', 'hazard-8018bb766dcbebafb48f2100da6af066e146de8fd92ea7098d5647c26b3fb9c7',` |
| `M23` | `hooks/skill-loading.py` — `    def claim_hazard(self, tag, epoch): ;         try: ;             os.mkdir('hazard-' + digest([tag, epoch]), 0o700, dir_fd=self.fd) ;             return True ;         except OSError: ;             return False` -> `    def claim_hazard(self, tag, epoch): ;         if self.has_hazard(tag, epoch): ;             return False ;         try: ;             os.mkdir('hazard-' + digest([tag, epoch]), 0o700, dir_fd=self.fd) ;         except FileExistsError: ;             pass ;         return True` | `rc=0` | `rc=1` — `FAIL: test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race (__main__.SkillLoadingTests.test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race); AssertionError: 2 != 1 : expected exactly 1 atomic os.mkdir claim winner under contention, got [{'cards': ['[ccl-hazard-card:concurrency] Concurrency & lifecycle: wrap goroutines/tasks in panic/exception firewalls; propagate cancellation and deadlines (no bare Background() on serving paths; drai` |
| `M24` | `hooks/skill-loading.py` — `def _encode_wire_epoch(epoch): ;     return [epoch[0], str(epoch[1]), str(epoch[2])]` -> `def _encode_wire_epoch(epoch): ;     return [epoch[0], str(int(float(epoch[1]))), str(int(float(epoch[2])))]` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: M24: 64-bit st_ino above Number.MAX_SAFE_INTEGER must persist disk claim across OpenCode JSON round-trip 6 !== 7` |
| `M25` | `packages/opencode-plugin/ccl-skills.ts` — `              .filter((item) => retainedOutput.includes(item.card))` -> `              .filter(() => Boolean(retainedOutput))` | `rc=0` | `rc=1` — `AssertionError [ERR_ASSERTION]: partial output must claim only the 1 retained card 6 !== 5` |

## 3. Candidate-Bound Full Repository & Linux Verification Matrix

- **Landing Base Authority**: `https://github.com/ccoalm/ccl-skills.git` `refs/heads/main` -> `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9` (`git rev-list --count HEAD..888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9 = 0`; pinned `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9:hooks/skill-loading.py` `sha256=12025e2b4c950321af1e2b9d8a17147c2a625c6a59eeed7fe5917ef10dbf3bc8` verified in packet Context B with `0` occurrences of `pending-delivery` or `pending-hazard-delivery`).
- **In-Process Latency Benchmark (`hooks/hazard_cards.py` on Python 3.11)**: `detect_hazards` + `pack_micro_cards` over a `16 KiB` `.go` workspace file + `new_string` snippet matching 3 hazard tags (`n=100` warm iterations): `p50=0.690 ms`, `p95=0.760 ms`, `max=0.781 ms` (within `< 2 ms` target).
- **Out-of-Tree `gate_receipt.py` Ledger**: Minted post-commit (`tree_clean: true`) in `/tmp/wp1-ledger-a0623c6e/` (`PYTHONPATH=/tmp/ccl-pytest-site`, `PYTEST_ADDOPTS=-p no:cacheprovider`), verified via `gate_receipt.py verify`, and attached verbatim in `delta-7-review.json`'s Context C for reviewed runtime commit `a0623c6e2ca695862a96577ee9ac876f23133231` (followed below by prior candidate `e94e8201b937` receipts):
  - `repo-gates` (`a0623c6e2ca6`, cmd `env PYTHONPATH=/tmp/ccl-pytest-site PYTEST_ADDOPTS=-p no:cacheprovider CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-repo-gates`): `sha256=b773119bc590055b5abdb3dbbaa0f23b3e1b98b344b19666258ed2874840677c` (`exit_code=0`, `tree_clean=true`)
  - `regressions-fast` (`a0623c6e2ca6`, cmd `make test-regressions-fast`): `sha256=1e4e1a77a2165f3987718f2810fc6646e8d87fd8216bf0869d76b04ec7dbe5de` (`exit_code=0`, `tree_clean=true`)
  - `regressions-heavy` (`a0623c6e2ca6`, cmd `env CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`): `sha256=7720f57f5ff636d7cab9160eccd16984dd4416e2bb4b5939e68ada7d61200b98` (`exit_code=0`, `tree_clean=true`)
  - `code-review` (`a0623c6e2ca6`, cmd `env CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-code-review`): `sha256=234be4237db6bdc8a8cd4cb325d18b18a3b4d55cee9a06c26f3583c0967b5c46` (`exit_code=0`, `tree_clean=true`)
  - `review-evidence` (`a0623c6e2ca6`, cmd `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --base origin/main`): `sha256=d77bc1737df1356168b838a738075690aa65dd214e12dd8f48ac0349e200ea26` (`exit_code=0`, `tree_clean=true`)
  - `npm-gates` (`a0623c6e2ca6`, cmd `env npm_config_prefer_offline=true npm_config_audit=false npm_config_fund=false bash -c make npm-publish-dry && npm --prefix packages/ccl-skills-npm run smoke:host`): `sha256=435b51b42ea889b63348624af33a24b2cd2426a272011b867e09733178f0ba69` (`exit_code=0`, `tree_clean=true`)
  - `repo-gates` (`e94e8201b937`, cmd `env PYTHONPATH=/tmp/ccl-pytest-site PYTEST_ADDOPTS=-p no:cacheprovider CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-repo-gates`): `sha256=42908606acefca4e859a60ba445f9b62d7f7dcdfc3e4b32b9936fc5ccd55d711` (`exit_code=0`, `tree_clean=true`)
  - `regressions-fast` (`e94e8201b937`, cmd `make test-regressions-fast`): `sha256=7f09f916f49efcc6b77ba9d9ccb401f90f8cdd272be8b6927848dee28f263ca5` (`exit_code=0`, `tree_clean=true`)
  - `regressions-heavy` (`e94e8201b937`, cmd `env CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`): `sha256=0951ace28c59e2e50b6b984a4d19922d9177e71eaa83813a042c0d7d4983e2d1` (`exit_code=0`, `tree_clean=true`)
  - `code-review` (`e94e8201b937`, cmd `env CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-code-review`): `sha256=c5014714f5c5f3c56584b45d11ff3ad66198f1ce4e086af9b336958094f537ce` (`exit_code=0`, `tree_clean=true`)
  - `review-evidence` (`e94e8201b937`, cmd `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --base origin/main`): `sha256=09ae2cb5033e73ff4e6ccb87e14899e2fd98a035378384b2a5ea32dcb8c697e9` (`exit_code=0`, `tree_clean=true`)
  - `npm-gates` (`e94e8201b937`, cmd `bash -c cd packages/ccl-skills-npm && npm run build && npm test && npm run test:pack && npm run smoke:host`): `sha256=ca45affd7d93bd84d7311474cb5a39aadc2b6951e9d716bfa98ca171ca556941` (`exit_code=0`, `tree_clean=true`)
- **Linux Full Repository Lanes (`Debian 6.1.180-1 x86_64`, `Python 3.12.13`, `Node.js v26.7.0`, `Ruby 3.1.2`)**:
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-repo-gates`: `rc=0` (`check-ccl-skills.sh` `ccl_skill_check_interim_ok`, `shared_git_surface_gate_ok`, `agent contract coverage ok`, `markdown_link_check_ok`, `spec_reference_check_ok`, `release_version_ok: 0.18.18`, `public_sanitization_ok`, `repo_hygiene_ok`, `doc_structure_check_ok: 0 ERROR`, `38/38` `repo_gates` parallel suites including `hooks/test_skill_loading.py` `45/45`, `hooks/test_agy_bridge.py` `69/69`, `scripts/test_install_status.py` `32/32`, `scripts/test_select_affected_tests.py` `25/25`, `hooks/test_hook_field_reads.py` `576/576`, `hooks/test_hook_remaining_field_reads.py` `532/532`, `pytest` & `eval` unittest suites).
  - `make test-regressions-fast`: `rc=0` (`46` fast-lane regression suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only`: `rc=0` (`9` heavy-lane impact-chain, catalog, and firing-path suites passed).
  - `CCL_SKILL_DEFAULT_BASE_REF=origin/main make test-code-review`: `rc=0` (`code_review_shard_1_ok: 10 suites`, `code_review_shard_2_ok: 9 suites`, and all `3` `test_review_gate_abort_leak.sh` legs passed).
  - `make npm-publish-dry` + `npm run smoke:host` (`packages/ccl-skills-npm`): `rc=0` (`npm test` `457` passed / `0` failed / `3` Darwin-only skipped on Linux, `npm run test:pack` `11/11` passed, `npm pack --dry-run` `ccoalm-ccl-skills-0.18.18.tgz` `638` files, `npm run smoke:host` `{"status":"four-host-smoke-passed","codexHooks":"native-plugin-registered","openCodeHooks":"plugin-registered","openCodeSharedFiles":"retained","antigravityPlugin":"native-plugin-registered"}`).
  - `python3 skills/skill-extraction-workflow/scripts/check_review_evidence_present.py --base origin/main`: `rc=0`.
  - **Standing Gate Note**: Private R0 alias audit (`ALIAS_AUDIT_CMD`) is not configured in this public-fallback environment (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim checkpoint status until private R0 runs).

## Review pass
- Reviewed commit: `eafc8df1e10965f1d3361edb41ab1c70afab750e` ([reviews/p1-review.json](reviews/p1-review.json) + [reviews/p2-review.json](reviews/p2-review.json), `selected_client: codex` after primary `claude` weekly quota fallback)
- Findings: `17` total (`0` P0 / `5` P1 / `12` P2) across `p1-review` (`3` P1 / `7` P2) and `p2-review` (`2` P1 / `5` P2)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 not run; interim checkpoint status)
- Dispositions:
  - `p1-review #1` (P1, `validation.md:10`): `source-refuted` — `p1` (`98,485B`, `18` files) and `p2` (`133,424B`, `21` files) partitioned the same candidate commit `eafc8df1e109` under `review_gate.py`'s `200,000B` single-packet limit; `skills/go-microservice-dev/SKILL.md`, `skills/python-service-dev/SKILL.md`, and `obligation-preservation.md` were present at `eafc8df1e109` and reviewed in `p2-review.json`.
  - `p1-review #2` (P1, `hooks/skill-loading.py:351`): `fixed` in `b833bf536b0d` — `hazard_cards_disabled()` is checked before `get_hazards()` and all optional helper import/scan/claim paths are isolated inside `try...except Exception` so core checkpoint `deny` decisions never degrade.
  - `p1-review #3` (P1, `hooks/hazard_cards.py:233`): `fixed` in `b833bf536b0d` — `open_workspace_root()` pins the workspace root directory descriptor with `O_NOFOLLOW | O_DIRECTORY` and pre/post ancestor `lstat` `(st_dev, st_ino)` checks before walking relative segments.
  - `p2-review #1` (P1, `source-register.md:939`): `source-refuted` — symmetric partition-scope mirror of `p1-review #1`; the 18 hook/adapter/test files were present on `eafc8df1e109` and reviewed in `p1-review.json`.
  - `p2-review #2` (P1, `skills/go-microservice-dev/references/protobuf-contract-patterns.md:77`): `fixed` in `b833bf536b0d` — updated all 9 relocated cross-skill relative links (`5` in Go `protobuf-contract-patterns.md`, `4` in Python `schema-and-validation-patterns.md`) from `../platform-service-connectivity/...` to `../../platform-service-connectivity/...` and verified target resolution on disk.
  - All `12` P2 items (`p1-review #4–#10`, `p2-review #3–#7`): `fixed` in `b833bf536b0d`.

## Challenge pass
- Reviewed commit: `eafc8df1e10965f1d3361edb41ab1c70afab750e` ([reviews/p1-challenge.json](reviews/p1-challenge.json) + [reviews/p2-challenge.json](reviews/p2-challenge.json), `selected_client: codex`, verified controller metadata attached in packet Context B)
- Findings: `13` total (`0` P0 / `8` P1 / `5` P2) across `p1-challenge` (`5` P1 / `2` P2) and `p2-challenge` (`3` P1 / `3` P2)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — private R0 not run; interim checkpoint status)
- Gate-fireability applicability: `yes` — change adds deterministic edit-time hazard micro-card injection and slims two shared skill entrypoints; Item 9 exercised: [reviews/p1-challenge.json](reviews/p1-challenge.json) and [reviews/p2-challenge.json](reviews/p2-challenge.json) (`mode: "challenge"`, `challenge_index: 1`; per `dual-track-review-gate.md` Step 5, `"the round's challenge already ran, and the delta pass ends with its dispositions"`, while landing remains gated on private `ALIAS_AUDIT_CMD` and any maintainer-requested post-replacement re-challenge)
- Dispositions:
  - `p1-challenge #1` (P1, `hooks/skill-loading.py:400`): `fixed` in `b833bf536b0d` — unified `claim_and_pack_cards()` across `deny` and `allow` so a parallel race emits a contested hazard tag at most once (`test_parallel_first_edit_and_allow_emit_contested_hazard_tag_once`).
  - `p1-challenge #2` (P1, `hooks/agy-bridge.py:1435`): `fixed` in `b833bf536b0d` — multi-target edits in `agy-bridge.py` and `ccl-skills.ts` defer post-checkpoint hazard claims until every target passes `deny`/`ask`.
  - `p1-challenge #3` (P1, `hooks/hazard_cards.py:233`): `fixed` in `b833bf536b0d` — same root-cause fix as `p1-review #3`.
  - `p1-challenge #4` (P1, `hooks/skill-loading.py:351`): `fixed` in `b833bf536b0d` — same root-cause fix as `p1-review #2`.
  - `p1-challenge #5` (P1, `validation.md:10`): `source-refuted` — same partition-scope false positive as `p1-review #1`.
  - `p2-challenge #1` (P1, `source-register.md:939`): `source-refuted` — same partition-scope false positive as `p2-review #1`.
  - `p2-challenge #2` (P1, `skills/go-microservice-dev/references/protobuf-contract-patterns.md:77`): `fixed` in `b833bf536b0d` — same cross-skill relative path fix as `p2-review #2`.
  - `p2-challenge #3` (P1, `skills/go-microservice-dev/references/release-ops-patterns.md:119`): `fixed` in `b833bf536b0d` — added explicit `SKILL.md` load trigger to `references/release-ops-patterns.md`.
  - All `5` P2 items (`p1-challenge #6–#7`, `p2-challenge #4–#6`): `fixed` in `b833bf536b0d`.

## Delta pass 1 (post-review delta `eafc8df1e109..b833bf536b0d`)
- Reviewed commit: `b833bf536b0d21f98785b0f86ebc1df0a062171f`; packet: `git diff eafc8df1e10965f1d3361edb41ab1c70afab750e..b833bf536b0d21f98785b0f86ebc1df0a062171f` ([reviews/delta-p1-review.json](reviews/delta-p1-review.json) `119,829B` and [reviews/delta-p2-review.json](reviews/delta-p2-review.json) `139,456B`, union `16/16` changed files)
- Selected reviewer: `delta-p1` `codex` (`status=findings`), `delta-p2` `codex` (`status=findings`)
- Findings: `delta-p1` 10 total (0 P0 / 3 P1 / 7 P2 / 0 P3); `delta-p2` 7 total (0 P0 / 4 P1 / 3 P2 / 0 P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions:
  - `delta-p1 #1` (P1, `hooks/skill-loading.py:350`): `fixed` in `2ffc7b5c95c2` & `dfdfce62132b` — removed ambient env claim-mode bypass; CLI-only `--defer-allow-hazards` + env scrubbing (`M14` killed).
  - `delta-p1 #2` (P1, `hooks/hazard_cards.py:234`): `fixed` in `2ffc7b5c95c2` — lexical + canonical `lstat` verification in `open_workspace_root()` (`M13` killed).
  - `delta-p1 #3` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:10`): `source-refuted` — partition-scope boundary per `dual-track-review-gate.md` `## Reviewer verification scope`.
  - `delta-p1 #4`–`#10` (P2): `fixed` in `2ffc7b5c95c2`.
  - `delta-p2 #1` (P1, `skills/skill-extraction-workflow/references/source-register.md:940`): `source-refuted` — symmetric partition-scope mirror of `delta-p1 #3`.
  - `delta-p2 #2` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:6`): `source-refuted` — deterministic repository-gate property per `dual-track-review-gate.md` `## Reviewer verification scope`.
  - `delta-p2 #3` (P1, `skills/python-service-dev/SKILL.md:98`): `fixed` in `2ffc7b5c95c2` (`90/90` `carrier_count=1`).
  - `delta-p2 #4` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:24`): `fixed` in `2ffc7b5c95c2`.
  - `delta-p2 #5`–`#7` (P2): `fixed` in `2ffc7b5c95c2`.

## Delta pass 2 (post-review delta `5052c4a8ab65..2ffc7b5c95c2`)
- Reviewed commit: `2ffc7b5c95c2eea5be4fb2c6f6b5b23aaa2716a6`; packet: [reviews/delta-2-review.json](reviews/delta-2-review.json) (`packet_sha256=28efe9d522eec1c6fc19d23bf9aa5e8491d7dc47475cb728a0afa6846f891bf6`, `candidate_sha256=01f48e6523af88cb948dd5760486dbd5b68f1b77a641094a998aac45bc94efe4`, unpartitioned `14/14` changed files)
- Selected reviewer: `codex` (`status=findings`); Findings: `6` total (`0` P0 / `6` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions:
  - `delta-2 #1` (P1, `hooks/skill-loading.py:308`): `fixed` in `dfdfce62132b` & `c934178e8947` — split Phase 1 read-only scan from Phase 2 post-delivery claim (`M15` killed).
  - `delta-2 #2` (P1, `hooks/skill-loading.py:266`): `fixed` in `dfdfce62132b` — compact `{base, targets}` batch envelope supporting >64 targets (`70`-target test).
  - `delta-2 #3` (P1, `hooks/owner-dispatch-guard.sh:12`): `fixed` in `dfdfce62132b` — CLI-only `--defer-allow-hazards` + unconditional env scrubbing (`M14` killed).
  - `delta-2 #4` (P1, `hooks/hazard_cards.py:430`): `source-refuted` (packet-context gap) — canonical `lstat`, `O_NOFOLLOW | O_DIRECTORY` segment walk, and `_read_from_pinned_root` at `hooks/hazard_cards.py:226-401` were unchanged outside the delta hunk (`0` findings on `hazard_cards.py` in `delta-3-review.json`..`delta-6-review.json`).
  - `delta-2 #5` (P1, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md:5`): `source-refuted` per `dual-track-review-gate.md` `## Reviewer verification scope`.
  - `delta-2 #6` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:26`): `fixed` in `dfdfce62132b` & `c934178e8947`.

## Delta pass 3 (post-review delta `2ffc7b5c95c2..dfdfce62132b`)
- Reviewed commit: `dfdfce62132b1b73c364aba491cfdf2799b1879e`; packet: [reviews/delta-3-review.json](reviews/delta-3-review.json) (`packet_sha256=0dbf796a22065c3da25d918289ebdd730da15e11683e7d36d4bc2e04b4bf1ae3`, `candidate_sha256=981c7d56dfc84406143dd3bcba02db006963b51cca38161aa480be48526e594c`, unpartitioned `11/11` changed files)
- Selected reviewer: `codex` (`status=findings`); Findings: `8` total (`0` P0 / `8` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions:
  - `delta-3 #1` (P1, `hooks/skill-loading.py:469`): `fixed` in `c934178e8947` — replaced pre-delivery claims and receipts with read-only `--scan-hazards-batch` + post-delivery `--claim-hazards-tags` (`M17`, `M18`, `M21` killed).
  - `delta-3 #2` (P1, `hooks/skill-loading.py:478`): `fixed` in `c934178e8947` — removed shared receipt files so concurrent multi-target calls contend solely on post-delivery `os.mkdir` (`M23` killed).
  - `delta-3 #3` (P1, `hooks/skill-loading.py:653`): `fixed` in `c934178e8947` — removed ordinary-edit receipt recovery and cross-process unlinking from `handle()`.
  - `delta-3 #4` (P1, `hooks/skill-loading.py:436`): `fixed` in `c934178e8947` — wrapped whole Phase 1 scan in `_interruptible_scan_deadline` (`ITIMER_REAL`, `M15` & `M19` killed).
  - `delta-3 #5` (P1, `packages/opencode-plugin/ccl-skills.ts:196`): `fixed` in `b60ef2f060ab` — `truncateUtf8Bytes()` caps `boundedBatchEditInput` at `<= 32,768` UTF-8 bytes (`M20` killed).
  - `delta-3 #6` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:32`): `fixed` in `c934178e8947` & `e94e8201b937` — recorded literal `old -> new` patches and pairwise-distinct failing assertions.
  - `delta-3 #7` (P1, `specs/wp1-hazard-cards-and-slim/plan.md:23`): `fixed` in `c934178e8947` — synchronized `plan.md` with `--scan-hazards-batch` / `--claim-hazards-tags`.
  - `delta-3 #8` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:114`): `fixed` in `b60ef2f060ab` — closed `delta-2` dispositions and persisted `reviews/delta-3-review.json`.

## Delta pass 4 (post-review delta `dfdfce62132b..b60ef2f060ab`)
- Reviewed commit: `b60ef2f060aba3a01a562419c5593dc85b3b8768`; packet: [reviews/delta-4-review.json](reviews/delta-4-review.json) (`result_sha256=51cd2992550b9f3d8ecd2e9c6ac75064307f46f45a82648a7cf1031d72a45289`, `packet_sha256=296a108dce6ee4e9eeac85e43675bd1c1e6cda35da2148f45b9871b56cf0530b`, `candidate_sha256=22c821348e2469115f8288bcc00b57b303d5bdd2a2bc09607dc800982c52c13d`, unpartitioned `11/11` changed files)
- Selected reviewer: `codex` (`status=findings`); Findings: `10` total (`0` P0 / `10` P1 / `0` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions (same-class recurrence resolved by explicit `replace` decision in `c934178e8947`, deleting `pending-delivery-*.json` journals, `flock`, and cross-process unlinking):
  - `delta-4 #1` (P1, `hooks/skill-loading.py:875`): `fixed` in `c934178e8947` — deleted `hazard_lock` (`flock`) so `handle()` claims non-blockingly via `os.mkdir`.
  - `delta-4 #2` (P1, `hooks/skill-loading.py:831`): `fixed` in `c934178e8947` — deleted cross-call journal replay (`peek_pending_deliveries`).
  - `delta-4 #3` (P1, `hooks/skill-loading.py:333`): `fixed` in `c934178e8947` — deleted journal reconciliation (`_reconcile_pending_deliveries_unlocked`).
  - `delta-4 #4` (P1, `hooks/skill-loading.py:319`): `fixed` in `c934178e8947` — deleted journal open/unlink error handling.
  - `delta-4 #5` (P1, `hooks/skill-loading.py:384`): `fixed` in `c934178e8947` — deleted journal rename/fsync protocol; claims use atomic `os.mkdir` post-delivery.
  - `delta-4 #6` (P1, `hooks/skill-loading.py:607`): `fixed` in `c934178e8947` — armed `_interruptible_scan_deadline` across whole Phase 1 target preparation and detection (`M15` & `M19` killed).
  - `delta-4 #7` (P1, `packages/opencode-plugin/ccl-skills.ts:235`): `fixed` in `c934178e8947` — deleted `ackHazardDeliveries` / `unlinkSync` completely from `ccl-skills.ts` and `agy-bridge.py`.
  - `delta-4 #8` (P1, `hooks/skill-loading.py:371`): `fixed` in `c934178e8947` — restored `origin/main`-compatible `State` layout (`context.json`, `precompact.json`, `attempt-*`, `hazard-*` only; zero new persisted file schemas).
  - `delta-4 #9` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:16`): `fixed` in `c934178e8947` — recorded literal `old -> new` patches from `mutation_results.json`.
  - `delta-4 #10` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:45`): `fixed` in `c934178e8947` — minted and verified 6 out-of-tree `gate_receipt.py` receipts attached verbatim in Context C.

## Delta pass 5 (post-review delta `b60ef2f060ab..c934178e8947`)
- Reviewed commit: `c934178e89470a06a42b4616a6b90cf320932fff`; packet: [reviews/delta-5-review.json](reviews/delta-5-review.json) (`result_sha256=2338331f27956fc94743c217f17758757efa433e7eab4b2c383e316b5fae66b2`, `packet_sha256=78da997c3d361c1e7395538c0ed950232828dea4720777f229742b23f9cfa2ac`, `candidate_sha256=194c482c9d0abc21c3ee40f9104d10b417094083a09597921fba2a8d3f8f0e10`, unpartitioned `11/11` changed files, `CONTRACT_COVERAGE=complete`)
- Selected reviewer: `codex` (`status=findings`); Findings: `10` total (`0` P0 / `3` P1 / `7` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions:
  - `delta-5 #1` (P1, `packages/opencode-plugin/ccl-skills.ts:992`): `fixed` in `e94e8201b937` — deferred single- and multi-target `allow` claims in OpenCode `tool.execute.before`, committing `hazard-*` only after `output.output` accepts cards (`M12` & `M22` killed).
  - `delta-5 #2` (P1, `hooks/skill-loading.py:443`): `fixed` in `e94e8201b937` — kept one read-only `State(..., create=False)` handle inside `_interruptible_scan_deadline` and packed `(tag, card)` pairs atomically in memory without reopening `State` (`M19` killed).
  - `delta-5 #3` (P1, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:31`): `fixed` in `e94e8201b937` — aligned `M02`, `M11`, `M12`, `M14`, `M19`–`M23` to literal `old -> new` snippets and pairwise-distinct failing assertions.
  - `delta-5 #4` (P2, `hooks/skill-loading.py:484`): `fixed` in `e94e8201b937` — bound `--scan-hazards-batch` and `--claim-hazards-tags` to matching 3-element `epoch` tuples.
  - `delta-5 #5` (P2, `hooks/skill-loading.py:168`): `fixed` in `e94e8201b937` — unified reader and writer temp-root discovery via zero-write `_resolve_temp_root()` without `tempfile.gettempdir()` probe files.
  - `delta-5 #6` (P2, `hooks/test_skill_loading.py:1217`): `fixed` in `e94e8201b937` — synchronized two Phase 2 subprocesses at an `os.mkdir` barrier to kill check-then-create `M23`.
  - `delta-5 #7` (P2, `hooks/skill-loading.py:443`): `fixed` in `e94e8201b937` — armed `ITIMER_REAL` before helper/normalizer loading and caught per-tag `OSError` (`ENOSPC`) in `claim_hazard`.
  - `delta-5 #8` (P2, `specs/wp1-hazard-cards-and-slim/plan.md:51`): `fixed` in `e94e8201b937` — updated `plan.md` with two-subprocess `5,000ms` caps (`2.5s` `ITIMER_REAL` scan budget).
  - `delta-5 #9` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:135`): `fixed` in `e94e8201b937` — cited Round 1 `p1-challenge.json`/`p2-challenge.json` and `dual-track-review-gate.md` Step 5 while keeping readiness `interim` on public-fallback R0.
  - `delta-5 #10` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:152`): `fixed` in `e94e8201b937` — documented `origin/main` (`888c43ea`) zero-journal baseline and WIP journal-and-claim upgrade compatibility.

## Delta pass 6 (post-review delta `c934178e8947..e94e8201b937`)
- Reviewed commit: `e94e8201b93706d167be14a2448b458a2c07f2af`; packet: [reviews/delta-6-review.json](reviews/delta-6-review.json) (`result_sha256=19a521d86c198e58359583520f2f4b8fbeafa992f08974123ed4fad929de7ba9`, `packet_sha256=6939f097f54442fc4aae2c2e37dd6ef8712a841c990b54b616dfc9ee393361aa`, `candidate_sha256=b4d42359ed447a3ac1543bafef3f0f5fe23009ac748dd3161af0a1dea5edafd6`, unpartitioned `10/10` changed files, `CONTRACT_COVERAGE=complete`)
- Selected reviewer: `codex` (`status=findings`); Findings: `10` total (`0` P0 / `1` P1 / `9` P2 / `0` P3)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback only)
- Dispositions:
  - `delta-6 #1` (P1, `packages/opencode-plugin/ccl-skills.ts:271`): `fixed` in `a0623c6e2ca6` — serialized `[head, str(st_dev), str(st_ino)]` as decimal strings on wire across `--scan-hazards-batch` and `--claim-hazards-tags` so 64-bit values above `2^53 - 1` survive JavaScript `JSON.parse` without IEEE-754 rounding (`M24` killed).
  - `delta-6 #2` (P2, `packages/opencode-plugin/ccl-skills.ts:1071`): `fixed` in `a0623c6e2ca6` — single readback of `output.output` claims surviving card blocks individually (`M25` killed).
  - `delta-6 #3` (P2, `hooks/skill-loading.py:497`): `fixed` in `a0623c6e2ca6` — `claim_allow_hazards_tags` opens `State(key, create=False)` so vanished actor directories are never recreated.
  - `delta-6 #4` (P2, `hooks/skill-loading.py:176`): `fixed` in `a0623c6e2ca6` — `_resolve_temp_root()` checks writable `os.getcwd()` before read-only fallback.
  - `delta-6 #5` (P2, `hooks/test_skill_loading.py:1254`): `fixed` in `a0623c6e2ca6` — unswallowable `os._exit(97)` + sentinel file outside `except` + seeded actor returning card on `cwd` fallback.
  - `delta-6 #6` (P2, `hooks/test_skill_loading.py:1303`): `fixed` in `a0623c6e2ca6` — explicit `os._exit(98)` on missed barrier rendezvous + bounded `ThreadPoolExecutor` `communicate(timeout=10)` + process reap.
  - `delta-6 #7` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:44`): `fixed` in `a0623c6e2ca6` — recorded `888c43ea:hooks/skill-loading.py` SHA-256 and asserted both legacy journal and existing `hazard-*` claim before scanning.
  - `delta-6 #8` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:126`): `fixed` in `a0623c6e2ca6` — attached `delta-4`, `delta-5`, `delta-6` and Round 1 `p1-challenge.json`/`p2-challenge.json` digests and controller metadata.
  - `delta-6 #9` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:123`): `fixed` in `a0623c6e2ca6` — restored all 8 individual `delta-3 #1..#8` P1 disposition lines and `hooks/hazard_cards.py:226-401` locator for `delta-2 #4`.
  - `delta-6 #10` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:9`): `fixed` in `a0623c6e2ca6` — minted `npm-gates` receipt via `make npm-publish-dry && npm --prefix packages/ccl-skills-npm run smoke:host` (`sha256=435b51b42ea889b63348624af33a24b2cd2426a272011b867e09733178f0ba69`).

## Delta pass 7 (post-review delta `e94e8201b937..a0623c6e2ca6`)
- Reviewed commit: `a0623c6e2ca695862a96577ee9ac876f23133231`; packet: [reviews/delta-7-review.json](reviews/delta-7-review.json) (`result_sha256=7299fc8ead8e9fe69a9e99e8c3ff7f50097afc305aeabb926c549386add54385`, `packet_sha256=0102c7995e6ae601d4d441760713ef4c49794e62f8c6afc05249c78fd1578845`, `candidate_sha256=6b78376416895c9575778f71c8d06c159b6e4787bf4153200d3791da7d32cc2a`, unpartitioned `9/9` changed files, `CONTRACT_COVERAGE=complete`)
- Selected reviewer: `codex` (`status=findings`); Findings: `9` total (`0` P0 / `0` P1 / `9` P2 / `0` P3 — **zero P0 and zero P1**; P1 trajectory `10 -> 3 -> 1 -> 0` converged)
- R0 evidence: `generic_r0_leak_scan_ok` + `alias_audit_unavailable` (`r0_status=public-fallback` / `ccl_skill_check_interim_ok` — interim public-fallback until private `ALIAS_AUDIT_CMD` runs)
- Dispositions (per `dual-track-review-gate.md` Steps 2, 4 & 5: zero undispositioned P0/P1; P2 findings receive explicit dispositions without reopening reviewed runtime files):
  - `delta-7 #1` (P2, `packages/opencode-plugin/ccl-skills.ts:1093`): `deferred` — requires a custom host setter that discards the appended suffix while existing tool stdout simultaneously contains a verbatim `[ccl-hazard-card:<tag>]` block; tracked as non-blocking occurrence-delta polish so reviewed runtime `a0623c6e2ca6` stays intact.
  - `delta-7 #2` (P2, `hooks/AGENTS.md:27`): `deferred` — expected property of the user-selected journal-free `Replace` design (concurrent pre-claim scans may both surface advisory context before one wins durable `os.mkdir` reservation); recorded here and tracked for next `hooks/AGENTS.md` edit.
  - `delta-7 #3` (P2, `hooks/test_skill_loading.py:1250`): `deferred` — `hooks/skill-loading.py` and `hooks/hazard_cards.py` both set `sys.dont_write_bytecode = True` and run under `python3 -B`; separate runtime-copy cloning for the cold-scan subcase is non-blocking test-hygiene polish.
  - `delta-7 #4` (P2, `hooks/skill-loading.py:469`): `source-refuted` (packet-context boundary per `dual-track-review-gate.md` `## Reviewer verification scope`) — `hooks/agy-bridge.py` forwards `batch_epoch` opaquely to `--claim-hazards-tags`, and all `69/69` `test_agy_bridge.py`, `45/45` `test_skill_loading.py`, and `457` `npm test` cases passed in `repo-gates` (`sha256=b773119bc590055b5abdb3dbbaa0f23b3e1b98b344b19666258ed2874840677c`) and `npm-gates` (`sha256=435b51b42ea889b63348624af33a24b2cd2426a272011b867e09733178f0ba69`).
  - `delta-7 #5` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:21`): `fixed` — Section 2 above explicitly states that ` ; ` in single-line Markdown table cells denotes literal `\n` source line breaks and that `M02`/`M03` are counted by distinct `(test, subTest, message)` tuples.
  - `delta-7 #6` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:46`): `source-refuted` (packet-verifiability boundary) — `test_whole_phase1_itimer_deadline_and_concurrent_tag_claim_race` runs `git show 888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9:hooks/skill-loading.py` inside `repo-gates` (`sha256=b773119bc590055b5abdb3dbbaa0f23b3e1b98b344b19666258ed2874840677c`, `exit_code=0`).
  - `delta-7 #7` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:77`): `source-refuted` (packet-verifiability boundary) — `p1-challenge.json`, `p2-challenge.json`, and `delta-4-review.json`..`delta-7-review.json` are checked-in verbatim controller JSON artifacts verified by `check_review_evidence_present.py --base origin/main` (`sha256=d77bc1737df1356168b838a738075690aa65dd214e12dd8f48ac0349e200ea26`).
  - `delta-7 #8` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:116`): `source-refuted` (packet-verifiability boundary) — `hooks/hazard_cards.py:226-401` was reviewed in full in Delta Pass 3 Context A (`0` findings across `delta-3`..`delta-7`) and pinned by `M02`, `M03`, and `M13` in `repo-gates`.
  - `delta-7 #9` (P2, `specs/wp1-hazard-cards-and-slim/evidence/validation.md:60`): `source-refuted` (deterministic repository-gate boundary) — `Makefile:287-288` defines `npm-publish-dry` to run `npm ci && npm test && npm run test:pack && npm pack --dry-run` transitively inside `npm-gates` (`sha256=435b51b42ea889b63348624af33a24b2cd2426a272011b867e09733178f0ba69`).

## Post-review delta & Falsifiable Closure Declaration
- **Post-review delta (`git diff --stat a0623c6e2ca695862a96577ee9ac876f23133231..HEAD`)**:
  - `specs/wp1-hazard-cards-and-slim/evidence/reviews/delta-7-review.json` — verbatim controller JSON output (`sha256=7299fc8ead8e9fe69a9e99e8c3ff7f50097afc305aeabb926c549386add54385`) covering `a0623c6e2ca695862a96577ee9ac876f23133231`.
  - `specs/wp1-hazard-cards-and-slim/evidence/validation.md` — recorded `a0623c6e2ca6` 6 `gate_receipt.py` SHA-256s, closed `delta-6 #1..#10`, and dispositioned `delta-7 #1..#9` (non-executable `evidence/` record files only; owes zero further delta passes per `dual-track-review-gate.md` Step 4).
- **Falsifiable Closure Summary**:
  - Covered runtime/skill commit: `a0623c6e2ca695862a96577ee9ac876f23133231` (base `origin/main` = `888c43ea9c6cf37cf3bcd4c761a6a7f298e18bd9`).
  - Walked axes: (1) input/UTF-8 bounds (`<= 32 KiB` edit, `<= 64 KiB` scanner, `<= 1,200B` cards), (2) workspace root lexical+canonical `lstat` + `O_NOFOLLOW` containment, (3) `ITIMER_REAL` read-only Phase 1 scan + decimal-string 64-bit wire-epoch Phase 2 `State(..., create=False)` `os.mkdir` claim across Claude Code, Codex, OpenCode, and Antigravity, (4) `go-microservice-dev` (`14,993B`, `113/113` `c=1`) & `python-service-dev` (`14,642B`, `90/90` `c=1`) single-carrier slimming, (5) `25/25` isolated differential mutations (`M01`–`M25`), and (6) all 6 Linux `gate_receipt.py` lanes + dual-track review (`p1/p2-review.json`), challenge (`p1/p2-challenge.json`), and Delta Passes 1–7 (`0` P0 / `0` P1 in `delta-7-review.json`).
  - Standing open items keeping landing readiness `interim` until human/CI closeout: (a) private R0 alias audit (`ALIAS_AUDIT_CMD` unavailable here; `r0_status=public-fallback` / `ccl_skill_check_interim_ok`), (b) deferred P2 polish items `delta-7 #1`–`#3`, and (c) optional maintainer post-replacement re-challenge if desired before merge.

## Behavioral evidence
- Status: `RED-baseline`
- Artifact + outcome: `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py`, `packages/ccl-skills-npm/test/opencode-hooks.test.mjs`, `scripts/test_install_status.py`, `specs/wp1-hazard-cards-and-slim/evidence/obligation-preservation.md`, and `M01`–`M25` differential mutation table above · Constructed scenarios run against unmodified baseline (`888c43ea`) and candidate · Without change: `T1` failed (`3` failures), `T2` failed (`1` failure), `T3` failed (`2` failures), and `T4` exceeded `24,000B` (`30,535B` Go / `26,894B` Python); with change: `T1` `45/45` OK, `T2` `69/69` OK, `T3` `make npm-publish-dry` `457` pass + `11/11` `test:pack` + `four-host-smoke-passed`, `T4` `14,993B` Go (`113/113` `c=1`) & `14,642B` Python (`90/90` `c=1`), and `25/25` applied mutants (`M01`–`M25`) killed.
