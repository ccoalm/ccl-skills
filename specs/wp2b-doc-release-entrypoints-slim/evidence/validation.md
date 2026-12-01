# WP-2b Validation Evidence (`wp2b-doc-release-entrypoints-slim`)

## 1. Status

- **Base**: `origin/main` at `1aa7241f4441b17437361f8242e6205f31ca94ea` (confirmed against remote via `git ls-remote origin refs/heads/main`, `git rev-list --count HEAD..1aa7241f4441b17437361f8242e6205f31ca94ea == 0`).
- **Landing status**: sections 2–6 record the handed-off candidate (`20bdc074`); section 8 records the closeout delta, the external review, challenge and delta passes with their dispositions, and the final gate runs. Private R0 ran on the host (`ccl_skill_check_clean_ok`, `r0_status=private-ok`). GitHub Actions CI on the pull request remains the authoritative rerun.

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
| `T3` | `python3 specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py` (`compile.sh` + `build.sh`) | `FAIL[deploy_cli_compile_recipe_safe]: compile.sh failed on leading-dash/dotfile output (rc=1)` and `FAIL[deploy_cli_build_recipe_safe]: build.sh lacks pipefail` (plus `echo "-e"` sending empty stdin) | `deploy_cli_compile_recipe_safe` + `deploy_cli_build_recipe_safe` pass (`COPYFILE_DISABLE=1 tar -czf ... -C output .`, empty-dir fail-closed, symlinked `./output` packs its target as the base recipe did, `printf '%s\n'` `-e` intact). The symlink case was flipped to positive in the closeout delta (section 8): RED on `20bdc074` (`compile.sh rejected a symlinked ./output directory`), GREEN after. |
| `T4` | `python3 specs/wp2b-doc-release-entrypoints-slim/evidence/verify_wp2b_firing_order.py --repo <export> --self-test` | `14/16` checks failed against `origin/main` (`12` decision-stage load triggers + `2` recipe checks) | `wp2b_firing_order_self_test_ok: 48/48 mutants failed only their owning check` + `wp2b_firing_order_ok: 16/16 checks passed` on `20bdc074`; `49/49` after the closeout delta (section 8) |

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

## 7. Dual-track review & challenge status at handoff (superseded by section 8)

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

## 8. Closeout delta and external passes

Charter: `specs/wp2b-doc-release-entrypoints-slim/plan.md` (`Closeout Delta Charter`). Receipts: `specs/wp2b-doc-release-entrypoints-slim/evidence/reviews/`.

### 8.1 Passes

All passes ran `extraction_review_gate.sh` from the host with `--stage build --review-harness`, `--base origin/main` (`1aa7241f`) and the plan-section `--paths` partitions. Reviewer: Claude, `native_skill_binding=established`, implementer family `gemini` as the handoff requested.

| Pass | Commit covered | Partition | Packet SHA-256 (prefix) | Findings |
| --- | --- | --- | --- | --- |
| review | `80d29b3` | `p1a-tighten-skill` | `bf088c27b669` | 2 × P2 |
| review | `80d29b3` | `p1b-tighten-ledger` | `b72618f3e3f5` | 1 × P1, 2 × P2 |
| review | `80d29b3` | `p2-release` | `f71316c25beb` | 2 × P2 |
| challenge | `39bdde5` | `p1a-tighten-skill` | `2d2fe1dd6d7f` | 2 × P1, 2 × P2 |
| challenge | `39bdde5` | `p1b-tighten-ledger` | `b8c5dd73df29` | 3 × P1, 2 × P2 |
| challenge | `39bdde5` | `p2-release` | `5c5c86ddf123` | 2 × P2 |

The delta pass over every commit after the handoff is recorded in 8.4.

### 8.2 Dispositions

