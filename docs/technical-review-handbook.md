# Reviewing a technical design

> Asking a clever model to pick holes in a design is not a review. **Find out which concerns the design touches, and check each one against the skill that owns it.** The person or agent who wrote the design does this first and keeps going until nothing new turns up. Then a second model, such as Codex or Claude, challenges it independently. The gates themselves are defined in the owner skills; this handbook shows how to use them. If this page and a skill differ, follow the skill.

## When to use it

- You need to review a technical design or a draft of one, yours or someone else's.
- The design touches several areas, such as backend architecture, platform, security and testing.

**Use something else** when:

- you are reviewing a narrow diff or a change to one file → [`code-review`](../skills/code-review/SKILL.md)
- you want to be questioned about the direction, one question at a time, instead of getting review comments → [`grill-me`](../skills/grill-me/SKILL.md)
- only the wording needs work → [`tighten-doc`](../skills/tighten-doc/SKILL.md)
- you are reproducing and classifying one bug → [`defect-diagnosis`](../skills/defect-diagnosis/SKILL.md)

## The steps

```mermaid
flowchart TD
  S["A technical design needs a review"] --> E["① List the concerns it touches"]
  E --> L["② Find the smallest set of owner skills that covers all of them, and load it before you draft the design, not only for the review"]
  L --> R["③ The author checks the design against each owner's criteria and each risk until nothing new turns up"]
  R --> X["④ Freeze this version and hand it to code-review for an independent review and challenge"]
  X --> F["⑤ Check each finding against the code or other direct evidence. Each fix creates a new version, which the author reviews again"]
  F --> C["⑥ After the last external review, record the exact commit or content hash it covered. A model's review never makes a decision that is reserved for a person"]
  C --> T["⑦ Finish with tighten-doc, keep the document's existing style, and update any other copy of it"]
```

## Which skill owns which concern

| What the design touches | Owner skill |
|---|---|
| Backend architecture: service boundaries, contracts, data ownership, consistency | [`software-architecture`](../skills/software-architecture/SKILL.md) |
| Connectivity: service mesh, traffic lanes (separate routes for environments and test traffic), mTLS, retries, timeouts, circuit breaking, baggage propagation | [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) |
| Release: multiple environments, gradual rollout, promotion, secret distribution, rollback | [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) |
| Observability: audit records, logs and traces, SLI/SLO, alerts | [`platform-observability`](../skills/platform-observability/SKILL.md) |
| Risk level, high-risk gates, what needs confirmation from security | [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) |
| LLM, agent, RAG, evaluation | [`llm-inference-integration`](../skills/llm-inference-integration/SKILL.md) |
| Test layers and acceptance | [`testing-strategy`](../skills/testing-strategy/SKILL.md) |
| Visible UI and interaction | [`product-ui-ux-design`](../skills/product-ui-ux-design/SKILL.md) |
| Delivery across stages, lifecycle gates | [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md), which routes the work |
| Running a production release, release documents | [`release-coordination`](../skills/release-coordination/SKILL.md) / [`release-doc-writer`](../skills/release-doc-writer/SKILL.md) |
| Open research questions: alternatives, competitors, the domain | [`multi-perspective-research`](../skills/multi-perspective-research/SKILL.md) does the research; the owners in this table still make the decision |

> No single skill owns security. `feature-risk-router` sets the risk level and the gates, and each owner checks its own part: architecture covers authorization and failing closed, connectivity covers mTLS and zero trust, and observability covers audit records and masking. Setting a risk level is not a security review.

## Four firm rules

1. **List the concerns first, then find the smallest set of owners that covers all of them.** You do not need every skill, and of each owner you load only the SKILL.md and the sections that matter for the design. But load the whole set before you start drafting. Do not discover owners one at a time along the way or patch one area after another. If you miss one, the review is incomplete: for example, the design uses a mesh and you never loaded the connectivity skill.
2. **The author reviews first, until nothing new turns up, and only then hands over.** Follow the real change through every branch, state and failure path it affects, using the owners' criteria. Also check security, privacy, authority (who may decide or do each thing) and data loss as far as the risk requires, and run the checks until they pass as expected. "I think it is fine" is not a review. The author's review also never replaces, shortens or softens the independent one that follows.
3. **The owner skill is the gate; a second model only adds to it.** The second model's review comes after the check against the owners' criteria and is never the gate itself. This is about its role as second reviewer: a model that does the work itself follows the owner skills like anyone else.
   - [`code-review`](../skills/code-review/SKILL.md) decides which client to use and makes sure the reviewer comes from another model family. Do not put CLI commands together by hand.
