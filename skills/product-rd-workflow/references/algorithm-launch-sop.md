# Launch gate SOP for algorithm capabilities

## 1. Purpose

When a product depends on an algorithm service, define the product first, then the business baseline, and then use that baseline as the launch gate. Every project must answer three questions:

- **Business goal:** does the algorithm really improve the user flow and the business result?
- **Delivery quality:** is there clear evidence for the requirements, development, evaluation, launch and rollback?
- **Risk control:** are algorithm quality, business metrics, engineering stability, cost and compliance risk under control?

No algorithm solution review until the product definition is clear. No development schedule until the business baseline is clear. No launch review until the baseline is met. A better local algorithm metric is necessary for launch but never sufficient.

## 2. Scope

This SOP applies to every algorithm service project that affects the live product experience or a business result:

- **New algorithm capability:** the product does not have the capability today, and this project adds a flow that users can notice. Example: voice input.
- **Iteration of an algorithm capability:** the product already has the capability, and this project improves the model, strategy, prompt, retrieval, ranking, post-processing or service implementation. Examples: document translation, question answering (QA).
- **Algorithm engineering change:** the change affects the algorithm interface, service chain, data dependencies, version routing, multi-version experiment or gradual rollout, rollback, cost or stability.

If a project splits out launch requirements, an execution spec, an evaluation report, a checklist or any other child document, sync the child document to Feishu and link it from the matching section of this SOP or of the project's main document.

## 3. Templates and related documents

| Document | Use | Link |
|---|---|---|
| Launch execution spec | Details of baseline freeze, multi-version experiment or gradual rollout, acceptance of combined chains, monitoring and rollback, evaluation-set governance, third-party comparison and operation after full launch | [Launch execution spec](algorithm-launch-execution-spec.md) |
| Launch checklist | Item-by-item confirmation in the launch review: required material, owner, evidence link, result and status | [Launch checklist](algorithm-launch-checklist.md) |
| Evaluation report template | The project's evaluation report: product definition, business baseline, evaluation data, metric comparison, engineering metrics, chain acceptance, risks and launch recommendation | [Evaluation report template](algorithm-launch-evaluation-report-template.md) |

The launch material uses at least these three kinds of template, in this order:

1. Answer the three questions of the product definition.
2. Fill in the business launch baseline, what is specific to a new or iterated capability, and the evaluation report.
3. Use the launch checklist to confirm the evidence link, result and status of every item.

Write the filled-in material in the user's language.

## 4. Responsibilities

| Role | Responsible for |
|---|---|
| Product owner | Business goal, user flow, launch scope, business metric baseline and acceptance criteria |
| Algorithm owner | Algorithm solution, core metrics, evaluation dataset, evaluation report and risk samples |
| Engineering owner | Service integration, interface contract, multi-version experiment or gradual rollout, rollback, monitoring, stability and cost |
| Test owner | Functional, regression, error-path, end-to-end and pre-launch acceptance |
| Data/analytics owner | Online metric definitions, analysis of the experiment or rollout, and the business conclusion |
| Project owner | Organizes the reviews, checks the gate material and drives risks to closure |

The table lists responsibilities, not head count. When the requester is the only person accountable (the test and the wording are in `agent-context/session-policy.md`, "The requester is the only accountable person"), all of these responsibilities are the requester's. Write the plan by responsibility: the work to do and the evidence to keep. Do not include a role table, do not write steps such as "joint confirmation", "owner sign-off" or "review meeting", and do not invent names or teams. Read every owner, accountable person and launch-decision owner in this SOP and its companion documents this way. The gate conditions stay the same: product definition, business baseline, evaluation, experiment or gradual rollout, monitoring and rollback are all still required, and the requester decides on that evidence whether to expand traffic and launch.

## 5. Overview

### 5.1 Gated development flow

