# Release Testing Scope Section

Whenever a release document has a section on scope, verification or handoff, include a testing-scope section too.

Derive it from the confirmed diff, not from branch names or memory. If `release-coordination` has already produced a test-scope prompt, reuse it and adapt it to the document's structure.

Recommended fields:

- **Must-cover capabilities**: changed user journeys, APIs or contracts, and admin or operator paths, plus compatibility modes.
- **Operational checks**: config or defaults, migrations, scripts, jobs, workers, queues, dependencies, external integrations, and what the deploy touches.
- **Regression focus**: the modules touched, their direct consumers, adjacent paths, past failures that a regression test now covers, rollback-sensitive paths.
- **Smoke suggestions**: the smallest smoke test before and after the release that gives enough confidence.
- **Open gaps**: live-only checks, unavailable environments, owners of manual checks, or items that need `testing-strategy`.

Do not write the testing-scope section as evidence of verification. Such evidence must cite actual runs or observations. If the user asks for a choice of test layers, a scenario matrix, mocks or fixtures, a choice between E2E and integration tests, executable tests, or a CI gate design, hand over to `testing-strategy`.