| Finding | Disposition | Evidence |
| --- | --- | --- |
| Review P1: evidence-level trigger fired only on structural edits, not on claim rewording | Fixed (trigger widened, then superseded by the unconditional load) | Verifier RED on `80d29b3`, GREEN after |
| Challenge P1 ×3 (`p1b`): three-state detail, closeout checklist and execution-card guards unloaded on paths their triggers did not name | Same class as the review P1 (five instances across two passes). Design decision by the requester: replace per-scenario triggers with unconditional loads of `writing-judgments.md` and `closeout-reread.md`; the applicability and boilerplate-strip guards return verbatim to `SKILL.md`; the closeout trigger names publish/sync/commit/push | New verifier checks RED on `39bdde5`, GREEN after; obligation map closeout-delta table |
| Challenge P1 (`p1a`): AI-tone token lists not loaded on a routine dirty scan | Fixed by the same unconditional load | As above |
| Challenge P1 (`p1a`): verifier proves string co-occurrence, not trigger coverage | Accepted as a limit and stated: the register row and this file no longer claim more than co-occurrence; the unconditional load removes the dependence on per-scenario coverage | Register row for the unconditional load |
| Review P2: `rm -rf output/` empties a symlinked target on rerun | Fixed: `rm -rf output` | Verifier RED on `80d29b3` (`rerun emptied the directory`), GREEN after; applied mutant restoring the slash is killed |
| Review P2 ×2: register mutant count `46/46` contradicts the evidence | Superseded by an appended register row (the run at `20bdc074` generated `48`); counts below are current | Register rows |
| Review P2: plan overstated the `echo` hazard | Fixed in the plan's root-cause table and pre-cover axis 1 | `plan.md` |
| Review P2 ×2: packet lacked the files needed to check a claim | Packet-input limit, not a candidate defect: the files are in a sibling partition reviewed in the same pass | Partition list in `plan.md` |
| Challenge P2: lazy continuation line clears the list stack | Fixed in `doc-lint.py`; new case in `test_figure_and_doc_lint.sh` | Case fails on the previous `doc-lint.py`, passes after; base and head scanners give byte-identical output on all tracked Markdown (`2,586` lines) |
| Challenge P2: scrub test covers four variables only | Fixed: a prefix-scrub test over fourteen `GIT_*` variables | Applied allowlist mutant fails only the new test |
| Challenge P2: external-baseline citing half has no load condition | Fixed: the FORM bullet triggers the read for citing and self-evaluation | Obligation map closeout-delta table |
| Challenge P2: release pitfalls loaded only when auditing | Fixed: the trigger names authoring a CI bootstrap, runner config or deploy script | Verifier RED on `39bdde5`, GREEN after |
| Challenge P2 ×2: mutant counts differ across rows | Reconciled here: `48` at `20bdc074`, `49` after the first delta, `51` after the review fixes, `57` after the challenge fixes, `58` after the first delta fixes, `57` after the symlink decision (8.6), `58` after the fourth delta fixes (8.7), `59` after the fifth (8.8), `58` after the sixth (8.9) | This table |

### 8.3 Other checks in this delta

- The bash `echo` probe: `-nfoo`, `a\nb` and `-e\tx` print unchanged; an argument made only of echo options (`-n`, `-e`, `-E`, or a combination such as `-ne`) is swallowed. The recipe rule states that.
- Docker `ADD` probe (local Docker 20.10, legacy builder): the `./` root entry from `tar -C output .` left the `WORKDIR` mode unchanged (`drwxr-xr-x root/root` for both archive forms), so the archive form stays.
- Entrypoint sizes now: `tighten-doc/SKILL.md` `23,946B`, `platform-release-engineering/SKILL.md` `23,991B`. `governing-chain-diff` for `platform-release-engineering` is unchanged (`990b45c6…`); for `tighten-doc` it derives `218` rows, accounted in the obligation map's closeout-delta table.
- Verifier on a `git archive` export of the candidate: `17/17` checks, `57/57` mutants isolated. `mutation_probe.sh`: `mutation_probe_ok`.

### 8.4 Delta pass

