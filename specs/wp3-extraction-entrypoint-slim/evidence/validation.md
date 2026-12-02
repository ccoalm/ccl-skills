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

The handoff version of this section cited identifiers that are not in the code (`SAFE_GIT_ENV`, `Open3.capture2`, `--base=--no-index`) and a size case the suite did not contain. It was replaced at closeout with the runs below. RED: the candidate's test suites run against the base (`16bcb6d7`) copies of the three gate scripts, in a fresh clone of `d665786`.

| Suite | Base scripts (RED) | Candidate `d665786` (GREEN) |
| --- | --- | --- |
| `skills/skill-extraction-workflow/scripts/test_check_review_evidence_present.sh` | `rc=1`; first failure: `poisoned GIT_DIR must still refuse unreviewed skill change (rc=1), got rc=0: review_evidence_not_required` | `test_check_review_evidence_present_ok (18 assertions)`; the new cases are the decoy `GIT_DIR`/`GIT_WORK_TREE`, a flag-shaped `--base=--numstat`, a symlinked receipt, a symlinked evidence directory, a committed evidence directory replaced by a symlink in the working tree, a receipt padded past `MAX_EVIDENCE_BYTES` with trailing whitespace, and a committed receipt replaced by a FIFO (run under `timeout 20`; on the previous loader it hung, `rc=124`) |
| `skills/skill-extraction-workflow/scripts/test_check_ccl_register_pending_exclusion.sh` | `rc=1`; first failure: `expected output to contain: register_nonterminal_status_added (poisoned GIT_DIR must not hide pending register row)` | `rc=0`; Case 9 decoy `GIT_DIR`, Case 10 uncommitted `pending` row, Case 11 failed `git diff` exits `2`. A merge base that cannot be resolved still prints `0` by design; the same `check-ccl-skills.sh` run then fails with `impact_chain_merge_base_missing` (probed: `CCL_SKILL_BASE_REF=does-not-exist` and `--no-index` both give `rc=1`) |
| `scripts/test_check_repo_hygiene.py` | `rc=1` (`check_review_evidence_present.py` absent from `GIT_ENV_TARGETS`) | `rc=0`, six targets |
| `specs/wp3-extraction-entrypoint-slim/evidence/verify_wp3_firing_order.py` | On the handoff commit `14335366`: `FAIL[relocated_sections_resolve_without_entrypoint_order]` with 15 hits (pointers such as `bullet A`, `the next ladder`, `this reference` inside relocated sections). On base: `SKILL.md` over the byte and word caps | `wp3_firing_order_ok: 15/15 checks passed`; `--self-test`: `38/38 mutants failed only their owning check` |

## 3. Differential Mutation Walk (`M1`–`M9`)

Each mutant was applied to its own fresh clone of `d665786`; the five suites ran on an unmutated control (all `rc=0`) and on each mutant. Script: the closeout session's scratch `mutwalk.py` (not committed); the mutant edits are listed in full here.

