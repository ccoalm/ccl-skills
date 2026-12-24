# 043: Frozen acceptance criteria for the evidence class `source-refuted`

*The criteria in the first part were fixed and committed before anyone touched `impact-chain-gate.rb`; Git history has the original wording and proves the order.*

The first part is what was frozen. The second part records what was made stricter later and the final decision, which withdrew the expected result of case A.

## Why the criteria came first

This work began because change 042 was refused by the impact-chain gate with `impact_chain_behavior_evidence_missing`. If the party that wants 042 to pass also decides when this work succeeds, the gate is being changed to let one particular change through. The 042 round had already measured that authors judge their own change with a systematic bias toward landing it: the phrases that the scoring looked for favored the new text, a threshold was adjusted after a bad result, and an isolation check was used in a way that proved nothing.

So the criteria were frozen before the gate was changed. They use made-up cases, not the diff of 042. Whether 042 passes is something to observe afterwards; it is not the goal.

## The problem

The gate asks every change to a shared skill for evidence. It had no class for a rule that triggers correctly but says something false.

| Kind of change | Appropriate evidence | Existing class |
| --- | --- | --- |
| Behavior or routing changes | `RED-baseline`: apply a mutation and watch the check turn red | yes |
| Rewording that keeps every obligation | `semantic-control` | yes |
| **A statement is refuted by a primary source and must be withdrawn** | **The refuting source, plus proof that no obligation is lost** | **none** |

A factual correction could then only claim `RED-baseline`, which often cannot be produced because deleting a false statement changes no behavior that can be measured, or be mislabeled `semantic-control`, which the gate refuses because each owner needs at least one RED baseline. **Leaving a false statement in a skill was easier than deleting it.**

## The proposed class: `source-refuted`

It is a different kind of evidence, not an exemption. A row that uses it must meet all four conditions:

1. `observed-failure: no`. The field asks whether the rule failed to work. The withdrawn statement **triggered correctly**; it was just false.
2. The evidence column contains **at least one external primary source** (a URL): the one that refutes the statement.
3. The evidence column contains a pointer that resolves (file path plus anchor) to a **zero-loss map of obligations**, a document that accounts for every obligation in the deleted text, and its target is not empty.
4. The **net change in this round of the text that sets rules in the owner's skill package is ≤ 0 bytes**. Withdrawing a false statement makes the package smaller. This stops someone from bringing in a new rule under the name of a correction.

Condition 4 is a mechanical minimum, not proof: a net deletion can still hide an addition elsewhere. The zero-loss check in review and challenge covers that. This work does not claim that a mechanical check can replace it.

## Frozen acceptance cases

All are synthetic and deterministic, and none calls a model.

| # | Case | Without the class | With the class | What it guards against |
| --- | --- | --- | --- | --- |
| **A** | A diff that withdraws a statement, plus a compliant `source-refuted` row (source URL, zero-loss pointer, net bytes < 0) | **red** | **green** | Shows that the class solves the problem |
| **B** | A **real behavior change** (a new normative rule) labeled `source-refuted` | red | **still red** | The class must not become a general exemption |
| **C** | A `source-refuted` row **without a source URL** | red | **still red** | The evidence requirement is real |
| **D** | A `source-refuted` row **without a zero-loss pointer**, or whose pointer leads to something empty | red | **still red** | The requirement to preserve obligations is real |
| **E** | A `source-refuted` row that says `observed-failure: yes` | red | **still red** | The author may not redefine what the class means |
| **F** | Existing behavior of `RED-baseline`, `semantic-control` and the two `not-required` classes | green or red, as today | **completely unchanged** | No regression |

**The work passes only if all six cases match.** If any one does not, the work is unfinished. It must not be closed as "main goal reached".

## What does not count as a criterion

- **Whether the diff of 042 passes.** It is not in the test set. Observe it afterwards and record it honestly, but it does not decide success.
- For this work itself: its net number of bytes, the number of changed lines, or the number of rounds.

## When to stop

- If any of B to F would have to be loosened to make A green, **stop and hand over the decision**. It would mean that the class has the wrong shape, not that the bar is too high.
- If condition 4 (net change ≤ 0) turns out to block legitimate corrections, for example because a withdrawal has to add a sentence saying why, **stop and hand over the decision**. Do not change the criteria yourself. That would repeat what happened in 042, where a threshold was adjusted after a bad result.

---

# Later changes: only ever stricter

## After the first review and challenge

A challenge is a second review that tries to break the change. Both found that each of the four conditions could be met cheaply on its own, so the class **was** a general way to get an exemption:

