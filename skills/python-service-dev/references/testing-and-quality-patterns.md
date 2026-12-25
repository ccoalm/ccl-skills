# Testing And Quality Patterns

Use this for pytest, async tests, fixtures, fakes, ruff, mypy/pyright, and CI quality gates.

## Scope

- Use `testing-strategy` when deciding which test layer should provide the confidence.
- Use this file for Python mechanics after the layer is chosen.

## pytest

- Prefer focused tests for changed modules.
- Use fixtures for app, settings, fake clients, DB sessions, and sample payloads.
- Use markers to separate unit, integration, API, contract, E2E, live-infra, failure-mode, and drill tests.
- Use `pytest-asyncio` for async code according to repo configuration.
- Avoid long sleeps and live credentials in default tests.

## TC Traceability And Deprecation Cascade

- **TC traceability**: link tests to their test cases with the `@pytest.mark.tc("TC-XX-NNN")` marker. It registers at collection time, so that `@skip` / `@skipif` / fixture failures still count for their case. It needs the `tc` plugin from `test-artifact-management/references/tc_helpers/tc.py`, loaded with `pytest_plugins = ["tc"]` in the `conftest.py` next to the pytest config. See `test-artifact-management/references/tc-marker-conventions.md`.
  - Before adding tests, check for existing coverage: run `grep -rnE 'TC[-_][A-Z]' --include='*.py' tests/` and also look in the sidecar `test/results/tc-map.jsonl`. Extend rather than duplicate.
  - When a TC is retired, grep both the source and the sidecar, and follow the deprecation cascade in `testing-strategy`.
  - For tests without any TC link, prompt the user only when the underlying code is also removed.
- **Deprecation cascade: is the business code still in use?** Finding which imports the test function uses is only the first step. Whether to delete depends on whether anything else calls them. For Python:
  1. List the modules the test imports: `grep -E "^(from |import )" tests/test_<x>.py`
  2. For each product module (not the stdlib, not a test helper), find its callers in the whole repository: `grep -rEn "from <pkg>\.<mod>|import <pkg>\.<mod>" --include='*.py' --exclude-dir=tests`
  3. No product caller: delete the module and the test in the same commit. A product caller exists: the code under test is still in use, so do not delete the test. If the TC is deprecated but the code is still in use, confirm the product decision first.
  4. Limits: grep misses dynamic imports (`importlib.import_module("...")`); check code that uses reflection by hand; for product code registered through DI or plugins (an `@register` decorator), check the registry instead of the imports.
- For scenario tests, use `testing-strategy` to build the scenario matrix first. In Python services, map scenarios to unit tests, API/contract tests, integration tests, workflow tests, or marked E2E/live-infra tests instead of putting every case into a slow end-to-end suite.

## Test Target Split

- Keep the default target fast, deterministic, and runnable without live DB, Redis, MQ, service discovery, cloud credentials, private-network endpoints, or external model servers.
- Put infrastructure-dependent tests behind explicit markers, environment variables, separate pytest targets, or separate CI jobs.
- Mark long-running tests clearly. Replace fixed sleeps with waits for a condition, such as persisted state, an emitted event, a drained queue, an HTTP response, or a visible status.
- Generated output tests should compare parsed structures or stable golden files, not require manual inspection.

## Unit And Boundary Tests

- Unit-test validation, domain rules, config parsing, cache-key builders, retry decisions, error mapping, idempotency decisions, and authorization/resource-scope resolution.
- For finite domain values, tests should use the domain `Enum`/`Literal` alias/constants or the boundary conversion helper instead of repeating raw strings. Raw strings are acceptable only inside boundary conversion tests that prove specific external wire/storage values map to domain symbols.
  - **How to find them.** Those tests must be machine-findable by BOTH a file/test name containing `boundary`, `conversion`, `wire`, or `storage` AND a sentinel comment/docstring `finite-value boundary conversion tests only`; there is no unmarked "dedicated converter file" exception. When the repo supports markers, add a `boundary_conversion` pytest marker or equivalent so the boundary-only set is easy to audit.
  - **Enforced.** A project lint, grep panel, or required review checklist MUST fail/block when sentinel boundary files import or call application service, repository, or workflow layers. The sentinel comment is invalid unless this enforcement of import isolation is active and passing for that file. If a repo does not have it yet, the same PR must add the checklist/check or link a tracked enforcement task before claiming the sentinel exception.
  - **Boundary only.** Boundary conversion test files must contain no assertions on business-rule inputs or application state; shared fixtures/helpers are allowed only when they do not assert application state. Any file with mixed assertions is non-compliant, with or without the sentinel.
  - **Coverage.** Cover every known wire/storage value, at least one unknown or invalid value, and the converter's own default/empty output, such as the domain's unknown/default symbol. Do not assert downstream application state in these tests.
  - **Migration.** When adding a finite-value boundary module, migrate the existing raw literals for that value in tests in the same pull request, or mark each remaining use with `finite-value-debt: <task-ref> <owner> <deadline> <reason>`. Pre-existing scattered raw literals in non-boundary tests are in scope only for the same touched file/module and finite value; flag them with the same debt marker even when the current slice does not introduce a new mapper.
  - **Review.** A PR containing an in-scope non-compliant `finite-value-debt` marker, or an in-scope unmarked raw literal in a non-boundary test, must not be approved; treat it as a blocking finding equivalent to a missing test. For out-of-scope occurrences found by grep, record the tracking issue instead of expanding the current PR indefinitely.
