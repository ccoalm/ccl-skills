# Test Scope Prompt Handoff

After the release scope is confirmed, write a test-scope prompt that shows reviewers and QA what must be proved before the release. This is a handoff, not a full test strategy.

Build the prompt from the confirmed release diff:

- **Capability scope**: user-visible behavior, API or contract changes, admin or operator workflows, compatibility paths.
- **Operational scope**: config or defaults, migrations, scripts, jobs, workers, queues, dependencies, external integrations, deploy changes.
- **Risk scope**: auth or permissions, tenant or user isolation, data mutation, money or quotas, completion of asynchronous work, irreversible actions, high-traffic or degraded-mode paths.
- **Regression scope**: the modules touched, their direct consumers, known adjacent paths, past failures that a regression test now covers, rollback-sensitive paths.
- **Evidence gaps**: layers that have not run yet, live-only checks, unavailable environments, owners of manual smoke tests.

Output format:

```text
Test-scope prompt:
- Must-cover capabilities: ...
- Operational checks: ...
- Regression focus: ...
- Suggested smoke: ...
- Requires testing-strategy handoff: yes/no, because ...
```

Hand over to `testing-strategy` when the user needs a choice of test layers, a scenario matrix, a fixture or mock policy, a decision between E2E and integration tests, executable test code, or a CI gate design. Do not mark release verification complete on the basis of this prompt alone.
