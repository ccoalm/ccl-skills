# Prevention Routing

Use this when deciding what should change after a defect.

## Prevention Types

- Contract prevention: schema, protobuf, API validation, enum default, required field, compatibility test.
- Data prevention: DB constraint, transaction boundary, migration check, unique key, retention policy.
- Runtime prevention: timeout, rate limit, circuit breaker, lock lease, idempotency record, alert.
- Test prevention: regression test, boundary case, contract test, integration test, replay check, generated-file drift check.
- Review prevention: checklist item for security, data integrity, permission, concurrency, migration, or release.
- Tooling prevention: deterministic generator, non-interactive command, safer default, file overwrite guard.
- Skill prevention: concise rule in the smallest relevant skill/reference.

## Postmortem Notes

- Record timeline, impact, contributing causes, action items with owners and due dates, and what worked or did not in the response.
- Link the guardrails so a reader can check that this class of defect now fails loudly.
- A postmortem looks back at a failure. A design decision it triggers is written where decisions live, not in the postmortem.
- Closing one hole, such as adding a unit test, leaves the alert, the runbook and the on-call steps as they were. Say which holes the team will close.

## Delegating To An Assistant

You may delegate log and trace summaries, drafts of reproduction scripts, lists of hypotheses, and refactoring after the fix. Never delegate the verdict, a fix without a test, or the decision on where the prevention belongs.

## Skill Update Decision

Add or update a skill only when all are true:

- the lesson is product-agnostic.
- it would change future behavior.
- it can be stated as a short rule, checklist item, or workflow step.
- it belongs to a clear owner skill.

Discard or keep local when:

- it depends on one business domain or one legacy repository.
- it is already covered by an existing rule.
- it is a temporary workaround rather than a durable pattern.
- it would make a skill longer without improving future execution.

## Examples

- Missed protobuf or OpenAPI/Pydantic compatibility break -> architecture contract rule plus dev contract test rule.
- Deleted failing test to pass CI -> defect-diagnosis rule plus development test-quality reference.
- Repeated unclear acceptance criteria -> product-rd-workflow shaping checklist.
- Missing Redis lock value comparison -> stack-specific Redis implementation reference, not product workflow.
