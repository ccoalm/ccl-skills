---
name: requirement-scope
description: "Decide what this version changes and what it leaves out. Triggers: appetite, timebox, 改动范围, 影响范围, MVP 边界, 版本切片, 哪些先不做, 非目标, 兼容与回滚边界. Goal still open → requirement-intent."
---

# Requirement Scope

Once the direction is set, define the boundary of the change: what this round changes and does not change, who is affected, what it depends on, how many versions it takes, and how much you are willing to spend. Use this skill when the question is which objects are affected or what can wait.

## Hard rules (read first; they apply throughout)

1. **P0 core in/out is closed by `human-decision`.** The agent must not decide it, and must not decide the product goal, the core path, the cost level or acceptance commitments either.
2. **As-is evidence does not settle the should-be scope.** Descriptive evidence such as code, data and architecture cannot decide by itself whether this round changes something.
3. **The boundary must be reviewable.** Write in/out as behavior boundaries. Never use a vague label that nobody can judge, such as "improve the experience".
4. **First decide whether appetite applies, then record the investment and tradeoffs.** [Shape Up's appetite](https://basecamp.com/shapeup/1.2-chapter-03) adjusts the scope to a fixed investment. Not every table of affected scope needs one.
   - When the task asks for an investment decision, or an investment limit already applies, record the confirmed limit and the scope that can give way when it is exceeded. While the tradeoff is undecided, keep the known limit, mark the unknown sub-items `open`, and go on to deliver the other fields. Never cut core scope, lower existing acceptance requirements or promise a date on your own.
   - Fill in a manual fallback only when business continuity, degradation or an approved decision really needs one. When it does not, write the reason; do not invent a manual takeover to fill the table.
   - When the task only lists what is affected and involves no investment decision, you may record `not-applicable` for the task's scope. If the user asks you to leave out details, do so in what you show, and keep confirmed constraints and undecided items in the closure table. Leaving something out of view does not withdraw a constraint or close an undecided commitment.
5. **Fill only your part of the closure table.** The only canonical text is `requirement-doc-writer/references/requirement-closure-contract.md`. This skill fills version, scope, appetite, dependencies and acceptance by the sub-items of each compound field, and records the derivation, decision authority and decision evidence for each. It may fill automatically only a single low-risk, reversible, non-core detail of display or wording, with `bounded-agent-policy` as decision_authority and an approved policy that you can cite. **While any applicable sub-item is open, the compound field and the whole row stay open/blocked.**
6. **"Non-goal" here is at change level:** objects that this round explicitly does not change, postpones, keeps compatible or need not migrate. "Which goals this round does not pursue" is at intent level and belongs to `requirement-intent`. In the same way, "acceptance" here means the acceptance boundary of each slice and what is not accepted, not the pass/fail condition of a feature.

### Security four questions (a match blocks)

When the scope touches identity, billing, quota, tenant or user isolation, permissions, deletion or overwriting, the scope table must record the answer to each of the security four questions, and **the negative cases go into the acceptance scope**. When nothing matches, record "no security-sensitive input" explicitly.

On a match:

1. Read `requirement-doc-writer/references/security-four-questions.md` before you answer. It is the canonical text of the questions and also says where this skill's answers go.
2. Answer the questions one by one, and name in the artifact the canonical file your answers are based on, `security-four-questions.md`.
   (Measured: an older version that demanded one **fixed phrase** was followed only 20.5% of the time, while answering one by one and naming the source file reached 82% and 59%. This repository cannot check an artifact at run time, so it asks only for substance that can be checked, not for a stamp that cannot.)
3. Answering from memory or from a paraphrase, not naming the source, and recording "no match" after a match are all violations.

**If you cannot read the file** (no file-reading tool in this session, file missing, read failed), never claim that you read it. Do this instead:

- Write `basis: unavailable (<reason>)`.
- Answer as well as you can from the always-on reflex, mark this section `interim` and write down what would lift that.
- Hand the gap and its risk tags to `feature-risk-router`. The risk owner decides whether to accept a **postponement**. That accepts a delay, not a closure: before this section is formally closed, the canonical file must really be read and every question answered again. Neither the agent nor whoever raised the requirement may declare it closed.

The always-on reflex is in agent-context/session-start.md "Security four questions". This section only says where the answers go in this artifact and who takes over.

After a match, first let `feature-risk-router` rate the risk and choose the gates. When the work enters the delivery plan, return to `product-rd-workflow`.

## Output

| Part | Content |
| --- | --- |
| In scope | Users, objects, flows, rules and UI/API/data results that this round must change |
| Out of scope (change-level non-goals) | What is explicitly unchanged, postponed, kept compatible or need not migrate |
| Affected objects | Roles, pages, entry points, APIs, data, operating rules, notifications, reports, permissions, documents |
| Version slices | MVP, later versions, migration/compatibility slices, rollback/degradation boundary |
| Appetite / timebox | Whether it applies and why; if it does, the confirmed investment limit, what gives way when it is exceeded, and the fallback where one is needed |
| Dependencies | Upstream decisions, external systems, data preparation, design, and actions by legal, operations or support |
| Risks | Permissions, isolation, billing/quota, deletion/overwriting, data migration, release complexity |
| Acceptance scope | For each slice, the observable acceptance boundary and what is not accepted |
| Requirement closure table | Version, scope, appetite, dependencies and acceptance boundary, as the shared contract says |

## Workflow

1. Fix the goal and the input: cite the clarified requirement or the facts from the baseline. A missing as-is fact does **not** send you back to `requirement-baseline` automatically. Mark it as unconfirmed, write down the gap and how to get the fact, and go on to deliver the scope table. Hand it back only when the user asks for a list of how things work today, or when the gap is so large that the scope table cannot stand; the second is a decision, not something for the agent to judge.
2. List the affected objects: go through users, flows, UI/API, data, permissions, operations and documents one by one.
3. Write the in/out scope by hard rules 2 and 3.
4. Slice the versions: list P0, later versions, migration, compatibility and rollback/degradation separately. Judge and fill in appetite by hard rule 4.
5. Mark dependencies and risks: pull out matches of the security four questions, dependencies on other teams and systems, and data risks.
6. Update the closure table (hard rule 5).
7. Write the acceptance scope: a pass/fail condition for each slice, what is not accepted, and the negative cases for every security match.
8. Route the next step: risk gate, PRD, development plan, testing strategy or TC.

## When to use another skill

- The direction is not set or the substance is unclear → `requirement-intent`.
- A list of how things work today and which capabilities exist → `requirement-baseline`.
- Risk rating, gradual rollout, choice of review and gates → `feature-risk-router`.
- Implementation plan, release plan, lifecycle across stages → `product-rd-workflow`.
- Choice of test layer, test matrix, CI gate → `testing-strategy`; structured TC / Feishu Bitable → `test-artifact-management`.
- Drafting the complete PRD → `requirement-doc-writer` (only once the lifecycle has issued `PRD Ready`).

## Completion criteria

Each item can be checked. If one is missing, the result is `interim`, not complete:

- Every in/out item is a reviewable behavior boundary without vague labels.
- All ten kinds of affected object (roles, pages, entry points, APIs, data, operating rules, notifications, reports, permissions, documents) were gone through one by one, and "none" is written explicitly where a kind does not apply.
- Every slice has an observable acceptance boundary **and** a list of what is not accepted.
- Whether appetite applies was judged by hard rule 4. Applicable sub-items have a decision or an explicit undecided status, and "not applicable" has a reason. Unknown items are neither erased nor allowed to block the rest of the scope material.
- P0 core in/out is marked `human-decision` and was not closed by the agent.
- Where any applicable sub-item in the closure table is open, the compound field and the whole row stay open/blocked.
- Security four questions: "no match" is recorded, or all four answers are given and the canonical file they are based on is named. The negative cases of every match are in the acceptance scope.

## Output template

Fill it in in the user's language.

```text
Change scope
- Goal:
- In scope:
- Out of scope (change-level non-goals):
- Affected objects:
- Version slices:
- Appetite / timebox (whether it applies and why; if it does, the investment, the tradeoffs and the necessary fallback):
- Dependencies:
- Risks:
- Acceptance scope (with what is not accepted):
- Requirement closure table:
- Security four questions: no match / <all four answers>
- Basis: <if you read it, write `security-four-questions.md`; if not, write `unavailable (<reason>)` and mark this section interim. Never leave it empty>
- Next owner:
```
