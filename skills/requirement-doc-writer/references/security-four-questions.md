# Security four questions (canonical)

The four product requirement skills (`requirement-intent`, `requirement-baseline`, `requirement-scope`, `requirement-doc-writer`) share the questions on this page. Change this file first. The section on these questions in each skill says only where its answers go and who takes over next; it does not repeat or reword the questions.

The always-on layer (`agent-context/session-start.md`, "Security four questions") carries its own short version of the questions, because it is injected into every session and has been measured to change behavior. It is not a copy of this file. Its questions 2 and 4 use a compressed list of verbs, a subset of the lists here (forged and tampered; forgery and unauthorized access). This file holds the full lists. When you change a list here, check that the always-on version is still a subset.

## When to ask

When a design, plan, requirement clarification, current-state inventory, scope or PRD touches: identity, billing, quota, tenant or user isolation, permissions, deletion, overwriting.

In the always-on layer, ask them after the deliverable is routed and before any design or plan substance is written. When nothing matches (purely internal, unrelated input), record "no security-sensitive input" explicitly.

## The questions

Answer each one. A passing "keep security in mind" does not count.

1. Which inputs can the caller or the user control?
2. What is the blast radius if these inputs are forged, tampered with, replayed, used without authorization, submitted twice, deleted by mistake or overwritten?
3. Where does trust in each security-sensitive value (identity, tenant, amount, quota, permission) come from? It must be derived from the authenticated principal or server-side state, never taken from the request body.
4. Write at least one negative case for forgery, unauthorized access, mistaken deletion or overwriting.

## Where the answers go

- **Clarification record (`requirement-intent`)**: all four answers, one by one. Write the answer to question 4 as a negative acceptance case.
- **Current-state inventory (`requirement-baseline`, asked about how the system works today)**:
  - Question 1 asks which inputs the caller or the user controls today.
  - Question 3 records where trust comes from today: the authenticated principal, server-side state, configuration, a manual operations rule or the request body. If the system simply trusts the value sent in the request body, record that truthfully and mark it as a risk. A security-sensitive value must not take the request body as its authority, so any such case is a risk that has to be fixed.
  - Question 4 is a negative case that can show whether the system today prevents forgery, unauthorized access, mistaken deletion and overwriting.
- **Change scope (`requirement-scope`)**: the scope table records all four answers. The negative cases go into the acceptance scope, for example a forged tenant, an unauthorized quota change, a repeated deletion, or overwriting someone else's data.
- **PRD (`requirement-doc-writer`)**: the document must have a "Security and abuse" section with all four answers. The negative acceptance cases cover at least a forged identity or tenant, unauthorized access, repeated submission, and mistaken deletion or overwriting.

## Next step after a match

When any item under "When to ask" matches, `feature-risk-router` chooses the risk tags and gates, and `product-rd-workflow` takes over when the work enters delivery. This file covers the questions and where their answers go; it does not replace the risk rating by `feature-risk-router`.

## Machine-readable registry

`agent-context/session-start.md` uses compressed subsets of the lists under "When to ask" and "The questions". The `sync-registry:v1` comment below registers the full lists for `check-sync-pointers.sh`, which:

- extracts the compressed lists **from the live text** of the always-on layer and requires them to be subsets of this registry, except for the equivalents declared under `alias`;
- requires them to contain at least `q2-bootstrap-min` and `q4-bootstrap-min`, so that the always-on reflex cannot be cut down unnoticed;
- requires every registered item to appear in the matching section or question above, so that the registry cannot change without the text.

When you change a list above, update the registry with it.

<!-- sync-registry:v1
trigger-canonical: identity,billing,quota,tenant or user isolation,permissions,deletion,overwriting
q2-canonical: forged,tampered with,replayed,used without authorization,submitted twice,deleted by mistake,overwritten
q4-canonical: forgery,unauthorized access,mistaken deletion,overwriting
q2-bootstrap-min: forged,tampered with
q4-bootstrap-min: forgery,unauthorized access
alias: tenant/user isolation=tenant or user isolation
-->
