# Error Handling Patterns

Use this for exceptions, HTTP errors, validation errors, and response envelopes.

> Sibling sync: the Go counterpart `go-microservice-dev/references/error-contract-patterns.md` holds the **canonical** shared error-model invariant list (canonical typed error model; convert only at the transport boundary; no leak of internals or secrets; structured-details envelope, not a freeform status-message string; closed classification enums with fail-closed defaults, and a correct classification before retry/fallback policy). This file must stay consistent with that list rather than restating it. Advisory — there is no automated parity gate; keep in sync by hand.

## Rules

- Keep one canonical error mapping per service.
- Convert internal exceptions at transport boundaries.
- Preserve original exceptions in logs where safe, but do not expose stack traces or secrets in API responses.
- Use typed domain exceptions for expected business failures.
- Do not simulate errors at the API/transport boundary with return values: `(data, err)` tuples, `None` plus a message, or `{"success": false}` / ad-hoc `{code, message}` dicts smuggled into the data payload. Expected failures raise typed exceptions (EAFP).
  - A pure/domain layer MAY use an explicit `Result`/`Either` value internally, but **"boundary" is defined by behavior, not file/module name**. Any code whose return value is serialized to an HTTP/RPC/WebSocket response or to the terminal response of a job is boundary code. It must raise a typed exception or emit the canonical envelope, never return a `Result`/dict as the wire payload. Relabeling a handler as "domain" does not exempt it.
- Treat validation errors as client errors; treat dependency failures according to retry/fallback policy.
- For shipped response envelopes and error payloads, keep client-readable fields, status/code meanings, and the location of business data stable by default. Removing legacy fields, or changing where clients read success/error information, is a breaking contract change. It requires explicit human approval plus a compatibility, rollout, and rollback plan.
- Test edge cases for error envelopes, status codes, and partial failures.

## Cross-RPC Typed Error Envelope (Cross-Stack)

When Python services belong to a portfolio that propagates typed errors across gRPC / Kitex / HTTP boundaries with a shared envelope:

- Server side: convert internal exceptions (validation failures, RPC timeouts, dependency errors, panics) to the canonical typed error class, and serialize it into the transport-level error slot of each protocol. Never let bare Python exceptions leak across the boundary.
  - For gRPC, encode structured details via `google.rpc.Status` with `details`, carried in the `grpc-status-details-bin` trailer or via the framework's documented details mechanism. Do NOT pack JSON into the freeform `status.message` string: that loses the retry/security semantics of the typed error and risks leaking server-rendered text.
  - For HTTP, use the response body envelope `{code, message, data}`.
- Client side: extract the canonical structured shape from the protocol-specific channel (gRPC `details` / HTTP body envelope) and reconstruct the typed error, so that callers can branch on `code` and use `isinstance` / pattern matching on the recovered error class. Parse the freeform gRPC status text as JSON only as a fallback. Wrap unknown wire shapes as a transport/unknown error without dropping the original cause.
- Numeric code ranges are allocated portfolio-wide; Python services that raise errors with business codes must use the same allocation table as Go services. Codes outside the allocated range fail at registration, not at runtime.
- i18n boundary: error messages in the envelope are in one language (typically English). User-facing translations live in the gateway or front-end, keyed by the code; do not localize on the Python producer side.
- Compatibility with standard-library exception chaining: inside one process, prefer raising chained exceptions with `raise NewError(...) from cause`. When crossing a transport boundary forces JSON serialization, keep a way to reconstruct the chain on the client side rather than silently dropping it.
