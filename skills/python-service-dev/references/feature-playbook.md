# Feature Playbook

Use this for concrete Python service implementation.

## Steps

1. Locate the project root and commands.
   - Prefer `pyproject.toml` and lockfiles over guessing.
   - Identify framework app, package root, tests, migrations, and scripts.
2. Define the contract.
   - Pydantic/OpenAPI, Django serializer/form, generated client, or protobuf.
3. Define state changes.
   - ORM model, migration, repository, transaction, cache, queue, or artifact.
4. Implement the use case.
   - Keep route/view thin and put decisions in service/domain code.
5. Add focused tests.
   - Use unit tests for pure logic, API/contract tests for route behavior, and integration tests only when the behavior of a real dependency matters.
6. Run the repo's quality commands.
   - pytest target, ruff, mypy/pyright, formatting, migrations/codegen checks.

## Common Implementation Slices

- New HTTP endpoint: update the schema/OpenAPI or serializer first, add the route/view wiring, and keep the handler thin. Pass the resolved auth/context into service code, and add API/contract tests for success and the canonical failures.
- New repository or DB mutation: design the model and the migration together, keep the transaction scope explicit, add rollback/error-path tests, and verify pagination or uniqueness/idempotency behavior when relevant.
- New Redis cache/lock/idempotency path: define the key namespace, the tenant/resource scope, the TTL, and what happens on a miss or an error. Unlock with compare-and-delete, and add tests for expiry or duplicate submits.
- New queue or background worker: before you write the business handler logic, define the payload schema, the retry/drop/DLQ policy, the idempotency key, the concurrency bound, graceful shutdown, metrics, and duplicate-delivery tests.
- New external or inter-service client: define the typed request/response, auth/signature headers, timeout, retry policy, error mapping, and trace propagation. Also define a fake client, and an integration marker for live contract checks.
- New generated artifact or report: render from typed inputs, write under a controlled output path, compare parsed structures or stable golden files, and check for generated-file drift in CI when the output is deterministic.

## Public API And Callback Security

- Authenticate before trusting request body, query, path, or header identity fields unless signature verification requires canonical raw body bytes.
- Resolve actor, tenant, resource scope, app/integration source, and permission from authenticated context; client-supplied owner/creator/scope fields are claims, not authority.
- Before any callback side effect, validate signatures/tokens and timestamp windows, protect against replay by nonce or request id, and validate the payload schema, event type, and resource id. State-changing public APIs and callbacks require replay defense unless the exception is explicitly read-only or already idempotent.
- Cache dynamic auth config briefly and fail closed for unknown app ids, disabled integrations, malformed config, expired timestamps, signature mismatch, or permission lookup errors.
- Add tests for signature canonicalization, timestamp expiry, replay, spoofed owner/tenant/scope fields, duplicate callback delivery, malformed payloads, and unknown event types. Keep provider sandbox/live-callback tests outside the default fast target.

## Do Not

- Add untyped dictionaries at API boundaries when the repo uses schemas.
- Introduce hidden global clients or import-time network I/O.
- Mix live dependency tests into default fast test suites.
- Copy local business terms from source examples into generic implementation rules.