- Exercise negative paths: missing required fields, malformed config, forbidden actor, tenant/resource-scope mismatch, duplicate idempotency key, dependency timeout, and malformed downstream response.
- For async code, test cancellation, shorter parent deadlines, bounded worker count, duplicate starts, exception recovery, and final state.
- API/contract tests should assert response shape, canonical error code, auth failure behavior, OpenAPI/Pydantic schema behavior, and backwards-compatible defaults.

## Fakes And Integration Boundaries

- Prefer small fakes or protocol-backed test doubles for external HTTP/RPC clients, object storage, repositories, queues, inference clients, and notification providers.
- Fake clients should cover success, transport error, timeout, non-OK domain status, malformed response, slow response with cancellation, and duplicate delivery where relevant.
- DB tests should cover transaction commit/rollback, migration shape, pagination, uniqueness/idempotency constraints, and query-safety expectations when the repo has hooks or review tooling.
- Redis tests should cover TTL, cache miss vs infrastructure error, failure to acquire a lock, compare-and-delete unlock, lease expiry, and idempotency states.
- Queue/worker tests should cover duplicate delivery, retry/drop/dead-letter behavior, ordering assumptions, worker concurrency, graceful shutdown, and replay visibility.

## Real-Flow Evidence

- Real dependency, E2E, and live-infra tests stay outside the default fast target, but they become release-blocking evidence for high-risk paths where fakes hide how credentials, the runtime, the network, callbacks, data shapes, queue/DB semantics, or the deployment behave.
- A real-flow test should assert the user or caller outcome plus the durable backend result: response envelope, canonical error code, trace/log id, persisted state, emitted event, callback receipt, or generated artifact.
- If a required real-flow gate is unavailable, record the remediation attempted, residual risk, and next unblock action. If a real-flow test fails, route through `defect-diagnosis`; do not replace it with a mock-only assertion unless the original scenario is invalid.
- Keep screenshots, payload samples, log snippets, or trace ids as evidence pointers; the test still needs deterministic assertions.

## Codegen And Migration Checks

- When Pydantic/OpenAPI/protobuf clients, Alembic migrations, templates, or deployment manifests change, run the repo's generation/check command and verify that the generated output either shows no diff or was intentionally reviewed.
- Migration tests or review evidence should cover upgrade path, downgrade/rollback expectation when supported, data backfill order, and compatibility with old readers/writers when the change is visible in the contract.

## Quality Tools

- Run ruff for lint/import/style when configured.
- Run mypy or pyright when configured.
- Keep generated or vendored code excluded according to repo policy.
- Use coverage gates when the repo already enforces them or the change is high risk.
- **`ruff` (Astral) is the current default recommendation for lint + format + import sort in a single tool**. Per Astral docs, one Rust binary replaces Flake8 (and dozens of plugins), Black, isort, pydocstyle, pyupgrade, and autoflake. It has ~900 lint rules (vs Pylint ~409, with ~209 rule overlap), auto-fixes most violations, and is roughly tens to hundreds of times faster than the tools it replaces (e.g., for a 250k-LOC codebase the FAQ cites 2.5min on Pylint vs 0.4s on Ruff).
  - Use ruff for new projects by default. Existing projects can migrate in steps: the linter and the formatter are independent, so you can adopt one without the other.
  - **Pylint coverage gap to audit before retiring it**: ruff does NOT replicate these Pylint capabilities:
    - deeper semantic / data-flow analysis: Pylint's inference engine can catch e.g. argument-count mismatches across complex call chains, unreachable-after-mutation patterns, and type confusion in dynamically typed code that doesn't reach the type checker;
    - broader dead-code detection than ruff's import-level checks: unused-method, unused-attribute, and unused-private-member with project-aware reasoning;
    - design smells: cyclomatic-complexity bands and too-many-arguments / too-many-locals / too-many-branches thresholds;
    - duplicate-code detection (the `similarities` checker);
    - any custom in-project Pylint plugin or rule.
  - Strategy: ruff + a type checker (mypy / pyright / ty) replaces Pylint for ~80% of teams. Teams that rely on the specific Pylint capabilities above should keep Pylint as a slower secondary gate, or move to equivalents before retiring it (e.g., use `radon` for complexity, `vulture` for dead code, a type-checker-level config for design smells).
- **`ty` (Astral) is stable since 1.0 (2026-12-01) and may be the type-check gate, but switching is a measured decision.** A new project may start on it. An existing project first runs `ty` as a non-blocking CI job next to its current mypy / pyright / basedpyright gate and compares the findings: switch when the differences are explained and the plugins or framework typing it relies on are covered (`ty` has built-in Pydantic and Django support; other mypy plugins must be checked). Then remove the old gate. Two blocking checkers cost a "triage tax": they narrow types differently, bundle different typeshed versions and double CI time, and a fix for one can break the other. Pin the version: under its [versioning policy](https://docs.astral.sh/ty/reference/versioning/) a minor release may report new type errors, so upgrade it in its own change. Speed figures are Astral's own benchmarks; measure on the actual codebase. If `ty` does not fit, basedpyright remains the strict alternative.

## Release Preconditions and Live-Infrastructure Integration Gates

- Define runtime config, health/readiness, entrypoint, and rollback controls before you write release-facing code.
- High-risk external flows that depend on real credentials, callback delivery, MQ/DB semantics, private-network services, or external model/runtime behavior need an explicit release-blocking integration, sandbox, replay, or manual evidence gate outside the default fast target. If that gate is unavailable, record the blocker, residual risk, and next unblock action instead of claiming that confidence from fakes alone is complete.
- Python AI/service-host tests that require live model servers, real datasets, private-network endpoints, long sleeps, or manual scripts are integration/manual evidence. Keep the default fast gate on deterministic handler, router, config, readiness, metadata, parser, and error-mapping assertions, but do not use the fast gate alone to close high-risk runtime integration.
