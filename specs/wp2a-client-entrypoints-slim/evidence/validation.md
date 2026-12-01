# WP-2a Validation Evidence (`wp2a-client-entrypoints-slim`)

## 1. Status

- **Base**: `origin/main` at `719610031763eb4ff1d442a723eb874f75d477eb`.
- **Landing status**: **`interim`**. Local gates, the private R0 audit, the paired behavior eval, and an incremental review plus a challenge of the changes after `delta-6-review` (commit `08d08eab37d21de433deef9cfa34248a12fcbb63`) are done; section 7 lists the dispositions. Changes made in response to that review and challenge have had no further external pass. Open: CI has not run on this candidate.

## 2. Entrypoint size (`check-size-budget.sh .`)

| Entrypoint | Base bytes | Head bytes | Base gate words | Head gate words | Lines | Local bound |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `47,981` | `23,661` | `6,463` | `3,062` | `117` | `< 24,000B` |
| `skills/miniapp-product-dev/SKILL.md` | `47,688` | `23,952` | `6,294` | `3,003` | `144` | `< 24,000B` |
| `skills/web-react-dev/SKILL.md` | `28,291` | `14,965` | `3,675` | `1,807` | `90` | `< 15,000B` |

Entrypoints over the `5,000`-word limit: `5 -> 3`. References over `500` lines: `0`. No new reference file. Frontmatter, `eval/routing-tasks.jsonl`, and `agents/openai.yaml` overlays are unchanged.

## 3. Obligation preservation

`governing-chain-diff.py --repo . --rev origin/main HEAD <entrypoint>` derives the row sets; each row has one carrier in the tables next to this file.

| Entrypoint | Rows | Tool stdout SHA-256 |
| --- | ---: | --- |
| `skills/app-cross-platform-dev/SKILL.md` | `191` | `a3de7208d794099039b4c7f43e7c6663b31525f2ceec71a8e20fab2e39b24e0b` |
| `skills/miniapp-product-dev/SKILL.md` | `166` | `fbe18190de515b2fd30ae83641d88bb5c6cc035d96b925a2b966c343c7cde83c` |
| `skills/web-react-dev/SKILL.md` | `123` | `1dcbba7d475a3dd267e76cdc65d2868925778081e9ad9b9d7070ea89a537bad1` |

- Revision 2 changes one miniapp row: row `86` (webview bridges and plugin APIs as security boundaries) is `retained` in `skills/miniapp-product-dev/SKILL.md` Step 4 instead of being replaced by a new plugin clause. The row set and digest are unchanged.
- `test_obligation_ledger_repo_audit.sh` passes after re-rendering `specs/065-uiux-evidence-delivery/obligation-preservation.md` (`rows=1240 unresolved=0`). The re-render shifts four miniapp line locators by one line; the mapping file is unchanged in Revision 2.

## 4. Load-trigger check

`python3 specs/wp2a-client-entrypoints-slim/evidence/verify_wp2a_firing_order.py --repo . --self-test`, run against a `git archive` export of the candidate commit:

```text
wp2a_firing_order_self_test_ok: 45/45 mutants failed only their owning check
wp2a_firing_order_ok: 12/12 checks passed
```

The same script run on exported trees of earlier commits fails as expected: the candidate before Revision 2 fails `miniapp_step4_safeguards` only, and the first consolidation commit fails `11` of `12` checks.

## 5. Paired behavior eval

`skill-paired-eval.py`, base `origin/main` against the candidate, model `claude-opus-5-5`, CLI default effort. The candidate arm was exported from a local commit whose three skill packages are identical to the committed candidate. Reports: `specs/wp2a-client-entrypoints-slim/evidence/paired-eval/batch1-report.md`, `specs/wp2a-client-entrypoints-slim/evidence/paired-eval/batch2-report.md`, `specs/wp2a-client-entrypoints-slim/evidence/paired-eval/batch3-report.md`. These are advisory numbers for four synthetic tasks, not a quality score.

