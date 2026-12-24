# How 042 landed: the gate is green, but not because of this change

**Read this first, or the green result will be misread.** The `impact-chain` gate requires at least one `RED-baseline` row for any package whose change goes beyond wording. It passes, and the row that satisfies it belongs to something else: 043 had not registered `test_impact_chain_source_refuted.sh` in a CI lane, CI caught it (`regression-fast` and `regression-heavy` both red, `test_*.sh not registered`), and this round fixed it. Removing the registration turns both lanes red, which is a genuine RED baseline.

**The evidence for the withdrawn sentence did not change.** With the full text in both arms, an independent frozen standard, blind grading and three repeats, the result is `NOT_REPLICATED`.

The user had already granted a waiver before the gate turned green. The gate no longer needs it, but the facts it records still hold.

## The waiver

| Item | Content |
| --- | --- |
| Gate | `impact_chain_behavior_evidence_missing`: a package change beyond wording needs at least one `RED-baseline` row |
| Granted by | The owner of the repository, by explicit instruction |
| What the register row says | `behavioral-evidence: semantic-control; observed-failure: no`. It does not claim a RED baseline |
| Why there is no RED baseline | Three repeats, `NOT_REPLICATED`. The variation between runs is larger than the difference between the arms |
| Accepted risk | Content was removed. If the sentence did carry weight in some case nobody probed, that effect is lost without notice. Against this stand two vendor sources that refute the sentence, a check that every obligation survives, and an entry page that is 304 bytes smaller |
| Lasting consequence | The register permanently records this round as "evidence below the bar, waived by a person". A later pull request cannot change that |

## What was measured

A first probe that showed only one bullet found no difference. That instrument had known defects, and a missing difference from an unfit instrument does not show that there is no effect. The measurement was repeated with the full `SKILL.md`:

| Repeat | Old text, with the false sentence | New text, without it |
| --- | --- | --- |
| 1 | 6/10 | 8/10 |
| 2 | 5/10 | 10/10 |
| 3 | **10/10** | **7/10** |

**The effect, if there is one, is smaller than this instrument can resolve at a reasonable cost.** Telling apart a difference of ten or twenty percentage points would take an n of several hundred. The third repeat ran only after the author had declared "one more, and all three get reported whatever it says". Without that declaration, the first two could have been presented as a RED baseline. Data and method: [`evidence/full-arms-README.md`](evidence/full-arms-README.md).

## Why it still should land

The removed sentence said that only the one most prominent rule takes effect. Neither Anthropic's nor OpenAI's guide supports it, and OpenAI's contradicts what was derived from it. **What justifies a factual correction is the source that refutes the statement.** The gate asked for the wrong kind of evidence, and 043 reached the same conclusion independently.

## Why the author did not change the gate

Before the waiver, everything else was green and this one condition blocked the change. The author's judgment had leaned toward landing the change several times in this round: keywords that favored the new text, a threshold adjusted after an unwelcome result, a circular check, and an ineffective swap that was almost adopted. **Whoever is stopped by a gate should not redesign that gate**, just as the author of a change should not design its measurement.

The gate was also not simply wrong. It demands evidence for removing content, which is what this repository has most reason to fear. An exemption for pure deletions would be a loosening, and loosening needs the strictest check because it never turns anything red.

Until the waiver, the false sentence stayed in the skill for longer than it should have. That cost less than weakening a gate that protects every removal in the repository.

## The gap, handed to a round that works only on the gate

The kind of evidence should fit the kind of claim:

| Claim | Fitting evidence | Did the gate know it? |
| --- | --- | --- |
| Behavior or routing changes | `RED-baseline`: apply a mutation and see it go red | Yes |
| New wording, same obligations | `semantic-control` | Yes |
| **A statement is false and has to go** | **A source that refutes it, and proof that every obligation survives** | **No** |

The suggestion was a `source-refuted` class with a real bar: cite the refuting source in the row and map every obligation. Its own RED baseline needs no model, because a factual correction must go red without the class and green with it. `specs/043-evidence-class-source-refuted/` took this up.

It is the third gap of the same kind, after 039's missing state for mutual backup and the four defects in 041. The question to ask is how these lists of classes are drawn up. Adding one more cell does not answer it.
