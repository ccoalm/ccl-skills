---
name: requirement-doc-writer
description: "Write the PRD once requirements are settled. Triggers: 写 PRD, 产品需求文档, 需求说明. Unsettled → requirement-intent; wrong content → product-rd-workflow."
---

# Requirement Doc Writer

After the lifecycle has issued `PRD Ready`, assemble the closed requirements into a PRD that people can understand and review. Use this skill once the clarification, baseline and scope closure material exists and every requirement point has a settled decision.

## Hard rules (read first; they apply throughout)

1. **Ready is a gate, not a wording.** Accept only a lifecycle-issued `PRD Ready` bound to `product`, `version`, `scope`, `closure_table_revision`, `behavior_inventory_revision` and `issued_at`. If a binding does not match or an input changed, return to the lifecycle for a new verdict. If any P0 row is not `closed`, or any Ready condition is not met, **never produce a PRD**. The words used do not decide the status; the meaning of the closure table is the gate.
2. **While the verdict is `PRD Not Ready`, output no PRD title, table of contents, skeleton, template or text.** Do not name WIP, a discussion draft or meeting material a PRD either. Output only the product decision view and keep the references to the machine register. Do not delete the underlying audit fields.
3. **The writer does not change facts.** Never change a derivation, decision authority, decision evidence or row status. Never turn a `human-decision` field into an automatic one (`requester-default`, level 4 of the closure contract, is authorized by the requester and does not count as automatic). Never set a whole row to `closed`.
4. **The writer does no technical design.** Never design an agent's technical schema, prompt/model policy, tool contract or eval implementation. Those go to `llm-inference-integration`, the architecture or stack owner, and `testing-strategy`. The writer only checks that on the machine side the named references, applicable versions, owners and item-by-item traceability are complete.
5. **The writer does not stand in for the design owner.** For a product with a UI or anything users can see, `product-ui-ux-design` produces or reviews the IA, interaction, page states and prototype. The writer only transfers confirmed content.

### Security four questions (a match blocks)

When the PRD touches identity, billing, quota, tenant or user isolation, permissions, deletion or overwriting, the document must have a "Security and abuse" section with the answer to each of the security four questions. When nothing matches, record "no security-sensitive input" explicitly.

On a match:

1. Read `references/security-four-questions.md` before you answer. It is the canonical text of the questions and also says where the answers go.
2. Answer the questions one by one, and name in the artifact the canonical file your answers are based on, `security-four-questions.md`.
   (Measured: an older version that demanded one **fixed phrase** was followed only 20.5% of the time, while answering one by one and naming the source file reached 82% and 59%. This repository cannot check an artifact at run time, so it asks only for substance that can be checked, not for a stamp that cannot.)
3. Answering from memory or from a paraphrase, not naming the source, and recording "no match" after a match are all violations.

**If you cannot read the file** (no file-reading tool in this session, file missing, read failed), never claim that you read it. Do this instead:

- Write `basis: unavailable (<reason>)`.
- Answer as well as you can from the always-on reflex, mark this section `interim` and write down what would lift that.
- Hand the gap and its risk tags to `feature-risk-router`. The risk owner decides whether to accept a **postponement**. That accepts a delay, not a closure: before this section is formally closed, the canonical file must really be read and every question answered again. Neither the agent nor whoever raised the requirement may declare it closed.

The always-on reflex is in agent-context/session-start.md "Security four questions". This section only says where the answers go in this artifact and who takes over.

After a match, the PRD only finishes expressing the requirement. Risk tags and gates go to `feature-risk-router`, and the delivery lifecycle goes to `product-rd-workflow`.

## Output

Read `references/requirement-closure-contract.md` before you write. Once the gate is passed, assemble the reader-facing PRD: **first help the reader understand the product, then state the closed product decisions, business rules, boundaries and acceptance.** The text answers three questions first:

1. **What product is this?** Distinguish target users from non-target users, the problem that triggers use from a general wish, and observable results from slogans. State the value, the P0 results and at least one explicit non-goal. A sentence that would still fit many unrelated products after you swap the product name does not qualify.
2. **What are its modules, or an equivalent structure?** Define a module by a stable product capability, business responsibility or value stream that takes part in an end-to-end change of state or result, and describe its purpose, input, output, upstream and downstream. Never define a module by route, menu, page or dialog. Pages must map to modules; if you cannot state the product responsibility or result without the page name, it is not a module. A product without pages may use a capability map, value stream, role responsibilities or state flow, but must state the boundaries of responsibility, the relationships and how it runs end to end. Never invent modules or pages.
3. **How does the product run end to end?** The main chain, and the key errors, corrections and ways back.

This order is recommended for the text. You may adapt it to the reader, but **understanding of the product must come before the details of the rules**:

| Section | Content |
| --- | --- |
| Product overview | Users, problem, value, P0 results, non-goals |
| Module map | Purpose, input, output, upstream and downstream of each product module, and how the modules relate |
| Core flow | End-to-end main chain, key state changes and results; for a product with a UI or anything users can see, also the flow detail and key branches |
| Module / page experience and prototype | Mapping of modules to pages, information architecture, relationships between screens, page states, and the prototype that the design owner produced or reviewed |
| Key business rules | Closed product decisions, thresholds, constraints and when they apply |
| Errors and recovery | Key errors, cancel, correction, retry, recovery and rollback |
| Roles / security boundary | Roles, permissions, trust boundary and matches of the security four questions |
| End-to-end acceptance scenarios | Organized by main, negative and boundary scenario or by capability; do not copy the machine trace table item by item |
| Scope / dependencies / release boundary | In/out scope, version slices, dependencies, release conditions and what is not promised |