```mermaid
flowchart LR
  A["Product definition\nusers/scenario/flow/goal/boundary"] --> B{"Capability type"}
  B --> C["New capability\nvoice input"]
  B --> D["Iteration\ndocument translation/QA"]
  C --> E["Business launch baseline\ncost-benefit of build vs. third party\nindustry/third-party comparison"]
  D --> F["Old-version baseline\nold vs. new comparison\nno business metric gets worse"]
  E --> G["Solution review\nconfirmed by algorithm/engineering/test/data"]
  F --> G
  G --> H["Development\ninterface/event tracking/experiment or rollout/monitoring/rollback"]
  H --> I["Evaluation and acceptance\nalgorithm/business/engineering metrics"]
  I --> J{"Launch review"}
  J --> K["Experiment or gradual rollout/full launch allowed"]
  J --> L["Launch postponed/forbidden"]
  K --> M["Experiment or rollout observation\ndaily metrics/expand/pause/roll back"]
  M --> N["Retrospective\nmetrics/failure cases/evaluation sets/next steps"]
```

### 5.2 Data and version flow

```mermaid
flowchart TB
  A["User request/business entry point"] --> B["Product flow\nvoice input/document translation/QA"]
  B --> C["Algorithm service\nmodel/prompt/retrieval/tools/post-processing"]
  C --> D["Business result\nsubmit/download/answer/cite/reuse"]
  C --> E["Logs and event tracking\nrequest_id/task_id/doc_id/operation_id"]
  C --> F["Version record\nmodel/prompt/index/knowledge base/third-party config"]
  E --> G["Live dashboard\nbusiness/algorithm/engineering metrics/cost"]
  F --> H["Evaluation report\nold vs. new/third-party comparison/risk conclusion"]
  G --> I["Experiment or rollout decision\nexpand/pause/degrade/roll back"]
  H --> I
  G --> J["Failure cases and human review"]
  J --> K["Regression evaluation set"]
  K --> H
```

### 5.3 Terms

| Term | Meaning |
|---|---|
| QPS | Requests per second; measures service throughput |
| P95/P99 | 95% / 99% of requests take no longer than this value; shows slow requests |
| CER/WER | Character / word error rate; measures speech recognition accuracy |
| BLEU/COMET | Common machine translation quality metrics; use them together with human review |
| SSE | Server-sent events; QA uses them to stream the answer |

## 6. Product definition

The product owner leads the product definition; algorithm, engineering, test and data confirm it together. Without a finished product definition there is no algorithm solution review.

Answer three questions first:

| Question | Must answer | Fails when |
|---|---|---|
| Who is it for, and which task gets better? | User group, scenario, what they use today, target flow and launch scope | It names only a capability, a model or an internal module |
| Which business result must improve, and what must not get worse? | Core business metric, guardrail metrics, baseline period, data source, who watches the numbers, and acceptance thresholds | There is no baseline or no owner, or there are only offline algorithm metrics |
| Why build, buy or iterate now? | Comparison of building and buying on cost-benefit, cost, quality, integration, risk and delivery time; for an iteration, why the old version is not enough | It assumes building in-house without a cost-benefit case, or the change has no product reason |

| Item | Must make clear |
|---|---|
| Who the users are | Which users, in which scenario, from which entry point |
| What problem it solves | The pain, loss or opportunity in the current flow |
| What the user does | The full path: enter, use, confirm, submit, finish |
| Business goal | Which business result should improve, such as completion rate, resolution rate, adoption rate, retention, cost or satisfaction |
| Capability boundary | What the algorithm is and is not responsible for, and how the user finishes the task when it fails |
| Upstream and downstream effects | Which product modules, data pipelines, services, operations or manual processes are affected |
| Risk boundary | Where it could mislead users, cause complaints, raise cost, create compliance risk or lower conversion |

Examples:

- **Voice input (new capability).** The goal is not "launch speech recognition". It is to let users finish their input faster and at lower cost.
- **Document translation (iteration).** The goal is not "a better translation score". It is that foreign-language material gets processed reliably, keeps its formatting, and yields a translation that can be traced, downloaded and reused.
- **QA (iteration).** The goal is not "recall more answers". It is more trustworthy answers, better source explanations and better task completion, while hallucinations and serious high-risk factual errors stay under control.

