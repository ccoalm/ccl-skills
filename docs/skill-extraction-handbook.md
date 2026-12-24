# Retrospectives, lasting lessons and improving skills

Learning from experience does not mean writing a new rule every time something happens. It means using what really happened to do better on the next task of the same kind. Failures show you gaps. Successes that keep repeating show you what is worth keeping and reusing. A lesson that sits in a file is only recorded. It has landed when agents come across it at the right moment and later tasks confirm that it helps. This page calls the whole way from the result of a task to a better skill an *extraction*.

## A retrospective learns from failures and from stable successes

| What you observed | The question to answer | What may come out of it |
|---|---|---|
| Failure, rework or a correction from the user | Which judgment, constraint or check did not work? Why did it still seem reasonable at the time? | A missing trigger condition, check or constraint on execution |
| Stable success: it went well several times in a row | Which reusable mechanism made it succeed, as opposed to luck? | Keep what works, and make it a default step, a template or a checklist item |
| Unstable results: sometimes good, sometimes not | Which conditions make the same practice fail? | A clearer statement of when the practice applies, or more observation instead of a hasty change |

Calling a result a "success" or a "failure" does not help much. Look for the mechanism behind it: an explanation that also holds for the next task, that someone can act on, and that you can verify.

## You are improving what exists, not starting from zero

```mermaid
flowchart TD
  A["Result of a real task"] --> B["Decide what you are looking at<br/>boundary, evidence, completion criteria"]
  B --> C{"Failure, stable success, or unstable?"}
  C --> D["Check the facts and the current version<br/>explain the mechanism behind the result"]
  D --> E{"Reusable and verifiable?"}
  E -->|"not enough evidence"| N["Keep the sample, keep observing"]
  E -->|"yes"| F["Choose the owner, the place and the trigger"]
  F --> G["Keep · merge · delete · move · add if needed"]
  G --> S["The implementer self-reviews until nothing new turns up"]
  S --> H["Test how agents behave now<br/>and have the change checked independently"]
  H --> I["Results of later tasks of the same kind"]
  I --> A
```

Most changes to a mature skill do not add a rule. They keep what works, merge duplicates, delete what does nothing and move content to where it will be used.

## Reconstruct what happened, then decide whether to change the skill

1. **Decide what you are looking at.** Before you start, write down the purpose, scope, sources of evidence and completion criteria. Otherwise the question drifts with whatever you happen to read.
2. **Define the result.** Write down the goal of the task, the actual result, the key evidence and what was not verified. Start with what the task actually produced, not with impressions of it.
3. **Check the current version.** Confirm that the problem or success comes from the skill in use now, not from an old branch, an old install or an implementation that has since changed.
4. **Explain the mechanism.** Look at all of these together: the decisions made on the spot, the information available, the existing rules, the feedback from tools and the limits of the environment. "Did not notice" and "be careful next time" are not causes.
5. **Judge whether it can be reused.** It belongs in a shared skill only if another person, project or neighboring task could benefit. One-off facts about one business stay in the original project.

## Find the place first, then decide what to do

First ask what the agent will really read the next time this decision comes up, and at what point in its work. Then decide what to change. If the content exists but did not come up when it was needed, the problem is usually what triggers it, where it is or how it is verified. Another paragraph that says the same thing does not solve that.

| Choice | When it fits |
|---|---|
| Keep | The mechanism is clear, it triggers, and results show that it works |
| Merge | Several places state the same obligation, and the repetition is noise or makes it harder to understand |
| Delete | The content has no effect of its own, a stronger mechanism covers it, or it leads agents to do the wrong thing |
| Move | The content is right, but it is not where the decision is really made |
| Add | There is a clear, reusable gap that nothing covers today |

The right place is not always a `SKILL.md`. A rule may fit better in the description that triggers a skill, the core flow, a reference page, a template, a check script, a repository contract such as `AGENTS.md`, or the project's code. Choose the narrowest place where it really takes effect at the right moment.

Before you say that a lesson has landed, answer three questions. Who is responsible for this kind of judgment? Where is the mechanism written, so that agents will carry it out? At which decision point will an agent actually come across it next time? If the content sits in a file but nothing triggers it, it has been recorded, not learned.

## When you improve a skill, look at conflict, size and place separately

