# Batch 2: can anything be deleted?

## Result

Two long rules of the largest entry page were tested by deleting them and asking a model what it must produce at a *closeout*, the end of a task, when the records the rules require have to exist. **Lines 106 and 107 of `skills/skill-extraction-workflow/SKILL.md` both carry weight and stay.** Nothing was deleted.

This is the third version of the result. The first two were wrong and are [described below](#the-two-withdrawn-versions).

What this does not show: that the file has nothing to delete. **Two** of the 104 bullets of at least 400 bytes were tested, at **one** decision point, the closeout. What is established is that these two rules stay and that a usable method now exists.

## The valid measurement

| Part | How it was done | Why |
| --- | --- | --- |
| Grading standard | An independent reviewer derived nine obligations from the full group of rules and the task. The prompt mentioned neither deletion nor candidates. [`frozen-rubric.md`](evidence/frozen-rubric.md) was committed before any run (`96871383`; the records of the time call it `a82058c`, a hash no longer in the history) | When the author of a change also designs its measurement, the design errors are not random. Nine defects in this round all leaned toward "my change works" |
| Grading | An independent grader decided for each obligation whether the answer asks for it. It accepted any wording and did not see which version of the text (*arm*) an answer came from | A keyword pattern written after reading the new text inherits its words |
| Control | Both candidates were tested in the same experiment, each as the control for the other | "Deleting it does no harm" is a result without a difference. It looks the same as an instrument that detects nothing |

Runs that met each obligation, n=10, two repeats ([raw output](evidence/frozen-rubric-run.txt)):

| Repeat | Line deleted | Obligations that dropped | The other line's obligations |
| --- | --- | --- | --- |
| 1 | 106 | O3 10→0, O4 10→7 | O5 9→8 |
| 1 | 107 | O5 9→1 | O3 and O4 stay at 10 |
| 2 | 106 | O3 10→1, O4 10→0, O2 10→6 | O5 rises 6→10 |
| 2 | 107 | O5 6→4, and O1 10→5, O2 10→6, O4 10→7 | O3 10→9 |

The verdict in both repeats was `LOAD_BEARING` for both lines. In the first repeat the separation is clean. In the second, deleting line 107 lowered its own obligation O5 only from 6 to 4, and the verdict came from the drops in O1, O2 and O4: the script counts a drop of 3 or more in any obligation, although the frozen page speaks of a line's own. **The reading for line 107 is therefore weaker than the one for line 106.**

A limit recorded when the standard was frozen, and not changed afterwards: O3 combines a duty (map a change to both the rules it depends on and the skills that carry it out) with the name of the file for that map, `references/source-register.md`, and its columns, so it cannot tell which of the two went missing. O4 states only a duty and dropped as well, so the conclusion does not depend on O3.

## What it means for the size gate

Batch 1 no longer needed one of its three options once its text came out smaller, but the question stays for later corrections: free the bytes by deleting first (option A), or change the gate (option C). Option A is neither refuted nor delivered. The method works, but these two rules cannot go. Going on means testing more candidates one by one, at about 85 model calls each. **Whether to invest that is the user's decision.**

## The two withdrawn versions

**Version 1: "nothing can be deleted, so 039 was wrong to assume redundancy."** Withdrawn, because the measurement was circular. The script [`deletion_arms.rb`](evidence/deletion_arms.rb) counted words that only one line used, such as `source-register`. Delete the line and the model stops using a word it has not seen. That measures the vanished word and not a worse closeout. The control, line 107, had the same flaw.

| Line | Bytes | Version 1 said (all void) | Reading |
| --- | --- | --- | --- |
| 106, impact chain in both directions | 1936 | Carries weight | 10/10 → 0/10 in both repeats |
| 113, after one missed item, check its immediate neighbors | 597 | Carries weight | Dropped by 6/10 and 5/10 |
| 107, small map of sibling stacks | 859 | Carries weight (used as control) | 9/10 → 0/10 |
| 120, install drift | 924 | Not reproduced | Dropped by 0/10 and 3/10, from a base of only 2/10 and 4/10 |

A gate the author had built made this worse. It demanded that the counted word occur in one line only, which forced circular choices and shut out every other kind of measurement. **An untested assumption about method, turned into a gate, becomes a bias nobody sees.** The demand is right for the control, where a loss must be visible. It is wrong for a candidate, because the same content in another line is exactly the evidence of redundancy.

Three more weaknesses:

| Weakness | Direction |
| --- | --- |
| The model saw an excerpt of 22 lines instead of the 338-line file, so losing one line weighed much more than in reality | Overstates weight |
| Only one decision point | Either way, more likely understates |
| One model, one wording, no random order | Unknown |

An experiment that leans toward a conclusion provides no evidence when it reaches that conclusion. Two claims were withdrawn with it: that 039's assumption of redundancy fails (**not proven**), and the recommendation to loosen the size gate (option C). Using a biased negative result to loosen a gate is the most dangerous direction.

**Version 2: "line 106 is redundant, because line 103 takes over its duty."** Also wrong. It came from reading two answers by eye and seeing `direction(upstream/downstream/sibling)` in them. A format string with those words does not demand what O4 demands: that the map covers at least the implementation skill, the test or review owner and the product workflow owner. The independent grader found that O4 dropped from 10 to 0.

So one question got three answers, depending on how good the method was. Reading by eye felt the most direct, and it was the easiest way to mistake similar wording for a duty.

## How to measure a deletion

1. Grade by what the rule requires, accept any wording, and preferably let someone independent do the grading.
2. Do not demand that a candidate's content is unique. That demand is only for the control.
3. Use the full text, or report the full text and the excerpt side by side.
4. Test one rule at several decision points.

## A free filter for choosing candidates

For each of the 104 long bullets, count how many of its significant words occur nowhere else in the file. The two rules shown to carry weight have 52% (line 106) and 43% (line 107). Nine bullets have **0%**: lines 120, 160, 54, 113, 44, 52, 121, 57 and 197, together 5234 bytes. Two of these (113 and 120) were in the void version 1, which called one of them load-bearing and could not decide the other.

The filter turns guessing into a reasoned choice of what to test. A low share only says that other lines use the same words. It does not show that a duty is redundant.

Version 1 also concluded that the size gate cannot be satisfied on this file and that the real lever is position. Both conclusions rested on the void measurement and have no support now.
