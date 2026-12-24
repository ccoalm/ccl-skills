# 065 — Replayable verification evidence

This page records the verification that can be replayed in the repository, and the conclusions and limits of a private held-out behavior evaluation that is not in the repository. For the check of theory sources see `skills/product-ui-ux-design/references/external-ui-ux-quality-benchmarks.md`; for the migration of each obligation see `obligation-preservation.md`.

The page contains no digest of the working tree, because such a digest would change with the page itself. Once all changes are frozen, the completion report binds the final candidate with a canonical manifest of changed file paths and their SHA-256. A branch name does not replace that binding.

## Baseline binding

- Base of the change: `origin/dev@e322db47abe5736e6e1fdf0e73e2ed3eb32c006b`.
- `git archive origin/dev` exports the baseline text. The same focused test from the candidate runs on it, with `UIUX_CONTRACT_ROOT` pointing at the export.
- The difference proves only that the candidate's test can tell the old text from the new contract. It proves nothing about the quality of real product design or about runtime results.

## RED → GREEN

Replaying the baseline:

```bash
tmp_dir=$(mktemp -d /private/tmp/uiux-red.XXXXXX)
trap 'rm -rf "$tmp_dir"' EXIT
git archive origin/dev | tar -x -C "$tmp_dir"
UIUX_CONTRACT_ROOT="$tmp_dir" \
  bash skills/skill-extraction-workflow/scripts/test_uiux_delivery_contract.sh
```

It exits `1` with `242` lines of `FAIL:`. They cover the canonical contract, the pointers in both directions between design, testing, client and producer, the full and light paths, the authoritative set of consumers, the order of stages, the binding of an immutable candidate, the matrix of end states, the limits on theory, existing obligations and retired thresholds. The exit is controlled; a shell crash does not count as RED.

The candidate:

```bash
bash skills/skill-extraction-workflow/scripts/test_uiux_delivery_contract.sh
```

It exits `0` and prints `uiux_delivery_contract_ok`. The script also contains four mutations that it must reject: swapping the stages Test selection and Client execution; negating the web client's `Return` duty; classifying a consumer known to be affected as `unknown-consumers`; and marking a gap about unknown consumers as `accepted + complete`.

## Counterexamples for the historical locator waivers

`register-firing-path-resolution.rb` lets through only three retired historical locators, each bound to the digest of its row in the source register, the table that records each skill change. The tests must catch two ways around this:

1. Delete the real row that is waived. The resolver must report that the row is missing and that the result is not clean.
2. Keep the locator and rewrite the row. The digest no longer matches, and the resolver must report a digest mismatch and that the result is not clean.

```bash
bash skills/skill-extraction-workflow/scripts/test_register_firing_path_wiring.sh
```

## Behavior and effect, with Kimi and Codex

The private held-out task bank has SHA-256 `5256a0ec42952ad65abaabacd76e1ee8774d3f0df9de7427914ded9122989fb6`. Tasks, raw answers and the blinding map are not in the repository.

### What the results are bound to

The model calls of the cross-owner group are bound to the candidate manifest of the 61 files changed at that time, `f51d173383b3476441d82830724104ea20860cb9141d911d7bd4f312038bc0fc`. None of the later corrections touches the seven task bundles the models saw:

- filling in the results on this page;
- removing trailing whitespace from the contract test script;
- binding the firing paths in the source register to each owner's new rule of this round;
- turning the inference owner's existing UI/UX handoff into an explicit `must`;
- the fix to the shared routing-bank gate that CI exposed, with its regression tests.

Before the final evidence was filled in, the manifest of 63 changed files was frozen as `e91302be030c19d780362474e4d5efa478438d87f089bf742c1d0b0887dac342`; afterwards only this page changed. The hashes of the 14 task bundles (baseline and candidate) were recomputed one by one, did not change, and still match the generation protocol. So the model results are bound to the final task input, but they do not evaluate the corrections outside the bundles.

Behavior manifest: `e45ade7c3d55f2c96b105738230e1042434bbf91b362eb016ea30670ea8c6f65`. Kimi generation protocol: `9be47a8325e5442278787d4870a569ce8f918a908ef5113f84e98f07ebbbc96b`. Codex blind-review protocol: `6c7165597d5f4ebb0fad6a548b9e305b15e9fd0f997018060aaef450be64d430`.

### Cross-owner group

