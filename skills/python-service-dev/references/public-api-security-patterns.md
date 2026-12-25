# Public API Security Patterns

Use this for implementing Python public APIs, partner integrations, signed callbacks, app credentials, authorization scope checks, and API security tests.

## Auth Middleware

- Keep bypass path lists explicit and small.
- Preserve raw body bytes when signature verification requires them; otherwise authenticate before parsing domain payloads.
- Extract only the untrusted selector needed to find verification material, such as app id or key id. Then load the auth config, verify the token/signature, and only after that resolve app/user identity and authorization/resource scope.
- Return canonical auth errors; log detailed causes with safe identifiers.
- Do not mutate global auth settings per request.

## App Credential Model

- Store app id, secret/public-key reference, allowed source restrictions, allowed resource scopes, integration/source identity, status, and rotation metadata.
- Generate secrets with cryptographic randomness and keep secret values out of logs, tests, docs, generated files, and fixtures.
- Support disabled apps and rotated credentials.
- If auth config is dynamic, cache briefly and fail closed for unknown app ids, disabled apps, expired credentials, or malformed config.

## Safer Composition (Python 3.14+)

- **Python 3.14 (released 7 October 2025) introduced t-strings via PEP 750**. These template literals use `t"..."` syntax and evaluate to `string.templatelib.Template` objects rather than `str`, so a consuming function can access the interpolated values BEFORE they are combined into a string. The standard library exposes `string.templatelib.Template`.
  - **t-strings are inert by themselves — the syntax alone is NOT automatic injection protection**. A bare t-string only carries the raw values plus their surrounding template. They are safe only when a trusted consumer library supports t-strings and validates/escapes each interpolation according to its target language (SQL, shell, HTML).
  - Writing `t"SELECT * FROM users WHERE id = {user_id}"` and passing it to an ORM/driver that has not added Template support gains nothing over an f-string. A `Template` is not a `str`: concatenating the two raises `TypeError`, but `str(template)` does not raise. It returns the repr (`Template(strings=…, interpolations=…)`), so a function that converts its argument silently produces the wrong text.
  - Rely on t-strings only when the documentation of the exact template engine or DB driver version says it accepts `Template`.
  - **The standard library's `subprocess` has no t-string support**: [PEP 787](https://peps.python.org/pep-0787/), which proposed it, is Deferred. Do NOT assume `subprocess.run(t"...")` works safely. For shell/subprocess composition, keep using `shlex.quote()` + argument-list form (`subprocess.run(["cmd", arg])`) until PEP 787 or its equivalent lands.
  - For Python ≤3.13 targets, t-strings are unavailable: keep `shlex.quote()` / parameterized DB queries / framework-native HTML escaping. t-strings are an opt-in for 3.14 and later, not a backport.

## Signature And Replay Verification

- Canonicalize signed data before verification.
- Include a timestamp and a nonce or request id in the signed payload.
- Enforce timestamp windows and replay protection for state-changing APIs and callbacks. Allow an exception only for explicitly read-only or already-idempotent calls with documented rationale.
- Use constant-time comparison for MAC/signature checks where applicable.
- Prefer HMAC or asymmetric signatures for new integrations.

## Authorization Scope

- Treat client-supplied tenant, owner, actor, creator, account, permission, and resource fields as claims until resolved from authenticated context or an authoritative service.
- For write paths, use the resolved authenticated identity as source of truth. Reject mismatches or overwrite client-supplied owner fields before domain logic.
- Put the resolved scope/source into a typed request context and include it in cache keys, idempotency keys, rate limits, logs, and audit records.
- A bypass of the scope check must be an explicit config setting with audit logging, not a hidden branch in handler code.

## Callback Handler

- Validate signature/token, timestamp, event type, resource id, and payload shape before side effects.
- Convert provider event codes into internal enums at the boundary.
- Persist a callback receipt or idempotency marker before expensive work when retries are expected.
- Treat empty payloads, unknown event types, and malformed signatures as permanent failures unless the provider contract says otherwise.

## Tests

- Unit-test signature canonicalization, timestamp expiry, replay handling, and authorization-scope checks.
- Add spoofing tests for owner, actor, tenant, creator, account, permission, and resource fields in every accepted input surface.
- Add tests which prove that auth, permission, profile-resolution, malformed-config, and disabled-integration errors fail closed before any downstream side effect.
- Add callback tests for duplicate delivery, malformed payloads, and unknown events.
- Use fake secrets in fixtures. Keep provider sandbox or live-callback tests behind explicit integration/live markers.