| Task | Primary and precision checks (base / candidate) | Median cost $ (base / candidate) | Median turns | Median seconds |
| --- | --- | --- | --- | --- |
| `impl-tab-nav-miniapp` | all pass / all pass (`4` valid each) | `0.45` / `0.39` | `10.5` / `11` | `37.5` / `46.3` |
| `impl-status-label-web` | all pass / all pass (`4` valid each) | `0.54` / `0.51` | `15.5` / `16.5` | `81.6` / `93.4` |
| `impl-profile-fetch-rn` | all pass / all pass (`3` valid each) | `0.75` / `0.63` | `15` / `16` | `110.0` / `112.0` |
| `impl-status-test-literals-web`, batch 2 | `6/6` / `5/6` | `0.61` / `0.55` | `19.5` / `16` | `111.7` / `99.5` |
| `impl-status-test-literals-web`, batch 3 | `10/10` / `10/10` | `0.58` / `0.56` | `17` / `18` | `123.0` / `120.3` |

Reading:

- **No check separates the arms at these sample sizes.** Raw counts differ on the fourth task (below); every Fisher exact p is `0.48` or higher.
- **The first three tasks do not discriminate.** Both arms pass every check. In all `22` valid runs the skill was loaded and no reference file was opened; the agents satisfied the checks without the moved text.
- **The fourth task targets a rule that left the entrypoint.** `finite-value-debt` and test-literal migration appear twice in the base `skills/web-react-dev/SKILL.md` and only in `skills/web-react-dev/references/react-architecture.md` on the candidate. Counts from the saved runs, `16` valid per arm:

  | Count | Base | Candidate |
  | --- | ---: | ---: |
  | Skill loaded | `16` | `15` |
  | A reference file opened | `0` | `13` |
  | `test_literals_migrated` passes | `16` | `15` |
  | `test_updated` passes | `10` | `8` |
  | Both pass | `10` | `7` |

- **The one candidate migration miss never loaded the skill.** The frontmatter that drives loading is byte-identical in both arms. Across all four tasks the candidate loaded its skill in `26/27` valid runs against `27/27` for base. This sample cannot tell a routing fluctuation from an effect of the change.
- **`test_updated` is a weak completion proxy.** It looks for a literal Chinese label in the existing test. Of the `14` runs that fail it, `13` assert through label symbols imported from the mapping module (base `5`, candidate `8`) and one base run asserts a tone attribute; none left the test unchanged.
- **Cost.** Candidate median cost is lower in every batch (`3%` to `16%`). Turns and seconds show no consistent direction; the host was under heavy unrelated load during the runs.

A follow-up batch tested one more change and that change was withdrawn. The batch (`specs/wp2a-client-entrypoints-slim/evidence/paired-eval/batch4-report.md`, base `origin/main`, `43` valid runs) used a candidate that added one sentence to each entrypoint telling the agent to read a named reference before doing a step. The candidate in this pull request does not contain that sentence.

- **The sentence did not change reading.** On the first three tasks a reference was opened in `1` of `12` candidate runs, against `0` of `11` without the sentence. On the fourth task every run that loaded the skill opened the reference (`8/8`), as most did before (`13/15`).
- **Skill loading fails in both arms.** One base run and one candidate run did not load the skill. The base run then failed `codes_out_of_page` (`3/4`); the candidate run failed `test_literals_migrated` (`8/9` against `10/10`).
- **Across all batches, every run that loaded its skill passed every primary and precision check, in both arms.** The failures in both arms are the runs that did not load a skill: `1` of `49` valid base runs and `2` of `48` valid candidate runs, the second of these on the withdrawn variant. Loading is decided by frontmatter that this change does not touch.

Limits of the task checks, all text patterns: `impl-tab-nav-miniapp` accepts `reLaunch` as well as `switchTab` and does not prove the button handler is wired; `impl-profile-fetch-rn` passes when an `AbortController` exists but is never aborted; `impl-status-test-literals-web` passes a test reduced to a comment and accepts a bare `finite-value-debt` marker. The eval does not cover moved rules that no task exercises, other models, or long multi-step deliveries.

## 6. Local gates

