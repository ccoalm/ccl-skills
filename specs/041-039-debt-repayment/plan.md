# 041: repay two debts of 039

Status: **executed**. The results are in [`dispositions.md`](dispositions.md); the artifacts and their hashes are in [`evidence/`](evidence/). As in 039, the round does not declare itself passed. The user decides whether it was worth doing.

Spec 039 sampled 30 rows of the source register, the table that records rule changes and their evidence, and asked whether each rule should stay. It left nine of these *slots* without a terminal state. A row's *firing path* lists the places (*locators*) that put the rule into effect, and an *arm* is one of the versions compared in an experiment. (Its `plan.md` defines the states, the search protocol and the meaning of `keep` (a) and (b).) Two of the causes were defects of 039 itself. This round took on both, in two batches, at the user's request.

| Item | Value |
| --- | --- |
| Base | `origin/dev` at `ad5f5a6`, which contains all of 039 |
| Batch 1 | Gate design and implementation: replace a condition nobody can meet with one a machine can decide |
| Batch 2 | A measurement that completes the evidence. No gate changes |
| Direction | The user chose to remove or redefine the unreachable condition |

## What came out differently from the design

- **Batch 2 landed in a cell the preregistered table gets wrong.** Control, delete A and delete B each passed 5/5; delete A+B passed 0/5. The first row of the table would read that as `keep`. An independent review overturned the reading with a P1 finding, which was accepted. Slots 2 and 9 stay non-terminal. The table below is therefore wrong in that row, and it is kept as it was frozen.
- **Test D2 of batch 1 failed when it was measured.** It hit 51 of 186 register rows, far more than the two slots it was for, and the narrower version missed one of those two. By the rule set in advance it was neither tuned again nor adopted.
- **Test D1 of batch 1 was withdrawn.** The third review chain showed that a runner can always get past it. `dispositions.md` has the details.
- **No shared gate changed.** Batch 1 used only the advisory check 039 had already added to `register-firing-path-resolution.rb`. A code change would have needed a regression test that is red first; here it is `not-applicable: no code diff`.

## Debt A: a condition no tool can satisfy

039 required `dormant` to be a positive finding by an independent reviewer (its table of terminal states, row 4, and the end of its search protocol). At the time, none of the available reviewers was thought to be able to produce that (spec 042 later found in the code that they have a field for a verdict per question, `concern_results`; no review was run to test it):

| Reviewer | Output | Evidence at the base commit |
| --- | --- | --- |
| Kimi, OpenCode and Codex, `review` and `challenge` | A list of findings | `kimi_review.sh:62`, `opencode_review.sh:170` and `codex_review.sh:54` accept only these two modes |
| Claude, `consult` | Has an `answer` field | Exists only in `claude_review.sh`. It is the author's own model family, so it is not independent, and by design it returns `gate_eligible:false` with rc=2 |

An empty list means "no blocking objection" and does not assert that the rule never fired.

It was the second defect of its kind. The first definition ("zero hits") could not be met because a rule's own text always matches. The second could not be met because no reviewer issues verdicts. When a defect comes back like this, the repository's rule is to ask whether the condition is what really has to hold or only a stand-in for it. This one was a stand-in, so this round replaced the condition instead of building a new kind of reviewer to satisfy it.

## Debt B: the experiment on slots 2 and 9

039 said that its negative result covered one of ten tasks and that 150 more calls were needed. Both statements were wrong.

1. **The 10 are repeated runs of one case.** Register row 58 says `3/10 before, 10/10 after`. That is the case `route-opencode-global-snapshot-audit` (line 79 of `eval/routing-tasks.jsonl`), run 10 times before and 10 times after. `docs/skill-taxonomy-optimization-plan.md` says the same where it explains the gain of the always-loaded layer.
2. **The real gap was a second clause that could hide the effect.** 039 deleted only clause A from the description. Clause B is in the same description:

   | Clause | What it tells the router (exact text in the preregistration) | Origin |
   | --- | --- | --- |
   | A | Check whether an old snapshot in a global install location shadows this repository's skills | The rule of slots 2 and 9. Row 58 credits it with 3/10 → 10/10 |
   | B | Govern the OpenCode project configuration and commands of this repository | Another round (`route-opencode-project-config`, 2/10 → 10/10). It was not yet in the description when the 3/10 baseline was measured |

   B contains the words `OpenCode`, `本仓` (this repository) and `技能仓` (skill repository) and might catch the task alone. So 5/5 without A does not show that A carries no weight. The missing evidence was two more arms with 5 runs each: **10 calls instead of 150.**

