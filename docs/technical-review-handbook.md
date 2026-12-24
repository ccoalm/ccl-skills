# Reviewing a technical solution

> The core of reviewing a technical solution is not "find a clever model to pick holes". It is **routing to the matching owner skills by the concerns the solution touches**. The implementer first self-reviews against those owners' criteria until it converges; then an external or second review model (Codex, Claude and so on) challenges it independently. The authoritative gates are in the source of each owner skill; this handbook is the working view.

## When to use it

- You need to review a technical solution or design draft (yours or someone else's).
- The solution spans several owners (backend architecture + platform + security + testing…).

**Not for**:

- A narrow diff or a change to one file → [`code-review`](../skills/code-review/SKILL.md)
- Being questioned about the direction one question at a time, instead of receiving review comments → [`grill-me`](../skills/grill-me/SKILL.md)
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

> Security cuts across concerns and has no single owner. The risk level and gates belong to `feature-risk-router`; the substance is spread over the owners (fail-closed and authorization in architecture, mTLS/zero-trust in connectivity, audit and masking in observability). Setting a risk level alone does not mean security has been reviewed.

## Four firm rules

1. **First list the concerns and confirm the smallest complete set of owners this solution touches** (not every skill), and load the relevant SKILL.md files or sections as needed. Do not discover them one by one along the way, and do not patch domain by domain. One missed concern (for example a mesh without the connectivity skill loaded) means the review is incomplete.
2. **Self-review until it converges, then hand over for the independent review**: the implementer first walks the affected branches, states and failure paths along the real change and the owners' criteria; adds the security, privacy, authority and data-loss axes by risk; and runs verification until it passes as expected. Self-review is not "I think it is fine", and it cannot replace, shorten or soften the independent review that follows.
3. **The owner skill is the review gate; a second review model only adds to it**: a second model runs below or after the owners' self-review and is never the gate itself. (When a model is the host doing the work, it still follows the owner skills; "only adds" refers only to its role as a second reviewer.)
   - Which client to choose, and how to make sure the review comes from another model family, belongs to [`code-review`](../skills/code-review/SKILL.md). Do not assemble CLI commands by hand.
4. **The owner covers the substance of the design as well as the review**: calling the entry router (`product-rd-workflow`) does not mean the owners have been dispatched. Really load the owner skills in the design stage to produce the substance, not only when you review.

> The authoritative definitions of these four are in the technical design gate of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md), in the candidate binding and review chain of [`code-review`](../skills/code-review/SKILL.md), and in the delegation rules of [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).

## A retrospective after the review explains failures and stable successes

- Trace an escaped defect, a repeated high-priority problem, a key concern nobody reviewed, repeated corrections from the user or a production incident to a point where it could have been prevented.
- If one kind of solution goes through review smoothly several times in a row, say which checks, boundaries or evidence made it succeed, and judge whether they are worth making the default.
- A root cause that stops at "the rule was not applied / a matter of discipline / will pay attention / put it in personal memory" is carelessness in disguise, not a root cause.
- When the root cause is "**the rule was there but did not trigger**", keep asking "**why was there no mechanism to trigger it**", and put the trigger mechanism (a trigger, gate or validator) into a **shared skill**. Personal memory does nothing for another agent or project.
- Retrospectives and lasting lessons go through [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md). When you change the behavior of a skill, complete the independent fact check, the adversarial check and the check for sensitive information separately.

## Key gates

- **What you review must be a design at review level, not a spec + plan** (going into implementation with only a spec + plan is a process defect). It must contain:
  - interfaces/contracts and data flow;
  - key decisions + rejected alternatives;
  - failure modes and high-risk handling (idempotence / server-side quotas / concurrency / rollback);
  - acceptance items by owner (release plan / observability metrics / test strategy / rollback drill).
- **Set the risk level by default, not only "when it is unclear"**: a technical solution goes through [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) first, for its risk tags and the gates it needs. Money, permissions, data isolation and contracts with external consumers are high risk.
- **A review produces a record**: each finding has a severity, owner, evidence anchor and disposition, plus the open items and the identity of the reviewer or tool; high risk adds the sign-off status and who signed. Store it as an artifact, not as something said aloud.
- **The self-review can be checked too**: record the candidate scope, the owners and risk axes, the key paths walked, and the verification commands really run with their results. Fix problems on the implementer's side until it converges, then freeze the candidate for the independent review. Do not hand an unconverged candidate to an external model so that it finds the main problems for you.
- **Human sign-off for high risk**: money, permissions, data isolation, and contract or API changes for external consumers, over the three stages of design, implementation and launch. The owner signs off before the merge or launch, and the independent adversarial review comes first.
- **Closing the document**: every full rewrite or new sync goes through the closeout of [`tighten-doc`](../skills/tighten-doc/SKILL.md). Name the source of truth and check that both sides match after a sync. The history of the review and the document's own version notes do not go into the deliverable.
- **Without evidence, do not claim a pass**: a review conclusion includes the owner, the findings and their disposition.

## Worked example: reviewing a "unified configuration and secrets platform" solution

1. List the concerns: architecture + connectivity (Istio/lanes) + release (several environments/promotion) + observability (audit/alerts) + security.
2. The implementer self-reviews owner by owner until it converges and runs the evidence, then freezes the candidate and hands it to `code-review` for a challenge by another model family.
3. Found and fixed: failed audit writes are fail-open or fail-closed **by risk level** (failing closed everywhere would destroy availability), **how the metric is defined** for the delay until a revoked permission takes effect, **tiers** of security alerts (page or notification), and protection against a forged env.

## Further reading

- [Building a requirement, adding a feature, refactoring](feature-delivery-handbook.md): the technical design gate is part of this lifecycle
- [Platform infrastructure](platform-infra-handbook.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md)
- [Writing and polishing documents](doc-writing-handbook.md)
