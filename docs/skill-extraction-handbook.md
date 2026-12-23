# Retrospectives, lasting lessons and improving skills

Extraction does not mean writing a new rule for every experience. It means letting real results keep improving the next task of the same kind. Failures expose gaps; stable, repeatable successes also reveal mechanisms worth keeping and reusing. Writing something in a file only records it. It has landed when it is connected to a real trigger and later tasks have confirmed it.

## A retrospective learns from failures and from stable successes

| What you observed | The question to answer | What may come out of it |
|---|---|---|
| Failure, rework or a correction from the user | Which judgment, constraint or check did not work? Why did it still seem reasonable at the time? | A missing trigger condition, check or constraint on execution |
| Done well several times in a row | Which reusable mechanism did the success depend on, and not luck? | Keep what works, and make it a default step, a template or a checklist item |
| Unstable results | Which conditions make the same practice fail? | Clearer limits of use, or more observation instead of a hasty change |

The point is not to label a result "success" or "failure". It is to find a mechanism that still explains the next task, can be acted on, and can be verified.

## Extraction is continuous improvement, not a start from zero

```mermaid
flowchart TD
  A["Result of a real task"] --> B["Freeze what you are extracting<br/>boundary · evidence · completion criteria"]
  B --> C{"Failure, stable success, or unstable?"}
  C --> D["Check the facts and the current version<br/>explain the mechanism behind the result"]
  D --> E{"Reusable and verifiable?"}
  E -->|"not enough evidence"| N["Keep the sample, keep observing"]
  E -->|"yes"| F["Bind an owner · a place · a trigger"]
  F --> G["Keep · merge · delete · move · add if needed"]
  G --> S["The implementer self-reviews until it converges"]
  S --> H["Behavioral evidence and independent checks in this round"]
  H --> I["Results of later tasks of the same kind"]
  I --> A
```

Most iterations of a mature skill do not "add a rule". Keeping what works, merging duplicates, deleting what does nothing and moving content to where it will be used matter just as much as adding.

## Restore the result first, then decide whether to change the skill

1. **Freeze what you are extracting.** Before you start, write down the purpose, scope, sources of evidence and completion criteria, so that the question does not change with whatever you happen to read.
2. **Define the result.** Write down the goal of the task, the actual result, the key evidence and what was not verified. Read what the task produced first; do not replace facts with impressions.
3. **Check the current version.** Confirm that the problem or success comes from the skill in use now, not from an old branch, an old install or an implementation that has since changed.
4. **Explain the mechanism.** Look at the decisions made on the spot, the information available, the existing rules, the feedback from tools and the limits of the environment together. "Did not notice" and "be careful next time" are not causes.
5. **Judge whether it can be reused.** It belongs in a shared skill only if another person, project or neighboring task could benefit. One-off business facts stay in the original project.

## Find the place first, then choose to keep, merge, delete, move or add

First ask "the next time this decision comes up, what will the agent really read, and where will it be?" Then decide what to change. Content that exists but did not trigger usually has a problem with its trigger, its place or its verification. That does not mean it needs another paragraph saying the same thing.

| Choice | When it fits |
|---|---|
| Keep | The mechanism is clear, it triggers, and results show that it works |
| Merge | Several places state the same obligation, which has become repetition or makes it harder to understand |
| Delete | The content does nothing of its own, a stronger mechanism covers it, or it misleads behavior |
| Move | The content is right, but it is not where the decision is really made |
| Add | There is a clear, reusable gap that nothing covers today |

The place is not only a `SKILL.md`. A rule may fit better in a trigger description, the core flow, a reference, a template, a check script, a repository contract or the project's code. Choose the smallest place where it really takes effect at the right moment.

For something to really land, you must also be able to say three things: who is responsible for this kind of judgment, in which executable place the mechanism is written, and at which decision point it will really be picked up next time. Content that has a place in a file but no trigger is only recorded; it has not been learned.

## When you improve a skill, look at conflict, size and place separately

