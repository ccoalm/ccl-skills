# Error Contract Patterns

Use this when implementing canonical errors, response builders, validation errors, dependency error mapping, or transport error conversion.

> Sibling sync (this file holds the canonical list): `python-service-dev/references/error-handling-patterns.md` mirrors these for Python and points back here rather than restating them, so the list lives in one place. Shared error-model invariants both stacks must hold — edit them HERE: canonical typed error model; convert only at the transport boundary; no leak of internals or secrets in API responses; cross-RPC envelope via structured details, not a freeform status-message string; closed classification enums with fail-closed defaults, and a correct classification before retry/fallback policy is built on it. Stack glue (Kitex/gRPC vs FastAPI/gRPC) may differ; the invariants may not. Advisory — there is no automated parity gate; keep the two in sync by hand.

## Error Type

- Implement a typed error with code and safe message, and make it compatible with `errors.As`.
- Keep the internal error chain when adding context; do not replace the cause with a formatted string unless intentionally crossing a trust boundary.
- Do not encode typed errors only as JSON strings; provide methods or fields for code/message access.
- Common constructors should cover known codes and default messages.
- Avoid embedding raw request bodies, secrets, credentials, tokens, or personal data in error messages.

## Definitions

- Group local errors by layer: validation, domain rules, data access, dependency, and system failures.
- Use common codes for common error classes and local definitions for local meanings.
- Validation errors should use stable field names and client-safe messages.
- Dependency adapters should translate upstream status/code/message into canonical local errors.
- Timeout, cancellation, and rate-limit errors should remain distinguishable.
- When policy code (retry, fallback, cooldown, alerting) branches on error class, define the classification as a closed enum and make every `switch` over it fail closed in `default`. The "safe direction" is decided per policy domain; there is no one global answer:
  - For actions with side effects (a retry that can execute twice, billing, writes), do not act on an unclassified error.
  - For availability paths, an unclassified error from a dependency may still enter bounded degradation that preserves semantics (count toward opening the circuit, take an already-safe fallback). A provider that changes the wire shape of its errors must not turn every response into a hard refusal.
  - The invariant is that a missed mapping never *amplifies* (no blind retry storms) and never silently acts on unknown semantics. Pick each default deliberately and record it.
- Get the classification layer right before you build retry/fallback/cooldown on top of it. The order cannot be reversed: policy stacked on a wrong or leaky classification hard-codes the wrong failure behavior and is expensive to unwind.

## Response Mapping

- Response builders should map typed errors to code/message and unknown errors to internal failure.
- Success responses should set the canonical success code and include data only when available.
- For shipped response envelopes or error payloads, preserve existing accepted fields and client-readable semantics by default while adding the new canonical shape. Removing legacy fields, changing success/error code meaning, or changing where business data lives is a breaking change and requires explicit human approval with a compatibility and rollback plan.
- When a breaking response-contract change is approved, update server tests, generated or typed clients, web/app parsing tests, smoke/E2E checks, documentation, and residual compatibility scans in the same delivery slice.
- HTTP and RPC handlers should convert errors once at the boundary.
- Worker and async job handlers should persist canonical error code/message on terminal failure.
- Logs should include trace/log id and the wrapped internal error where safe.

## Cross-RPC Envelope Serdes

When typed errors must traverse Kitex/gRPC/HTTP boundaries, both sides participate:

- The server-side ErrorHandler converts internal causes (framework business error, RPC timeout, ACL denial, panic, validation) into the canonical typed error and serializes it into the transport-level error slot of each protocol. Do not let raw internal errors leak across the boundary.
  - For gRPC, use `google.rpc.Status` details (carried via `grpc-status-details-bin` trailer or framework-native details mechanism), not the freeform status message string.
  - For header-based RPC protocols, use protocol-native metadata frames.
  - For HTTP, use a response body envelope.
- The client-side ErrorHandler does the reverse. It extracts the canonical structured shape from the protocol-specific channel, reconstructs the typed error, and surfaces it to the caller as a real Go error that implements the project's typed-error interface.
  - For gRPC, parse `google.rpc.Status` details from the `grpc-status-details-bin` trailer or framework details mechanism, NOT the freeform `rpcErr.Error()` text. Parsing `rpcErr.Error()` as a JSON envelope loses the retry / security decisions that depend on the error type and risks leaking server-rendered messages that were meant for logs.
  - For header-based RPC, read protocol-native metadata frames.
  - For HTTP, parse the response body envelope.
  - If the wire payload does not have the canonical shape, wrap it as a transport / unknown error and never drop the original cause silently.
- Reserve a numeric code range for the shared envelope (e.g., `[0, 11999]`) inside the shared IDL (`base.proto` or equivalent). Within that range, a sub-range per tier (platform / api / domain) prevents collisions when services define their own codes.
- Distinguish "system errors with a structured code" from "business errors with a structured code" in the envelope so that middleware decisions (alert or ignore, safe to retry or not) are deterministic.
- Document the i18n boundary: error messages in the envelope are typically in a single language (often English). The gateway / front-end owns user-facing translations and bases them on the code, not the message text.

## Standard Library Wrap Compatibility

- Prefer `fmt.Errorf("...: %w", err)` for non-boundary wrapping inside one process. When crossing a transport boundary forces JSON / string serialization of the typed error, keep the `errors.As`-compatible reconstruction on the client side so consumers can still type-assert. Document any place where the `%w` chain is intentionally severed (boundary serialization) and provide a way to reverse it.
- `%w` makes the wrapped error part of the package's public API: callers can match it with `errors.Is`/`As`.
  - Inside the process, keep `%w`.
  - At an exported / public-contract or transport boundary, **return the typed safe error (or canonical envelope) itself**. Do not wrap the typed error with `%v`, or the boundary mapper's `errors.As` stops matching and you emit unknown/500.
  - Use `%v` only to embed a raw internal/driver cause as *text* inside a safe message or log line, never to wrap the canonical typed error.
  - Do not use `%v` across the board for errors that callers legitimately match on. `context.Canceled` / `context.DeadlineExceeded`, not-found, and documented domain sentinels stay wrapped with `%w`, and tests assert this via `errors.Is`/`As`. Switching them to `%v` breaks cancellation/timeout/not-found mapping and loses the error chain for observability.

## Tests

- Test that typed errors match with `errors.As`, that wrapping is preserved, and that unknown errors take the fallback. Also test validation field output, the mapping of dependency errors, panics and timeouts, and response envelope output.
- For cross-RPC envelope serdes, test a roundtrip: the server raises a typed error, the test captures the wire format, and the client reconstructs a typed error with the same code/message, and `errors.As` matches it on the original type. Include the path for an unknown shape: test that a wire format that does not match the canonical envelope returns a transport/unknown error without silent data loss.
- Test code-range allocation: assert that a service trying to register a code outside its allocated range fails at build/test time, not at runtime.
- For closed error-classification enums, add an exhaustive test with positive assertions. It explicitly asserts that every enum member maps to its intended policy outcome, and that at least one unknown/unclassified value takes the fail-closed branch.
