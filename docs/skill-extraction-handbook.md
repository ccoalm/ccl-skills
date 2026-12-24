# Retrospectives, lasting lessons and improving skills

Extracting lessons does not mean writing a new rule after every experience. It means using what really happened to improve the next task of the same kind. Failures expose gaps. Stable, repeatable successes also show you mechanisms worth keeping and reusing. Writing a lesson in a file only records it. It has landed when a real trigger leads to it and later tasks have confirmed it.

## A retrospective learns from failures and from stable successes

| What you observed | The question to answer | What may come out of it |
|---|---|---|
| Failure, rework or a correction from the user | Which judgment, constraint or check did not work? Why did it still seem reasonable at the time? | A missing trigger condition, check or constraint on execution |
| Done well several times in a row | Which reusable mechanism made it succeed, as opposed to luck? | Keep what works, and make it a default step, a template or a checklist item |
| Unstable results | Which conditions make the same practice fail? | A clearer statement of when the practice applies, or more observation instead of a hasty change |

Labeling a result "success" or "failure" does not help much. Look for a mechanism that also explains the next task, that someone can act on, and that you can verify.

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
  G --> S["The implementer self-reviews until nothing new turns up"]
  S --> H["Behavioral evidence and independent checks in this round"]
  H --> I["Results of later tasks of the same kind"]
  I --> A
```

Most changes to a mature skill do not add a rule. It matters just as much to keep what works, merge duplicates, delete what does nothing and move content to where it will be used.

## Reconstruct what happened, then decide whether to change the skill

1. **Freeze what you are extracting.** Before you start, write down the purpose, scope, sources of evidence and completion criteria, so that the question does not change with whatever you happen to read.
2. **Define the result.** Write down the goal of the task, the actual result, the key evidence and what was not verified. Read what the task produced first; do not replace facts with impressions.
3. **Check the current version.** Confirm that the problem or success comes from the skill in use now, not from an old branch, an old install or an implementation that has since changed.
4. **Explain the mechanism.** Look at the decisions made on the spot, the information available, the existing rules, the feedback from tools and the limits of the environment together. "Did not notice" and "be careful next time" are not causes.
5. **Judge whether it can be reused.** It belongs in a shared skill only if another person, project or neighboring task could benefit. One-off business facts stay in the original project.

## Find the place first, then choose to keep, merge, delete, move or add

First ask what the agent will really read the next time this decision comes up, and where it will be in its work. Then decide what to change. If the content exists but did not trigger, the problem is usually its trigger, its place or its verification. Another paragraph that says the same thing does not fix that.

| Choice | When it fits |
|---|---|
| Keep | The mechanism is clear, it triggers, and results show that it works |
| Merge | Several places state the same obligation, and the repetition is noise or makes it harder to understand |
| Delete | The content does nothing of its own, a stronger mechanism covers it, or it leads agents to do the wrong thing |
| Move | The content is right, but it is not where the decision is really made |
| Add | There is a clear, reusable gap that nothing covers today |

The right place is not always a `SKILL.md`. A rule may fit better in a trigger description, the core flow, a reference, a template, a check script, a repository contract or the project's code. Choose the smallest place where it really takes effect at the right moment.

Before you can say that a lesson has landed, you must also be able to answer three questions. Who is responsible for this kind of judgment? Where is the mechanism written, so that agents will carry it out? At which decision point will an agent actually pick it up next time? If the content sits in a file but nothing triggers it, it has been recorded, not learned.

## When you improve a skill, look at conflict, size and place separately

- **Conflict:** first find instructions at the same level of authority that compete, and make their priority explicit. Moving an instruction to a better place never lets it override safety and authorization constraints from a higher level.
- **Size:** every paragraph uses part of the attention budget. Keep as little as is enough, and make each part count. Avoid both vagueness and piling up.
- **Place:** put a key obligation at the real trigger, decision point or closing point. "It is written somewhere" does not mean it will be used when the work is done.

So it is usually safer to merge a point into the main rule than to add a clause with the same meaning at the end. That does not mean adding never works. First judge whether the problem comes from conflict, size or place, then choose the means.

The "attention budget" here is **a descriptive design constraint, not an excuse for missing a rule**. The more constraints there are, the harder it is to satisfy them all. That is no reason to refuse a necessary obligation or to explain away breaking one of them. If several requirements must hold together, do not just write them side by side as paragraphs of prose. Prefer to merge them into the one canonical rule, and at the real trigger, set them out as a short list that an agent can go through item by item. When you merge or delete, you still have to show that nothing was lost: for each old obligation, say which surviving mechanism carries it.

## Verify the behavior a rule requires, not its keywords

Before the change, write down the evaluation criteria and the obligations that the behavior must meet. Then compare before and after, or different solutions. The evaluator should not know which version an answer came from. They should also accept other wording with the same meaning, so that words from the new text do not end up defining what "passes".

- Freeze the criteria and the order of judgment before you look at the candidate results.
- Test with the complete skill, or with what is really loaded; if you use only an excerpt, state the limits.
- Run several times and report the range of variation; no difference in a small sample does not prove that two versions are equal.
- To prove that a deletion is harmless, you must have a positive control. Delete something that really carries an obligation, and the same evaluation must show that the ability dropped.
- Static checks prove only properties such as structure, links or format. In the end, look at real tasks: did their quality, efficiency and autonomy improve, and did people have to step in less?
- If a rule depends on an external tool, a standard or a vendor's behavior, say when to check it again. Once those conditions change, old evidence can no longer pass for current fact.

### A minimal record for measuring: fix the unit of comparison first, then explain the change

| Record | What it must state |
|---|---|
| Unit of comparison | The same task type, acceptance obligations and risk level; do not mix tasks from different distributions in one group |
| Baseline and candidate | Skill version, model, host, tool configuration, number of repeated runs and time window |
| Real results | Quality, completeness, maintainability; time, turns, retries and tool calls; how often tasks finish without help, and how often people step in |
| Attribution and interference | Whether the model, environment, data or requirement changed at the same time; explain the effect of the skill separately from other changes |
| Decision | Keep, revise, withdraw or keep observing, with where the evidence is and when to check again |

One success or failure is a sample, not a trend. No single total score works across tasks. First make sure that quality does not fall below the floor. Then compare efficiency, autonomy and human involvement among the candidates whose quality is acceptable.

## A complete extraction leaves conclusions others can check

- What you extracted and where its boundary is, the sources of evidence and the completion criteria.
- Which results were included: failures, stable successes, or both.
- Which mechanisms were kept, and which were merged, deleted, moved or added, each with its reason.
- For each mechanism, the owner, the place and the real trigger.
- The evaluation criteria, controls, number of runs, distribution of results and risks still not verified.
- For a change in the behavior of a shared skill, the implementer first reviews their own work for owner, impact chain and risk until nothing new turns up. An independent fact check, an adversarial check and a check for sensitive information follow. Self-review cannot replace or soften the independent gates.

If this round's checks pass, you know only that a candidate mechanism has landed and has local evidence. You can claim that the agent got better only when later tasks of the same kind are more reliable, take less effort, or need less work from people.

## Further reading

- [The theory behind the skills](skills-theory-foundations.md)
- [Architecture overview](ARCHITECTURE.md)
- [Contributing and verification](CONTRIBUTING.md)
- [`skill-extraction-workflow` rules](../skills/skill-extraction-workflow/SKILL.md)
- [Behavioral evidence and evaluation design](../skills/skill-extraction-workflow/references/external-practice-controls.md#designing-a-behavioral-evidence-measurement)