`extraction_review_gate.sh --mode review --base 20bdc07` over every post-handoff commit (paths: all changed files except `evidence/reviews/`, `76,239B` diff), `--implementer-family claude`, so Claude was skipped as same-family and Codex reviewed (`native_skill_binding=established`). Commit covered: `7ce9391`. Packet SHA-256 prefix `a15f82996164`. Receipt: `reviews/delta1-review.json`.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: an ATX heading after a list item leaves stale list indentation | Refuted from source: the heading branch clears the list stack before the lazy-continuation rule runs. A regression case now locks it | New `heading-ends-list.md` case passes; the linter reports the headerless table (`1 ERROR`) |
| P1: `./output` linked to the workspace or an ancestor packs the workspace | Fixed: `compile.sh` refuses an `output` whose `pwd -P` is the workspace or an ancestor | Verifier RED on `7ce9391` (`packed a ./output symlinked to the ancestor`), GREEN after; mutant removing the check is killed |
| P1: release pitfalls trigger misses changes to an existing bootstrap | Fixed: the trigger reads "authoring or changing" | Verifier RED on `7ce9391`, GREEN after |
| P1: boilerplate-strip guard sits under the card-only heading | Fixed: moved to WORKFLOW, where every bulk edit passes | Verifier RED on `7ce9391`, GREEN after; obligation map updated |
| P1: section 8.4 absent; no receipts or current `make test` record in the packet | Evidence-record gap, closed by this section, the receipts under `reviews/` and 8.8. Receipts were kept out of the packet on purpose (size) | This file |
| P2: final gate-word counts and differential outputs not in the packet | Packet limit; the deterministic gates in 8.8 rerun them on the full tree | 8.8 |
| P2: scrub test would pass if the forced overrides were dropped | Fixed: the test also requires all four forced overrides | Applied mutant deleting `GIT_CONFIG_GLOBAL` fails only that test |
| P2: plan promised authentication and no log exposure | Fixed: the plan now claims byte-exact stdin delivery and no argv exposure, and names shell tracing as a remaining exposure the recipe does not enable | `plan.md` pre-cover axis 1 |

### 8.5 Second delta pass

`--mode review --base 7ce9391`, `--implementer-family claude`, Codex reviewer (`native_skill_binding=established`), packet SHA-256 prefix `e6605e6ffeb3`, receipt `reviews/delta2-review.json`. It covered commit `a846144`; that commit was unpushed and was amended with the fixes below so each source-register row stays in the round that changed its owner. The third delta pass (8.6) covers the amendment against `a846144`; the original is kept on the local branch `backup/wp2b-pre-amend-a846144`.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: `cd output` honours `CDPATH`, command substitution strips trailing newlines, and the link can be retargeted before `tar` | Fixed for the first two: `compile.sh` enters the workspace with `cd -P` and walks its physical path and ancestors with `[ ./output -ef "$d" ]`, with no `cd` into `output` and no command substitution. The retarget race is outside the recipe's threat model: `BUILD_SCRIPT` is trusted, has exited, and nothing else writes the workspace during `compile.sh` | Verifier probe with a `CDPATH` decoy: on `a846144` the guard is bypassed and `tar` fails only on `file changed as we read it`; GREEN now, and the probe requires the guard's own message |
| P1: the bulk-strip guard comes after step 5 while step 2 applies DELETE | Fixed: the guard sits before the numbered steps; the verifier checks it in the slice that ends at step 0 | New `tighten_workflow_bulk_guard_before_steps` check RED on `a846144`, GREEN now |
| P1: no current-candidate full test record; delta receipt is Claude-family | Evidence gap, closed in 8.8. The partitioned review and challenge used `--implementer-family gemini` as the handoff asked (8.1); the delta passes cover Claude-authored commits, so they use `--implementer-family claude`, which routes to Codex | 8.1, 8.4, 8.8 |
| P2: negative symlink probes accept any nonzero exit | Fixed: the probes require the guard's message | As above |
| P2: packet defers gate words, carriers and differentials | Packet limit; 8.8 records them from the full tree | 8.8 |
| P2: `echo` summary said only exact `-n` / `-e` are swallowed | Fixed: bash also swallows `-E` and combinations such as `-ne` (probed); recipe, plan and 8.3 say so | `bash -c 'echo "$a"'` for `-E`, `-ne`, `-nE` printed nothing |
| P2: `tighten-doc/scripts/AGENTS.md` example command word-splits `find` output | Deferred: pre-existing text outside this branch's diff; not changed here | `git diff origin/main -- skills/tighten-doc/scripts/AGENTS.md` is empty |

### 8.6 Third delta pass and the symlink decision

