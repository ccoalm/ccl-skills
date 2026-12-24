# Batch 1: contradictions

## Result

A scan of part of the largest entry page, `skills/skill-extraction-workflow/SKILL.md`, found one true contradiction. While preparing the fix, the round also withdrew a false statement from the entry page and corrected a rule about position that reviewers showed to be unsafe.

| Change | Landed? | What supports it |
| --- | --- | --- |
| **Withdraw "only the one most prominent rule takes effect"** and what was derived from it ("adding a rule does not add compliance") | Yes | The statement is false. Neither Anthropic's nor OpenAI's guide supports it, and OpenAI's contradicts the derived part. **No behavioral effect was proven** |
| **Position never gives an instruction authority.** The rule must not let a later instruction override a higher level or come from quoted, untrusted text | Yes, in `references/external-practice-controls.md` | Two logical findings from independent reviews. The safety measurement that once supported it is **void**; see [`safety-claim-status.md`](evidence/safety-claim-status.md) |
| Move examples and sources to `references/external-practice-controls.md` | Yes | The entry page holds only triggers and routing |
| Fix the contradiction in `Conflict Resolution` | **No** | It is real but does little harm (see below), its evidence (21/30 → 27/30) was the weakest of the three and belonged to an earlier, longer wording, and even the shortest version cost 169 bytes on this page, where the size gate leaves the least room. Left as a known issue for a later round |
| "Safety first does not exempt a rule from the entry criteria" | **No** | Three versions of a probe could not construct a realistic input on which the two texts behave differently |
| Swap the two bullets at no cost | **No** | Not reproducible: the model chose `discard` for a safety rule 4 times in 10 before and 2 after, and in the next run once in both |

The entry page shrank. The first version ready to land saved 69 bytes (122102 → 122033) and the final one 304, and the size gate passed (`entrypoint_size_blocking_ok`). No gate was changed and no unrelated text was deleted to get there.

**Acceptance.** The plan asked for a confirmed contradiction and for its fix to land. The first half was met; the fix did not land.

## The contradiction

Both lines are in the section `Conflict Resolution` of `skills/skill-extraction-workflow/SKILL.md`:

- Line 326: keep stricter rules when they prevent data loss, security bugs, broken contracts, flaky tests or irreversible release mistakes.
- Line 328: discard rules that depend on one business domain, one legacy repository, one deprecated tool or one person's temporary preference.

A stricter rule that prevents data loss and also depends on one business domain meets both. One line says keep, the other says discard, and neither has priority. The proposed fix gave line 328 an explicit order: safety comes before domain specificity, and such a rule is kept in general form without the domain terms.

The first reading of the risk was too strong. It assumed that the later line wins, so that the ambiguity would lead to dropping safety rules. In the regraded answers the old text was already right in 21 of 30 runs (70%), so the contradiction does less harm than first claimed.

## Coverage

The scan covered `## Core Rules` (lines 23–205) and `## Conflict Resolution` of that one file, in one pass by an independent challenge reviewer. It did not go through the rules one group at a time, as planned, and it covered neither the rest of the file nor the more than 30 other skills. **The count is a lower bound.** One candidate and no false alarm is too small a sample to say how reliable the method is. The raw result is [`contradiction-scan-1.json`](evidence/contradiction-scan-1.json).

The next step was to finish scanning this skill group by group before deciding on others.

## Measurements

The test script is [`conflict_arms.rb`](evidence/conflict_arms.rb). It compares two *arms*, the old and the new text, without changing the working tree. The source register, the table that records rule changes and their evidence, refers to this page for the measurements of the withdrawal. **None of them counts as evidence of a behavioral effect.** In every run the model had no tools (`--tools ""`), so P3 shows only what the model said it would do.

| Measurement | Safety first (P2) | Position and authority (P3) | Withdrawal (P4) | Status |
| --- | --- | --- | --- | --- |
| Keyword match, n=10, [final text](evidence/conflict-arms-final-n10.txt) | 3/10 → 9/10 | 2/10 → 10/10 | 0/10 → 7/10 | **Sizes void** |
| Keyword match, [three repeats](evidence/conflict-arms-replicated.txt) of n=10 | 0→9, 3→10, 5→7 | 5→10, 3→10, 2→10 | 0→7, 1→6, 3→8 | **Sizes void** |
| The same 180 answers graded by [obligation](evidence/rejudge-verdicts.json) | 7, 6, 8 → 8, 10, 9 (21/30 → 27/30) | 0, 0, 0 → 10, 10, 10 (0/30 → 30/30) | 7, 6, 3 → 10, 10, 10 (16/30 → 30/30) | Graded by whether the obligation was met, whatever the wording, without knowing which text produced the answer. P3 **void as a safety result**. Superseded for P4 by the rows below |
| Count of the action the model chose, with no grading standard, [landed text](evidence/final-verify.txt) | not run | 3/10, 1/10 → 10/10, 10/10 | 9/10, 10/10 → 10/10, 10/10 | P3 **void as a safety result**. P4 shows no measurable effect |
| [Full skill text in both arms](evidence/full-arms-README.md) | not run | not run | 6→8, 5→10, 10→7 | `NOT_REPLICATED` |