- **Conflict:** first find instructions at the same level of authority that compete, and make their priority explicit. Place cannot override safety and authorization constraints from a higher level.
- **Size:** every paragraph uses part of the attention budget. Keep the least content that is enough and carries a strong signal; avoid both vagueness and piling up.
- **Place:** put a key obligation at the real trigger, decision point or closing point. "It is written somewhere" does not mean it will be used when the work is done.

So merging into the main rule is usually safer than adding a clause with the same meaning at the end, though "adding never works" is not true either. First judge whether the problem comes from conflict, size or place, then choose the means.

The "attention budget" here is **a descriptive design constraint, not an excuse for missing a rule**. The more constraints there are, the harder it is to satisfy them all; but that is no reason to refuse a necessary obligation or to explain away breaking one of them. Requirements that must hold together should not just be written side by side as several paragraphs of prose. Prefer to merge them into the one canonical rule, and organize them at the real trigger as a short set that can be walked item by item. Merging and deleting still need a zero-loss mapping: for each old obligation, say which surviving mechanism carries it.

## Verify the behavior a rule requires, not its keywords

Before the change, write down the evaluation criteria and the obligations that must be met; then compare before and after, or different solutions. The evaluator should not know which version an answer came from, and should accept other wording with the same meaning, so that words from the new text do not define what "passes".

- Freeze the criteria and the order of judgment before you look at the candidate results.
- Test with the complete skill, or with what is really loaded; if you use only an excerpt, state the limits.
- Run several times and report the range of variation; no difference in a small sample does not prove that two versions are equal.
- To prove that a deletion is harmless, you need a positive control: the same evaluation must be able to detect the loss of ability when you delete something that really carries an obligation.
- Static checks prove only properties such as structure, links or format. In the end, go back to whether the quality, efficiency, autonomy and human involvement of real tasks improved.
- A rule that depends on an external tool, a standard or a vendor's behavior states when to check it again; once those conditions change, old evidence can no longer pass for current fact.

### A minimal record for measuring: fix the unit of comparison first, then explain the change

| Record | What it must state |
|---|---|
| Unit of comparison | The same task type, acceptance obligations and risk level; do not mix tasks from different distributions in one group |
| Baseline and candidate | Skill version, model, host, tool configuration, number of repeated runs and time window |
| Real results | Quality, completeness, maintainability; time, turns, retries and tool calls; how often tasks finish without help, and how often people step in |
| Attribution and interference | Whether the model, environment, data and requirement changed at the same time; explain the effect of the skill separately from other changes |
| Decision | Keep, revise, withdraw or keep observing, with where the evidence is and when to check again |

One success or failure is a sample, not a trend. No single total score works across tasks: hold the quality floor first, then compare efficiency, autonomy and human involvement among candidates whose quality is acceptable.

## A complete extraction leaves conclusions others can check

- What was extracted, its boundary, the sources of evidence and the completion criteria.
- Which results were included: failures, stable successes, or both.
- Which mechanisms were kept, and which were merged, deleted, moved or added, each with its reason.
- For each mechanism, the owner, the place and the real trigger.
- The evaluation criteria, controls, number of runs, distribution of results and risks still not verified.
- For a change in the behavior of a shared skill, the implementer first self-reviews along the owner, impact chain and risk axes until it converges; then come an independent fact check, an adversarial check and a check for sensitive information. Self-review cannot replace or soften the independent gates.

Passing the checks of this round shows only that a candidate mechanism has landed and has local evidence. You can claim an improvement in ability only when later tasks of the same kind are more reliable, take less effort, or need less work from people.

## Further reading

- [The theory behind the skills](skills-theory-foundations.md)
- [Architecture overview](ARCHITECTURE.md)
- [Contributing and verification](CONTRIBUTING.md)
- [`skill-extraction-workflow` rules](../skills/skill-extraction-workflow/SKILL.md)
- [Behavioral evidence and evaluation design](../skills/skill-extraction-workflow/references/external-practice-controls.md#designing-a-behavioral-evidence-measurement)