`--mode review --base a846144`, `--implementer-family claude`, Codex reviewer (`native_skill_binding=established`), packet SHA-256 prefix `54d9020f7253`, receipt `reviews/delta3-review.json`, covering `8c21922`. The full local lane on `8c21922` was green (`ccl_skill_check_clean_ok`, `make test-repo-gates`, `make test-regressions-fast`, `--heavy-only`, `mutation_probe_ok`, verifier `17/17`, `58/58`).

Three of its four P1s were again about a followed symlinked `./output`: `cd -P` changes the `PWD` a build sees, `CDPATH` still applies to a relative `CP_WORKSPACE`, and a background child can retarget the link between the check and `tar`. That makes four consecutive passes (review P2, delta 1, delta 2, delta 3) that each found a new escape through the same capability. Following the link was not in the handed-off candidate; it was restored in this closeout only for compatibility with the base example. Decision under the repeated-findings rule: **delete**. `compile.sh` refuses a symlinked `./output` (as `20bdc074` did) with its own message, keeps the no-slash cleanup so a leftover link is removed without touching its target, unsets `CDPATH`, and enters the workspace once and writes the archive relative to it. To restore symlink support later, start from the four findings above.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: `cd -P` exports a physical `PWD` to `BUILD_SCRIPT` | Removed with the ancestor walk; plain `cd "$CP_WORKSPACE"` as in the base recipe | Recipe diff |
| P1: `CDPATH` redirects a relative `CP_WORKSPACE` | Fixed: `unset CDPATH`; archive paths are relative to the workspace entered, so a relative workspace now works at all | Verifier relative-workspace probe with a `CDPATH` decoy; mutant keeping `CDPATH` is killed |
| P1: link retarget between the checks and `tar` | Closed by the decision: no link is followed | Verifier: sibling, workspace and ancestor links each refused with the symlink message, on a first run and a rerun, with the link target left intact |
| P1: section 8.6 cited but absent | Closed: 8.6 and 8.8 | This file |
| P2: negative probes covered only two levels | Moot after the decision: every link target is refused before any path is resolved | As above |

RED on `8c21922`: `compile.sh packed a ./output symlinked to the sibling`. GREEN after: verifier `17/17`, `57/57` mutants, including ones that drop the symlink check, restore the trailing-slash cleanup or keep `CDPATH`.

### 8.7 Fourth delta pass

`--mode review --base 8c21922`, `--implementer-family claude`, Codex reviewer (`native_skill_binding=established`), packet SHA-256 prefix `95086a0e3098`, receipt `reviews/delta4-review.json`, covering `b14d539`. The full local lane on `b14d539` was green (same set as 8.6, plus the doc-lint corpus differential: identical, `2,586` lines).

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: a build descendant can replace a real `output` after the checks | Not a defect in the recipe's trust model: `BUILD_SCRIPT` is the user's trusted build, has returned, and a descendant that keeps writing the workspace could as easily write the files into `output` itself; no boundary separates the two | Recipe threat model (`BUILD_SCRIPT` owns `./output`) |
| P1: refusing a symlinked `output` regresses a layout the base recipe accepted | Kept: deliberate `delete` decision (8.6). The acceptance line in the review plan still said "follows a symlinked output"; it was stale and now matches the decision | 8.6; review plan for the next pass |
| P1: `mkdir` and logical `cd` can disagree for a `CP_WORKSPACE` with a symlink followed by `..` | Fixed: `.gomod` is created after `cd`, so creation and cleanup act on one directory; the workspace itself is still created first, as in the base recipe | Verifier: missing-workspace probe and its mutant |
| P2: `unset CDPATH` changes the environment `BUILD_SCRIPT` sees | Fixed: `CDPATH= cd -- "$CP_WORKSPACE"` clears it for that `cd` only | Verifier RED on `b14d539` (`changed the CDPATH that BUILD_SCRIPT sees`), GREEN after |
| P2: symlink mutant dies on the message; a refused run could still leave an archive | Fixed the second half: on a refused run `compile.sh` itself writes no `output.tar.gz` or temp archive (it removes both before the build runs); an archive the build writes on its own is outside this guard; the recipe exits non-zero, and whether a caller publishes a stale archive after that is outside this recipe and not tested here. The first half is accepted as stated: the emptiness check also refuses a stable link, so the mutant is killed by its message, and the no-archive assertion covers the outcome | Verifier |
| P1: 8.7 cited but absent; no full `make test`, `code-review` lane, archive commit or acceptance details in the packet | Closed in 8.8. The `code-review` lane is not run: no `code-review` file changed on this branch | 8.8 |
| P2: `source-register.md` exceeds 500 lines | Not a defect: the line budget covers skill references, and the append-only ledger is outside it; `reference_line_budget_blocking_ok` | `check-size-budget.sh` |