## 7. Defining the business baseline

The business baseline is the product basis for the launch decision. Define it when the project starts and apply it during evaluation, experiment and gradual rollout.

| Item | Requirement |
|---|---|
| Current business baseline | Business performance today: the live system, the manual process, the old version or a third-party solution |
| Minimum launch standard | Below this standard, postpone the launch, pause the rollout or roll back |
| Target | The business gain this project aims for |
| Observation period | How long to observe the experiment or rollout, for example 3, 7 or 14 days |
| Metric definition | User scope, channel, version, sample size, exclusions and calculation method |
| Who acts | Who watches the numbers every day, who decides to expand traffic, who triggers a rollback |
| Threshold approval | Who proposes a threshold, who confirms it, who may change it |

The business baseline must include metrics for the whole flow, not only for the algorithm.

| Scenario | Example business baseline |
|---|---|
| Voice input | Input completion rate, abandonment rate, self-correction rate, successful submission rate, average input time, complaint rate |
| Document translation | Translation task completion rate, timeout rate of tasks in progress, failure rate, share of result files that can be downloaded, format preservation, reuse rate of translations, completeness of doc_id/task_id links, completeness of status callbacks from downstream |
| QA | Task completion rate, answered rate, trustworthy-answer rate, source coverage, source accuracy, hallucination rate, serious error rate, user acceptance rate, reuse rate |

## 8. Applying the business baseline

The business baseline must drive every stage of the project. It must not stay on paper.

| Stage | Action | If not met |
|---|---|---|
| Project start | The product owner submits the product definition and a draft business baseline | No solution review |
| Solution review | Algorithm, engineering, test and data jointly confirm the metric definitions and that the metrics can be observed | No development schedule |
| Development | Engineering and data complete event tracking, logs, dashboards, experiment groups, version identifiers and the rollback switch | No evaluation and acceptance |
| Evaluation and acceptance | The evaluation report gives an acceptance conclusion for algorithm, engineering and business metrics | No launch review |
| Experiment or gradual rollout | The project owner checks the business baseline every day and records each decision to expand, pause or roll back | Below the minimum standard: stop expanding or roll back |
| Retrospective | Compare the target, the minimum launch standard and the actual live result | If the result falls short, give the reasons and an improvement plan |

A multi-version experiment or gradual rollout is a basic requirement for launching an algorithm service. An algorithm change that affects the live experience must have traffic splitting by version, version identifiers, metric attribution and rollback. Never replace the old version for all traffic at once.

During the experiment or rollout, always do three things:

- **Read the numbers every day:** business, algorithm, engineering and cost metrics.
- **Act on the thresholds:** expand only when the expansion standard is met; below the minimum launch standard, pause or roll back.
- **Record the conclusion:** for every expansion, pause and rollback, record the metric evidence and the person responsible.

The experiment or rollout plan must state:

- **Traffic split:** by user, tenant, entry point, version, traffic percentage or allowlist.
- **Version identifiers:** logs, event tracking, the evaluation report and the live dashboard can all tell the old, new, third-party and fallback versions apart.
- **Sample definition:** sample size, observation period, exclusions and statistical method are consistent.
- **Decision thresholds:** the conditions for expanding, pausing, degrading and rolling back are defined in advance.
- **Risk isolation:** whether high-risk scenarios, key users or tenants, and red-line questions are excluded or observed separately.

Do not use the conclusion of a gradual rollout as that of an A/B experiment, or the other way round:

- An A/B experiment tells you whether the business result differs. Define the random assignment, sample size, observation period, core metrics and stop rule before it starts.
- A gradual rollout controls launch risk. Define the expansion steps, pause conditions, rollback conditions and fallback version.
- When the business effect is disputed, prefer an A/B experiment. To verify engineering stability, cost or risk, a gradual rollout will do.
- Never fill in the sample definition, stop rule or success criteria after seeing live results.

