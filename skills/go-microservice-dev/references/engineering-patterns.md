# Engineering Patterns

## Repo Layout

Recommended layout for a new service:

```text
cmd/ or main.go
conf/
idl/ or proto/
handler/
service/ or logic/
domain/
infra/
  dal/
  cache/
  rpc/
  mq/
model/
inject/ or internal/di/
tests/
```

If the repo already has a layout, use it.

When a layering boundary must actually hold (e.g. the core domain must never import infra or heavy SDK dependencies), consider giving that layer its own Go module. If the module's `go.mod` physically lacks the dependency, a violation becomes a compile error, which is strictly harder to bypass than an import linter or a review convention. Reserve this for boundaries worth the extra module/versioning overhead.

## Code Generation

- IDL/protobuf generates RPC/HTTP contracts and stubs.
- DB DDL can generate model/query/updater/DAL helpers if the project has a generator.
- DI code can be generated from provider declarations.
- Swagger/OpenAPI annotations can be generated from handlers or contracts.

Rules:

- Keep source inputs and generated outputs in the same change.
- Document commands in Makefile, README, or scripts.
- Use repo-relative paths; do not commit generator commands with personal absolute paths.
- Do not patch generated files manually unless the generator is unavailable and the risk is accepted.
- When a repo uses multiple generators, identify the source of truth for IDL/routes, DB models/query helpers, and DI output before editing. Update the source inputs first, then regenerate the outputs.

## DB Pattern

- DAL exposes intent-focused methods, not raw query fragments everywhere.
- Query builder/updater helpers are useful when they prevent unsafe ad hoc SQL.
- Use `R(ctx)` for reads and `W(ctx)` for writes when supported.
- Configure the connection pool, read/write resolver, tracing, and query logger when the DB proxy is initialized.
- Treat sharding as a first-class DB concern: define shard key, shard count, DDL behavior, and bypass rules explicitly.
- Use transactions for multi-step writes and recover/rollback on panic.
- Apply the detailed DAL guardrails in `data-access-patterns.md` for list bounds, update/delete conditions, explicit update columns, and upsert column selection.

## Redis Pattern

- Key format should be deterministic and centralized.
- TTL must be explicit for every cache key.
- Cache miss should be distinguishable from infrastructure failure.
- Locks must use unique values and unlock safely.
- Lua/CAS scripts are appropriate for compound atomic operations.
- Script-backed helpers should handle script-cache misses by reloading or falling back according to the client contract, and tests should cover missing-key, compare-failed, and invalid-return paths.

## MQ Pattern

- Event names should describe domain facts, not implementation steps.
- Producers attach trace/log metadata where the stack supports it.
- Producers should use a bounded send context and document whether a send is sync, async, or one-way.
- Consumers must tolerate duplicate, delayed, and out-of-order messages unless ordering is guaranteed and configured.
- The handler's return value should deliberately control whether a message is retried or skipped.
- Consumer config should state worker count, broadcast or cluster mode, retry count, ordering, topic, and tag/filter expression explicitly.

## Tests

- Table-driven unit tests for domain logic, pure helpers, validation, and DAL query options.
- Component tests for DB/Redis/MQ wrappers when the local environment is available.
- Fake clients for RPC/HTTP integrations, including timeout, dependency error, and non-OK domain status.
- Contract tests for protobuf default values, enum handling, and response error mapping.
- Handler/service scenario tests for request mapping, auth context, resource-scope context, and response codes.
- Consumer tests for duplicate message and retry/skip decisions.
- Scheduled job tests for lock acquisition failure, timeout, retry exhaustion, and panic recovery.
- Build/codegen verification when IDL, generated code, or DI changes.
- Keep infrastructure-dependent tests out of the default fast test path unless the local environment is guaranteed.

## Middleware Pattern

- Inbound middleware should create or accept a trace/log id, attach it to context, and return it to the caller when the protocol supports it.
- Request and response body logging should be gated by config and environment.
- Recovery middleware should log panic stack, return canonical internal/panic error, and increment panic metrics.
- Metrics middleware should record QPS, latency, success, error, and canonical error code for both server and client sides.
- Auth middleware should populate typed context values; application code should not parse tokens or cookies directly.

## Error Handling Pattern

- Domain/application code returns typed or wrapped errors with stable canonical codes.
- Transport code converts canonical errors into HTTP/RPC responses.
- Client middleware converts remote canonical errors back into local errors so callers can branch on the code.
- When a dependency or helper returns an explicit status/envelope, callers must branch on success or error before reading optional result fields. Never assume success from a nil error alone when the contract carries domain status separately.
- Unknown errors default to internal/dependency failure and must be logged with context.
- Validation errors should be permanent; dependency timeouts and unavailable errors may be retryable depending on operation idempotency.