| Finding | Attack | What was done |
| --- | --- | --- |
| REVIEW-1 | One owner has a compliant withdrawal and a `semantic-control` row for a real behavior change. `any?` satisfied the minimum for the owner, and the behavior change came along for free | `source-refuted` can meet the minimum only if **every** row of that owner has this class, not counting rows of the two `not-required` classes; a `RED-baseline` row still meets the minimum as before |
| CHALLENGE-1 | Delete unrelated text to get net bytes below zero, add a new rule, cite any URL, and point to an anchor that does not exist in `README.md`. The code only checked that the file existed and was not empty | (1) Condition 4 became: **this round may add no normative rule line**, using the test by which the gate already recognizes a line that states a rule. (2) The **anchor** of the zero-loss pointer must resolve |

As a consequence, a withdrawal must be a **pure deletion**, and any explanation goes into a file under `references/`. (The later version of condition 4 allows no added line in any file of the package, so such an explanation cannot be part of the same round.) The new condition correctly refused the original fixture of case A, which withdrew the statement by rewording it, so the fixture became a pure deletion. A pure deletion has no added line to point at, so the class needs **no firing path** (the pointer to the changed line where a rule takes effect), like the two `not-required` classes.

Two cases were added. The original six and their expected results did not change.

| # | Case | Expected |
| --- | --- | --- |
| G | Mixed rows: a compliant withdrawal plus an unrelated behavior change | **red** |
| H | An addition offset by a deletion, plus a fake anchor | **red** |

**No criterion was loosened, only made stricter,** and the first reason to stop did not arise.

## After the second review and challenge

Both found that condition 4 was still only an approximation. "No new normative rule line" does not see a changed script, a behavioral instruction that is not a list item, or a rule beginning with `Always`, which that test leaves out on purpose. A change that deleted nothing could pass.

Condition 4 became a structural test for a **pure deletion**: every changed path is a regular `.md` file of that owner; every status is "modified", with nothing added, deleted, renamed or copied and no mode change; and the diff adds 0 lines and deletes more than 0. It no longer depends on wording.

Two regression cases were added: I (a script change that deletes nothing) and J (an `Always` rule that deletes nothing). That made ten cases, **and the expected results of the original six had still not changed**.

This was the third time that a check approximated the condition instead of testing it. "Pure deletion" has an exact definition, yet the two earlier versions had guessed at it.

# Decision: the class no longer satisfies the RED requirement

The central expectation of the frozen criteria was that a compliant withdrawal turns green. **After seven rounds of independent review, the user withdrew that expectation.**

The rules on when to stop say: if the class turns out to have the wrong shape, stop, hand over the decision, and do not change the criteria yourself. That point came in round seven. The problem was not one badly written condition. The conditions that protected the ability to **clear the RED requirement automatically** had been broken in six versions in a row, and the seventh had not been reviewed:

| Version | Condition | How it was bypassed |
| --- | --- | --- |
| 1 | Net bytes ≤ 0 | An unrelated deletion offsets a new rule |
| 2 | No new normative rule line | A script change, an `Always` rule, no deletion at all |
| 3 | `--name-status` shows only M | A `chmod` also shows as M and counts as 0 lines, so it can ride along with a real deletion |
| 4 | The file exists and is not empty | `../..`, a symlink that leaves the repository, a file read without a size limit |
| 5 | `body.include?(anchor)` | `README.md#a` |
| 6 | All of the above | A well-formed pointer that has nothing to do with the deleted text |
| 7 | Quote the deleted text word for word | Not reviewed |

Review and challenge gave the same advice **twice**: do not let the pointer satisfy the RED requirement until it can be tied to the obligation being withdrawn. In this repository, the same kind of finding coming back in round after round means that the design is wrong and another patch will not help. So the **ability** was removed instead of adding an eighth condition.

**What remains cannot be checked mechanically.** A pointer can lead to a real heading and quote the deleted text exactly. Whether the source really refutes the statement is something only a person can judge.

## What holds now

- The conditions stay as version 7 left them: `observed-failure: no`, a source URL, a pointer that resolves to a heading in a tracked `.md` file, a pure deletion, and every deleted line of substance quoted in the map. They keep the label honest, force the author to write the zero-loss map, and make the error message point to the right remedy.
- **The class no longer satisfies the RED requirement.** A withdrawal still needs a `RED-baseline` row, or the existing manual approval by a named risk owner.
- The expected result of case A changed from green to red. The other fifteen cases kept theirs: B to J above, and six that were added with the later versions.

## What this means for 042

At this point 042 was still blocked and a person had to decide. That is where it stood before 043 began, except that the position now rested on seven rounds of evidence instead of a guess. 042 landed later through PR #34; `specs/042-skill-corpus-optimization/waiver-and-why.md` explains how.
