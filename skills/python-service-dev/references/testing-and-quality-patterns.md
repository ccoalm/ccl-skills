# Testing And Quality Patterns

Use this for pytest, async tests, fixtures, fakes, ruff, mypy/pyright, and CI quality gates.

## Scope

- Use `testing-strategy` when deciding which test layer should own confidence.
- Use this file for Python mechanics after the layer is chosen.

## pytest

- Prefer focused tests for changed modules.
- Use fixtures for app, settings, fake clients, DB sessions, and sample payloads.
- Use markers to separate unit, integration, API, contract, E2E, live-infra, failure-mode, and drill tests.
- Use `pytest-asyncio` for async code according to repo configuration.
- Avoid long sleeps and live credentials in default tests.

## TC Traceability And Deprecation Cascade

- **TC traceability**: link tests via `@pytest.mark.tc("TC-XX-NNN")` marker. Registers at collection time, so that `@skip` / `@skipif` / fixture failures still count for their case. Needs the `tc` plugin from `test-artifact-management/references/tc_helpers/tc.py` loaded with `pytest_plugins = ["tc"]` in the `conftest.py` next to the pytest config. See `test-artifact-management/references/tc-marker-conventions.md`. Before adding tests, `grep -rnE 'TC[-_][A-Z]' --include='*.py' tests/` plus the sidecar `test/results/tc-map.jsonl` to check for existing coverage — extend rather than duplicate. When a TC is retired, grep both source and sidecar; follow deprecation cascade in `testing-strategy`. Tests without any TC link: prompt user only when the underlying code is also removed.
- **Deprecation cascade: is the business code still in use?** Finding which imports the test function uses is only the first step. Whether to delete depends on whether anything else calls them. For Python:
  1. List the modules the test imports: `grep -E "^(from |import )" tests/test_<x>.py`
  2. For each product module (not the stdlib, not a test helper), find its callers in the whole repository: `grep -rEn "from <pkg>\.<mod>|import <pkg>\.<mod>" --include='*.py' --exclude-dir=tests`
  3. No product caller: delete the module and the test in the same commit. A product caller exists: the code under test is still in use, so do not delete the test. If the TC is deprecated but the code is alive, confirm the product decision first.
  4. Limits: grep misses dynamic imports (`importlib.import_module("...")`); confirm code with reflection by hand; for product code registered through DI or plugins (an `@register` decorator), check the registry instead of the imports.
- For scenario tests, use `testing-strategy` to build the scenario matrix first; in Python services, map scenarios to unit tests, API/contract tests, integration tests, workflow tests, or marked E2E/live-infra tests instead of putting every case into a slow end-to-end suite.

## Test Target Split

- Keep the default target fast, deterministic, and runnable without live DB, Redis, MQ, service discovery, cloud credentials, private-network endpoints, or external model servers.
- Put infrastructure-dependent tests behind explicit markers, environment variables, separate pytest targets, or separate CI jobs.
- Mark long-running tests clearly. Replace fixed sleeps with condition waits such as persisted state, emitted event, queue drain, HTTP response, or visible status.
- Generated output tests should compare parsed structures or stable golden files, not require manual inspection.

## Unit And Boundary Tests

- Unit-test validation, domain rules, config parsing, cache-key builders, retry decisions, error mapping, idempotency decisions, and authorization/resource-scope resolution.
- For finite domain values, tests should use the domain `Enum`/`Literal` alias/constants or boundary conversion helper instead of repeating raw strings. Raw strings are acceptable only inside boundary conversion tests that prove specific external wire/storage values map to domain symbols. Those tests must be machine-findable by BOTH a file/test name containing `boundary`, `conversion`, `wire`, or `storage` AND a sentinel comment/docstring `finite-value boundary conversion tests only`; there is no unmarked "dedicated converter file" exception. The sentinel comment is invalid unless the project's lint, grep panel, or required review checklist for import isolation is active and passing for that file; for a repo without that enforcement yet, the same PR must add the checklist/check or link a tracked enforcement task before claiming the sentinel exception. When the repo supports markers, add a `boundary_conversion` pytest marker or equivalent so the boundary-only set is easy to audit. Boundary conversion test files must contain no assertions on business-rule inputs or application state; shared fixtures/helpers are allowed only when they do not assert application state. Any mixed assertion file is non-compliant regardless of sentinel presence. A project lint, grep panel, or required review checklist MUST fail/block when sentinel boundary files import or call application service, repository, or workflow layers. Cover every known wire/storage value plus at least one unknown or invalid value and the converter-level default/empty output, such as returning the domain unknown/default symbol; do not assert downstream application state in these tests. When adding a finite-value boundary module, migrate existing test raw literals for that value in the same pull request or mark each remaining use with `finite-value-debt: <task-ref> <owner> <deadline> <reason>`. Pre-existing scattered raw literals in non-boundary tests are in scope only for the same touched file/module and finite value; flag them with the same debt marker even when the current slice does not introduce a new mapper. A PR containing an in-scope non-compliant `finite-value-debt` marker, or an in-scope unmarked raw literal in a non-boundary test, must not be approved; treat it as a blocking finding equivalent to a missing test. For out-of-scope occurrences found by grep, record the tracking issue instead of expanding the current PR indefinitely.
- Exercise negative paths: missing required fields, malformed config, forbidden actor, tenant/resource-scope mismatch, duplicate idempotency key, dependency timeout, and malformed downstream response.
- For async code, test cancellation, shorter parent deadlines, bounded worker count, duplicate starts, exception recovery, and final state.
- API/contract tests should assert response shape, canonical error code, auth failure behavior, OpenAPI/Pydantic schema behavior, and backwards-compatible defaults.