## Context Key Convention And Metainfo Propagation

The set of ctx keys a service relies on is part of the service's public surface; design it deliberately, not ad hoc.

- Organize ctx keys in tiers by trust and lifetime. Document the tier in code (separate const blocks or files) so reviewers can see which keys are platform-level and which are business-level.
  - Global keys travel with every request (trace/log id, PSM, lane, IDC, cluster, stress tag).
  - API-context keys are derived from the gateway after auth (user id, tenant id, organization id, role).
  - Raw header keys map inbound `X-*` HTTP headers to their canonical ctx name.
- Define a typed accessor per ctx key. A function `LogIDFromCtx(ctx) string` that performs the type assertion is safer than asking callers to remember `ctx.Value("logId").(string)`. Bare string-key access returning `any` is acceptable only for short-lived experiments; production code should hide the assertion behind typed helpers.
- When a Kitex-style framework must propagate ctx values both inside the binary and across the wire, inject each value twice: into `metainfo.WithPersistentValue(ctx, key)` for cross-hop persistence, and into the framework-specific outgoing metadata (HTTP/2 metadata for gRPC, TTHeader for Thrift). The framework's `MetaHandler` chosen at server-build time determines which transport carries the value; the application code remains transport-agnostic.
- Distinguish "persistent" metainfo (forwarded on every downstream hop) from "transient" metainfo (one hop only). Lane, stress tag, and trace identity are persistent; one-off control flags should be transient or moved to typed request fields.
- For HTTP gateways, define the mapping between inbound `X-*` headers and ctx keys once, in a binding step at the edge; do not re-read raw headers in domain code.

## Go Language Baseline 2025-2026

Adopt newer Go stdlib idioms when the project targets Go 1.21+. The older patterns (hand-rolled `sync.Once` value-cache, `for { ... <- ch }` iterators, manual JSON omit-zero handling, ad-hoc context propagation in tests) are now non-idiomatic, and reviewers question them.

- **`sync.OnceFunc` / `sync.OnceValue` / `sync.OnceValues` (Go 1.21+) replace the `sync.Once` + closure + cached-result pattern** for lazy singletons. Per Go stdlib docs, `sync.OnceValue(func() *Client { ... }) func() *Client` returns a function that initializes once and returns the cached value on every subsequent call. Use `OnceValues` for a `(value, error)` pair. The old pattern (`var once sync.Once; var client *Client; func get() *Client { once.Do(...); return client }`) is verbose and easy to get wrong; `sync.OnceValue` is a one-liner.
  - **Panic semantics to know**: if the init function panics, every subsequent call re-panics with the same panic value (literally the same value, not a wrapped error). Concurrent callers waiting during init unblock after `Do` completes and also re-panic. This is fail-fast by design: the cached value is never partial.
  - OnceValue never retries on its own. If you might want to retry a transient init failure across calls, write explicit retry-or-reset logic outside the OnceValue closure.
- **Range-over-function iterators (`iter.Seq[T]` / `iter.Seq2[K,V]`, Go 1.23+)** are the new idiom for user-defined iteration over arbitrary in-process sequences: paginated API results held in memory, lazy filter/map/take/zip chains, tree/graph traversal, slice/map iteration via `slices.Values`/`maps.All`. Producers expose `func(yield func(T) bool) {...}`; consumers use `for v := range producer { ... }`. The `iter` package is new in 1.23; the `slices` and `maps` packages already existed and gained iterator-oriented helpers in 1.23 (`slices.All`, `slices.Values`, `maps.All`, etc).
  - **NOT the right tool for cancellable streaming over a network or long-lived async source**: yield is synchronous, and the iterator does not compose with `select { case <-ctx.Done(): ... case v := <-ch: ... }` the way a channel does. Channels + cancellation context remain the right shape for streaming RPC responses, MQ consumers, long-poll, websocket message loops, and anywhere else the consumer needs to interleave the data source with a deadline, shutdown, or multiple sources.
  - The producer-side rule: if the source can block on I/O for an arbitrary duration AND the consumer needs to cancel it, prefer a channel + context. If the source is synchronous (computation, in-memory traversal) or blocks only on cooperative read calls that the producer controls, prefer an iterator.
