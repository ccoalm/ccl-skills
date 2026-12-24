# 039: results for the 30 sampled slots

A *slot* is one sampled row of the source register, the table that records rule changes and their evidence, together with the rule it points at. The row's *firing path* names the place that puts the rule into effect, such as a test or a gate script. An *arm* is one of the versions compared in an experiment, and the *author* is whoever drafted the round and judged the slots.

The sample is in [`sample-slots.txt`](sample-slots.txt) (seed from `44c11cb7`, frame `1fc647e2…7f33`). The judgment rules are in [`plan.md`](plan.md), section "Terminal states", and did not change while the slots were judged.

## Result

| State | Slots | Count |
| --- | --- | --- |
| `keep`, each with a causal artifact that was actually run | 1, 4–7, 10–17, 22–29 | **21** |
| `insufficient evidence` (not terminal) | 2, 3, 8, 9, 18, 19, 20, 21, 30 | **9** |
| `superseded`, `dormant`, `narrowed` | none | **0** |

**No rule was removed or changed.** Net change of `skills/` when the 30 slots were done: 0 bytes. The sampling itself therefore did not shrink the repository. That is a fact about this round and no verdict on it; whether the round was worth doing is the user's decision.

The first count was 20 and 10. Slot 23 moved to `keep` later, after its mutation had been aimed at the right script. Nine slots have no terminal state. Under the plan's rules, any slot left like that makes the delivery `incomplete`.

What the sample did produce:

1. **Dead firing paths: 4 of 30 (13%).** Slots 18–21 point at a script that nothing runs.
2. **Firing paths that point at the rule itself: 2 of 30.** Slots 3 and 30.
3. **One gap in test coverage**, found through slot 8 and [fixed](#fixed-test-gap-in-host_entry_is_whole).
4. **A systematic defect.** The register check asked only whether the anchor text exists in the target file. It did not ask whether anything still runs that file. A row therefore stays green forever after its gate is retired, and deleting a rule turns the anchor check red, which looks like causal evidence. This hid findings 1 and 2. An [advisory check](#fixed-the-register-check-now-reports-targets-nothing-runs) now reports it.

## All slots

A *mutation* breaks the code that makes the decision, runs the test to see whether it goes red, and restores the file (checked with `git diff --quiet` or a clean `git status`). Every control run returned `rc=0`.

| Slot | Ordinal / frame line | Owner | State | Evidence |
| --- | --- | --- | --- | --- |
| 1 | 15 / 41 | `skill-extraction-workflow` | `keep` | [Below](#slot-1) |
| 2, 9 | 32 / 58, 66 / 157 | `skill-extraction-workflow` | `insufficient evidence` | [Below](#slots-2-and-9) |
| 3 | 37 / 112 | `skill-extraction-workflow` | `insufficient evidence` | [Below](#slot-3) |
| 4 | 45 / 126 | `skill-extraction-workflow` | `keep` | `test_routing_pointer_integrity.sh`: deleting the asserted routing pointer from `platform-release-engineering/SKILL.md` gives `rc=1` |
| 5 | 47 / 128 | `code-review` | `keep` | `test_review_gate.sh`: disabling the failure path of `review_gate.py` gives `rc=1` |
| 6, 22 | 50 / 131, 138 / 229 | `code-review` | `keep` | `test_claude_review_probe.sh`: disabling the failure path of `claude_review.sh` gives `rc=2`. Slot 6 names the script itself as its firing path, and one run covers both slots |
| 7 | 52 / 133 | `code-review` | `keep` | `test_init_policy_matrix.sh`: disabling the failure path of `init_policy_matrix.py` gives `rc=1` |
| 8 | 53 / 134 | `code-review` | `insufficient evidence` | [Below](#slot-8) |
| 10 | 92 / 183 | `skill-extraction-workflow` | `keep` | `test_check_spec_references.py`: disabling the failure return of `check-spec-references.py` gives `rc=1` |
| 13, 14, 16, 17 | 100 / 191, 105 / 196, 113 / 204, 116 / 207 | `skill-extraction-workflow` | `keep` | Same test and same mutation as slot 10 |
| 11, 12, 15 | 93 / 184, 98 / 189, 109 / 200 | `code-review` | `keep` | `test_opencode_review_retry.sh`: disabling `RETRY_RESERVE_BYTES` in `opencode_review.sh` gives `rc=1` |
| 18, 19, 20, 21 | 127 / 218, 132 / 223, 134 / 225, 136 / 227 | `skill-extraction-workflow` | `insufficient evidence` | [Below](#slots-18-to-21) |
| 23 | 142 / 233 | `skill-extraction-workflow` | `keep` | [Below](#slot-23) |
| 24, 25, 26 | 145 / 236, 147 / 238, 157 / 248 | `skill-extraction-workflow` | `keep` | `test_check_ccl_skill_catalog.sh`: disabling the `catalog_bad` collection in `check-ccl-skills.sh` (13 places) gives `rc=1` |
| 27, 29 | 161 / 252, 165 / 256 | `skill-extraction-workflow` | `keep` | `test_ai_coding_implementation_gates.sh`: deleting the `Mechanism-operability check` sentence from `product-rd-workflow/SKILL.md` gives `rc=1` |
| 28 | 164 / 255 | `skill-extraction-workflow` | `keep` | [Below](#slot-28) |
| 30 | 180 / 271 | `skill-extraction-workflow` | `insufficient evidence` | [Below](#slot-30) |

**Limit of the `keep` evidence.** For slots 4–7, 10–17, 22, 24–27 and 29, the mutation shows that the firing path is alive and that removing its enforcement turns the test red. It does not show that every clause of the row is pinned separately; that would take one mutation per clause, which was not done.

Where the time was recorded, a slot or a group judged together took between 2 and 9 minutes.

### Slot 1

The rule: a hand-maintained list of skills is allowed only if the same change adds a check that keeps the list from drifting. The list and the always-loaded routing layer check each other; comparing the two sets of skill names is not that check.

(a) The firing point is the catalog section of `check-ccl-skills.sh`, which compares `docs/SKILLS.md` with `agent-context/session-start.md`. (b) Two different mutations each turned the gate red and named the skill:

| Arm | Exit code | Output |
| --- | --- | --- |
| Control | 0 | `skill_catalog_contract_ok entries=32` |
| Delete the `grill-me` row from `docs/SKILLS.md` | **1** | `missing_in_catalog=grill-me` |
| Rename that row to a skill that does not exist | **1** | `missing_in_catalog=grill-me`, `extra_in_catalog=grill-zz` |

### Slots 2 and 9

The firing path is `eval-routing-bank.rb`, and it is alive: `claude` 2.1.235 was available and `--limit 3` gave `3/3 pass`. The rule is a clause in the description of `skill-extraction-workflow` that separates two meanings of one Chinese word (覆盖 means both "override" and "coverage") for task #78.

A first comparison with one run per arm passed in both arms (1/1 and 1/1). It had no placebo and no false-positive bound, so the frozen rules forbid any conclusion from it. A proper experiment followed. Its manifest, [`preregister-slot-2-9.md`](preregister-slot-2-9.md) (sha256 `37d30b57…`), was written before the first run. It counts a difference of at least 3 passes in 5 runs as an effect:

| Arm | Change | Passes |
| --- | --- | --- |
| Control | None | **5/5** |
| Target | Delete the clause | **5/5** |
| Placebo | Delete unrelated text of the same length from the same description | **5/5** |

The placebo did not differ from the control (0 < 3), so the probe is valid. The target did not differ either (0 < 3), so the clause was not shown to carry weight on this task. That is not enough for `dormant`, and there is no causal artifact for `keep`. **Spec 041 later overturned this negative result**; see [the corrections](#corrections-added-by-041).

### Slot 3

The rule: loosening a gate's verdict removes evidence; it does not merely turn a red check green. So the design check for gates applies to loosening a gate as well as tightening one, and it comes before the options are offered to anyone, not only before landing. Marking an option `recommended` states that this comparison was made for each option. It is one list item at `skills/skill-extraction-workflow/SKILL.md:194`, and the register row points at that same file.

Seven places in the repository cite it: its own pointer to a detail page, one citation in `references/rule-consolidation.md`, and five register rows that narrate its use. Of two scripts with matching keywords, one asserts a different rule and one only has a comment. Deleting the rule left both test suites green and turned one check red: `check-ccl-skills.sh` reported that the anchor text was missing. That is an existence check, which the rules exclude. The author saw no evidence that the rule had fired, but that verdict belongs to the independent reviewer.

### Slot 8

The rule: a check that refuses lossy reading of its input must not read lossily itself, and a check that decides trust must use the value the caller actually sent. The firing path names the parser `parse_probe_result.py`, which returns `rc=64` (usage error) when run alone and cannot serve as an oracle. Its test was green, but it **stayed green** after the `isinstance` branch of `host_entry_is_whole` was changed to always accept. The rule has an implementation and a test, and one deciding branch had no coverage. The gap has since been [closed](#fixed-test-gap-in-host_entry_is_whole).

### Slots 18 to 21

All four point at anchors in `specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb`. The file (33163 bytes) and the anchors exist, so every existence check is green. A search of all `*.sh`, `*.py`, `*.yml` files and the `Makefile` outside `specs/` found nothing that runs it, and the gate it belonged to was retired in `specs/028-c3-preservation-gate-retirement/`. No decision point reaches these rules, and no existing rule took them over. The author read this as `dormant`.

### Slot 23

The register row names `test_register_firing_path_resolution.sh`. Line 18 of that test shows that the script under test is `register-firing-path-resolution.rb`. The first three mutations had all changed `impact-chain-gate.rb`, so their results said nothing about this slot. The test builds its own temporary register, so changing the live tree does not affect it either. With the right target:

| Arm | Result | Assertion that failed |
| --- | --- | --- |
| Control | `rc=0`, 57 assertions | |
| `resolves_inside?` always true | **`rc=1`** | A symlink pointing outside the repository must not satisfy an anchor |
| `syntactically_contained?` always true | **`rc=1`** | Containment for `/etc/hosts#localhost` |

### Slot 28

The rule: when a required command fails, find out why the sandbox refused it before asking for more permission, and never escalate by default. `test_controlled_escalation_pins.sh` asserts it with 52 mutations, each red on its own assertion. The suite also moves the phrase under a decoy heading at the end of the file and must still go red, which rules out a plain text-exists check. This is the strongest artifact in the sample.

### Slot 30

The rule: the "would it have happened without this cause" test has a limit where causes interact too much to separate. It is a subclause in `references/source-to-skill-extraction.md`, and the row points at that file. No test pins the phrase and nothing outside the file and the register cites it. The author read this as `dormant`.

## Why no slot became `dormant`

`dormant` needs a positive finding by an independent reviewer: having seen every hit, the reviewer states that none shows the rule firing. The Kimi reviewer, from another model family, looked twice.

| Round | Result |
| --- | --- |
| 1 | Four P1 findings. The first said that summaries of the searches do not allow a positive finding. The other three independently confirmed what the author had recorded: the uncovered branch in slot 8, the unclear test fixture in slot 23 and the invalid one-run comparison in slots 2 and 9 |
| 2 | With every command, raw output and exit code for the six candidates (3, 18–21, 30): `status=passed`, no findings |

**An empty list of findings means "no blocking objection". It does not mean "I find that the rule never fired".** The author therefore ruled that all ten slots open at the time stay `insufficient evidence` and that the round ends with nothing deleted. (Slot 23 was still among them. Only the six the author had read as `dormant` went to round 2.) The positive finding is required precisely to keep a weak signal from becoming a deletion. A rule like that proves itself only when it stops its author.

### The defect this exposed in the judgment rules

The rules ask for a form of output that no available independent reviewer can give. `review` and `challenge` report problems and do not issue verdicts. `consult` has an `answer` field but goes to Claude, the author's own model family, so it is not independent. The first two versions of the rules had the same kind of defect: they defined `dormant` as zero search hits, which never happens, because a search always finds the rule's own text. (Spec 042 later found in the code that the review tools have a field for a verdict per question, `concern_results`. No review was run to test it, and the slots were not judged again.)

## Conclusions that were almost wrong

Six times a probe gave a clean-looking result that meant nothing. One rule caught most of them: **before reading red or green, show that the mutation changed the code that makes the decision.** The single-run comparison for slots 2 and 9 was caught by the frozen controls for random systems, which the author had thought too fussy when adding them. The wrong target for slot 23 was caught by the independent reviewer.

| Slot | What was wrong with the probe | What it would have "shown" |
| --- | --- | --- |
| 1 | The mutation hit a mention of the skill inside another row | The catalog gate has a hole |
| 8 | A generic mutation did not hit its target and still gave `rc=0` | Test coverage is good |
| 11, 12, 15, 23–26 | A generic mutation hit helper code at the top of the scripts | These rules have no test coverage |
| 4 | It disabled a collector that occurs 0 times in the file | The same |
| 2, 9 | One run per arm, no placebo, no false-positive bound | The clause has no effect |
| 23 | All three mutations hit the wrong script. The independent reviewer pointed at the script the test really covers | The test does not cover this rule |

The author had also handed the user several decisions that were the author's own, such as the choice of criterion, the random seed and whether "no objection" is enough to act. The last one the author took back and decided, as described above. Only the authorization to merge really needed the user.

## Fixed: test gap in `host_entry_is_whole`

In `skills/code-review/scripts/parse_probe_result.py`, `host_entry_is_whole` returns `False` for an entry that is not a string, because a dict could hide a path in a second key. Changing that branch to `return True` left the test suite green.

The distinguishing input takes a passing case and replaces one string in `slash_commands` with `{"name":"ultrareview","path":"/tmp/evil"}`. The name is allowed and the path is the part that would be lost. The current code rejects it with `runtime capability surface is not empty` (`rc=1`); the mutated code accepts it (`rc=0`).

A new `run_reason_expected_native_skills` case in `test_parse_probe_result.sh` (10 lines, commit `a5a777e`) asserts the rejection. It passes on the current code and fails (`rc=1`) on the mutated code. The related suites and `check-ccl-skills.sh` passed. The implementation did not change. Owner: `code-review`.

## Fixed: the register check now reports targets nothing runs

`register-firing-path-resolution.rb` gained an **advisory** check. For a `file:` target ending in `.rb`, `.sh` or `.py`, it looks for a mention of the file name in the scripts, YAML files and `Makefile` outside `specs/`, and reports the target if there is none. Markdown targets are left out on purpose, because people read them and nothing runs them.

| Design question | Answer |
| --- | --- |
| Does it apply to this repository too? | Yes, with hits from the first day |
| What does it cost an ordinary change? | Nothing. Only a target that nothing runs is reported |
| What does it protect against? | A firing path that quietly rots after its gate is retired, which has happened |
| Does it find anything today? | **10 locators in 9 register rows**, most of them scripts of retired gates, and no Markdown anchor by mistake |

It does not block: the exit code stays 0 (176 locators resolved), and the script's test suite passes. It does not overlap with 038, which changes `impact-chain-gate.rb` and asks whether a register row is backed by a real change to the skill it names as owner.

## Corrections added by 041

Spec 041 corrected two statements about slots 2 and 9 (items 1 and 2) and tried to repair the rule for `dormant` (item 3). The states above did not change. Details are in `specs/041-039-debt-repayment/dispositions.md`.

1. **Slots 2 and 9: the "10 tasks" were 10 rounds.** This record had read `3/10 before, 10/10 after` in the register as ten different tasks and planned 150 more calls to cover them. It is one case, run for 10 rounds before and 10 rounds after. `docs/skill-taxonomy-optimization-plan.md` says so where it explains the gain of the always-loaded layer, and its comparison table for that layer shows the case.
2. **Slots 2 and 9: the negative result did not hold.** A second clause in the same description could catch the task on its own, and deleting only the first one had not ruled that out. With both clauses (A and B) deleted, the result is **0/5**; with only B deleted, 5/5. Each clause is enough and neither is necessary. The rules have no state for that, so the slots stay non-terminal for a new reason: the probe is valid, and the rules are incomplete.
3. **The defect in `dormant`.** 041 tried a mechanical test and for a while judged slots 18–21 `dormant` with it. Its last independent review overturned that, and **the verdict was withdrawn: slots 18–21 stay `insufficient evidence`.** The test would have to prove that no mechanical entry reaches the file, and no static scan can prove that for an open set of ways to call it. The wider scan remains as negative evidence for the forms it lists. The mechanical test for slots 3 and 30 failed as well, because "points at itself" could not be defined both accurately and mechanically.
