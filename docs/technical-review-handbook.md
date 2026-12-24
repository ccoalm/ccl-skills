# Reviewing a technical solution

> To review a technical solution well, do not just ask a clever model to pick holes in it. **Look at which concerns the solution touches, and route each one to its owner skill.** The implementer first reviews the solution against those owners' criteria until nothing new turns up. Then an external or second review model (Codex, Claude and so on) challenges it independently. The authoritative gates are in the source of each owner skill; this handbook shows how to use them.

## When to use it

- You need to review a technical solution or design draft (yours or someone else's).
- The solution spans several owners (backend architecture + platform + security + testing…).

**Not for**:

- A narrow diff or a change to one file → [`code-review`](../skills/code-review/SKILL.md)
- You want to be questioned about the direction one question at a time, instead of receiving review comments → [`grill-me`](../skills/grill-me/SKILL.md)
- Polishing the wording only → [`tighten-doc`](../skills/tighten-doc/SKILL.md)
- Reproducing and classifying one bug → [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md)

## The flow at a glance

```mermaid
flowchart TD
  S["A technical solution needs a review"] --> E["① List the concerns the solution touches"]
  E --> L["② Confirm the smallest complete set of owners it touches, and load them as needed (from the design stage, not only for the review)"]
  L --> R["③ The implementer self-reviews by owner / risk axis until it converges"]
  R --> X["④ Freeze the candidate and hand it to code-review for an independent review / challenge"]
  X --> F["⑤ Trace findings to first-hand evidence; a fix makes a new candidate, which is self-reviewed again"]
  F --> C["⑥ After the final external review, bind the exact candidate; human authority stays outside"]
  C --> T["⑦ Close with tighten-doc and sync in the existing style"]
```

## ① Route each concern to its owner skill

| Concern the solution touches | Owner skill |
|---|---|
| Backend architecture: service boundaries / contracts / data ownership / consistency | [`software-architecture`](../skills/software-architecture/SKILL.md) |
| Connectivity: mesh / lanes / mTLS / retries, timeouts, circuit breaking / baggage propagation | [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) |
| Release: several environments / gradual rollout / promotion / secret distribution / rollback | [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) |
| Observability: audit / logs and traces / SLI/SLO / alerts | [`platform-observability`](../skills/platform-observability/SKILL.md) |
| Risk level / high-risk gates / the boundary for security confirmation | [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) |
| LLM / agent / RAG / evaluation | [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) |
| Choosing test layers / acceptance | [`testing-strategy`](../skills/testing-strategy/SKILL.md) |
| Visible UI / interaction | [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) |
| Delivery across stages / lifecycle gates | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md) (the entry router) |
| Running a production release / release documents | [`release-coordination`](../skills/release-coordination/SKILL.md) / [`release-doc-writer`](../skills/release-doc-writer/SKILL.md) |
| The solution lacks a factual basis (selection, competitors, domain) | [`multi-perspective-research`](../skills/multi-perspective-research/SKILL.md) produces the research; the decision still goes back to the owners in this table |

> Security cuts across concerns and has no single owner. `feature-risk-router` sets the risk level and the gates; each owner covers its own part of the substance (fail-closed and authorization in architecture, mTLS/zero-trust in connectivity, audit and masking in observability). If you have only set a risk level, you have not reviewed security.

## Four firm rules

1. **First list the concerns and confirm the smallest complete set of owners this solution touches** (not every skill), and load the relevant SKILL.md files or sections as needed. Do not discover them one by one along the way, and do not patch domain by domain. If you miss one concern (for example, the solution uses a mesh and you did not load the connectivity skill), the review is incomplete.
2. **Self-review until it converges, that is, until nothing new turns up; then hand over for the independent review**: the implementer first follows the real change and the owners' criteria through the affected branches, states and failure paths. They add the security, privacy, authority and data-loss axes according to the risk, and run verification until it passes as expected. "I think it is fine" is not a self-review, and a self-review cannot replace, shorten or soften the independent review that follows.
3. **The owner skill is the review gate; a second review model only adds to it**: a second model runs below or after the self-review against the owners' criteria and is never the gate itself. (When a model is the host doing the work, it still follows the owner skills; "only adds" refers only to its role as a second reviewer.)
   - Which client to choose, and how to make sure the review comes from another model family, belongs to [`code-review`](../skills/code-review/SKILL.md). Do not assemble CLI commands by hand.