- **`omitzero` struct tag (Go 1.24+)** replaces the `omitempty` foot-gun for time / struct fields: `omitempty` never drops a zero `time.Time` or another zero struct. `omitzero` drops the Go zero value of the field type; if the type has `IsZero() bool` (e.g. `time.Time`), it uses that. An empty slice or map that is not nil is dropped by `omitempty` and kept by `omitzero`. Both tags drop `0`, `""` and `false`, which is often incorrect for fields where zero IS meaningful; there, use neither tag, or a pointer with `omitempty`. Migrate `time.Time omitempty` to `omitzero` first, because it is the most common source of bugs.
  - **Not every JSON encoder recognizes `omitzero`.** Go's stdlib `encoding/json` does from 1.24 on, and so do `sonic` 1.16.0 and `goccy/go-json` 0.12.0. `json-iterator/go` 1.1.12 ignores the tag silently and behaves as if no `omitempty` is set. Older versions and other encoders (`easyjson`, etc) may do the same. **Before migration, verify that the project's actual JSON serializer accepts `omitzero`, or the marshaled output reverts to "always emit" semantics.** The same caveat applies to any non-stdlib codegen serializer.
- **Per-object / per-request state maps: `delete` when the lifecycle ends; otherwise a strong-pointer key leaks memory, and a numeric/id key attributes state to the wrong object.** A long-lived map holding per-connection / per-request / per-object state must delete its entry when the object is closed or its lifecycle ends. Call `delete` deterministically at the close/lifecycle end that you control; Go does not prune a strong-keyed map for you. The key type determines what goes wrong when a delete is missed:
  - A `map[*T]` with a **strong pointer key keeps the object alive**, so a missed delete is a memory leak: the object is never freed.
  - A `map[id]` / `map[uintptr]` keyed by a **numeric id or address does NOT keep the object alive**. Once the original is gone, that id/address can be **reused**, and the map silently attributes one object's state to a different, later one.
- **Guard that map** with a mutex or `sync.Map`, but a map mutex alone is not enough.
  - On `Close`, take the registry lock, mark the object closed (tombstone) and block future lookups. Then **release the lock to cancel/drain/wait** for in-flight goroutines; holding the lock through the drain deadlocks if those goroutines need it to finish. Then re-acquire the lock and `delete`. Otherwise a concurrent goroutine reads or lazily recreates state for a closing object (use-after-delete / resurrected state).
  - Keep the `closed` marker on the **object itself** (an object-owned flag / generation token), not only in the registry entry. Otherwise the `delete` erases the tombstone, and a later call on the still-referenced object recreates state.
  - Go 1.24+ `weak` pointers + `runtime.AddCleanup` help for objects with **no** explicit close, but only as a backstop: they fire after the object is unreachable, may be delayed, and are not guaranteed before process exit.
  - Route `Close` and the cleanup through **one idempotent release** (`sync.Once`/atomic), and call the cleanup's `Stop()` on a successful `Close` to avoid a double-free. The cleanup func must NOT capture the object itself, because that keeps the object reachable and the cleanup never runs. Pass only the underlying handle, and call `runtime.KeepAlive` on the object after its last real use.
- **`testing.TB.Context()` (Go 1.24+) and `t.Chdir(dir)` (Go 1.24+)** clean up two common test patterns.
  - `tb.Context()` is a context that is cancelled automatically on test cleanup: replace `ctx, cancel := context.WithCancel(...); t.Cleanup(cancel)` with `ctx := t.Context()`. **Scope is the current test/subtest, not the parent**: a goroutine spawned inside `t.Run("sub", func(t *testing.T) { go work(t.Context()) })` sees the context cancel when the subtest ends, NOT when the parent ends. The test itself is responsible if that goroutine leaks past the subtest: use a wait + verify, or use the parent's context if cross-subtest scope is intended.
  - `t.Chdir()` changes directory for the test and restores it on cleanup: replace manual `os.Chdir + t.Cleanup(os.Chdir(orig))`.
- **`encoding/json/v2` is a normal standard-library package from Go 1.27; Go 1.25 and 1.26 have it only behind `GOEXPERIMENT=jsonv2`.** Base the decision on the `go` line in `go.mod` and the `GOEXPERIMENT` value that CI and production builds really use: a 1.27 build with `GOEXPERIMENT=nojsonv2` has no v2 package, so the import fails to compile there. On 1.27 or later, new packages may import v2 directly; v1 stays supported, so migrate existing code only when there is a reason to. Moving v1 code to v2 is a behavior change, because v2 rejects invalid UTF-8 and duplicate object names by default: test real payloads first. On 1.25 or 1.26, keep it off production paths. Code written against the experiment must be checked on upgrade: some tag options were removed or renamed. The 1.27 toolchain also runs v1 on the v2 implementation, so error text can change; fix tests that match it exactly. Source: the [Go 1.27 release notes](https://go.dev/doc/go1.27).
