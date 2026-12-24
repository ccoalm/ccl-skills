# Launching an algorithm service

Where to find the material, the flow and the review points for launching an algorithm service. The authoritative gates and templates are in `product-rd-workflow/references/`.

## Which document first

| What you want to do | Read |
|---|---|
| Connect an LLM / RAG / prompts / evaluation / streaming in engineering | [Connecting an LLM or algorithm, and launching it](llm-algorithm-handbook.md) |
| Decide whether an algorithm capability can enter development or launch | [Launch gate SOP for algorithm capabilities](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Write an evaluation report | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) |
| Check item by item before the launch review | [Launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) |
| Work out gradual rollout, rollback, combined chains and the management of evaluation sets | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Have OpenCode/Codex/Claude generate or check material for you | [Using CCL Skills for an algorithm launch](algorithm-service-launch-with-skills.md) |

## The launch flow at a glance

Project start → solution review (freeze the thresholds) → development (several versions + monitoring + rollback) → evaluation and acceptance → launch review (one of four conclusions) → gradual rollout and observation → full traffic → retrospective.

| Stage | What it produces | Hard line for the next step |
|---|---|---|
| Project start | The three questions of the product definition + a draft business baseline | An unclear product definition does not enter the solution review |
| Solution review | Frozen business/algorithm/engineering/cost thresholds | Thresholds changed on the spot at the review |
| Development | Service + interface contract + versions that can be told apart + monitoring + rollback + logs | Versions cannot be told apart / no rollback / no fallback |
| Evaluation and acceptance | Evaluation report + business and engineering metrics + three-layer acceptance of the combined chain | Missing evaluation report or dataset description |
| Launch review | Every item of the checklist confirmed, and one of four conclusions | "Basically fine / launch first and see" instead of a conclusion |
| Gradual rollout and observation | Observation by business/algorithm/engineering metrics | Pause or roll back as soon as a threshold is hit |
| Full traffic | — | — |
| Retrospective | Benefit / bad cases / datasets / later improvements | — |

For the full gates and veto items, the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) and the [checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) decide.

## By role

| Role | Mainly responsible for | Read first |
|---|---|---|
| Product owner | The three questions of the product definition, baseline of the business effect, acceptance criteria, launch conclusion | "What must be clear before launch" on this page + the [SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md) |
| Algorithm owner | Algorithm solution, core metrics, evaluation dataset, evaluation report, risk samples, management of evaluation sets | [Evaluation report template](../skills/product-rd-workflow/references/algorithm-launch-evaluation-report-template.md) + [execution standard, §5 on managing evaluation sets](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Engineering owner | Interface contract, gradual rollout of several versions, monitoring, rollback, stability, cost | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Test owner | Functional/regression/error acceptance, three-layer acceptance of combined chains, regression set of bad cases | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) + `testing-strategy` |
| Data/analytics owner | Definition of online metrics, analysis of the gradual rollout, business conclusion | [Execution standard](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md) |
| Project owner | Organizes the review, checks that the gate material is complete, drives risks to closure | [Checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) + [veto items, SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) |

## What must be clear before launch

| Question | Output |
|---|---|
| Who is it for, and which task gets better? | Users, scenario, entry point, target chain, launch scope |
| Which business result improves, and what must not get worse? | Baseline of the business effect, guardrail metrics, observation period, data source, owner |
| Why build, buy or iterate now? | ROI, effect, cost, delivery, risk and exit plan for building it and for a third party |

For the full list of blocking items, the [veto items of the launch gate SOP](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) and the [launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) decide.

## New capabilities and iterations differ

| Type | What to prove |
|---|---|
| New algorithm capability | First that the business launch baseline holds, then that building or buying is a reasonable choice, and last that the algorithm effect, engineering metrics and industry or third-party comparison meet the standard |
| Iteration of an algorithm | First the baseline of the old version and the difference between old and new, then that a local change to the algorithm does not make the whole business chain worse |
| Combined chain of several algorithms | First verify the real chain, then accept the changed module, the upstream and downstream contracts, the end-to-end result, version attribution and the rollback path |

## The review in brief

A launch review looks at three kinds of evidence:

- Product evidence: product goal, baseline of the business effect, capability boundary and risk boundary.
- Evaluation evidence: evaluation report, dataset description, comparison of old and new or with a third party, failed samples.
- Launch evidence: experiment with several versions or gradual rollout, version attribution, monitoring and alerts, authority to roll back, and the risk owner.

Use the [launch checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md) to confirm item by item.

## Common questions

- **The algorithm metric went up. Can we launch?** Not necessarily. A better local metric is only a necessary condition. A core business metric below the minimum launch standard, or a long chain with only local metrics and no assessment of the whole business, is vetoed.
- **Can a small iteration skip the description of the evaluation set?** No. A missing description of the evaluation dataset is a veto, and so is a missing description of the evaluation set version, labeling rules, fixed benchmark set or regression set of bad cases.
- **Can we loosen a threshold a little at the review?** No. Changing a baseline, threshold, metric definition or stop rule on the spot at the review is a veto. Change it in the solution review and freeze it there, with the reason, the affected scope and who approved it.
- **We use a third-party large model / customer files / financial data / private user data?** You need a security and compliance confirmation; without it, it is a veto.
- **Which set can be the fixed benchmark?** A held-out set that was not used for training, fine-tuning, prompt tuning or threshold tuning, and that nobody changed things against by looking at it again and again. Once a set has been touched, file it separately as a dev or training set and do not use it as the benchmark. See the [execution standard, §5 on managing evaluation sets](../skills/product-rd-workflow/references/algorithm-launch-execution-spec.md).
- **What if we cannot do a 100% human review for high risk?** Reduce the launch scope, or have product or compliance approve and take on the residual risk. Never silently drop the review rate for high risk to 0.

The authoritative rules are the [veto items, SOP §17](../skills/product-rd-workflow/references/algorithm-launch-sop.md#17-一票否决项) and the [checklist](../skills/product-rd-workflow/references/algorithm-launch-checklist.md).

## Keeping documents in sync

- Sync the project's main document, evaluation report, launch checklist and execution standard to Feishu.
- The main document links to its child documents.
- `docs/` and `references/` in this repository hold reusable templates and handbooks. They do not hold project evidence, real customer information, internal IDs or one-off review records.