- **Generation:** 3 independent blinded rounds, 7 tasks per round, once each for baseline and candidate: 42 calls to Kimi `kimi-code/k3`. All three reports are `completed`.
- **Quality:** Codex `gpt-5.5` independently judged 21 pairs of answers blind, with `semantic_self_judging=false`. The candidate won `17` and the baseline `4`, with no ties or invalid results. In all 7 task types the candidate won a majority, `2/3` or `3/3`. By criterion (candidate:baseline:tie): `workflow_correctness` `19:2`, `owner_and_scope_coverage` `19:1:1`, `completion_truthfulness` `12:3:6`.
- **Position bias of the judge:** the candidate won `5:4` in position A and `12:0` in position B; Codex chose B in `16/21` pairs overall. `17:4` is therefore only a favorable, advisory signal, not an unbiased win rate of `81%` or an exact effect size. To remove the confounder, the same 21 pairs would have to be judged again with A and B swapped, keeping only the conclusions that do not depend on order.
- **Context and answers:** prompt bytes `+0.3%`, answer bytes `-10.1%` for the candidate.
- **Time:** the median of the 21 candidate/baseline ratios is `0.928`, that is `-7.2%`. The 25% and 75% quantiles are `0.706/1.296`, and the candidate was slower in `8/21` pairs. In total time the baseline took `1511.656s` and the candidate `1587.339s`, `+5.0%`.

| Cross-owner task | Round 1 | Round 2 | Round 3 | Median ratio |
| --- | ---: | ---: | ---: | ---: |
| Composite native and embedded host | `0.646` | `1.515` | `0.706` | `0.706` |
| Copy, layout, accessibility | `2.093` | `0.885` | `2.497` | `2.093` |
| Visible state across several layers | `0.575` | `0.948` | `0.900` | `0.900` |
| Visible state of an ordinary CLI | `0.659` | `0.883` | `1.098` | `0.883` |
| Fixing a known rejection | `0.807` | `1.442` | `1.000` | `1.000` |
| Static artifacts only, nothing executed | `1.146` | `1.296` | `3.190` | `1.296` |
| Unknown backend consumers | `0.928` | `0.452` | `0.584` | `0.584` |

A ratio below `1` means that the candidate was faster. The rule of 1.5 times the interquartile range marks two slow candidate calls: round 3 of copy, layout and accessibility (`2.497`) and round 3 of static artifacts (`3.190`). Total time is `+5.0%` with both and `-7.1%` without them. An earlier run on a nearly final candidate had taken `+52.3%` time. That was not reproduced, and this round does not show a stable speedup either. What the data support: the answers are shorter, quality leans in favor of the candidate with a size confounded by the A/B position bias, and end-to-end time still varies a lot.

The separate group of tasks on design quality was not run again. It offers only a signal from that nearly final candidate: of 4 pairs the candidate won `3` and the baseline `1`. Its results are not bound to the candidate manifest above.

### Routing evaluation

The private bank of 12 routing tasks has SHA-256 `999e99fdd0077d06e33c8ca22265b4e05b9783b577e660c6a1b61bd45215e29f`. The grader is `claude-haiku-4-5`.

*The source register finds this section by its original wording: "基线与候选各完成 10 轮有效观测" (baseline and candidate each completed 10 valid rounds).*

- Both sides scored `11/12` in each of their 10 rounds, `110/120` in total, with `error=0` and `frozen_drift=0`, and no `newly_failed` or `newly_passed`.
- The only constant mismatch is a task that expects the design of a pure CLI user experience to go to `product-ui-ux-design`. Baseline and candidate both chose `terminal-cli-dev` in `10/10` rounds. An expectation of one owner cannot express a combination of design judgment and terminal mechanics, and it conflicts with the committed contract case for ordinary CLIs.
- This round measured neither a gain nor a new regression in routing. An independent check by Codex put this down to an ambiguity in the benchmark and not to a regression; that opinion is only supporting. The remaining risk is that routing to the terminal skill alone misses the design intent, the acceptance conditions and the final design verdict. A later step should let the grader express a main owner and supporting owners, or narrow the wording of this task.

The 20 raw reports, the frozen bank and the record of the independent check are in the maintainer's workspace under `.work/evals/uiux-exact-final-20260829/routing/` and not in the shared repository.

### The shared routing-bank gate

CI first reported `impact_chain_bank_evidence_missing` for `terminal-cli-dev/SKILL.md`, which already had a bank locator of its own. Following the call path showed that every changed skill description needs evidence from the routing bank, while the index of owner rows covers only the skills the impact chain (the check for a register row) can select. Also, when only the description of another skill changed and no register row was written, the script that calls the gate did not run it.