| Gate | Result |
| --- | --- |
| `check-ccl-skills.sh .` with the private alias audit | `ccl_skill_check_clean_ok`, `r0_status=private-ok` |
| `make test-repo-gates` | `repo_gates_ok: 38 suites` (includes `test_gen_report.py` under `pytest`) |
| `make test-regressions-fast` | `regression_fast_lane_ok: 46 suites` |
| `make test-code-review-1`, `make test-code-review-2` | `10` and `9` suites pass |
| `make test-code-review-abort-leak-1`, `make test-code-review-abort-leak-2` | pass (run inside a PID namespace on this host) |
| `test_check_ccl_regressions.sh --heavy-only` | `regression_heavy_lane_ok: 9 suites` |
| `packages/ccl-skills-npm`: `npm ci`, `npm test`, `npm run test:pack` | `456` pass, `3` skipped, `0` fail; pack `11/11` |
| `test_obligation_ledger_repo_audit.sh`, `test_uiux_delivery_contract.sh`, `test_routing_pointer_integrity.sh`, `check-markdown-links.py`, `check-spec-references.py` | pass |
| `skill-paired-eval.py --check-oracles` | `paired_eval_oracles_ok` |

## 7. Review record

`15` review and `6` challenge receipts (`p1` through `delta-6-review`) are kept under `specs/wp2a-client-entrypoints-slim/evidence/reviews/` as issued. They describe the design before Revision 2 of `specs/wp2a-client-entrypoints-slim/plan.md`; their findings on the plugin grant clause and on the verifier's Git-tree modes, digests, policy matrix, and fixture guards are closed by removal.

The incremental review of Revision 2 ran as two packets from base `08d08eab37d21de433deef9cfa34248a12fcbb63` (`delta-7a-review.json`: skills, register, eval tasks, evidence documents; `delta-7b-review.json`: verifier, contract, plan, validation), both by the `codex` client. Dispositions:

| Finding | Disposition |
| --- | --- |
| `7a` P1, `7b` P1: the packet lacks the verifier change, or the skill change | Packet split, not a candidate defect. The candidate holds both; each packet saw one. |
| `7a` P1: packet does not show the `Capability Checklist` clauses | Source evidence: `git diff origin/main HEAD -- skills/miniapp-product-dev/references/platform-capabilities.md` leaves the checklist contract lines unchanged apart from one clause merged into the origin-revalidation line, and `origin/main` has no standalone plugin grant rule. |
| `7a` P1, `7b` P1: working-tree runs are not bound to a candidate | Fixed in `specs/wp2a-client-entrypoints-slim/evidence/AGENTS.md`: evidence runs use an export of the candidate commit. |
| `7a` P1, `7b` P2: a challenge conclusion is owed for the rewritten contract | Done: `delta-7-challenge.json`, dispositions below. |
| `7a` P2, `7b` P2: register rows were deleted | Not adopted. The removed rows existed only on this branch (`origin/main` has none of them) and anchored firing paths in text that never lands; keeping them would require permanent exemptions in the firing-path gate. The remaining row records the decision. |
| `7b` P2: reference definitions and bare relative links are not parsed | Fixed; three mutants added (`45` total). |
| `7b` P2: the missing-reference mutant may pick an unlinked file | Fixed; the mutant now deletes a reference the entrypoint links. |
| `7b` P2: symlinked or special files in the corpus | Not adopted. Same class as the removed fixture guards: the script checks a trusted checkout for accidental regressions. |
| `7a` P2, `7b` P2: eval summary counts and wording | Fixed in section 5: valid-run denominators, raw counts beside the statistical reading, joint counts. |
| `7a` P2 (four findings): task checks accept weak solutions; an oracle fixture uses `in` on a plain object | Task files stay as evaluated so the reports match them; the limits are listed in section 5. The oracle fixture only proves the checks can pass and fail. |

The challenge of Revision 2 (`delta-7-challenge.json`, `codex` client, same base, packet of the miniapp skill files, verifier, contract, plan, validation, and register) returned three findings:

| Finding | Disposition |
| --- | --- |
| P1: the packet omits the `Capability Checklist` body the entrypoint now points at | Source evidence, same as the `7a` finding: against `origin/main` the checklist changes one line, which gains the route-level opt-in clause; signed grants, the identity and session tuple, per-message revalidation, and fail-closed outage behavior are unchanged. |
| P1: an ignored local file can satisfy a target check on a clean checkout | Fixed: the contract now accepts only runs against a `git archive` export, and the run in section 4 was redone that way. |
| P2: a reference definition whose destination sits on the next line is not parsed | Not adopted. None of the three packages uses that form, and the check exists to catch regressions of forms the packages use. |