## Batch 1: make `dormant` mechanical

This plan calls the new condition "v3" and the two earlier definitions "v1" and "v2". **Spec 042 counts differently**: its "v3" is the positive finding, which is "v2" here.

A slot is `dormant` **if and only if** a frozen script finds that its register row meets one of these tests, with the same result on a second run:

| Test | Condition | Decided by |
| --- | --- | --- |
| D1, unreachable target | For **all** firing-path locators of the row, the target is a `.rb`, `.sh` or `.py` file, and no script, YAML file or `Makefile` outside `specs/` mentions its name | `register-firing-path-resolution.rb` |
| D2, points at itself | For **all** firing-path locators of the row, the target is the file that contains the rule, so nothing outside the rule's own text uses it | A new deterministic check in the same script |

**"All" is a hard condition.** If any locator is neither D1 nor D2, the row may not be judged `dormant` and goes back to the ordered test of 039. The original wording leaves open how to judge a row whose locators are partly D1 and partly D2. The rest of 039's rules stay word for word: the states `superseded`, `narrowed` and `keep`, both conditions of `keep`, the four statistical controls for random systems and the zero-loss table of obligations. The independent reviewer reports findings on the test and its inputs, and is no longer asked for the verdict.

This could look like an author loosening the rules to get the deletions the author wanted. Four safeguards were fixed in advance:

1. Once landed, the test runs on **every** register row and every hit is reported, including rows outside 039's sample and rows the author does not want to delete.
2. It yields a state and never a deletion. That is still decided with 039's zero-loss table, which has to show for each obligation where it went.
3. The old condition was shown to be unreachable, and the user chose to replace it.
4. If D1 and D2 hit nothing, or clearly more than the six candidates of 039, the design has failed. (No number was set for "clearly more".) Report that and do not tune it again.

Seven of the nine open slots belonged to this batch. The expected paths were D1 for slots 18–21 and D2 for slots 3 and 30. Slot 8 goes back to 039's ordered test of the states, for `keep` (b), because `a5a777e` had added the missing test for the function `host_entry_is_whole`. Slots 2 and 9 waited for batch 2.

## Batch 2: two more arms

The manifest [`preregister-slot-2-9-round2.md`](preregister-slot-2-9-round2.md) was committed before the first run. It inherits everything frozen in 039's manifest and adds two arms.

| Item | Frozen value |
| --- | --- |
| Observed | `eval-routing-bank.rb` on the case `route-opencode-global-snapshot-audit` |
| Arms taken from 039 without a rerun | Control 5/5, delete A 5/5, placebo 5/5 |
| New arms | **Delete A+B**, 5 runs. **Delete B**, 5 runs |
| Decision function | In how many of 5 runs the task goes to `skill-extraction-workflow` (`pass_count`) |
| Effect | The text an arm deletes counts as carrying weight only if `pass_count(control) − pass_count(arm) >= 3` |
| False-positive bound | Placebo and control differing by `>= 3` voids the probe. 039 measured 0 |
| Model | The default of `eval-routing-bank.rb`, `claude-haiku-4-5` |

How the results were to be read, fixed before the run (a drop means 3 runs or more; for the last row, this plan originally asked for 5/5 instead, which made no difference to the result):

| A+B deleted | B deleted | Reading | Slots 2 and 9 |
| --- | --- | --- | --- |
| Drops | No drop | A carries the weight and B hid it | `keep` (b) |
| Drops | Drops | B carries the weight, or A and B back each other up | `superseded`, with a zero-loss table |
| No drop | any | Neither carries weight for this case | Judge again as `narrowed` or `superseded`, and record that the claim of row 58 no longer holds for the current description. This record does not authorize a deletion |

**The first row is the defective one**: two clauses that are each sufficient give the same pattern.

The probe says something only about this one case, this grader and this version of the description. It neither confirms nor refutes what the register measured on the older description.

## Gates and completion

- A change to a shared gate goes through `feature-risk-router` as `shared-gate`, and what that requires is done before the change lands.
- An independent review and a challenge cover the implementation diff, and every finding is answered. The implementer's own review is recorded before them.
- A change to the decision in `register-firing-path-resolution.rb` needs a deterministic regression test that was seen RED before the change. Batch 2 changes no code.
- The round's two register rows follow the attribution rules of 038.
- The delivery is complete when the batch 1 test has landed and has run over the whole register with all hits reported, each of the seven slots has a terminal or an explicit non-terminal state, the two arms have run as preregistered and give a terminal state under the frozen reading rules, and the two wrong entries in 039 are corrected in place.
