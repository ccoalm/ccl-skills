# Launch execution spec for algorithm services

Companion to the [launch gate SOP for algorithm capabilities](algorithm-launch-sop.md).

When the requester is the only person accountable, every owner in this document is the requester. Write it the way the last paragraph of section 4 of the [SOP](algorithm-launch-sop.md) says: no list of roles and no joint confirmation steps.

## 1. Baselines and thresholds

Settle the business baseline and the launch thresholds in the solution review and freeze them there, before development starts. The launch review only checks whether they are met; it cannot change the standard on the spot.

| Step | Requirement |
|---|---|
| Propose | The product owner proposes the business metrics, minimum launch standard and targets; algorithm, engineering, test and data add thresholds for the algorithm, engineering, cost and risk |
| Confirm | Confirm the metric definitions, data sources, dashboard location, statistical method and owners at the solution review |
| Freeze | Frozen metrics and thresholds go into the evaluation report; every later change must record the reason, the affected scope and who approved it |
| Exceptions | High-risk metrics such as high-risk factual errors, wrong answers to red-line questions, serious mistranslations and serious source-tracing errors have zero tolerance in principle; an exception must be approved in writing at project start or in the solution review (SOP §13.3) |
| Archive | Archive the thresholds, definitions, change records and review conclusions with the evaluation report |

## 2. Specification of the experiment or gradual rollout

| Case | Must state |
|---|---|
| A/B experiment | Purpose, random assignment, sample size, observation period, core metrics, guardrail metrics, stop rule, statistical method |
| Gradual rollout | Starting percentage, expansion step, time between expansions, pause conditions, rollback conditions, fallback version, isolation of key users or high-risk scenarios |
| Both | Version identifiers, logs and event tracking, dashboard groups, cost attribution, alerts on anomalies, and the owner |

## 3. Changes in a combined algorithm chain

When several algorithms, strategies, tools or services make up one product capability, never accept a change to one module by checking that module alone. Before launch, verify the real chain and run an end-to-end regression.

| Item | Requirement |
|---|---|
| Real chain | Confirm the real chain from product documents, technical documents, code, configuration or logs; never write an unconfirmed node as part of the existing chain |
| Affected scope | Mark the affected entry points, modules, data sources, tools, knowledge bases, third-party services, front-end display, event tracking, billing, monitoring and rollback path |
| Module acceptance | The changed module must have an old vs. new comparison, error type analysis, latency, cost and error fallback |
| Interface contract | Upstream and downstream input and output, version identifiers, error codes, timeouts, retries, degradation and log fields must be verifiable |
| End-to-end regression | Cover the path from the user's entry point to the final result on screen; for a long chain, also check whether any downstream business metric got worse |
| Version attribution | Logs, event tracking, the evaluation report and the rollout dashboard must point to the exact module version |

When QA query rewriting, knowledge base retrieval, hybrid retrieval, NL2SQL, agent/tool planning, SSE/SSE V2 or front-end streaming changes, both the module's own quality and the result of the whole QA chain must be checked and accepted.

### 3.1 How to accept the QA chain

The QA implementation changes from version to version, so launch acceptance does not hard-code module names. First verify the real chain of the version at hand, then accept it layer by layer.

```mermaid
flowchart LR
  A["User question"] --> B["Entry point/session/history"]
  B --> C["Question understanding"]
  C --> D["Retrieval/data query/tool call"]
  D --> E["Citations/source tracing"]
  E --> F["Answer generation"]
  F --> G["Streamed display/state write-back"]
```

| Layer | Must check |
|---|---|
| Entry point/session/history | The entry point works, the history context is correct, and the current file is not confused with earlier files |
| Question understanding | Multi-turn continuity, coreference resolution, query rewriting and intent detection do not turn the question into a wrong one |
| Retrieval/query/tool call | No regression in retrieval hits, data queries, tool choice, tool timeouts or the fallback for empty results |
| Citations/source tracing | Citation content, source, order, deduplication and front-end display are correct |
| Answer generation | Answers are accurate and trustworthy and do not over-answer; unanswerable and high-risk questions can be refused |
| Streamed display/state write-back | Time to first token, full response, stop, failure, timeout, reconnection and final states are correct |

Never present an unverified node as part of the real chain. When you find a node you are not sure about, mark it only as "affected scope to be confirmed" and do not make it a fixed step of launch acceptance.

## 4. Monitoring, drift and rollback time limits

Before launch, define the monitoring and rollback specification, and state how long handling takes once something triggers.

| Item | Must state |
|---|---|
| Alert threshold | Which metric, which absolute threshold or relative change, and how long it must last before the alert fires |
| Response time | How soon after the alert someone acknowledges it, how soon there is a decision, and who is responsible |
| Action | Stop expanding, degrade, switch back to the old version, switch to a third party, close the entry point, or fall back to people |
| Rollback time limit | Target time from the trigger condition being met to the rollback being finished |
| Authority | Who can pause, degrade or roll back directly, during and outside working hours |
| Verification | How to confirm after a rollback that the version, success rate, latency, cost and business metrics have recovered |

## 5. Evaluation-set governance

| Item | Must state |
|---|---|
| Contamination | Whether the evaluation set was used for training, fine-tuning, prompt tuning or writing manual rules; if it was, it cannot be the fixed benchmark set |
| Version control | Version number of the evaluation set, creation date, sample source, labeling rules, owner and storage location |
| Change process | Adding, deleting or relabeling samples must record the reason, who submitted it, who reviewed it and the affected scope |
| Retention | Evaluation sets and evaluation results of old versions must stay traceable |
| Separation of duties | In a high-risk project, the owner of the evaluation set and the owner of model optimization are different people in principle |

## 6. Cost-benefit and third-party comparison

Compare the cost-benefit of building in-house and of a third-party solution over the same time window and on the same dataset.

| Item | Must state |
|---|---|
| Cost | Development, labeling, evaluation, inference resources, operations and monitoring, third-party calls, compliance and security, and opportunity cost |
| Benefit | Better business metrics, lower cost, better experience, lower risk, accumulated data and control over the capability |
| Time window | At least a 6-month or 12-month view; never look only at the cost per call |
| Third-party comparison | Quality, latency, stability, price, data security, control, migration cost and exit plan |
| Conclusion | Build, buy, combine or postpone; the conclusion must state the key assumptions |

## 7. Operation after full launch

After full launch, reassess or rerun the core evaluation when:

- The model, prompt, retrieval strategy, index, knowledge base, a tool or a third-party service configuration changes.
- The live input distribution, share of unanswered questions, failure rate, timeout rate, cost or types of failure case clearly change.
- A serious high-risk factual error, a wrong answer to a red-line question, a serious mistranslation or a serious source-tracing error is found.
- The supplier changes the model, price, service commitment or data processing terms.
- A core business metric stays below the minimum launch standard.