`references/prd-composition-contract.md` holds the contract for flow detail and prototypes, how to split acceptance scenarios, the coverage check against the closure table, the cold-reader retelling gate, and the rule that splitting into layers must not lose content. Read it before you assemble the text.

## Workflow

1. Verify the Ready verdict: confirm that the lifecycle reconciled the behavior inventory, checked the sub-items of compound fields, has valid evidence of human decisions, checked security and compliance item by item, and set all P0 rows to `closed`.
2. `PRD Not Ready`: output the product decision view as hard rule 2 says, and stop here.
3. `PRD Ready`: fix the document's goal and readers. Use the closure table as input and evidence for the reader-facing PRD. Do not reinterpret or re-sign decisions, and do not project the full closure table into the text.
4. Assemble the text by the three questions and the section contract above, with the details in `references/prd-composition-contract.md`.
5. For a product with a UI or anything users can see, check that `product-ui-ux-design` produced or reviewed the IA, flows, page states and prototype. If the product involves an agent, an LLM, RAG or automatic judgment, check the reference to a separate Agent/Machine Spec. Hand gaps to the owner concerned.
6. Build the minimal references: name, location, version and owner of the machine register, design artifacts, Agent/Machine Spec and test evidence.
7. Fill in the basis, and write acceptance by the scenario-splitting rule. Never write something without a source as a settled conclusion.
8. Run `tighten-doc` to get the final post-tighten candidate.
9. Run the coverage check against the closure table on the final candidate and generate the derived coverage index on the machine side. If any applicable facet has no place in the text, it fails.
10. Run the cold-reader retelling gate on the same final candidate, and save the result and the omissions.
11. Hand over: the development plan returns to `product-rd-workflow`, TCs go to `test-artifact-management`, and technical specifications and evaluation tools go to their owners. **Publish, share, sync or commit only after both the coverage check and the independent retelling have passed.**

## When to use another skill

- The substance of the requirement is not clarified → `requirement-intent`.
- The current state does not meet the three-value and evidence requirements of the shared contract → `requirement-baseline`. Never write an authoritative baseline as N/A.
- Scope, version slices or open decisions are not closed → `requirement-scope`.
- IA, interaction, page states and prototypes of a product with a UI or anything users can see → `product-ui-ux-design`; the implementation → the owner of the web, app or miniapp stack.
- Only polishing a finished document, cutting filler or restructuring → `tighten-doc`.
- Test case documents, Feishu/Bitable TC → `test-artifact-management`; test layers and coverage strategy → `testing-strategy`.
- Multi-stage delivery, technical solution, implementation or release plan → `product-rd-workflow`.

## Completion criteria

Each item can be checked. If one is missing, the result is `interim`, not complete:

- All six fields that Ready is bound to were checked, and every P0 row of the current `version` / `scope` is `closed`.
- The text answers all three questions, and "What product is this?" survives swapping the product name.
- Every module has a purpose, input, output, upstream and downstream. No pseudo-module is defined by a page or menu.
- The coverage check against the closure table was run, the coverage index was generated, and no applicable facet lacks a place in the text.
- The cold-reader retelling gate was run (the reviewer took no part in drafting, had a fresh context and saw only the text), the omissions are recorded, and none is substantive.
- `tighten-doc` was run on the final candidate, and the coverage check and the retelling were run on the post-tighten candidate.
- Security four questions: "no match" is recorded, or all four answers are given and the canonical file they are based on is named. If the file could not be read, `unavailable (<reason>)` is written and the section is marked interim.

## Output template

Fill it in in the user's language.

### Only when PRD Ready

```text
PRD / requirements document
1. Product overview (users / problem / value / P0 results / non-goals)
2. Module map or equivalent structure (responsibility / input / output / upstream and downstream)
3. Core flow and flow detail (end-to-end main chain / actions / responses / states / branches)
4. Module / page experience, information architecture and prototype (without a UI, write the basis for N/A)
5. Key business rules
6. Errors and recovery (errors / correction / rollback)
7. Roles and security boundary
   - Security four questions: no match / <all four answers>
   - Basis: <if you read it, write `security-four-questions.md`; if not, write `unavailable (<reason>)` and mark this section interim. Never leave it empty>
8. End-to-end acceptance scenarios
9. Scope, dependencies and release boundary

Minimal references
- artifact / location / version / owner

Agent/Machine Spec reference (only when an agent, an LLM, RAG or automatic judgment is involved)
- artifact / location / version / owner
```

### PRD Not Ready

```text
Product decision view
- Question to decide:
- Candidates / recommendation:
- Cost:
- accountable_owner: <a named human owner with the authority; when the requester is the only person accountable, write "requester">
- Affected requirement / P0:

Next action
- <the smallest evidence, authorization or decision action>

Machine register
- <reference to the closure table, or an appendix; keep all per-field audit metadata>
```

## Reference Loading

- `references/requirement-closure-contract.md`: the only canonical requirement closure table. Always read it before you write.
- `references/security-four-questions.md`: the security four questions and where each owner's answers go. Always read it on a match.
- `references/prd-composition-contract.md`: contract for flow detail and prototypes, splitting acceptance scenarios, coverage check against the closure table, cold-reader retelling gate, and layers without lost content.
