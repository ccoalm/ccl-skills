# Launching an algorithm service

This page shows the steps for launching an algorithm service, where to find each document, and what the launch review looks at. The gates and templates in `product-rd-workflow/references/` are authoritative.

## Which document to read

| What you want to do | Read |
|---|---|
| Integrate an LLM: RAG, prompts, evaluation, streaming | [Integrating and launching an LLM or algorithm](llm-algorithm-handbook.md) |
| Decide whether an algorithm capability can go into development or launch | [Launch gate SOP for algorithm capabilities](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Write an evaluation report | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) |
| Check every item before the launch review | [Launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) |
| Work out the details of a gradual rollout, a rollback, the evaluation sets, or a combined chain (several algorithms or strategies that make up one capability) | [Launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Have OpenCode, Codex or Claude prepare or check the launch documents | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## The steps

| Stage | What it produces | What stops you from moving on |
|---|---|---|
| Project start | Answers to the [three questions](#three-questions-to-answer-before-launch) of the product definition, and a draft of the business baseline | The product definition is unclear. Without a clear one, there is no solution review |
| Solution review | Frozen thresholds for the business, the algorithm, engineering and cost | The thresholds are not frozen. Nobody may change them on the spot in the launch review |
| Development | The service and its interface contract, versions that can be told apart, monitoring, rollback and logs | You cannot tell the versions apart, or there is no rollback or no fallback |
| Evaluation and acceptance | The evaluation report, the business and engineering metrics, and acceptance of a combined chain at module, chain and product level | The evaluation report or the description of the dataset is missing |
| Launch review | Every item of the checklist confirmed, and one of the [four conclusions](../skills/product-rd-workflow/references/algorithm-launch-sop.md#16-launch-review-conclusions): full launch allowed, experiment or gradual rollout allowed, launch postponed, or launch forbidden | The review says "basically fine" or "launch first and see" instead of giving a conclusion |
| Experiment or gradual rollout | The business, algorithm and engineering metrics you observe | A metric no longer meets its threshold. Pause or roll back at once |
| Full launch | — | — |
| Retrospective | The benefits, the failure cases, the datasets and later improvements | — |

For all the gates, the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) and the [checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) are authoritative. [SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-veto-items) lists the veto items. In principle, any one of them stops the launch.

## Who does what

| Role | Mainly responsible for | Read first |
|---|---|---|
| Product owner | The three questions of the product definition, the business baseline, the acceptance criteria and the launch conclusion | [Three questions](#three-questions-to-answer-before-launch) on this page, then the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Algorithm owner | The algorithm solution, core metrics, evaluation dataset, evaluation report and risk samples (examples of harmful errors), and how the evaluation sets are managed | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md), and [§5 of the launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md#5-evaluation-set-governance) |
| Engineering owner | The interface contract, the experiment with several versions (such as an A/B test) or the gradual rollout, monitoring, rollback, stability and cost | [Launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Test owner | Acceptance of normal behavior, regressions and error cases, acceptance of a combined chain at module, chain and product level, and the regression set of failure cases | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) and `testing-strategy` |
| Data/analytics owner | How the live metrics are defined and calculated, the analysis of the gradual rollout, and the business conclusion | [Launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Project owner | Organizing the reviews, checking that the documents and evidence for the gates are complete, and tracking each risk until it is closed | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) and the [veto items in SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-veto-items) |

## Three questions to answer before launch

| Question | Your answer covers |
|---|---|
| Who is it for, and which task gets better? | Users, scenario, entry point, target flow and launch scope |
| Which business result must improve, and what must not get worse? | The business baseline, guardrail metrics, observation period, data source and owner |
| Why build, buy or iterate now? | A comparison of building it and using a third party: ROI, quality, cost, delivery, risk and exit plan |

## What you have to prove

It depends on the kind of change. Work through the list for a new capability or for an iteration in order. If the change is part of a combined chain, the third list comes on top.

**A new algorithm capability:**

1. The business launch baseline is met, that is, the lowest business result that is acceptable.
2. Building it, or buying it, is a reasonable choice.
3. The algorithm quality and the engineering metrics meet the standard, also in comparison with the industry or a third party.

**An iteration of an algorithm:**

1. What the baseline of the old version is, and how the new version differs from it.
2. A local change to the algorithm does not make the business chain as a whole worse.

**A combined chain of several algorithms:**

1. What the chain really looks like in the product and in the code.
2. The module you changed, the contracts upstream and downstream, the end-to-end result, version attribution (logs, event tracking, the evaluation report and the dashboards show which version produced a result) and the rollback path all pass acceptance.

## What the launch review looks at

- **Product evidence:** the product goal, the business baseline, and the boundaries of the capability and its risks.
- **Evaluation evidence:** the evaluation report, the description of the dataset, the comparison of old and new or with a third party, and the samples that failed.
- **Launch evidence:** an experiment with several versions or a gradual rollout, version attribution, monitoring and alerts, who may roll back, and who owns the risk.

At the review, confirm every item on the [launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md).

## Common questions

- **The algorithm metric went up. Can we launch?** Not for that reason alone. A better local metric is necessary, but it is not enough. The launch is vetoed if a core business metric is below the minimum launch standard. It is also vetoed if you give only local metrics for a long chain and nobody assessed the business as a whole.
- **Can a small iteration skip the description of the evaluation set?** No. Without a description of the evaluation dataset, the launch is vetoed. The same goes for a description that leaves out the version of the evaluation set, the labeling rules, the fixed benchmark set or the regression set of failure cases.
- **Can we relax a threshold a little at the review?** No. If a baseline, a threshold, a metric definition or a stop rule (when an experiment has to end) is changed on the spot in the launch review, the launch is vetoed. Make the change in the solution review and freeze it there. Record the reason, what it affects and who approved it.
- **What if we use customer files, private user data, sensitive industry data such as financial data, or a third-party AI service such as a large model?** You must have a security and compliance confirmation. Without one, the launch is vetoed.
- **Which set can be the fixed benchmark?** Only a held-out set. That means nobody has used it for training, for fine-tuning, for tuning prompts or thresholds, or for writing manual rules, and nobody has kept looking at its results while making changes. Once a set has been used in any of these ways, store it separately as a development or training set and do not use it as the benchmark. See [§5 of the launch execution spec](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md#5-evaluation-set-governance).
- **What if people cannot review 100% of the high-risk cases?** Reduce the launch scope, or have product or compliance approve the risk that remains and take responsibility for it. Never silently let the review rate for high-risk cases drop to 0. The review rates are in [Model and prompt evaluation](../skills/llm-inference-integration/references/model-prompt-evaluation.md).

## Where to keep the documents

- Put the project's main document, evaluation report, launch checklist and launch execution spec where the team keeps its documents, and link the others from the main document.
- `docs/` and `references/` in this repository are for templates and handbooks that anyone can reuse. Keep project evidence, real customer information, internal IDs and one-off review records out of them.
