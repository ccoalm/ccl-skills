# Session handoffs are complete takeovers

## Problem

When a plan step is handed to its own new session (for example a fresh Orca session), the brief carried limits the user never set: no push, no further sessions, sometimes read-only. The new session then finished the work but could not push or hand the next part on, and came back to the user.

## Correction RCA

| Previous wrong behavior | Contributing causes | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- |
| Follow-up session briefs said "do not push" and "do not start other sessions" | Rule gap: `multi-agent-delegation` had one worker class, so a session that owns a whole slice fell under the leaf-worker no-recursion and capability-scoping defaults. Firing point: the continuation gate loads this skill right before launching the next-step session. Default gap: `push_scope` offered "no push" with no default | A session handoff (ownership of a slice transferred, output not integrated back) is not a leaf worker; it carries this session's task authority and decides on further handoffs; its brief adds no limits that neither the user nor a binding contract set | `skills/multi-agent-delegation/SKILL.md` Core Rules; playbook `## Session Handoff` | Source pins in `skills/skill-extraction-workflow/scripts/test_ai_coding_implementation_gates.sh` fail on the base text |

## Changes

- `skills/multi-agent-delegation/SKILL.md`: new Core Rules bullet separating a session handoff from coordinator dispatch.
- `skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md`: `## Session Handoff` edge cases (reviewers started in their own session stay leaf workers; an in-progress slice or one with an earlier offer goes through Manual transfer acceptance; merge follows the user's authorization; binding limits carried verbatim). Two product-agent owner parentheticals moved here from the entrypoint, links rebased, to keep the entrypoint word count at its budget.
- Source-register rows for both owners.

## Out of scope

Orca's own bundled skills (not in this repository) and the coordinator-dispatch leaf rules, which are unchanged.

## Validation

See `evidence/validation.md`.