## 9. Capability types and what the gate looks at

| Type | Definition | Example | Must be proven before launch |
|---|---|---|---|
| New algorithm capability | Adds an algorithm flow that users can notice | Voice input | The business launch baseline holds; the cost-benefit case for building in-house against a third party holds; the industry/third-party comparison is acceptable; algorithm quality, engineering metrics, and the experiment or rollout with rollback meet the standard |
| Iteration | Improves the model, strategy, data, prompt, retrieval, ranking or post-processing of an existing capability | Document translation, QA | The new version is better than the old one, or its risk and benefit are clear; no business metric gets worse; the evaluation dataset can be trusted; failure cases and the experiment or rollout with rollback are under control |

For an iteration, "better than the old version" must be proven by an old-vs-new metric comparison and a regression check: compare on the fixed benchmark set with the same metric definitions, and run the regression set of failure cases for every release (§14.1). Even when only one algorithm in a combined chain changes, prove that no product-level business metric gets worse.

## 10. Standard development flow

| Stage | Must do | Output |
|---|---|---|
| Project start | Settle the product definition, business goal, capability type, user flow and affected scope | Product definition, draft business baseline |
| Solution review | Review the algorithm solution, data, service chain, risks, and the cost-benefit case or the gain of the new version | Solution review conclusion |
| Development | Finish the algorithm service, interfaces, experiment or rollout, monitoring, rollback and logs | Releasable version, service description |
| Evaluation and acceptance | Finish algorithm evaluation, business metric acceptance and engineering metric verification | Evaluation report, test report |
| Launch review | Check that the gate material is complete, and decide whether a gradual rollout or full launch is allowed | Launch review conclusion |
| Experiment or rollout observation | Watch the business, algorithm and engineering metrics; pause or roll back when they fall short | Observation record |
| Retrospective | Review the business gain, problems, samples, datasets and later improvements | Retrospective conclusion, follow-up plan |

## 11. Launch requirements for a new capability

Before launching a new algorithm capability, set a business baseline it can launch on. Without a business baseline there is no launch review.

### 11.1 Required material

| Material | Requirement | Blocks launch if missing |
|---|---|---|
| Product definition | Users, scenario, flow, business goal, capability boundary and risk boundary | Yes |
| Business launch baseline | Lowest acceptable business result, observation period and metric definitions | Yes |
| Build vs. third-party cost-benefit | Why build in-house instead of buying a mature third-party capability | Yes |
| Industry/third-party quality comparison | Comparison with industry figures, a mature third party or a public benchmark | Yes |
| Algorithm quality metrics | Proof that the algorithm itself is good enough to use | Yes |
| Algorithm engineering metrics | Proof that latency, success rate, cost and stability are fit for launch | Yes |
| Evaluation dataset description | Data source, scenarios covered, sample size, labeling method and bias risk | Yes |
| Experiment or rollout plan | Traffic split, version identifiers, sample definition, metrics to watch, conditions for expanding, pausing and rolling back, and the fallback | Yes |

### 11.2 Example: voice input

Voice input is a new capability. Recognition accuracy alone does not justify the launch; prove that the input flow really helps users.

| Dimension | Example metrics |
|---|---|
| Business | Voice input usage rate, input completion rate, abandonment rate, self-correction rate, successful submission rate, user satisfaction, complaint rate |
| Algorithm quality | Character error rate (CER), word error rate (WER), recognition rate of domain terms, punctuation and sentence-break accuracy, recognition with noise, accents and dialects |
| Algorithm engineering | QPS, concurrent requests, average latency, P95/P99, latency to the first character, latency of a full sentence, success rate, timeout rate, cost per call, resource use |
| Third-party comparison | Quality, latency, cost, stability, hotword support and data security terms of a mature speech recognition service on the same dataset |
| Fallback | Switch to the keyboard, switch to third-party speech recognition, close the entry point, keep the text editable |