4. **The owner covers the substance of the design as well as the review**: calling the entry router (`product-rd-workflow`) does not mean that the owners have been dispatched. You must load the owner skills in the design stage, to produce the substance, and not only when you review.

> The authoritative definitions of these four are in the technical design gate of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md), in the candidate binding and review chain of [`code-review`](../skills/code-review/SKILL.md), and in the delegation rules of [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).

## A retrospective after the review explains failures and stable successes

- If a defect escaped, a high-priority problem came back, nobody reviewed a key concern, the user had to correct the same thing repeatedly or a production incident happened, you must trace it to a point where you could have prevented it.
- If one kind of solution goes through review smoothly several times in a row, say which checks, boundaries or evidence made it succeed, and judge whether they are worth making the default.
- If your root cause stops at "the rule was not applied / a matter of discipline / will pay attention / put it in personal memory", you have only said "carelessness" in other words. That is not a root cause.
- When the root cause is "**the rule was there but did not trigger**", keep asking "**why was there no mechanism to trigger it**", and put the trigger mechanism (a trigger, gate or validator) into a **shared skill**. Personal memory does nothing for another agent or project.
- For retrospectives and lasting lessons, use [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md). When you change the behavior of a skill, complete the independent fact check, the adversarial check and the check for sensitive information separately.

## Key gates

- **What you review must be a design detailed enough to review, not a spec + plan** (going into implementation with only a spec + plan is a process defect). It must contain:
  - interfaces/contracts and data flow;
  - key decisions + rejected alternatives;
  - failure modes and high-risk handling (idempotence / server-side quotas / concurrency / rollback);
  - acceptance items by owner (release plan / observability metrics / test strategy / rollback drill).
- **Set the risk level by default, not only "when it is unclear"**: by default, put a technical solution through [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) first to get its risk tags and the gates it needs. Money, permissions, data isolation and contracts with external consumers are high risk.
- **A review produces a record**: give each finding a severity, an owner, an evidence anchor and a disposition. Also record the open items and the identity of the reviewer or tool. For high risk, add the sign-off status and who signed. Store the record as an artifact; saying it aloud is not enough.
- **Others must be able to check the self-review too**: record the candidate scope, the owners and risk axes, the key paths you walked, and the verification commands you really ran with their results. Implementers fix the problems on their own side until nothing new turns up, and only then freeze the candidate for the independent review. Do not hand over an unfinished candidate so that an external model finds the main problems for you.
- **High risk needs human sign-off**: this covers money, permissions, data isolation, and contract or API changes for external consumers, in all three stages: design, implementation and launch. The independent adversarial review comes first, and the owner signs off before the merge or launch.
- **Close the document**: every time you rewrite the whole document or sync it again, run the closeout of [`tighten-doc`](../skills/tighten-doc/SKILL.md). Name the source of truth and check that both sides match after a sync. Keep the history of the review and the document's own version notes out of the deliverable.
- **Without evidence, do not claim a pass**: a review conclusion must include the owner, the findings and their disposition.

## Worked example: reviewing a "unified configuration and secrets platform" solution

1. List the concerns: architecture + connectivity (Istio/lanes) + release (several environments/promotion) + observability (audit/alerts) + security.
2. The implementer reviews the solution owner by owner until nothing new turns up, and runs all the checks. Then they freeze the candidate and hand it to `code-review` for a challenge by another model family.
3. The review finds four problems, and they are fixed. Failed audit writes now fail open or closed **by risk level** (failing closed everywhere would destroy availability). There is a **definition of the metric** for how long a revoked permission takes to stop working. Security alerts have **tiers** (page or notification). The solution now protects against a forged env.

## Further reading

- [Building a requirement, adding a feature, refactoring](feature-delivery-handbook.md): the technical design gate is part of this lifecycle
- [Platform infrastructure](platform-infra-handbook.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md)
- [Writing and polishing documents](doc-writing-handbook.md)