### 8.8 Fifth delta pass and review continuation checkpoint

`--mode review --base b14d539`, `--implementer-family claude`, Codex reviewer (`native_skill_binding=established`), packet SHA-256 prefix `d36850b3bb6b`, receipt `reviews/delta5-review.json`, covering `a0893c2`.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: `mkdir -p "$CP_WORKSPACE"` before `cd` creates a directory `cd` never enters when the path has a symlink followed by `..` | Fixed, then superseded in 8.9: the workspace is no longer created at all | Verifier `link/..` probe: RED on `a0893c2` (`created a workspace at a path cd never entered`), GREEN after; mutant restoring the unconditional `mkdir` is killed |
| P1: "a refused run leaves no archive" is broader than the probe | Wording narrowed in 8.7 to what the probe shows: `compile.sh` itself writes no archive on a refused run | 8.7 |
| P1: 8.8 cited but absent; gate run tied to `b14d539`; `code-review` lane skipped | Closed here and in 8.10, which also records the `code-review` lane run on the final candidate | 8.10 |

Review continuation checkpoint (five delta passes run). What changed: each delta pass found a narrower case than the one before. Passes 1–4 found symlink escapes, then the decision in 8.6 removed the capability. Passes 4–5 found workspace path resolution cases (`CDPATH`, `mkdir` versus logical `cd`). No P1 recurred unchanged. Every disposition is above. The method stays the same: the next pass covers only the one-line `cd`-or-`mkdir` change and the evidence rows. No further capability decision is open.

### 8.9 Sixth delta pass

`--mode review --base a0893c2`, `--implementer-family claude`, Codex reviewer (`native_skill_binding=established`), packet SHA-256 prefix `41ea6e720df0`, receipt `reviews/delta6-review.json`, covering `6c039d5`. The full local lane on `6c039d5` was green.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: in `cd || { mkdir && cd; }`, a failed `mkdir` sits left of `&&`, so `errexit` ignores it; the script then cleans and builds in the launch directory | Confirmed in bash (`set -euo pipefail; cd /missing \|\| { mkdir -p /proc/x && cd /proc/x; }` continued in the launch directory). Fixed by deleting the capability: `compile.sh` never creates the workspace | Verifier: a missing workspace and a workspace that is a regular file both fail, nothing is created, and the launch directory's `output` and `.gomod` are untouched; RED on `6c039d5` (`succeeded with a missing workspace`), GREEN after |
| P1: a missing path component before `..` still let `mkdir -p` create a stray physical directory | Same fix: no `mkdir` on the workspace path at all. Third pass in a row on create-if-missing path resolution; under the repeated-findings rule the decision is `delete`. The workspace holds the checkout and its build script, so a missing one has nothing to build. This differs from the base recipe, whose `mkdir -p "$CP_WORKSPACE/.gomod"` created it | Recipe and rule text; mutant restoring the fallback is killed |
| P1: 8.9 cited but absent; the `code-review` lane is part of the required `make test` | Closed: this section and 8.10. The `code-review` lane runs on the final candidate | 8.10 |
| P1: "a build-written archive is never published" relies on the CLI, which the verifier does not run | Narrowed in 8.7: the recipe exits non-zero; what a caller does afterwards is outside the recipe and not tested | 8.7 |

### 8.10 Seventh and eighth delta passes, and the final candidate

Commit history: the commits reviewed as `0c4498b` (seventh pass) and `c585680` (eighth pass) were unpushed and are squashed into one commit together with a one-cell fix: the newest register row carried a literal `||` that stopped it parsing as five columns (`impact_chain_row_blocking_malformed`); it is now escaped as `\|\|`. The originals are kept on the local branch `backup/wp2b-pre-squash-c585680`. The ninth pass covers that escape.