The launch conclusion for voice input must answer:

- Is the product definition clear: target users, entry point, complete input flow and fallback on failure?
- What is the business launch baseline, and what is the lowest value allowed?
- Does building in-house have a clear cost-benefit advantage over a third party?
- Do the in-house quality, latency, cost and stability meet the launch requirements?
- If the speech recognition metrics improve but the input completion rate drops, is the launch paused?

## 12. Launch requirements for an iteration

Before launching an iteration, prove that the new version is clearly better than the old one and that no overall business metric gets worse.

### 12.1 Required material

| Material | Requirement | Blocks launch if missing |
|---|---|---|
| Product definition changes | Whether this iteration changes the user flow, entry point, capability boundary or risk boundary | Yes |
| Old-version baseline | Algorithm, business and engineering metrics of the current live version | Yes |
| Core metrics of the new version | Core metrics of the new version, evaluated with the same definitions | Yes |
| Old vs. new comparison | Same dataset, same metric definitions, same calculation method | Yes |
| Evaluation dataset description | Data source, scenarios covered, sample size, labeling method and bias risk | Yes |
| Business metric acceptance criteria | Minimum business metrics, observation period and metric definitions | Yes |
| Failure case analysis | Samples where the new version is worse, high-risk errors and how they are handled | Yes |
| Experiment or rollout plan | Traffic split, version identifiers, sample definition, metrics to watch, pause and rollback conditions | Yes |

### 12.2 Example: document translation

When you iterate an existing translation capability, the main question is no longer why to build it in-house. Prove that the new version is the better one to launch.

| Dimension | Example metrics |
|---|---|
| Algorithm | BLEU/COMET, human acceptance rate, terminology hit rate, semantic consistency, omission rate, mistranslation rate |
| Business | Translation task completion rate, timeout rate of tasks in progress, failure rate, share of result files that can be downloaded, format preservation, reuse rate of translations, completeness of doc_id/task_id links, completeness of status callbacks from downstream |
| Engineering | QPS, concurrent tasks, average latency, P95/P99, every task reaching a final state (start/processing/success/fail/timeout), time to first response, task duration, success rate, timeout rate, cost, ability to degrade |
| Dataset description | Coverage of industry documents, abstracts and public material; languages, domains, sample size, long and short documents, technical terms, samples with tables, images and formatting; labeling method |
| Risk samples | Mistranslated terms, reversed meaning, omissions, wrong results in tables or images, lost formatting, missing result files, lost status callbacks |

If translation quality improves but the task completion rate, the share of downloadable result files, format preservation, final-state tracking, tracing or cost gets clearly worse, do not launch the new version directly for all traffic.

### 12.3 Example: QA

When you iterate an existing QA capability, guard against a single metric that improves while the overall answers get worse. QA is a combined chain; never accept it as if it were one algorithm module.

For launch acceptance, look at QA as this simplified chain:

```mermaid
flowchart LR
  A["User question"] --> B["QA entry point"]
  B --> C["Understand the question"]
  C --> D["Retrieval/data query/tool call"]
  D --> E["Citations/source tracing"]
  E --> F["Answer generation"]
  F --> G["Streamed display"]
```

Take the actual modules from the verified real chain, as the execution spec describes. Never present a node as part of the real chain unless a product document, technical document, code, configuration or log confirms it.

