# How we measure whether a skill works

The checks of this repository prove that a skill loads and that its links lead somewhere. They do not prove that an agent picks the skill in a real task, follows it, and does better work with it. This page describes how we measure that. In scripts and file names, this part of the repository is called F4.

There are five measurements, because these are different questions, and one number cannot answer them all:

| Measurement | The question | Command | How it works |
|---|---|---|---|
| **T1: the routing check** | Do the descriptions of the skills contradict each other, or send work to a skill that does not exist? | `make eval-routing` | A script reads the descriptions. It calls no model and gives the same result every time |
| **T2: routing tasks** | Does a small model pick the right skill for a request, if it sees only the descriptions? | `make eval-routing-bank` | The requests and the expected skills are fixed in `eval/routing-tasks.jsonl` |
| **T3: golden traces** | Does a real agent, with the complete skills and the hooks, load the right skills? | `make eval-golden-trace` | The agent gets a request from `eval/golden-traces/`, and a person judges the result |
| **B: questions about the rules** | Once a skill is loaded, does the agent follow its hard rules, that is, the rules that allow no exception? | `make eval-body-compliance` | The model gets the text of the skill and a situation in which one rule matters. The script looks for the words that must or must not be in the answer |
| **P: tasks with and without the change** | What does the agent leave behind with the old skills, with the new skills, and with no skills at all? | `make eval-paired` | The agent works in a small Git repository made for the task. The script checks the state of that repository afterwards |

T1 is part of every check of this repository. The other four need the `claude` command with a login, and they cost money.

## What a result means for a merge

Only T1 can block a merge on its own, because its result does not depend on a model. It blocks a merge for two reasons:

- A description sends work to a skill that does not exist.
- Two skills claim the same trigger phrase, and neither of them says when to use the other one.

Everything else that T1 reports is only advice: similar trigger phrases, a reference in the text that probably leads nowhere, or the same phrase in two skills with a rule that says which one to use. The script `eval-routing.rb` decides which findings block a merge. If you want to change this list, read the script first. T1 always reads all skills, because one skill can take work away from another.

T2, T3, B and P never block a merge by themselves. A model gave the answer, or an agent did the work, and both can be wrong or different the next time. But the review of a change can require one of these results. Decide that before you measure, and write down why. The review then weighs how certain the result is, how likely a false alarm is, and what a mistake would cost. Nothing turns into a blocking check by itself after a number of warnings. Dangerous commands and security problems have checks of their own, and those do block a change.

## Two tracks of evidence, and when each runs

**The tests** (`check-ccl-skills.sh` and all `test_*.sh` files that CI runs) look at the text and the structure: Is the rule still there? Is it still linked? Is the file too long? CI runs them for every pull request.

**The measurements** T2, T3, B and P look at what an agent does. CI cannot run them, because it cannot log in to a model. Nobody starts them on a schedule either, so you have to start them yourself:

| If your change | run | |
|---|---|---|
| is a pull request of any kind | nothing more: CI runs the tests, with T1 | |
| changes a hard rule in a skill, or a rule for when the agent may stop | B, with the questions for this skill: `ruby eval/body-compliance-eval.rb . --ids a,b` | Must run before the merge |
| changes the `description` at the top of a `SKILL.md`, also the part that sends work to another skill, or what a task in `eval/routing-tasks.jsonl` expects | T2, and in some cases T3. [The contract for the routing measurements](../skills/skill-extraction-workflow/references/eval-routing.md) says how to run T2, and when T3 is needed | T2 must run before the merge |
| changes how an agent works, and you can see it in what is left behind, such as branches, worktrees or files | P, with the commit before your change as `BASE` and your commit as `CANDIDATE` | One way to show the effect |
| is none of these, but you want to know where the weak spots are | all of them, and `make eval-health` | Optional |

One track does not replace the other. We tried it: we added a sentence that cancels a rule for when to stop, and kept the length of the text the same. All tests still passed. We made two such changes and asked two questions of B for each. B did not show a difference either. But B did find a real mistake in its first run, so it can fail. A test notices when a certain sentence or structure is gone. A measurement notices when the agent answers or acts differently. Some changes do neither, and then neither track shows them.

**If you want a finding from a measurement to block a merge,** turn it into a test: a sentence that must be there, a structure that must hold, or a test in one of the test files. The test must look only at files in this repository, so that it gives the same result every time. The answer of a model must never block a merge; [`eval/AGENTS.md`](../eval/AGENTS.md) forbids it.

## Rules for each measurement

### T2: routing tasks

