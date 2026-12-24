# Launching an algorithm service

This page covers the steps for launching an algorithm service, where the material is, and what the review looks at. The authoritative gates and templates are in `product-rd-workflow/references/`.

## Which document first

| What you want to do | Read |
|---|---|
| Build the engineering side of an LLM / RAG / prompts / evaluation / streaming | [Connecting an LLM or algorithm, and launching it](llm-algorithm-handbook.md) |
| Decide whether an algorithm capability can go into development or launch | [Launch gate SOP for algorithm capabilities](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Write an evaluation report | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) |
| Go through every item before the launch review | [Launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) |
| Plan the details of gradual rollout, rollback, combined chains and evaluation sets | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Have OpenCode/Codex/Claude generate or check material for you | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## The launch flow at a glance

Project start → solution review (freeze the thresholds) → development (several versions + monitoring + rollback) → evaluation and acceptance → launch review (one of four conclusions) → gradual rollout and observation → full traffic → retrospective.

| Stage | What it produces | What stops you from moving on |
|---|---|---|
| Project start | The three questions of the product definition + a draft business baseline | The product definition is unclear: no solution review yet |
| Solution review | Frozen business/algorithm/engineering/cost thresholds | Someone changes a threshold on the spot at the review |
| Development | Service + interface contract + versions that can be told apart + monitoring + rollback + logs | Versions cannot be told apart / no rollback / no fallback |
| Evaluation and acceptance | Evaluation report + business and engineering metrics + three-layer acceptance of the combined chain | The evaluation report or dataset description is missing |
| Launch review | Every item of the checklist confirmed, and one of four conclusions | The review says "basically fine" or "launch first and see" instead of giving a conclusion |
| Gradual rollout and observation | Observed business/algorithm/engineering metrics | A threshold is hit: pause or roll back at once |
| Full traffic | — | — |
| Retrospective | Benefits / bad cases / datasets / later improvements | — |

For the full gates and veto items, the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) and the [checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) decide.

## By role

| Role | Mainly responsible for | Read first |
|---|---|---|
| Product owner | The three questions of the product definition, baseline of the business effect, acceptance criteria, launch conclusion | "What must be clear before launch" on this page + the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Algorithm owner | Algorithm solution, core metrics, evaluation dataset, evaluation report, risk samples, management of evaluation sets | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) + [execution standard, §5 on managing evaluation sets](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Engineering owner | Interface contract, gradual rollout of several versions, monitoring, rollback, stability, cost | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Test owner | Functional/regression/error acceptance, three-layer acceptance of combined chains, regression set of bad cases | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) + `testing-strategy` |
| Data/analytics owner | How online metrics are defined and counted, analysis of the gradual rollout, business conclusion | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Project owner | Organizes the review, checks that the gate material is complete, drives risks to closure | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) + [veto items, SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) |

## What must be clear before launch

| Question | Output |
|---|---|
| Who is it for, and which task gets better? | Users, scenario, entry point, target chain, launch scope |
| Which business result improves, and what must not get worse? | Baseline of the business effect, guardrail metrics, observation period, data source, owner |
| Why build, buy or iterate now? | For building it and for using a third party: ROI, effect, cost, delivery, risk and exit plan |

For the full list of blocking items, the [veto items of the launch gate SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) and the [launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) decide.

## New capabilities and iterations differ

| Type | What to prove |
|---|---|
| New algorithm capability | First show that the business launch baseline holds. Then show that building or buying is a reasonable choice. Last, show that the algorithm effect, the engineering metrics and the comparison with the industry or a third party meet the standard |
| Iteration of an algorithm | First show the old version's baseline and how the new version differs. Then show that a local change to the algorithm does not make the whole business chain worse |
| Combined chain of several algorithms | First find out what the real chain is. Then run acceptance on the changed module, the upstream and downstream contracts, the end-to-end result, version attribution and the rollback path |

## The review in brief

A launch review looks at three kinds of evidence:

- Product evidence: product goal, baseline of the business effect, capability boundary and risk boundary.
- Evaluation evidence: evaluation report, dataset description, comparison of old and new or with a third party, failed samples.
- Launch evidence: experiment with several versions or gradual rollout, version attribution, monitoring and alerts, authority to roll back, and the risk owner.

At the review, confirm every item on the [launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md).

## Common questions

- **The algorithm metric went up. Can we launch?** Not necessarily. A better local metric is necessary but not enough. The launch is vetoed if a core business metric is below the minimum launch standard, or if a long chain reports only local metrics and nobody assessed the whole business.
- **Can a small iteration skip the description of the evaluation set?** No. The launch is vetoed if the evaluation dataset is not described. It is also vetoed if the description leaves out the version of the evaluation set, the labeling rules, the fixed benchmark set or the regression set of bad cases.
- **Can we loosen a threshold a little at the review?** No. If anyone changes a baseline, threshold, metric definition or stop rule on the spot at the review, the launch is vetoed. Make the change in the solution review and freeze it there. Record the reason, the affected scope and who approved it.
- **We use a third-party large model / customer files / financial data / private user data?** You must have a security and compliance confirmation. Without one, the launch is vetoed.
- **Which set can be the fixed benchmark?** A held-out set. Nobody has used it for training, fine-tuning, prompt tuning or threshold tuning, and nobody has kept making changes while looking at its results. Once a set has been touched, store it separately as a dev or training set and do not use it as the benchmark. See the [execution standard, §5 on managing evaluation sets](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md).
- **What if people cannot review 100% of the high-risk cases?** Reduce the launch scope, or have product or compliance approve the residual risk and take responsibility for it. Never silently drop the review rate for high-risk cases to 0.

The authoritative rules are the [veto items, SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) and the [checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md).

## Keeping documents in sync

- Sync the project's main document, evaluation report, launch checklist and execution standard to Feishu.
- Link the child documents from the main document.
- `docs/` and `references/` in this repository hold reusable templates and handbooks. They do not hold project evidence, real customer information, internal IDs or one-off review records.