4. **Owners shape the design as well as review it.** Calling `product-rd-workflow` does not bring in the owners. You must load their skills while you design, to produce the content, and not only when you review.

> These rules are defined in the technical design gate of [`product-rd-workflow`](../skills/product-rd-workflow/SKILL.md), in how [`code-review`](../skills/code-review/SKILL.md) binds a review to the exact content it covered, and in the delegation rules of [`multi-agent-delegation`](../skills/multi-agent-delegation/SKILL.md).

## What a review needs

- **A design detailed enough to review.** A spec and a plan are not enough, and starting implementation with only those is a process defect. The design must contain:
  - interfaces, contracts and data flow;
  - the key decisions and the options you rejected;
  - what can fail, and how high-risk parts are handled: idempotence, server-side quotas, concurrency, rollback;
  - acceptance items for each owner: release plan, metrics, test strategy, rollback drill.
- **A risk level.** Set one by default, not only when the risk is unclear: put a technical design through [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) first to get its risk tags and the gates it needs. Money, permissions, data isolation and contracts with external consumers are high risk.
- **A record of the author's own review that others can check**: which files and which exact version you covered, which owners and risks, which key paths you walked, and which verification commands you actually ran, with their results. Fix the problems you find until nothing new turns up, and only then freeze the version for the independent review. Do not hand over unfinished work so that an external model finds the main problems for you.
- **A written record of the result.** Each finding gets a severity, an owner, the evidence it rests on and what was done about it. Also record what is still open and who or what did the review. For high risk, add whether it was signed off and by whom. Keep the record as an artifact, such as a commit or a page with a version history; telling someone is not enough.
- **Human sign-off for high risk.** This covers money, permissions, data isolation, and contract or API changes for external consumers, in all three stages: design, implementation and launch. The independent adversarial review comes first. Then the person responsible signs off, before the merge or launch. The person who asked for the work can be the one who signs only if nobody else is named as responsible, no platform rule requires someone else's approval, and everything the change touches belongs to them: no customer data, nobody else's production environment, no third-party account. Local implementation that can be undone does not have to wait for the sign-off, unless a stricter rule of the user, the repository or the team says so.
- **A clean document.** Every time you rewrite the whole document or sync it to another copy, such as a wiki page, run the final checks of [`tighten-doc`](../skills/tighten-doc/SKILL.md). Say which copy is the source of truth, and check that the copies match. Keep the review history and the document's own version notes out of it.
- **Evidence behind the conclusion.** Every review conclusion must name the owners, their findings and what was done about each one. Without that, do not say that the design passed.

## Learning from the review

- **When something went wrong**, trace it to a point where you could have prevented it. That applies when a defect escaped, a high-priority problem came back, nobody reviewed a key concern, the user had to correct the same thing again and again, or production had an incident.
- **When one kind of design keeps passing smoothly**, work out which checks, boundaries or evidence made the difference and whether they should become the default.
- **Do not stop at "the rule was not followed", "we need more discipline", "I will be more careful" or "I will remember it".** That only says that someone was careless. It is not a root cause.
- **If the rule existed but nobody applied it**, ask why nothing triggered it. Then put the missing trigger, gate or validator into a **shared skill**. Personal memory does nothing for another agent or project.
- **Use [`skill-extraction-workflow`](../skills/skill-extraction-workflow/SKILL.md)** for retrospectives and lessons worth keeping. When you change how a skill behaves, complete three separate checks: an independent fact check, an adversarial check and a check for sensitive information.

## Worked example: a unified platform for configuration and secrets

1. List the concerns: architecture, connectivity (Istio and lanes), release (multiple environments and promotion), observability (audit and alerts) and security.
2. The author reviews the design owner by owner until nothing new turns up and runs all the checks. Then they freeze that version and hand it to `code-review` for a challenge by another model family.
3. The review finds four problems, and they are fixed:
   - When an audit write fails, the platform now blocks or continues **depending on the risk level**. Blocking every time would have destroyed availability.
   - The time a revoked permission takes to stop working now has a **defined metric**.
   - Security alerts now have **levels**: some page someone, others only notify.
   - The design now protects against a forged environment name.

## Further reading

- [Delivering features and refactors](feature-delivery-handbook.md): the technical design gate is part of this lifecycle
- [Platform infrastructure](platform-infra-handbook.md)
- [Retrospectives, lasting lessons and improving skills](skill-extraction-handbook.md)
- [Writing and polishing documents](doc-writing-handbook.md)