## Fakes And Integration Boundaries

- Prefer small fakes or protocol-backed test doubles for external HTTP/RPC clients, object storage, repositories, queues, inference clients, and notification providers.
- Fake clients should cover success, transport error, timeout, non-OK domain status, malformed response, slow response with cancellation, and duplicate delivery where relevant.
- DB tests should cover transaction commit/rollback, migration shape, pagination, uniqueness/idempotency constraints, and query-safety expectations when the repo has hooks or review tooling.
- Redis tests should cover TTL, cache miss vs infrastructure error, lock acquire failure, compare-and-delete unlock, lease expiry, and idempotency states.
- Queue/worker tests should cover duplicate delivery, retry/drop/dead-letter behavior, ordering assumptions, worker concurrency, graceful shutdown, and replay visibility.

## Real-Flow Evidence

- Real dependency, E2E, and live-infra tests stay outside the default fast target, but they become release-blocking evidence for high-risk paths where fakes hide credential, runtime, network, callback, data-shape, queue/DB semantics, or deployment behavior.
- A real-flow test should assert the user or caller outcome plus the durable backend result: response envelope, canonical error code, trace/log id, persisted state, emitted event, callback receipt, or generated artifact.
- If a required real-flow gate is unavailable, record the remediation attempted, residual risk, and next unblock action. If a real-flow test fails, route through `defect-diagnosis`; do not replace it with a mock-only assertion unless the original scenario is invalid.
- Keep screenshots, payload samples, log snippets, or trace ids as evidence pointers; the test still needs deterministic assertions.

## Codegen And Migration Checks

- When Pydantic/OpenAPI/protobuf clients, Alembic migrations, templates, or deployment manifests change, run the repo's generation/check command and verify generated output is either clean or intentionally reviewed.
- Migration tests or review evidence should cover upgrade path, downgrade/rollback expectation when supported, data backfill order, and compatibility with old readers/writers when the change is contract-visible.

## Quality Tools

- Run ruff for lint/import/style when configured.
- Run mypy or pyright when configured.
- Keep generated or vendored code excluded according to repo policy.
- Use coverage gates when the repo already enforces them or the change is high risk.
- **`ruff` (Astral) is the current default-recommendation single tool for lint + format + import sort** — per Astral docs, replaces Flake8 (and dozens of plugins), Black, isort, pydocstyle, pyupgrade, autoflake with one Rust binary; ~900 lint rules (vs Pylint ~409, with ~209 rule overlap); ~tens to hundreds of times faster than the tools it replaces (e.g., the FAQ cites 250k-LOC codebase 2.5min on Pylint vs 0.4s on Ruff). Auto-fix for most violations. Use ruff for new projects by default; existing projects can migrate piecewise (linter and formatter are independent — adopt one without the other). **Pylint coverage gap to audit before retiring it**: ruff does NOT replicate Pylint's deeper semantic / data-flow analysis (Pylint's inference engine can catch e.g. argument-count mismatches across complex call chains, unreachable-after-mutation patterns, type-confusion in dynamically typed code that doesn't reach the type checker), Pylint's broader dead-code detection (beyond ruff's import-level checks — unused-method, unused-attribute, unused-private-member with project-aware reasoning), design smells (cyclomatic-complexity bands, too-many-arguments / too-many-locals / too-many-branches thresholds), duplicate-code detection (`similarities` checker), and any custom in-project Pylint plugin or rule. Strategy: ruff + a type checker (mypy / pyright / ty) replaces Pylint for ~80% of teams; teams relying on the specific Pylint capabilities above should keep Pylint as a slower secondary gate or migrate the equivalents (e.g., use `radon` for complexity, `vulture` for dead-code, a type-checker-level config for design smells) before retiring.
- **`ty` (Astral) is stable since 1.0 (2026-12-01) and may be the type-check gate, but switching is a measured decision.** A new project may start on it. An existing project first runs `ty` as a non-blocking CI job next to its current mypy / pyright / basedpyright gate and compares the findings: switch when the differences are explained and the plugins or framework typing it relies on are covered (`ty` has built-in Pydantic and Django support; other mypy plugins need a check). Then remove the old gate. Two blocking checkers cost a "triage tax": they narrow types differently, bundle different typeshed versions, double CI time, and a fix for one can break the other. Pin the version: under its [versioning policy](https://docs.astral.sh/ty/reference/versioning/) a minor release may report new type errors, so upgrade it in its own change. Speed figures are Astral's own benchmarks; measure on the actual codebase. If `ty` does not fit, basedpyright remains the strict alternative.

## Release Preconditions and Live-Infrastructure Integration Gates

- Define runtime config, health/readiness, entrypoint, and rollback controls before release-facing code.
- High-risk external flows that depend on real credentials, callback delivery, MQ/DB semantics, private-network services, or external model/runtime behavior need an explicit release-blocking integration, sandbox, replay, or manual evidence gate outside the default fast target. If that gate is unavailable, record the blocker, residual risk, and next unblock action instead of claiming fake-only confidence is complete.
- Python AI/service-host tests that require live model servers, real datasets, private-network endpoints, long sleeps, or manual scripts are integration/manual evidence. Keep the default fast gate on deterministic handler, router, config, readiness, metadata, parser, and error-mapping assertions, but do not use the fast gate alone to close high-risk runtime integration.
