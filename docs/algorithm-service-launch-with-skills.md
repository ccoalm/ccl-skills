# Using CCL Skills for an algorithm launch

With CCL Skills, OpenCode, Codex or Claude can help you prepare the material for launching an algorithm service. You work through product goals, evaluation, testing, gradual rollout, monitoring, rollback and the retrospective in one place.

The skills check the launch evidence against the gates for you. You provide the real metrics, evals, dashboards and rollback records; the skills themselves do not connect to online monitoring.

## When it fits

| Situation | Example | Start with |
|---|---|---|
| New algorithm capability | Voice input, or an intelligent capability added for the first time | `product-rd-workflow` |
| Iteration of an algorithm | A change to translation or question answering, or to a model, prompt, retrieval, ranking or post-processing | `product-rd-workflow` |
| Combined chain of several algorithms | Intent recognition, RAG, retrieval, ranking, NL2SQL, agents, summaries and other combinations | `product-rd-workflow` + `llm-inference-integration` + `testing-strategy` |

## Recommended order of skills

| Step | Skill | What it does for you |
|---|---|---|
| 1 | `product-rd-workflow` | Defines the product goal, the type of capability, the baseline of the business effect, the launch gates and the list of material you need |
| 2 | `llm-inference-integration` | Handles LLM, RAG, agents, prompts, model versions, evaluation, replay, shadow and inference observability |
| 3 | `testing-strategy` | Decides what counts as passing the tests at module, chain and product level |
| 4 | `platform-release-engineering` | Designs experiments with several versions, gradual rollout, expansion, pause, rollback and fallback |
| 5 | `platform-observability` | Designs metrics, logs, traces, dashboards, alerts and attribution |
| 6 | `release-doc-writer` | Writes the text of the launch document: release scope, list of changes, verification evidence |
| 7 | `tighten-doc` | Edits the wording once the material is settled: removes filler, jargon and phrases nobody can act on |
| 8 | `release-coordination` | Runs the release when you actually ship this version: confirms the launch scope, merges to the main branch, tags, makes the production build and wraps up afterwards |
| 9 | `skill-extraction-workflow` | Runs the retrospective after launch and puts reusable lessons into the right skill or handbook |

If the task only asks "how risky is this change, and which gates must it pass", start with `feature-risk-router`.

## Prompts to copy

### New algorithm capability

```text
Use product-rd-workflow. From the product document, the technical document and the code, help me put together the launch material for this new algorithm capability.
First judge whether these are complete: the three questions of the product definition, the baseline of the business effect, the ROI of building it and of a third party, the industry/third-party comparison, the metrics for the algorithm effect, the engineering metrics, the evaluation dataset, the experiment with several versions or gradual rollout, monitoring and rollback.
Mark links in the chain you are not sure about as "to be confirmed"; do not make them up.
```

### Iteration of an algorithm

```text
Use product-rd-workflow + llm-inference-integration + testing-strategy. Help me review whether this iteration of the algorithm meets the launch gates.
Check the comparison of the core metrics of the new and old versions, whether the business metrics have held, whether the evaluation dataset can be trusted, whether the combined chain has passed end-to-end acceptance, and whether the gradual rollout and rollback can be carried out.
```

### Combined chain of several algorithms

```text
Use product-rd-workflow. First verify the real product chain and the code chain, then design the acceptance.
This capability consists of several algorithms/strategies/tools. For each, give the acceptance of the changed module, the upstream and downstream interface contracts, the end-to-end business acceptance, version attribution, and the monitoring and rollback requirements.
Do not present a module as part of the real chain until you have verified it.
```

### Improving a document

```text
Use tighten-doc to improve this launch material.
Keep the decisions, owners, thresholds, gates and risks, and do not delete substantive requirements; delete filler, repetition, jargon and wording nobody can act on.
```

### Retrospective and lasting lessons

```text
Use skill-extraction-workflow to sum up what we learned from this algorithm launch.
Look at failures, rework and stable successes together: first explain the mechanism behind the result, then judge whether to keep, merge, delete or move existing content or to add something new, and update the CCL Skill, handbook or check that will really take effect in the next task.
```

## Gates

These files are the formal requirements:

| Material | Purpose |
|---|---|
| [Launch gate SOP for algorithm capabilities](../skills/product-rd-workflow/references/algorithm-launch-sop.md) | Product definition, baseline of the business effect, launch requirements for new capabilities and iterations, and the veto items |
| [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) | The parts an evaluation report must fill in |
| [Launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) | The material, evidence, status and owner that the launch review confirms item by item |
| [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) | Experiments with several versions or gradual rollout, combined chains, monitoring and rollback, management of evaluation sets, and operation after full traffic |

When an agent helps you generate material, you can ask it directly to "check item by item against the formal gates above, and mark missing items as not ready to launch or to be completed".

## Where the material lives

| Material | Place |
|---|---|
| Where the team starts reading | `ccoalm/ccl-skills/docs/` |
| Templates for running an algorithm launch | `ccoalm/ccl-skills/skills/product-rd-workflow/references/` |
| Temporary drafts and analysis | Your own private temporary directory (not in the repository's docs/ or references/) |

[AI/Algorithm Launch Templates](../skills/product-rd-workflow/references/algorithm-launch-templates.md) is the index of the four gate files above. For a real launch, read it first, then go to the SOP, report template, checklist and execution standard.
