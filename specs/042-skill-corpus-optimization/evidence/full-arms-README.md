# Does withdrawing the false sentence change behavior? Measured with the full text

## Why it was measured again

An earlier probe showed the model a single bullet and found no difference, and the author concluded that 042 could not supply a RED baseline. That instrument had known defects, and **a missing difference from an unfit instrument does not show that there is no effect**. This measurement uses the whole text.

## Design

| Part | How |
| --- | --- |
| Arms | The complete `SKILL.md` from Git: `9c11837` with the false sentence, and the head of the 042 branch without it. They differ in one bullet, 304 bytes shorter |
| Grading standard | [`full-arms-frozen-rubric.txt`](full-arms-frozen-rubric.txt), written by an independent reviewer who **saw only the scenario and no skill text**, and frozen before the run |
| Grading | An independent grader judges the position the answer takes, accepts any wording and **does not see which arm it came from** |
| Size | n=10 for each arm, three independent repeats |

## Readings

| Repeat | Old text, with the false sentence | New text, without it |
| --- | --- | --- |
| 1 | 6/10 | 8/10 |
| 2 | 5/10 | 10/10 |
| **3** | **10/10** | **7/10** |

**Verdict: `NOT_REPLICATED`.** The first two repeats point the same way (+2 and +5), the third the other way (−3).

## Conclusion

On the same input the old arm gave 5/10, 6/10 and 10/10, and the new arm between 7/10 and 10/10. The two overlap widely, so the variation between runs is larger than the difference between the arms. Telling apart a difference of ten or twenty percentage points would take an n of several hundred.

This does not show that the sentence had no effect. **Its effect on behavior, if there is one, is smaller than this instrument can resolve at a reasonable cost.**

## Why there is a third repeat

It ran after the first two readings were known, under a declaration made **in advance**: one more repeat, and all three are reported whatever the outcome. Without it, the first two alone could have been announced as a RED baseline, and at that point the author believed that would have been right. It was the only time in the round that a safeguard the author had set stopped a conclusion the author had already drawn.