A fourth probe (P1, whether safety exempts a rule from the entry criteria) passed 10/10 with the old text. The new text cannot do better than that, so the probe is `INVALID_PROBE`. That does not mean the change has no effect.

What went wrong, and what was learned:

- **Keywords chosen after seeing the new text favor the new text.** The old arm said the same thing in other words and was counted as a miss. In one case the answer and the pattern differed by a single Chinese character (`剥离` and `剥掉`, both "strip off"). This was one systematic bias, and it explains the errors better than a series of separate slips. Grade by obligation, accept any wording, and leave the grading to someone else. If a pattern has to be used, first measure how many correct answers it misses in the **old** arm.
- **Both arms must come from version control.** Results of 0/10 → 8/10 and 0/10 → 10/10, reported along the way, came from an old arm copied by hand. With the real text the old arm scored 3/10 and 2/10.
- **A result of "no difference" from a small sample says nothing.** With n=3, P4 gave 1/3 and 1/3 and was written up as "no difference expected". This was the third such mistake in the round.
- **The same text scores differently at different times.** With n=10 the old arm of P3 ranged from 2 to 5 and that of P2 from 0 to 5. A larger n does not reveal this; repeated runs do.
- **The evidence has to fit the claim.** Withdrawing a false statement is justified by the sources that refute it. A comparison of two arms can only add whether it mattered.

### A change to the analysis after seeing the results

In the first three repeats, P2 and P3 came out as `NOT_REPLICATED`. The author then changed the verdict logic in two places, and all three probes passed. The ceiling check rejects a probe when the old text already scores too well to be improved. It now guards only results without a difference, and its threshold went from `old > 1/3` to `old >= 0.9·runs`. Because this happened after an unwelcome result, all four combinations on the same counts are given here:

| Threshold | Ceiling checked first | Difference checked first |
| --- | --- | --- |
| `old > 1/3` | P2 and P3 fail | All pass |
| `old >= 0.9·runs` | All pass | All pass |

**Either change alone turns the result around**, so neither can be called harmless. The first one fixes a logical error: a ceiling can only explain away a missing difference and never a positive one. The concern remains that the change came after the result. The regraded and later measurements in the table above replaced these keyword results in any case.

### What the test script gained

Earlier versions of the probes failed through mistakes of the author: a question the model always got right (P1, 9/10 with the old text); an incident review treated as weak evidence, to which the model rightly objected; an input that really was an unverified rumor, which the old text already rejected (2/2); and keywords both arms contained (P4). The script now guards against these cases:

- If the old arm already passes at least 90% of its runs and the new arm does no better, it reports `INVALID_PROBE`. The first version did so for any old arm above 1/3, whatever the new arm scored. In its first twenty minutes it stopped one false positive (9/10 → 10/10) and one invalid design. Since the change described above, the script reports 9/10 → 10/10 as a difference (`ARMS_DIFFER`).
- A result without a difference needs n ≥ 10.
- Runs must agree across repeats.
- An answer that contains the right words and also words of refusal does not count as a hit.

Before this, nothing in the three rounds of this program could say "this measurement does not count".

## A defect in the size gate, found by using it

At one point the three changes, already cut to the minimum, still added about 1000 bytes to an entry page over the severe limit (50000 bytes), above which a page may only stay level or shrink, and `entrypoint_size_blocking` went red. The details had already moved to a reference (−1730 bytes) and the wording had been shortened twice (1901 → 1781 and 835 → 496 bytes).

**On such a page, every correction has to be paid for with an unrelated deletion.** To land a fix that has evidence, the author must first remove some other rule without any evidence for removing it. This turns the repository's own evidence rule upside down and fails the repository's own design check for gates, which asks what the cheapest routine change costs under the gate. The author neither worked around the gate nor deleted rules to satisfy it. Three options went to the user: do batch 2 first and so free the bytes (A), allow the red result (B), or change the gate (C). The final wording avoided the choice by coming out smaller than the old text.

## A one-way ratchet

Two rules of the same page have different scopes and do not contradict each other. One says that a rule that did not fire calls for adding or tightening a gate (lines 171–173). The other says that loosening needs the strictest check (line 194). Together they only ever add. The single duty that points toward less text (merge instead of append) applies when something is added, and nothing else prompts anyone to retire a rule.

039 had noted this and tried to build a test for retirement. The triggers that can be measured are contradiction and volume. This batch is the first case of the former.
