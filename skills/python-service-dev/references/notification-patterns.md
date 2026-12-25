# Notification Patterns

Use this when implementing notification clients, webhooks, operator alerts, outbound callbacks, or delivery jobs. For durable delivery state, retries, and terminal-state behavior, also apply `state-machine-task-patterns.md`. (Inbound callback *verification* is covered in `public-api-security-patterns.md`; this file owns the outbound side.)

Sibling note: `go-microservice-dev/references/notification-patterns.md` is the Go version of this page. Each version is adapted to its stack, and review keeps them in sync (the parallel-stack parity gate does not cover them).

## Client

- Wrap each delivery provider behind a `typing.Protocol` with a `send(message) -> Result` method (`dependency-client-patterns.md` owns the Protocol-vs-ABC rule).
- Set a deadline and a content type on each request, validate the status code, and limit the response body size.
- Treat empty message batches as a no-op.
- Map provider responses to canonical success, retryable error, and permanent error.
- **Outbound URLs are an SSRF surface** when endpoints are tenant- or operator-configurable:
  - Enforce approved schemes/ports.
  - Resolve the hostname once, validate the resolved IP against private/link-local/loopback/cloud-metadata ranges, and **connect to that same validated IP** (connect by IP with Host/SNI set from the hostname, or use a client hook that pins the resolver). If you validate and then let the client resolve again, DNS rebinding bypasses the check: it returns a public IP to the validator and a private one to the connection.
  - Repeat the resolve-validate-pin cycle on every redirect hop, or disable redirects.
  - Prefer routing deliveries through a constrained egress proxy.

## Message Shape

- Include notification type, recipient or endpoint reference, template id/version, actor or service identity, trace/log id, safe summary, and dedupe key.
- Render templates through typed variables, not string concatenation of raw objects.
- Redact secrets, credentials, tokens, signatures, and large payloads.

## Async Delivery

- Critical delivery uses an outbox table or durable queue with retry count, next retry time, terminal status, and last error.
- Best-effort alerts may run asynchronously, but they must recover from exceptions and emit logs/metrics on failure (use the firewall wrapper for detached work in `async-and-worker-patterns.md`).
- Use bounded concurrency and backoff; group or throttle repeated alerts by stable fingerprint.
- Flush or drain delivery workers during graceful shutdown when messages are critical.

## Realtime Client Channels

- For WebSocket/SSE realtime channels, authenticate and resolve app, tenant, and user context before accepting the connection.
- Keep connection identity in a concurrency-safe registry keyed by the smallest delivery scope, and remove the client on disconnect via `finally`/context-manager cleanup.
- Rebuild initial client state from the durable store on first connect or cache miss; send a snapshot after connect, then typed/versioned deltas.
- Maintain cached unread/count state with explicit TTL refresh and atomic increments. A missing realtime cache must not affect the durable count.
- After durable storage succeeds, queue consumers treat delivery to a disconnected client as a no-op.

## Tests

- Test empty batch, timeout, non-2xx response, malformed response, retryable vs permanent classification, redaction, template rendering, dedupe key, throttling, and shutdown drain.
- Test that the SSRF boundary rejects loopback/private/link-local/metadata-range targets, a disallowed scheme/port, and a redirect to a blocked range. Test the pin too: assert that the connection is made to the validated IP. With a fake resolver that returns different answers on the first and second resolution, the connection must not go to the second answer.
- Test realtime connect, duplicate connection, disconnect cleanup, cache-miss bootstrap, disconnected-delivery no-op, and write failure on a closed socket.
