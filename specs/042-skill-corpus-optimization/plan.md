# 042: optimize the skill texts

Status: batches 1 and 2 are done ([batch 1](batch-1-result.md), [batch 2](batch-2-result.md)). There is no result for batch 3 in this folder, and no record of why. [`waiver-and-why.md`](waiver-and-why.md) explains how the change came to land. The round does not declare itself passed.

## Goal

The skills should stay useful and not sink under their own rules.

Spec 039 had measured the problem: 12.9 lines added to `skills/` for every line deleted, two packages about process (extraction and review) holding 40.5% of all text, and 22 of 29 rounds spent on the process itself. (A *round* is one piece of work with its own folder under `specs/`.) **Between 039's base and the start of this round, `skills/` changed by +1489 / −53, or 28:1.** During three rounds meant to shrink the texts, they grew twice as fast as before.

**What counts here:** every batch makes at least one real change to the texts (merge, delete or move), and every change comes with a check that can go red. If a batch finds nothing to change, it says that this lever does not pay off here. That is a result too.

**What this round does not do:** build another device that rules on whether a rule should be retired. Three rounds had shown that this interrogates old rules and does not measure effects.

## What the design rests on

Each of these three mechanisms needs its own remedy. The older claim that "only the one most prominent rule takes effect" is not among them. Neither vendor guide supports it, OpenAI's guide contradicts what was derived from it ("adding a rule does not add compliance"), and this round withdrew it from `skill-extraction-workflow`.

| # | Mechanism | Source | Remedy |
| --- | --- | --- | --- |
| 1 | **Conflict.** Contradicting instructions tend to be settled by position, and the later one wins. The first thing to check when behavior is wrong is whether instructions contradict each other | OpenAI, GPT-4.1 and GPT-5.1 prompting guides | Find contradictions and remove them |
| 2 | **Volume.** Every token uses up a limited attention budget. Long contexts degrade every model, only to different degrees | Anthropic, *Effective context engineering for AI agents* | Keep the smallest set that carries the signal, at the right level of detail. Brittle hard-coded if-else rules and empty generalities are both named as failures |
| 3 | **Position.** The start and the end are read and the middle is lost. In a long context, instructions work best at both ends | OpenAI, GPT-4.1 prompting guide | Put a key rule where it has to fire. A rule in the middle of a deep reference will not |

A separate fact: the more constraints there are, the less often a model meets all of them. In the RECAST benchmark the best model met all of them less than half the time (Gemini-2.5-Pro, average HSR 39.75%). Requirements that must hold together therefore cannot rely on separate sentences in one text. The repository already had that rule.

## Levers, in order

1. **Contradictions (the main lever).** Both vendors put this first in debugging. This repository, with more than 30 skills, 186 register rows and three rounds of corrections, had never checked for contradictions in meaning; `eval-routing` only checks for colliding triggers. It also supplies the test for retiring a rule that 039 could not find. "These two rules contradict each other" is a relation between two rules that can be shown positively. It needs no proof of a negative, no vocabulary of firing paths and no theory of terminal states. Once it is confirmed, the only options are to merge the two or to delete one.
2. **Volume.** The entry page of `skill-extraction-workflow` alone has 119 KB, which breaks the rule of the smallest set. `check-size-budget.sh` stops growth but does not make anything shrink.
3. **Position.** Partly in place already, since each rule has to name a place where it fires, and cheap to complete.

The two-arm probe (`eval/body-compliance-eval.rb --arm`) is used only to confirm that behavior did not get worse after a merge or a deletion.

## Batches

**Batch 1, contradictions.** Scan the `## Core Rules` of `skill-extraction-workflow`, group by group, plus known recurring themes across groups. An independent reviewer lists candidate pairs: both passages, the conflict and which one would win by position. Each pair is then judged, by someone other than the author, to be a true contradiction or an apparent one between rules with different scopes. Accepted when at least one confirmed contradiction is found and its fix has landed (the two rules merged, or one deleted). Finding none is also a result and lowers the priority of this lever. **Stop if more than half of the candidates only differ in scope**: then fix the method first.

**Batch 2, volume.** Look for brittle, hard-coded if-else rules on the largest entry page; the test is whether a rule has the right level of detail. Handle them in the same form as batch 1, which this plan does not spell out further for single rules. Scope and size are set when batch 1 closes, not in advance.

**Batch 3, position.** Move rules that are declared important but sit in the middle of deep references to where they fire.

## Measurements kept from the earlier form of this round

The round began as a redesign of 039's judgment rules, which was withdrawn. These measurements still stand:

| Finding | Evidence |
| --- | --- |
| 51 of 186 rows of the source register (the table that records rule changes and their evidence) name as their *firing path*, the place that puts the rule into effect, the very text the rule landed in. For 13 of them the Evidence column names something executable they could point at instead; the other 38 name only Markdown | `evidence/run_control_legs.sh`, with controls, and it stops when a precondition fails |
| **The wide D2 probe of 041 cannot check such a repair.** It really asks whether the target is among the files in the Evidence column, so a repaired row still counts as pointing at itself | The same script, control `m1` |
| Defects 1 and 4 of 041 can be reproduced, but **neither is a defect of the rules in force** (called v3 here). Defect 1 belongs to v1 and v2, and defect 4 to a method 041 chose | `evidence/anchor_zero_hit_probe.py`, `evidence/d1_escape_repro.sh` |

## What was withdrawn, and why

The new set of terminal states, the decision to delete `dormant` and the v4 decision table were **withdrawn as a whole**, for two reasons:

1. An independent review (finding R1-2) showed that none of the four defects registered by 041 had been proved to be a defect of `dormant` in v3. The decision to delete it had no basis.
2. More fundamentally, the redesign worked on a proxy. The firing point in a register row is something the author writes down about where the rule came from. It is no evidence of effect, and making it mechanical yields a number unrelated to what the product needs.

[`dispositions.md`](dispositions.md) records the four P1 findings.

## Limits

- No new sample, no change to 039's slots, and no edits to results 039 and 041 have recorded.
- No byte gate for `references/`. 039 had concluded that it would only move the growth again, into script comments, templates and examples.
- No made-up RED baseline for a change that deletes a false sentence. If a gate asks for something that does not fit the change, stop and let the user decide. Do not work around it.