- **Conflict:** first find instructions that compete at the same level of authority, and make their priority explicit. Moving an instruction to a better place never lets it override safety and authorization constraints from a higher level.
- **Size:** an agent's attention is limited, and every paragraph uses part of it (the attention budget). Write only what is needed, and make every part count. Being vague and piling up detail are both mistakes.
- **Place:** put a key obligation where the work starts, where the decision is made, or where the work is closed.

So it is usually safer to merge a point into the main rule than to add a clause with the same meaning at the end. That does not mean adding never works. First judge whether the problem comes from conflict, size or place, then choose the remedy.

The attention budget is **a fact to design around, not an excuse for missing a rule**. The more constraints there are, the harder it is to satisfy them all. That is no reason to refuse a necessary obligation or to explain away breaking one of them. If several requirements must hold together, do not just write them side by side as paragraphs of prose. It is better to merge them into the one canonical rule and, at the point that really triggers it, to give an agent a short list to go through item by item. When you merge or delete, you still have to show that nothing was lost: for each old obligation, say which remaining rule or check covers it.

## Verify the behavior a rule requires, not its keywords

Before the change, write down the evaluation criteria and the obligations that the behavior must meet. Then compare before and after, or different solutions. The evaluator should not know which version an answer came from. They should also accept other wording with the same meaning, so that words from the new text do not end up defining what "passes".

- Decide on the criteria, and on the order in which you apply them, before you look at the results of the candidates. Do not change them afterwards.
- Test with the complete skill, or with what is really loaded; if you use only an excerpt, state the limits.
- Run several times and report the range of variation; no difference in a small sample does not prove that two versions are equal.
- To prove that a deletion is harmless, you need a positive control: delete a rule that agents really need, and check that the same evaluation shows a drop.
- Static checks prove only properties such as structure, links or format. In the end, look at real tasks: did their quality, efficiency and autonomy improve, and did people have to step in less?
- If a rule depends on an external tool, a standard or a vendor's behavior, say when to check it again. Once those conditions change, old evidence can no longer pass for current fact.

### What to record when you measure

| Record | What it must state |
|---|---|
| What is compared | Tasks of the same type, with the same acceptance criteria and risk level; do not mix different kinds of tasks in one group |
| Baseline and candidate | Version of the skill, model, host (the program the agent runs in), tool configuration, number of repeated runs and time window |
| Actual results | Quality, completeness, maintainability; time, turns, retries and tool calls; how often tasks finish without help, and how often people step in |
| Cause and other influences | Whether the model, environment, data or requirement changed at the same time; explain the effect of the skill separately from other changes |
| Decision | Keep, revise, withdraw or keep observing, with where the evidence is and when to check again |

Decide what you compare before you explain any change. One success or failure is a sample, not a trend, and no single total score works across tasks. First make sure that quality does not fall below the floor. Then compare efficiency, autonomy and human involvement among the candidates whose quality is acceptable.

## What a complete extraction leaves behind

Others must be able to check its conclusions, so it records:

- What you extracted and where its boundary is, the sources of evidence and the completion criteria.
- Which results were included: failures, stable successes, or both.
- Which mechanisms were kept, and which were merged, deleted, moved or added, each with its reason.
- For each mechanism, the owner, the place and the real trigger.
- The evaluation criteria, controls, number of runs, distribution of results and risks still not verified.

A change in the behavior of a shared skill needs more. The implementer first reviews their own work until nothing new turns up: is it in the right skill, what else does it affect, and what can go wrong? An independent fact check, a check that tries to break the change, and a check for sensitive information follow. Self-review cannot replace or soften these independent checks.

When the checks of this round pass, you know only that a candidate mechanism is in place and that this round has evidence for it. You can claim that the agent got better only when later tasks of the same kind are more reliable, take less effort, or need less work from people.

## Further reading

- [The theory behind the skills](skills-theory-foundations.md)
- [Architecture overview](ARCHITECTURE.md)
- [Contributing and verification](CONTRIBUTING.md)
- [`skill-extraction-workflow` rules](../skills/skill-extraction-workflow/SKILL.md)
- [Behavioral evidence and evaluation design](../skills/skill-extraction-workflow/references/external-practice-controls.md#designing-a-behavioral-evidence-measurement)