| Dimension | Example metrics |
|---|---|
| Algorithm quality | Choose by the module this change affects: answered rate and recall quality of retrieval, knowledge base hit quality, citation accuracy, completeness of source explanations, answer accuracy, detection rate of unanswerable questions, refusal accuracy, hallucination rate, rate of serious high-risk factual errors, entity extraction accuracy, NL2SQL accuracy, accuracy of template hits and fallbacks |
| Business | Choose from the business baseline: trustworthy-answer rate, answered rate, source coverage, source accuracy, serious error rate, user acceptance rate, reuse rate. Never add a metric as launch evidence on the spot when the product dashboard or acceptance process does not define it |
| Engineering experience | QPS, concurrent requests, average latency, P95/P99, time to first token, time to the full response, stream interruption rate, SSE/SSE V2 connection success rate, success rate, timeout rate, tool call failure rate, cost per answer, ability to degrade |
| Chain regression | Whether both the quick-answer and the deep-thinking entry points are affected; whether history compression, coreference resolution, query rewriting, knowledge base retrieval, hybrid retrieval, structured data queries, citations/source tracing, summarization or front-end streaming has regressed |
| Dataset description | Question source, entry type, knowledge base version, data source version, question types, hard samples, share of unanswerable samples, multi-turn history samples, samples with files uploaded in the current turn, labeling method |
| Risk samples | Wrong answers, over-answering, wrong refusals, wrong answers to high-risk questions, citing outdated knowledge, coreference errors, taking an earlier document for the current one, misjudged query rewriting, wrong or empty NL2SQL results |

If a local metric of the new QA version improves but the trustworthy-answer rate, source coverage, source accuracy, hallucination rate, serious error rate, answered rate, time to first token, time to the full response or streaming stability gets worse, do not launch it directly.

Before you change one algorithm in the chain, determine what the change affects:

| Changed part | Must accept |
|---|---|
| Understanding the question | Multi-turn continuity, coreference resolution, files uploaded in the current turn, short input, business questions about numbers |
| Retrieval/query/tool call | Hit quality, answered rate, NL2SQL accuracy, fallback for empty results, tool failures and timeouts |
| Citations/source tracing | Citation accuracy, completeness of source explanations, outdated or wrong citations |
| Answer generation | Answer accuracy, trustworthy-answer rate, hallucination rate, serious error rate, refusal accuracy |
| Streamed display | Time to first token, full response, SSE/SSE V2 stability, stop and abnormal end states |

A change to any one module needs both a module-level evaluation and an end-to-end regression of the chain. Proving that the module improved does not replace business launch acceptance.

## 13. Business acceptance

Every algorithm launch needs business acceptance. The conclusion must say whether the user flow, the business result and the risks each meet the minimum launch standard.

### 13.1 What to accept

| Object | What to check |
|---|---|
| User flow | Can users finish the task from the entry point? Do failure, retry, cancel and going back work? |
| Business result | Does it meet the minimum launch standard in the business baseline? |
| Algorithm result | Is the quality good enough, with no new unacceptable failure cases? |
| Engineering experience | Do QPS, average latency, P95/P99, time to first token, full response, success rate and timeout rate meet the standard? |
| Cost and resources | Are cost per call, token cost and GPU/CPU/memory within budget? |
| Risk fallback | Can the experiment or rollout, monitoring, alerts, rollback, degradation and human fallback actually be carried out? |

### 13.2 How to accept

| Method | Use it for | Output |
|---|---|---|
| Offline evaluation | Algorithm quality, old vs. new comparison, failure case analysis | Evaluation report |
| End-to-end acceptance | The whole path from the entry point to the finished task | Acceptance record, screenshots or logs |
| Experiment or gradual rollout | Business metrics, engineering experience, cost, risk | Observation table |
| Failure case review | High-risk factual errors, hallucinations, mistranslations, source-tracing errors, high-risk samples | List of failure cases and what was decided for each |
| Live dashboard | Success rate, timeout rate, latency, final-state tracking, cost, task completion | Dashboard link or query result |
| Rollback drill | New version misbehaves, a metric falls below its threshold, the service fails | Rollback verification record |

### 13.3 When it passes