| Mutant | Applied change | Suites that turned red | Attribution |
| --- | --- | --- | --- |
| `M1` | `check_review_evidence_present.py`: `git_environment()` returns `os.environ.copy()` before scrubbing | evidence suite | isolated |
| `M2` | `check_review_evidence_present.py`: drop the `cur.is_symlink()` check in `_resolves_without_symlinks_inside` | evidence suite (working-tree symlinked ancestor case) | isolated. Before the closeout this mutant survived: the old symlinked-directory case is stopped by `git diff` (it lists the symlink, not the receipt) and never reached the walk |
| `M3` | `check_review_evidence_present.py`: drop the `len(data) > MAX_EVIDENCE_BYTES` check | evidence suite (whitespace-padded receipt) | isolated. With the earlier field-padded receipt this mutant survived, because the truncated read already failed JSON parsing |
| `M4` | `check_review_evidence_present.py`: drop `--end-of-options` before `base` | evidence suite (flag-shaped base) | isolated |
| `M5` | `check_review_evidence_present.py`: drop `GIT_ALTERNATE_OBJECT_DIRECTORIES` from the scrub list | `check-repo-hygiene.py .` and `test_check_repo_hygiene.py` | the owning gate (both suites are the hygiene gate's) |
| `M6` | `source-register-pending-status.rb`: diff `merge_base HEAD` instead of the working tree | pending suite (Case 10) | isolated |
| `M7` | `source-register-pending-status.rb`: `clean_git_env` returns `ENV.to_h` unscrubbed | pending suite (Case 9) | isolated |
| `M8` | `source-register-pending-status.rb`: print `0` and exit `0` when `git diff` fails | pending suite (Case 11) | isolated |
| `M9` | `SKILL.md`: `within the 800-char cap` -> `within the cap` | `verify_wp3_firing_order.py` (pinned phrases) | isolated |

Not covered by a single-mutant kill: the `lstat` regular-file check before the open and `O_NONBLOCK` on the open each stop the FIFO case alone, so the FIFO case fails only when both are removed (as on the previous loader). `O_NOFOLLOW` and the `fstat` check guard a swap between the walk and the open, which these suites do not stage; removing either leaves every suite green.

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

The closeout ran these steps on a host with network access and reviewer credentials; results are in section 7.


## 7. Closeout: Review, Challenge, Dispositions and Final Gates

### 7.1 Passes

All passes: `--base origin/main` (`16bcb6d7`), `--stage build --review-harness`, implementer family `gemini` (the handoff's), reviewer Claude. P1–P3 and the P4 challenge ran through `extraction_review_gate.sh`. The P4 review ran through the generic `review_gate.sh` (chain `wp3-p4-ledger`, `--challenge-budget 0`), because the extraction lane refuses a packet without a file this skill owns; the P4 challenge added `references/source-register.md` to the packet so the extraction lane accepts it. Receipts: `reviews/`.

| Pass | Commit covered | Packet | Packet SHA-256 (prefix) | Result |
| --- | --- | --- | --- | --- |
| review | `14335366` | P1 | `9c87a7af992e` | 3 × P1, 1 × P2 |
| review | `14335366` | P2 | `d9e24be9a822` | 2 × P1, 1 × P2 |
| review | `14335366` | P3 | `7bf89082bfbf` | 2 × P2 |
| review | `14335366` | P4 | `32c67b4827ce` | 2 × P2 |
| challenge | `ada19d6` (first fix checkpoint) | P1 | `1b560d5b3868` | 4 × P1, 1 × P2 |
| challenge | `ada19d6` | P2 | `2c3d0ecf6809` | 3 × P1, 2 × P2 |
| challenge | `ada19d6` | P3 | `24962d52d2e4` | 3 × P1, 1 × P2 |
| challenge | `d665786` | P4 + `source-register.md` | `6053e7028f53` | passed |

The fix checkpoints `ada19d6`, `a6f43df` and `d665786` and the delta-pass fixes (7.4) were squashed into `d665786` before push, so that one commit carries the round's register row. The delta pass over everything after `14335366` is in 7.4.

### 7.2 Dispositions

"Packet limit" means the finding asks for files that sit in a sibling packet reviewed in the same pass (partition in `plan.md`), not a defect in the candidate.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| Review P1 (P1): references not in the packet, rule loss cannot be checked | Packet limit; the loss question is answered by measurement | 7.3 |
| Review P1 (P1), challenge P1 (P1): `plan.md` lists items as kept inline that moved to references | Fixed: the column is now labelled as the pre-implementation plan, the moved items are named, and the measured carriers are cited | `plan.md` carrier map |
| Review P1 (P1), review P2 (P1), challenge P1/P2/P3 (P1 each): scripts, tests or ledger not in the packet | Packet limit | P3 and P4 receipts |
| Review P1 (P2): routing-miss bullet names only axis (b) | Fixed: `SKILL.md` names all three axes; (a) and (c) text stays verbatim in `description-authoring.md` | `SKILL.md` Triggers group |
| Review P2 (P1): moved delivery-state bullet ends at "forms:" with its target dropped | Fixed: target restored (`source-to-skill-extraction.md`, Task Retrospective Extraction) | `incident-postmortem-extraction.md` |
| Review P2 (P2), challenge P2 (P1): positional references ("bullet A", "the next ladder", "above") lost their targets after relocation | Fixed as a class: every relocated section swept; `verify_wp3_firing_order.py` gained `relocated_sections_resolve_without_entrypoint_order`, red on `14335366` (15 hits), green now, with its own self-test mutant | Section 2 |
| Challenge P2 (P2): relocated bullets say "read this reference" inside that reference | Fixed in the same sweep; the new check covers it | Section 2 |
| Review P3 (P2): oversized-receipt claim has no test | Fixed: whitespace-padded receipt case; mutant `M3` killed | Section 3 |
| Review P3 (P2), challenge P3 (P1): RED and mutation rows cite identifiers not in the code | Fixed: sections 2 and 3 regenerated from runs | Sections 2–3 |
| Challenge P3 (P2): race between the symlink walk and the read; size checked by `lstat` only | Fixed in part: `O_NOFOLLOW` open and a read bounded to `MAX_EVIDENCE_BYTES + 1`. A swap of an ancestor directory during the run remains possible; it needs write access to the checkout during the CI step | Section 3 (not covered by a test) |
| Review P4 (P2): row 69 is `rehosted` to `source-to-skill-extraction.md`, which the plan says gained no lines | Refuted: the sentence was already in that file at base (`git diff origin/main -- references/source-to-skill-extraction.md` is empty); the WP-3 change removed only the `SKILL.md` copy, which the handoff ledger labels `rehosted` | — |
| Review P4 (P2): `7/7` and `37/37` mutation counts unexplained | Fixed: `plan.md` names the two sets (gate-script walk, verifier self-test) | `plan.md` completion standard |
| Challenge P1 (P1): the relabel rule (only independent review may accept a relabel into an RCA-skipping class) left `SKILL.md` | Fixed in part: the rule stays in `incident-postmortem-extraction.md` §Result Classification, and `SKILL.md` now makes that read unconditional before the class is recorded and names the section | `SKILL.md` Evidence group |
| Challenge P1 (P1): review hard stops (no self-authorized skips, inconclusive blocks commit, wording-only definition, tightening sweep) left `SKILL.md` | Refuted: they are in `validation-and-landing.md` and `dual-track-review-gate.md`, which the Extraction Workflow entry loads unconditionally before any completion claim, commit, push or PR | `SKILL.md` Extraction Workflow, first bullet |
| Challenge P2 (P1): charter-before-findings trigger only loads on an exhaustion claim | Refuted: the Triggers group loads `coverage-exhaustion-traps.md` "before benchmarking or reviewing the skill repo"; the closeout backstop for an uninvoked round is in `extraction-quickstart.md`, an unconditional load | `SKILL.md` Triggers group |
| Challenge P2 (P2): keep/merge/discard and no-fabrication have two carriers | Refuted for keep/merge/discard (one carrier). The no-fabrication rule moved back into `SKILL.md` (one carrier) because it applies to every extraction, not only coverage claims | 7.3 |
| Challenge P1 (P2), challenge P3 (P1): an unresolvable merge base prints `0`; exit `2` with empty stdout | Refuted: `check-ccl-skills.sh` runs under `set -euo pipefail` and accepts only `0` or `1` from the helper (any other output exits `2`); an unresolvable base fails the same run with `impact_chain_merge_base_missing` (`rc=1`, probed). The helper's header now says so | Section 2 |

### 7.3 Obligation carriers (reproducible)

`python3 specs/wp3-extraction-entrypoint-slim/evidence/count_obligation_carriers.py` on the final tree: `rows=614 carriers={0: 23, 1: 586, 2: 4, 3: 1}`. For each row with no verbatim carrier the tool prints where its longest surviving prefix sits; four rows changed at their start, so their location was found by hand.

| Rows (`ZERO#`) | Now at | What changed |
| --- | --- | --- |
| 01–03, 07, 08 | `r0-leakage-audit.md:199`, `example-domain-preselect.md:83`, `extraction-lifecycle-handoff.md:69`, `attribution-verification.md:73`, `eval-routing.md:126` | "read `references/<this file>`" -> "see the rest of this file" |
| 04 | `SKILL.md:33` | pointer now names §Result Classification and §Success reviews and is read before the class is recorded |
| 05, 06 | `external-practice-controls.md:180`, `:181` (found by hand) | "Failure shape 见 `references/external-practice-controls.md`" -> a named section of the same file. Row 06's pointer had been dropped in `14335366`; restored |
| 09 | `SKILL.md:54` + `description-authoring.md` | axis (b) inline, axes (a) and (c) verbatim in the reference, all three named inline |
| 10, 13 | `l0-l1-l2-routing.md:121`, `:129` (13 found by hand) | "the anchor rule", "the next rule" -> named rules |
| 11 | `SKILL.md:64` | neighbor-scan pointer names `l0-l1-l2-routing.md` |
| 12 | `l0-l1-l2-routing.md:128` (found by hand) | "For such a change" -> "For a class-wide routing or trigger change" (delta P2) |
| 14–16 | `correction-routing-map.md:29`, `:30`, `:34` | "bullet B", "below", "bullet A step 3" -> named targets |
| 17, 18 | `firing-point-placement.md:124`, `validation-and-landing.md:200` | "above" -> named file or anchor |
| 19 | `validation-and-landing.md:220` | `../code-review/SKILL.md` -> `code-review/SKILL.md`, the skill-name form other references use |
| 20, 22, 23 | `validation-and-landing.md:220`, `external-practice-controls.md:188`, `validation-and-landing.md:255` | "`references/<this file>`" -> "this file" |
| 21 | `external-practice-controls.md:188` | "step 6" -> "`SKILL.md` Extraction Workflow step 6" |

Every row was read against its new text; all are pointer wording, and the only real loss found (row 06) is fixed. The 5 rows with more than one carrier are short fragments that already appeared in a reference at base (for example `"when X, do Y, verify Z".`), not duplicated rules.

The handoff ledger (`obligation-preservation.md`) is kept as the record of `14335366`. Its stdout SHA does not reproduce (rerun: `f602c513…`), and its carrier column was not produced by `obligation-ledger.py` (this round has no mapping file), so it cannot be regenerated from repository inputs.

### 7.4 Delta pass

`extraction_review_gate.sh --mode review --base 14335366` over every file changed after the handoff except `evidence/reviews/` (22 paths, `129,666B` diff), `--implementer-family claude`, so Claude was skipped as same-family and Codex reviewed. Commit covered: `4350bf6` (pre-squash; its fix content is in `d665786`). Packet SHA-256 prefix `ea3041523697`. Receipt: `reviews/delta1-review.json`. This is the last external pass; the findings below are closed by tests or source.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| P1: a FIFO receipt blocks the new `os.open` | Fixed: `lstat` regular-file check before the open, `O_NONBLOCK` on it | FIFO case: `rc=124` (hang) on the previous loader, passes now |
| P1: closeout still `pending`, final-candidate lanes and R0 not recorded | Fixed by 7.5 | 7.5 |
| P2: "For such a change" reads as following the single-miss rule | Fixed | `l0-l1-l2-routing.md:128` |
| P2: `os.O_NOFOLLOW` missing on Windows raises `AttributeError` | Fixed: `getattr(os, "O_NOFOLLOW", 0)` and the same for `O_NONBLOCK` | `check_review_evidence_present.py` |
| P2: the open-boundary swap guards are untested | Accepted as stated in section 3: the swap needs write access to the checkout during the CI step, and the `lstat`/walk checks still run first | Section 3 |
| P2: zero-carrier rows reported only by category | Fixed: per-row table above, from the tool's per-row output | 7.3 |
| P2: the verifier's self-test mutant is appended at end of file, outside a later section's scope | Fixed: the mutant is inserted inside the matched relocated section | `--self-test`: `38/38` |

The fast regression lane also found `specs/065-uiux-evidence-delivery/obligation-preservation.md` stale (its carrier lines shifted with this round's edits); regenerated with the command the audit prints, `audit_ok domain=60 rows=1240 unresolved=0`.

### 7.5 Final gates

Run on `6af63fe` (code identical to `d665786`), with `PATH` led by the test virtualenv and `umask 022`:

- `make test-repo-gates` -> `rc=0`; `make test-regressions-fast` -> `rc=0`; `test_check_ccl_regressions.sh --heavy-only` -> `rc=0`.
- `make test-code-review-1`, `-2`, and `test-code-review-abort-leak-1`, `-2` (the abort-leak shards under `unshare --user --pid` so orphans reparent to PID 1) -> all `rc=0`. These ran during the delta pass; no file under `skills/code-review/` changed after it.
- Private R0: `ALIAS_AUDIT_CMD` set, `R0_BASE=origin/main`, `check-ccl-skills.sh .` -> `ccl_skill_check_clean_ok`.
- `python3 scripts/check-skill-count.py .` -> `skill_count_ok (33)`.
- `check_review_evidence_present.py --repo-root . --base $(git merge-base origin/main HEAD)` -> `review_evidence_present_ok: 5 review, 4 challenge`.
- npm: `npm --prefix packages/ccl-skills-npm ci && … test && … run test:pack` -> `rc=0` (`pass 11, fail 0` in the pack smoke). `packages/` is unchanged by this round.
- Focused: `test_check_review_evidence_present.sh` (18 assertions), `verify_wp3_firing_order.py --self-test` (`15/15`, `38/38`), `test_obligation_ledger_repo_audit.sh` (`audit_ok`).

After this record was written, the documentation checks were rerun on the final commit (7.6 lists them in the PR description).
