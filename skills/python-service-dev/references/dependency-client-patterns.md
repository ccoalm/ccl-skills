# Dependency Client Patterns

Use this for external HTTP clients, SDKs, object storage, service discovery, generated clients, and inference clients.

## Rules

- Create clients through explicit providers or app startup, not scattered constructors.
- Import-time or module-level convenience clients must be replaceable through dependency overrides, app lifespan wiring, or provider injection. If initialization can perform network I/O or fail, keep it in startup/bootstrap and expose constructors that return ordinary errors for request-time dependencies.
- If an adapter over an OPTIONAL dependency must never break its caller, it catches `Exception` on import/init, not just `ImportError`, because the import-time side effects of a third-party module can raise anything. It does not swallow `BaseException` subclasses such as `KeyboardInterrupt`/`SystemExit`. Degrade to a safe default, and test the path where the import raises, not only the path where the module is missing.
- Set timeouts, retries, base URL, credentials, user agent, and observability labels.
- **A middleware/client WRAPPER (interceptor, governance layer) owns deadline *propagation*, not a fixed timeout *policy* — but every production call still gets a bounded effective deadline.**
  - Honor the deadline that the caller set (the `context` / `asyncio.timeout`). Do not build an arbitrary fixed default into a wrapper that overrides it.
  - "No wrapper default" does not mean "unbounded": a caller with no deadline plus a hung dependency pins tasks/connections forever. When the caller supplies no deadline, apply an **env-configured max backstop** as the effective deadline, overridable at the call site.
  - Allow an explicit opt-out only for long-lived watch/stream calls **that still bound their own liveness** (idle/read timeout, heartbeat, bounded reconnect, cancel cleanup). They opt out of the request deadline only, not of all bounds; otherwise a half-open stream pins tasks/connections forever.
  - Clamp **every untrusted/external inbound deadline**, whether it is an inbound gRPC `grpc-timeout` or an HTTP deadline header, to the platform min/max **before** you honor or propagate it. Otherwise an external caller sets a huge deadline to hold resources (slow-DoS).
  - Propagate with the transport's **native** deadline mechanism where it exists (gRPC `grpc-timeout`, propagated and decremented), not with a reinvented header. HTTP has no native on-wire deadline: an HTTP client's own timeout bounds only the *local* call and is **not** sent downstream. Cross-hop propagation over HTTP therefore needs an explicit deadline-header contract. That header is untrusted: strip a caller-supplied one at ingress, and generate the internal one from the server-side clamped context.
  - Do not add an *independent competing* timer. A **derived** per-attempt cap is correct: `per-attempt = min(caller-remaining, configured max)`. Before each retry, recompute the remaining budget and **skip** the attempt when the budget cannot cover attempt + backoff + cleanup, because doomed retries amplify overload.
- Validate status codes and response schemas.
- Wrap provider-specific exceptions into canonical service errors.
- Provide fakes for tests.
- Close async clients and connection pools.
- **Per-object state registries: release entries when the object's lifecycle ends, and never key by `id()`.** These rules apply when you keep state in a long-lived dict/registry tied to individual objects (a DB engine, connection, session, or client), e.g. per-engine listeners or per-connection counters.
  - Release the entry when that object is closed/disposed, or it leaks for the process lifetime.
  - Do NOT key the registry by `id(obj)`. CPython **reuses** `id()` values after an object is garbage-collected, so a retained stale entry silently attributes one object's state to a *different, later* object.
  - Prefer a `weakref.WeakKeyDictionary`, which releases the entry automatically when the object is collected. It has three limitations:
    - It needs **hashable, weak-referenceable** keys. A class with `__slots__` and no `__weakref__`, most C-extension/builtin types, or a type with `__eq__` but no `__hash__` raises `TypeError`. For those, use an owned stable token/wrapper plus a deterministic delete on close.
    - It keys by the object's `__eq__`/`__hash__`, **not identity**. A key type with value-based `__eq__`/`__hash__` aliases two distinct live objects into one entry, so state is attributed to the wrong object. Require identity equality/hash (default `object` identity), or key by an owned per-object identity token.
    - It releases an entry automatically only when the stored **value does not strongly reference the key**. A listener, closure or back-pointer that captures the object keeps it alive, so the weak key is never collected and you still leak. When values can reach the key, a deterministic delete on close is mandatory; weak auto-release is not enough.
  - Make the registry own its lock. Protect the `closed`/tombstone flag and the state with the **same** critical section, reject get/create after close, and drain in-flight users before the final delete. Otherwise a concurrent thread/task recreates stale state right after disposal.
  - Keep the closed flag on the object itself, not only in the registry entry. Otherwise the delete erases the tombstone, and a later call on the still-referenced object recreates state.
- **Adapter / fake / test-substitution boundaries are typed with `typing.Protocol` (PEP 544, structural typing), not abstract base classes**. The Protocol declares the surface the application code needs (`def get(url: str) -> Response: ...`). The production client and the test fake both satisfy it implicitly, without inheritance or registration.
  - Reserve `abc.ABC` / nominal base classes for cases where you genuinely need an authoritative runtime type gate, or where a published package has a public hierarchy that downstream code subclasses.
  - If a Protocol must be used with `isinstance`, decorate it with `@runtime_checkable` and treat the check as a shallow runtime guard: it checks that attributes are present, not the shape of their signatures. When the runtime gate must be authoritative, prefer ABC / nominal base classes.
  - Do not invent an `IUserRepository` for each concrete class out of habit. That is Java-style nominal interface inflation; Python's structural typing makes it unnecessary.

## HTTP Clients

- Prefer `httpx` for modern sync/async clients when repo conventions allow it.
- Use `aiohttp` only when the project standard or dependency requires it.
- Avoid `requests` inside async endpoints unless isolated.

## Dynamic Config And Discovery

- Wrap service discovery, secret lookup, and dynamic config behind typed provider classes or functions; do not let raw backend keys, registry metadata, or secret-store payload shape leak into route or domain code.
- Centralize namespace and backend key construction in the provider; list/watch APIs should return caller-facing keys or documented resume markers.
- Cache hot config reads with a bounded TTL only when stale reads are acceptable, and expose cache hit/miss/error metrics when the stack supports it.
- Listener or watch callbacks should recover/log exceptions, update the local cache atomically, and stop cleanly during application shutdown.
- Tests should cover missing config, malformed payloads, dependency failure, cache behavior, and dependency override/fake behavior.

## Object Storage

- Add source service, environment/lane, request id, ownership, retention, and content metadata on writes when the provider supports it.
- For copy or migration tools, define the overwrite/conflict policy before transfer and tag migrated objects with their source identity. Emit success/error/conflict records that can be replayed, bound concurrency, and close or flush report writers on shutdown.
- Signed URLs must have explicit expiry and requester scope; do not log full signed URLs when they contain credentials.

Evidence note: the object-migration rules here are general backend mechanics derived from Go shared packages; no Python source has confirmed them. When a Python codebase has its own object-migration framework, confirm or narrow these rules against that framework before you treat them as local convention.
