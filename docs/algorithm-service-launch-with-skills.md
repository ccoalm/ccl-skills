# Using CCL Skills for an algorithm launch

CCL Skills, the skills in this repository, let OpenCode, Codex or Claude help you prepare the launch of an algorithm service. The skills cover the product goal, evaluation, testing, gradual rollout, monitoring, rollback and the retrospective, so you can do all of it in one place.

The skills check your launch evidence against the gates. They are not connected to your live monitoring, so the real metrics, evaluation results, dashboards and rollback records have to come from you.

## When to use them

| Situation | Example | Start with |
|---|---|---|
| A new algorithm capability | Voice input, or another intelligent feature that the product does not have yet | `product-rd-workflow` |
| An iteration of an algorithm | A change to translation or question answering, or to a model, prompt, retrieval, ranking or post-processing | `product-rd-workflow` |
| A combined chain of several algorithms | Intent recognition, RAG, retrieval, ranking, NL2SQL, agents, summaries and other combinations | `product-rd-workflow` + `llm-inference-integration` + `testing-strategy` |

If you only want to know how risky a change is and which gates it must pass, start with `feature-risk-router`.

## Which skill to use, and in which order

| Step | Skill | What it does for you |
|---|---|---|
| 1 | `product-rd-workflow` | Defines the product goal, the type of capability, the business baseline, the launch gates and the documents you need |
| 2 | `llm-inference-integration` | Handles LLMs, RAG, agents, prompts, model versions, evaluation, replay, shadow runs and inference observability |
| 3 | `testing-strategy` | Decides what counts as passing at module, chain and product level |
| 4 | `platform-release-engineering` | Designs the experiment with several versions (such as an A/B test) or the gradual rollout, with the rules for expanding, pausing and rolling back, and the fallback |
| 5 | `platform-observability` | Designs metrics, logs, traces, dashboards and alerts, and makes sure that each result can be attributed to a version |
| 6 | `release-doc-writer` | Writes the launch document: the release scope, the list of changes and the verification evidence |
| 7 | `tighten-doc` | Edits the wording once the content is settled. It takes out filler, jargon and phrases nobody can act on |
| 8 | `release-coordination` | Runs the actual release of this version: confirms the launch scope, merges to the main branch, tags, makes the production build and cleans up afterwards |
| 9 | `skill-extraction-workflow` | Runs the retrospective after the launch and puts lessons that can be reused into the right skill or handbook |

## Prompts to copy

### A new algorithm capability

```text
Use product-rd-workflow. From the product document, the technical document and the code, put together the launch documents for this new algorithm capability.
First tell me whether each of these is complete: the three questions of the product definition (who it is for and which task gets better; which business result must improve and what must not get worse; why we build, buy or iterate now), the business baseline, the costs and benefits of building it and of using a third party, the comparison with the industry or a third party, the algorithm quality metrics, the engineering metrics, the evaluation dataset, the experiment with several versions or gradual rollout, and monitoring and rollback.
If you are not sure about a step in the chain, mark it "to be confirmed". Do not make it up.
```

### An iteration of an algorithm

```text
Use product-rd-workflow + llm-inference-integration + testing-strategy. Review whether this iteration of the algorithm meets the launch gates.
Check how the core metrics of the new version compare with the old one, whether the business metrics have held, whether the evaluation dataset can be trusted, whether the combined chain has passed end-to-end acceptance, and whether the gradual rollout and the rollback would work in practice.
```

### A combined chain of several algorithms

```text
Use product-rd-workflow. First verify in the product and in the code what the chain really looks like, then design the acceptance.
This capability consists of several algorithms, strategies and tools. Give me, one by one: how to accept the module that changed, the interface contracts upstream and downstream, the end-to-end acceptance for the business, how each result is attributed to a version, and what is required for monitoring and rollback.
Do not present a module as part of the real chain until you have verified it.
```

### Editing a document

```text
Use tighten-doc to improve this launch document.
Keep the decisions, owners, thresholds, gates and risks, and do not delete any substantive requirement. Delete filler, repetition, jargon and wording nobody can act on.
```

### Retrospective

```text
Use skill-extraction-workflow to sum up what we learned from this algorithm launch.
Look at what failed or had to be redone, and at what worked reliably. First explain what caused each result. Then decide whether to keep, merge, delete or move existing content or to add something new, and update the CCL Skill, handbook or check that the next task will really use.
```

## The formal requirements

These four files define the launch gates:

| File | What it is for |
|---|---|
| [Launch gate SOP for algorithm capabilities](../skills/product-rd-workflow/references/algorithm-launch-sop.md) | The product definition, the business baseline, the launch requirements for new capabilities and iterations, and the veto items, which in principle stop a launch |
| [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) | The sections that an evaluation report must have |
| [Launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) | The documents, evidence, status and owner that the launch review confirms item by item |
| [Launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) | Experiments with several versions or gradual rollout, combined chains, monitoring and rollback, how the evaluation sets are managed, and what happens after full launch |

When an agent prepares documents for you, you can ask it directly: "Check this item by item against the formal gates. Mark whatever is missing as not ready to launch or still to be completed."

## Where everything is

| What | Place |
|---|---|
| Guides for the team; start here | `ccoalm/ccl-skills/docs/` |
| Templates for an algorithm launch | `ccoalm/ccl-skills/skills/product-rd-workflow/references/` |
| Drafts and working notes | Your own private temporary directory. Do not put them into `docs/` or `references/` of the repository |

For an actual launch, start with [AI/Algorithm Launch Templates](../skills/product-rd-workflow/references/algorithm-launch-templates.md), the index of the four files above. Then go to the SOP, the evaluation report template, the checklist and the launch execution spec.