| Criterion | Passes when |
|---|---|
| Business baseline | No core business metric is below the minimum launch standard |
| Gain | The new version is clearly better than the old one, or the review accepted the balance of gain and risk |
| Effect on a long chain | No downstream business metric gets worse; if one does, explain why, and postpone or roll back |
| Serious risk | Serious high-risk factual errors, wrong answers to red-line questions, unacceptable mistranslations and serious source-tracing errors must have a hard threshold. It is 0 in principle; an exception must be approved in writing at project start or in the solution review |
| Engineering experience | QPS, average latency, P95/P99, time to first token/full response, success rate and timeout rate meet the launch standard |
| Cost | Cost per call, token cost or resource cost does not exceed the budget line |
| Fallback | The experiment or rollout, monitoring, alerts, degradation and rollback have been verified |

### 13.4 Required business checks by scenario

| Scenario | Must check |
|---|---|
| Voice input | The entry point works; users can finish their input; input completion rate, abandonment rate, self-correction rate, successful submission rate and average input time meet the standard; no clear regression on samples with noise, accents or long sentences; users can switch to the keyboard or to third-party speech recognition |
| Document translation | Works for industry documents, abstracts and public material; task completion rate, failure rate, timeout rate, share of downloadable result files, format preservation, final-state tracking and completeness of doc_id/task_id links meet the standard; failure cases with mistranslated terms, omissions and lost formatting are acceptable |
| QA | The QA chain works; answered rate, trustworthy-answer rate, source coverage, source accuracy, serious error rate and user acceptance rate meet the standard; time to first token, full response and streaming stability meet the standard; red-line questions are refused, and a high-risk wrong answer never passes |

For a long chain, always judge the overall business metrics:

- If the click-through rate of recommendations rises but the conversion rate falls, do not pass it on the click-through rate alone.
- If speech recognition accuracy rises but the input completion rate falls, do not launch.
- If QA recall rises but the trustworthy-answer rate falls, source tracing is incomplete, or the hallucination or serious error rate rises, do not launch.
- If the translation score rises but result files cannot be downloaded, format preservation gets worse, status callbacks are lost, or the timeout rate or cost clearly rises, do not launch directly for all traffic.

## 14. Additional launch requirements for AI algorithms

Never launch an AI algorithm service on the strength of one offline evaluation. A change in the model, prompt, retrieval, data, third-party service or live traffic can move the quality, so meet these requirements before launch:

| Item | Must do | If not met |
|---|---|---|
| Evaluation set versioning | Record the evaluation set version, source and date, sample size, scenario distribution, labelers and labeling rules; manage the fixed benchmark set and the regression set of failure cases separately | No launch review |
| Layered evaluation | At least offline evaluation, replay of the old version, and an experiment or gradual rollout of the new version; add a red-line/safety sample evaluation for a high-risk capability | No full launch |
| Experiment or rollout capability | The old, new, third-party and fallback versions can be run and told apart; logs, event tracking and dashboards can be attributed to a version | No launch review |
| Version traceability | The evaluation report records the versions of the model, prompt, retrieval/index, knowledge base, tools, post-processing strategy, and third-party service or configuration | No launch review |
| Continuous evaluation | After launch, add live failure cases, user feedback and human-reviewed samples to the regression set; rerun the core evaluation after any major change to the model, prompt, retrieval or knowledge base | No further expansion |
| Live drift monitoring | Monitor input distribution, share of unanswered questions, error types, latency, cost, timeouts, failure rate and third-party faults; define alert thresholds, response times and who handles them in advance | Pause expansion as soon as a threshold is hit |
| Human review | Define a sampling rate and a time limit for high-risk samples: high-risk factual errors, mistranslations, wrong answers to red-line questions, speech recognition errors that cause a wrong submission, and similar | No full launch |
| Data security and compliance | Get a security/compliance confirmation when you use a third-party AI service, transfer data across borders, or use customer files, sensitive industry data or private user data | No launch review |

### 14.1 Changes in a combined algorithm chain

When several algorithms or strategies make up one product capability, every change to one of them must answer three questions:

| Question | Must produce |
|---|---|
| Which part changed? | Diagram of the real chain, entry points, modules, upstream and downstream interfaces, version identifiers. Take the chain from product documents, technical documents, code or logs; never add a node from experience |
| Who is affected? | Affected entry points, data sources, tools, knowledge bases, third-party services, front-end display, event tracking, billing, monitoring and rollback path |
| How do we prove that the whole did not get worse? | Module-level evaluation, interface contract tests, end-to-end regression, replay of the old version, observation of the experiment or rollout |

Accept the change at all three levels:

| Level | What to look at |
|---|---|
| Module | Algorithm quality, error types, latency, cost and error fallback of the changed module |
| Chain | Whether upstream and downstream input/output contracts, version propagation, logs and event tracking, error handling and rollback work |
| Product | Whether the business baseline, user flow, risk samples and live rollout observation meet the standard |

If you cannot confirm the real chain, the project must not enter the launch review; verify the chain first.

Split the evaluation set into at least three:

- **Fixed benchmark set:** compares the old version, new version, third-party solutions and industry benchmarks with the same definitions.
- **Regression set of failure cases:** live problems, problems found in human review and past serious errors must go in. Run it for every release.
- **Rollout observation set:** comes from real live traffic and shows whether the new version suits what users enter now.

## 15. Execution spec

The [launch execution spec](algorithm-launch-execution-spec.md) has the detailed requirements: baseline freeze, experiment or gradual rollout, acceptance of combined chains, monitoring and rollback, evaluation-set governance, cost-benefit and third-party comparison, and operation after full launch.

## 16. Launch review conclusions

A launch review can end in only four ways:

| Conclusion | Meaning |
|---|---|
| Full launch allowed | Every gate passed and the experiment or rollout result is stable |
| Experiment or gradual rollout allowed | The basic gates passed, but the version needs observation on a small share of traffic |
| Launch postponed | Material, metrics or risks have gaps; review again once they are closed |
| Launch forbidden | Core metrics, business metrics, engineering capability or risk fallback fall short |

Never put a vague statement such as "basically fine", "no big problem" or "launch first and see" in place of a conclusion.

## 17. Veto items

In principle, any one of these stops the launch:

- The business launch baseline or the business metric acceptance criteria are missing.
- The business baseline, a core threshold, the sample definition or the stop rule was changed on the spot in the launch review.
- The product definition is missing, or does not state the users, scenario, flow, boundary and business goal.
- The business baseline is not part of event tracking, the dashboard, experiment or rollout observation and rollback decisions.
- The evaluation report is missing.
- The comparison of the core metrics of the old and new versions is missing.
- The description of the evaluation dataset is missing.
- The evaluation set version, the labeling rules, or the description of the fixed benchmark set or of the regression set of failure cases is missing.
- The version record of the model, prompt, retrieval, knowledge base, index, tools, post-processing or third-party service is missing.
- The experiment or rollout plan is missing, or logs, event tracking and dashboards cannot tell the versions apart.
- The alert thresholds, response times, rollback time limit or the person authorized to roll back is missing.
- The evaluation set was contaminated by training or tuning and is still used as the fixed benchmark set.
- A new capability has no cost-benefit case for building in-house against a third party.
- A new capability has no industry/third-party quality comparison.
- A third-party AI service, customer files, sensitive industry data or private user data are used without a security/compliance confirmation.
- The algorithm metrics meet the standard but a core business metric is below the minimum launch standard.
- Only local algorithm metrics are given for a long chain, and the overall business metrics were not assessed.
- An algorithm engineering metric falls short, including latency, success rate, timeout rate, cost or stability.
- There is no experiment or gradual rollout, no monitoring, no drift observation, no rollback, or no fallback.
- There are high-risk error samples but no way of handling them.
- A key owner has not confirmed the risks and the launch conclusion.

## 18. Appendix: launch checklist

Check item by item with the [launch checklist](algorithm-launch-checklist.md).

## 19. Appendix: evaluation report template

The format of the evaluation report is in the [evaluation report template](algorithm-launch-evaluation-report-template.md).
