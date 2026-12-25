# Web Framework Patterns

Use this for FastAPI, Flask, Django, Starlette, route handlers, app factories, middleware, and dependencies.

## FastAPI

- Use routers for feature boundaries.
- Use Pydantic models for request/response contracts.
- Use dependency functions for request-scoped dependencies, not to hide expensive construction.
- Use lifespan/startup to assemble shared clients and for cleanup.
- Test APIs through framework test clients or `httpx` ASGI clients when appropriate.

## Litestar (FastAPI Alternative)

- **Litestar (formerly Starlite) is the current batteries-included alternative to FastAPI** for typed ASGI services. It suits a project that wants more framework-level structure out of the box (built-in ORM integration, server-side sessions, caching, OpenTelemetry, plugin system) without assembling it per project.
  - Per Litestar benchmarks, it is among the fastest ASGI frameworks. It does not extend Starlette: it implements its own routing and a significant ASGI layer, and it precomputes route requirements at bootstrap so that per-request work is minimized.
  - Its DI model differs from FastAPI's. Dependencies are declared as `{key: Provide(callable)}` dicts at app/router/controller/route level rather than with per-parameter `Depends()`, so every nesting level can override them transparently.
  - Choose Litestar over FastAPI when: (a) the team wants the framework to own ORM/cache/sessions/OTel rather than choosing each, (b) deeply nested DI overrides are common, (c) the OpenAPI schema is the dominant contract surface and Litestar's first-class controller pattern fits the team's mental model.
  - Stay on FastAPI when: (a) the team already has FastAPI experience and ecosystem pieces, (b) the team prefers Pydantic + `Depends()` per parameter, (c) ecosystem maturity (third-party tutorials, hiring pool, vendor integrations) matters more than the extra framework features.
  - Architecture-level framework choice belongs in `software-architecture/references/web-framework-boundaries.md`; this file owns the per-feature Litestar implementation details once it is chosen.
- Treat identity, ownership, actor, tenant, creator, account, and permission fields in headers, query params, bodies, and downstream service calls as client claims until resolved from authenticated context or an authoritative service.
- For write paths, use the resolved authenticated identity as the source of truth. Either overwrite client-supplied owner/creator fields or reject mismatches; never use authenticated identity only as a fallback after trusting a request field.
- When fixing an auth or permission bug, search every ingress and propagation point for the same class of trust problem: headers, body fields, query params, path params, generated client/server schemas, service defaults, and downstream repository inputs.
- When fixing auth or permission behavior, test every input surface that could carry the same class of spoofing, and assert that downstream services receive the resolved identity or that the request is rejected.
- Add tests that auth, permission, capability, and profile-resolution errors fail closed before any side effect.

## Flask

- Prefer app factories for non-trivial apps.
- Keep views thin and push business logic into services.
- Use blueprints for modular routes.
- Avoid process-global mutable state unless it is explicitly initialized and replaceable in tests.
- Do not trust request-provided ownership or actor fields for writes; resolve them from authenticated context and pass the resolved identity into services.

## Django

- Follow framework conventions for apps, settings, migrations, and admin when they serve the product.
- Keep domain logic out of views/templates when it needs testing or reuse.
- Use transactions for multi-write workflows.
- Take the authoritative user/tenant/owner attribution from `request.user`, a signed session/context, or a trusted service; reject or ignore conflicting request payload fields.