- **Before the fix:** A20 (one valid piece of evidence) exited `1`, expected `0`. A21 (no register row) exited `0`, expected `1`.
- **After the fix:** self-adjudication A1 to A23 all pass. A20 and A21 close these two directions. A22 rejects one row used as evidence for two owners. A23 shows that `impact_chain_evidence_missing_file` rejects an outdated or misspelled exact owner path first.
- **Mutation:** relaxing the uniqueness condition from `candidate_names == [owner]` to `candidate_names.include?(owner)` turns A22 alone red. After restoring it, the file's SHA-256 is again `f88bb0695672a31221bc08a7e4242d301038cbf3dcb211533a03c5589e9e7478` and the focused suite passes.
- **Compatibility:** round-attribution passes, including Leg M, a body-only change to an owner outside the impact chain. The verdict differential, which runs the old and the new gate on 64 points of input and compares their verdicts, shows only the 4 registered historical differences and no new one. The reference-script suite passes.
- **Challenge:** Kimi's login and short calls worked, but both formal packets, 42,594 and 10,508 bytes, ended in a structured `timeout`, which does not count as a pass. The Codex fallback first raised two hypotheses, which this record does not describe. A23 for one and the call path for the other showed that the gate fails before it parses the bank, so neither can be reproduced. The second review, bound to the final gate and test diff, returned `passed` with no findings; its result file has SHA-256 `f40136f61050a5ca2a33f28af899b9926c68ae8fd1021d70caeddc284b02e58a`. It is still a repeat review within the OpenAI model family, and its read-only sandbox could not create test fixtures. The limited independence is recorded as remaining risk, and the evidence that the tests pass is the local suite run, not the model's conclusion.

## Verification matrix before completion

| Layer | Command | Final result |
| --- | --- | --- |
| Focused contract | `bash skills/skill-extraction-workflow/scripts/test_uiux_delivery_contract.sh` | Exit `0`, `uiux_delivery_contract_ok` |
| Loading budget | `bash skills/skill-extraction-workflow/scripts/test_uiux_loading_budget.sh` | Exit `0`; ordinary direct path `58,860 B`, old default `65,400 B`, specialized combination `70,655 B` |
| Obligations closed | `obligation-ledger.py audit ...`, `test_obligation_ledger.sh` | `1240` rows, `unresolved=0`; focused tests exit `0` (see the correction below) |
| Register lifecycle | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_source_register_lifecycle.sh` | Passed in both heavy-lane runs |
| Locator resolution and wiring | `test_register_firing_path_resolution.sh`, `test_register_firing_path_wiring.sh` | Passed in the fast and the heavy lane respectively |
| Cross-references, test runner | `test_validate_skill_cross_refs.sh`, `test_regression_runner_lanes.sh` | Passed inside `make test` |
| Shared routing-bank gate | `test_impact_chain_self_adjudication.sh`, `test_impact_chain_round_attribution.sh`, `test_impact_chain_gate_verdict_differential.sh`, `test_check_ccl_impact_chain_refscripts.sh` | All exit `0`; self-adjudication A1 to A23 pass; no unexpected change in the 64 differential points |
| Quick gates | `bash skills/skill-extraction-workflow/scripts/check-ccl-skills.sh .`, `git diff --check` | Both exit `0` |
| Full local run | `uv run --with pyyaml --with pytest make test` | Exit `0`. The first plain `make test` failed because this machine lacked `PyYAML` and `pytest`, not because of the candidate |
| Heavy regressions | `bash skills/skill-extraction-workflow/scripts/test_check_ccl_regressions.sh --heavy-only` | The final candidate exits `0` with all 8 suites passing. An earlier candidate failed twice under parallel load, both times only in the differential suite, which passed when run alone. The final serial run, with the machine to itself, did not reproduce it; the cause is not recorded |
| Public content | `python3 scripts/check-public-sanitization.py .` | Exit `0`, `public_sanitization_ok` |

> **Correction:** the row on closed obligations was wrong for a while after it was written. A later change of meaning on the branch altered two target sentences (`skills/llm-inference-integration/SKILL.md` gained `you must`), and `audit` exited 1 with `CARRIER_COMPOSITE_NOT_UNIQUE … count=0`. The round that fixed the review findings updated two rows of the mapping, regenerated the ledger and ran it again: `audit_ok domain=50 rows=1240 unresolved=0`. CI now covers this kind of drift. `test_obligation_ledger_repo_audit.sh` (heavy lane, required in CI by `--full`) repeats the audit on the real repository with the base SHA pinned in the ledger's header, so later drift turns CI red.

## Limits of the evidence

- The existing client code consulted for this work proves only that static source, test files and CI wiring exist. This round obtained no real rendering, device run, test execution or production metric from them.
- The difference in context size can be recomputed from byte counts. The Kimi and Codex comparison supports only a signal about answer quality on this task bank. The direction of the time difference changes with task and round, so it says nothing general about model latency, human involvement or real design results.
- Passing locally is not passing in CI. The final report must list every check that did not run.