| Pass | Commit covered | Reviewer | Findings and dispositions |
| --- | --- | --- | --- |
| delta 7 (`reviews/delta7-review.json`, packet `32cb47b9947d`) | `0c4498b` | Codex | P1 evidence: final-candidate gate results absent, closed by this section. P1 verifier blind spot: the restored-fallback mutant died on the plain missing case before the regular-file case ran, and no case covered a missing component before `..`. Fixed: cases run most-specific first, each checks its own stray paths, and a mutant that falls back only for `..` paths is killed at the intended case (`created missing for a missing component before .. workspace`, observed on a `git archive` export with only that mutation applied) |
| delta 8 (`reviews/delta8-review.json`, packet `2869f52c74a4`; generic controller, because the delta held only the verifier, which this skill does not own) | `c585680` | Codex | P1: a fallback limited to a regular-file workspace that tries `mkdir` and then exits would pass every assertion. Not a defect: that behavior is safe (non-zero exit, nothing created, launch directory untouched), which is exactly what the verifier protects. P1 evidence: the `..` mutant's attribution and the full test record, closed by the row above and the lanes below |

### 8.11 Ninth and tenth delta passes and the final candidate

The squashed commit picked up one more change before landing: the recipe rule now names the rejected fallback ("create the workspace only when `cd` cannot enter it") and why, so the superseded register row's anchor resolves (`register_firing_path_unresolved` on the first squash). Final candidate: `4687204`.

| Pass | Covers | Reviewer | Findings and dispositions |
| --- | --- | --- | --- |
| delta 9 (`reviews/delta9-review.json`, packet `923d7da1a48b`) | the `\|\|` escape in one register row | Codex | P1: no checker output showing the escaped row parses. Closed: `check-ccl-skills.sh` on `4687204` reports no `impact_chain_row_malformed` and ends `ccl_skill_check_clean_ok`. P1: required lanes not shown. Closed by the lanes below |
| delta 10 (`reviews/delta10-review.json`, packet `33fbb6158e21`; generic controller, because the delta held only the recipe reference) | the added recipe clause | Codex | P1: no anchor-resolution result. Closed: `register_firing_path_resolution_ok` inside `ccl_skill_check_clean_ok` on `4687204`. P1: `make test` and heavy lanes not shown. Closed by the lanes below |

Lanes on `4687204`:

| Lane | Result |
| --- | --- |
| `check-ccl-skills.sh` with the private alias audit | `ccl_skill_check_clean_ok` (`r0_status=private-ok`) |
| `make test-repo-gates` / `make test-regressions-fast` / `test_check_ccl_regressions.sh --heavy-only` | exit `0` / `0` / `0` |
| `make test-code-review-1`, `-2`, `-abort-leak-1`, `-abort-leak-2` (abort-leak in a PID namespace) | exit `0` each, run on the working tree during the sixth to eighth passes; no `skills/code-review` file changes on this branch |
| `verify_wp2b_firing_order.py --self-test` on a `git archive` export of `4687204` | `17/17` checks, `59/59` mutants isolated |
| `mutation_probe.sh`, `test_doc_lint_repo.py`, `test_figure_and_doc_lint.sh` | `mutation_probe_ok`, `OK`, `OK` |
| `doc-lint.py` base vs head on all tracked Markdown | byte-identical, `2,586` lines |
| `governing-chain-diff.py` | `tighten-doc` `7a591e6e…` (`218` rows, closeout-delta table in the obligation map); `platform-release-engineering` `990b45c6…` (unchanged) |
| Entrypoints | `tighten-doc/SKILL.md` `23,946B`, `4,478` gate words; `platform-release-engineering/SKILL.md` `23,987B`, `3,064` gate words; frontmatter byte-identical to `origin/main`; word-budget debt `3 → 1` |
| CI repository-gates steps | `skill_count_ok`, `spec_reference_check_ok`, `markdown_link_check_ok`, `public_sanitization_ok`, `repo_hygiene_ok`, `release_version_ok`, `shared_git_surface_gate_ok` |

Open items: none blocking. Deferred: `tighten-doc/scripts/AGENTS.md` example command (pre-existing, outside this diff; 8.5). GitHub Actions CI on the pull request remains the authoritative rerun.