- Every task says where it comes from (`source`), and names a commit that must be in the history of your branch (`frozen_at_sha`). The commit does not say when the task was last checked. If you change a description and add or change tasks at the same time, these tasks prove nothing about this change.
- Three answers for each task show you only where to look. Before you change something because of a task, collect at least ten valid answers for it. An answer that timed out, or that the script cannot read, does not count. If you use another number, write the reason next to the result.
- Use the default model only to find tasks that may have a problem. For a decision, use the model that works with the skill in practice (`--model`).
- Measure the final text. A result for an earlier version does not count for a later one.
- Also run the tasks of the skills that take similar requests, at least three times before and three times after the change. If one of them got worse, write it into the review as a blocking finding. Only the independent reviewer, that is, the other model or the person who reviews your change, can waive it.
- If you delete a task, or change what counts as right, add a row to the [register](../skills/skill-extraction-workflow/references/source-register.md) in the same change. It has to contain `case-retired: <id>` or `case-rescoped: <id>`, and the reason. The same holds for a golden trace of T3. Without the row, a test fails. A better average never makes up for a lost task.
- Keep the command, the model, the version of the skills that you measured, and the path of the raw results together.

### T3: golden traces

- A golden trace says which skills the agent must load and which it must not load. It can also forbid dangerous commands, but at the moment the agent can only read files, so this part cannot fail.
- It does not say how the agent words something, in which order it does ordinary steps, or how many tools it uses.
- Keep the whole record of the run, for `PASS`, `FAIL` and `INCONCLUSIVE`. One run is not enough for a conclusion.
- You can use T3 to show that a routing problem exists before you fix it. That counts only if you really saw the agent do it wrong with the old version.

### B: questions about the rules

- The questions cover only some skills and rules. The start of `eval/body-compliance-eval.rb` says which ones, and what a good result does not prove.
- Some questions come in pairs: the same situation, with only one fact changed, so that the agent may stop in one case and must go on in the other.

### P: tasks with and without the change

- There are two sets of tasks: `eval/paired-tasks/` for how an agent works, and `eval/code-quality-tasks/` for whether its code works. `make eval-paired` takes the first set. For the second, add `PAIRED_ARGS=--tasks-dir=eval/code-quality-tasks`.
- If no task shows the behavior that you changed, add one. Each check in a task needs an example of wrong behavior that it catches. To run every check on its examples, without a model, use `python3 skills/skill-extraction-workflow/scripts/skill-paired-eval.py --check-oracles`, or `make test-code-quality-tasks` for the second set.
- If the agent always succeeds with the old and the new skills, and fails only without any, the task cannot show the effect of your change.
- The report says how often each version passed, and gives a p-value from Fisher's exact test, not corrected for the number of comparisons. The samples are so small that it does not show whether a difference is significant.
- Every run checks that only the skills of its own version were loaded. If other instructions got in, the run does not count.

## What to write down

Before you say that a skill got better, write down these points. For P, the files `plan.json` and `report.md` contain the first five.

| Point | What to say |
|---|---|
| What you compared | Which task, with which input, and where the change begins and ends |
| Before and after | Version, settings, model and conditions of both sides |
| Quality | Is the result right and accepted? Are there defects? Does something no longer work that worked before? This comes first |
| Effort | Time, number of turns and tool calls, and how often a person had to help. Compare only numbers that were counted in the same way |
| Other differences | Did the tasks, the model, the permissions, the environment or the version of a tool change? |
| Decision | Keep the change, undo it, or watch it longer, and who decides |

Good numbers for the effort do not make up for bad quality. If the quality is not good enough, it does not matter that the agent was faster or needed fewer tokens.

## The overview: `make eval-health`

This command combines the checks of the structure and T1 into one number from 0 to 10, and shows how it changed. If you have reports of T2 and T3, run the script yourself and add them: `ruby skills/skill-extraction-workflow/scripts/eval-health.rb . --bank-json <file> --trace-json <file>`. The number shows you where to look. It is not a grade for the repository:

- A part that did not run does not count as passed. The output says which parts are in the number.
- If the tasks, the traces or the parts changed, the comparison starts again, because the old number measured something else.
- The number is not part of `check-ccl-skills.sh`, and it does not replace a check, a measurement or a decision by a person.
- Do not conclude from the number alone that the repository got better or worse. Look at the part that changed, at the results of the tasks, and at what you wrote down.

## Commands

```bash
make eval-routing
make eval-routing-bank
make eval-golden-trace
make eval-body-compliance
make eval-paired BASE=<commit before> CANDIDATE=<your commit> OUT=<private folder outside the repository>
make eval-health
```

The exact rules for T1, T2, T3 and the overview, with exit codes, options and the format of the reports, are in [the contract for the routing measurements](../skills/skill-extraction-workflow/references/eval-routing.md).
