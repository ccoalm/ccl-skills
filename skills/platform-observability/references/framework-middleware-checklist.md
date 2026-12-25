# Framework Middleware Checklist

These are the four mandatory middleware that the platform HTTP/RPC framework MUST attach by default. A service constructed via `NewServer()` / `NewClient()` inherits all four; ad-hoc construction is a bug.

## Middleware (order matters)

### 1. Context Inject (`ctx_inject`)

First of our steps in the chain. Establishes correlation before anything else runs.

Responsibilities:
- Read `<log-id-header>` from incoming request; if absent, generate (`time_ns + random + pod_suffix` or UUIDv7).
- Read OTel context (`traceparent`, `tracestate`) — typically already handled by OTel HTTP/RPC instrumentation; this middleware just confirms the span is in ctx.
- Read `<lane/env header>` if the platform propagates env as a header.
- Read service identity (PSM-equivalent) for outbound calls.
- Inject all of the above into `context.Context` via platform-defined ctx keys.
- Write the log-id back into the response header so clients can echo it on errors.

Verification: synthetic request with no log-id header → response includes a generated log-id; downstream RPC call observes the same log-id in its inbound headers.

### 2. Tracing (`tracing`)

Hooks in OTel instrumentation. Usually from `hertz-contrib/obs-opentelemetry`, `kitex-contrib/obs-opentelemetry`, or language equivalent.

Responsibilities:
- Start a server span on inbound request, with kind=server.
- Propagate trace context to outbound RPC/HTTP/queue calls.
- Record span attributes: `http.method`, `http.route` (templated), `http.status_code`, `error=true` on 5xx.
- Set span status correctly (UNSET / OK / ERROR per OTel spec).

Span-construction correctness (subtle OTel footguns, each from a real fix):
- **In-process spans nest via the active span in the context — and you must thread the *returned* child context down.** Start a new span from the parent already in the context. Then pass the child context that `StartSpan` returns to the code that starts the next span. There are two distinct ways to break the tree, and both lose the real parent/child shape:
  - (a) There is **no** active parent in the context, and nothing seeds it from the in-process parent. Each `StartSpan` is then an **independent root trace**.
  - (b) There is an active parent, but each span is started from the *original* context instead of the previous child's returned context. The spans then come out as **siblings** under that parent, not as a nested chain.
- **Queue/async boundary: the consumer span LINKS to each message's creation context (the OTel default); parenting is an optional single-message extra.**
  - Per OTel messaging semconv, **span links are the default** producer↔consumer correlation. The consumer "Process"/"Receive" span SHOULD carry a **link** to each message's creation context. Only this structure holds across **batch and fan-in**: one consumer span accounting for N messages from M producers cannot have N parents.
  - For a **single-message "Process" span** you MAY *additionally* set the message's creation context as its parent, to keep one joined trace-id. This optional parent is for **"Process" spans only** (not "Receive" spans) and for single messages only, never for batch/fan-in.
  - Span kind is `CONSUMER` for a "process" span and `CLIENT` for a "receive" span (per the semconv table). Verify the current messaging semconv for your instrumentation version, since it is still marked Development.
- **A link / attribute / event is only captured if the span it's added to is *recording* (`IsRecording()` true).** Adding a link to a no-op / non-recording span silently drops it. Gate on `IsRecording()`, **not** on the sampled trace-flag. A `RECORD_ONLY` span is recording (attributes/links are captured locally) but *not* sampled for export, and backend export is a separate condition again. So do not drop valid links on record-only spans by checking the sampled flag. Attach links to a real recording span. When you seed the context, carry the actual recording/sampled state rather than assuming it.

Verification:
- The trace backend shows one server span per inbound request, with child spans for outbound calls and the same trace-id.
- A nested in-process call is a child, not a second root.
- A batch/fan-in consumer shows a link to each message's creation context and no single parent. A single-message consumer carries the link too, and optionally also has a parent for a joined trace-id.
- A forced non-recording span still round-trips context without erroring. Its link is simply absent and does not corrupt the trace.

### 3. Metrics (`metrics`)

Records request count, latency, panic count.

Responsibilities:
- Increment `<framework>_server_request_total` counter on every request (labels: baseline + route + method).
- Record `<framework>_server_request_duration_seconds` histogram (base-unit seconds, per R3; labels: baseline + route + method).
- On 5xx, increment `<framework>_server_request_error_total` with error-class label.

Verification: dashboard query confirms QPS bump and latency histogram populated.

### 4. Recovery (`recovery`)

Catches panics so a bad request does not kill the pod.

Responsibilities:
- On panic, capture stack trace, log at ERROR level with `_stack` field.
- Increment `service_panic_total` counter with route label.
- Return 500 with a fixed error code (e.g. `code: SERVER_PANIC`, `message: internal error`). The panic value and its type go to the log only.
- Continue serving (do not propagate the panic up).

Verification: deliberately trigger a panic in a test endpoint; service stays up, log includes stack, panic counter increments.

## Cross-domain (`cross_domain` / CORS)

Optional but standard for public-facing APIs. Configure allow-list per environment; default-deny in prod.

## Order

```
incoming request
    │
    ▼
  outer recovery ← the framework's own; catches only panics from the steps before `recovery`
    │
    ▼
  ctx_inject     ← must be the first of our steps; everything else relies on ctx fields
    │
    ▼
  tracing        ← starts span; subsequent log/metrics get trace fields
    │
    ▼
  metrics        ← measures full handler duration including child middleware; counts a recovered panic as failed
    │
    ▼
  recovery       ← wraps everything below it; catches panics from later middleware + handler
    │
    ▼
  cross_domain   ← may short-circuit OPTIONS before handler; place after recovery so its panic is caught
    │
    ▼
  user handler
```

Order rationale:

- Each later middleware relies on earlier ctx state. Recovery is placed late enough that its own log/metric writes have valid ctx, but early enough to wrap the handler and every middleware after it, authentication included.
- Metrics must stand outside recovery. Recovery turns the panic into the failure result (HTTP 500, or the server-panic error of the RPC framework); only then can the metrics step count the request as failed. With recovery outside, a panic skips the recording, or a `defer` records it before the result is set.
- Recovery must end the request. In a linear chain (Hertz, Gin) it calls `Abort`. If it only sets the status, the outer `Next` goes on with the next step: after a panic in the login check, the handler runs for a caller nobody has checked.
- If the response has already started when the panic comes, its status can no longer change, and an error body would be added to the data already sent. Recovery must then write nothing, mark the failure on the request object (`c.Set` in Hertz and Gin), and metrics must read that mark. A value added with `context.WithValue` does not reach a step further out.
- This recovery does not protect the steps before it. For them, keep the framework's own recovery as the outermost step. In Hertz, `server.Default()` installs it. In Gin, start from `gin.New()` and add `gin.Recovery()` first, because `gin.Default()` also adds a plain-text request log. Without this outer step, a panic there drops the connection and, with some HTTP transports, ends the process. It does not replace the recovery behind metrics: with the outer one alone, a panic in the handler is missing from the metrics. Test each early step with missing and malformed headers and with an unwired backend.

## Verification commands

Run these on a new or audited service:

```bash
# 1. Static — framework default options include all four
grep -E "ctx_inject|tracing|metrics|recovery" <framework-default-options-file>
# expect 4 hits

# 2. Live — synthetic request shows log-id, trace-id propagation
curl -i -X POST <service-health-url>
# expect response header includes log-id; response body within latency SLO

# 3. Static — service code does NOT manually add the same middleware
grep -rE "Use\(.*(CtxInject|Metrics|Recovery|Tracing)" <service-handler-dir>
# expect zero hits (otherwise: duplicated middleware, may double-count metrics)

# 4. Live — kill switch (panic) does not crash pod
# trigger known panic route, then:
kubectl -n <ns> get pod <pod> -o jsonpath='{.status.containerStatuses[0].restartCount}'
# expect: unchanged
```

## When to NOT use the default chain

- Pure ingress proxy that intentionally bypasses business semantics.
- Health-check-only sidecar.
- Specialized streaming endpoint where metrics middleware would inflate.

In all such cases, the deviation is documented in the service README and reviewed by the platform team. The default chain is the path of least audit friction.

## Instrumentation registration must be atomic and fail-open (install-time hooks)

Some adapters wire telemetry by registering **multiple** hooks into a host: ORM callbacks (before/after query, create, update, delete, raw, row), DB/driver event listeners, or imperatively-installed middleware. They do so once at startup, not per request. The per-request chain above has its own Recovery rule; the install step needs the same discipline:

- **All-or-nothing registration, scoped to hooks you own.** If hook *k* of *n* fails to register, roll back the *k−1* already-registered hooks and surface the error. Never leave the host half-instrumented: when some query paths are traced and some are not, the invisible gaps read as "that path isn't hot" when it is merely un-instrumented. Ignoring each registration's error (`_ = register(...)`) is the anti-pattern that silently produces this partial state.
  - Roll back **only your own handles**. Remove them by the owner token / registration handle / generation id you got back, never by list position or by clearing a shared hook chain; otherwise you disable another adapter's or the host's own hooks.
  - If deregistration itself can throw or partially mutate the host, treat a failed rollback as a separate surfaced error, and quarantine/recreate that host object rather than reusing a half-mutated one.
- **Un-removable hooks: disable immediately, bind to owner identity — not "clean up later".** When the host API cannot cleanly deregister a hook mid-rollback, make the hook itself idempotent and generation-checked, so that a stale closure **no-ops immediately** (don't leave it live until the next install), and bind cleanup to the host's lifecycle + your owner id.
  - A reconnect / re-init must not accumulate duplicate live hooks (double-counted metrics, duplicate spans, memory growth) or remove a newer owner's hook.
  - Serialize install under a host/init lock (or do an atomic chain-swap), and publish the new generation only **after** the full set is registered. A concurrent reconnect then never observes a half-installed set.
- **Fail-open is for OPTIONAL telemetry only — never for policy or a source-of-record.** Classify each hook as mandatory control or optional telemetry before applying this rule.
  - A pure-telemetry registration failure, or a per-hook *observability* callback error at runtime, must never abort the host's query/request. Telemetry that cannot attach degrades to no-telemetry, not to a broken business path.
  - This does **not** license fail-open for (a) a security / authorization / audit / tenant-policy hook, or (b) a hook that is the **source of record** for metering / billing / audit. Both are control/data-plane, not telemetry. They fail **closed**, or enter an explicit degraded-deny mode, or synchronously buffer + replay the record before the host op proceeds. They never "alert and continue", which lets unmetered / unaudited actions through.
  - "Fail-open" is not "fail-silent". Even optional telemetry degrades **visibly** (health signal + alert), and a signal that gates an SLO / rollback decision must not vanish silently.
- **The adapter must fail-open on its OWN misconfiguration — construct a pass-through noop, never `panic` / fail-fast at wiring.** A nil / unwired / missing runtime (no emitter, no provider, absent config) must yield a pass-through interceptor/middleware, not a `panic` or fail-fast at construction.
  - **Scope the noop precisely.** Fail-open drops only the **optional telemetry emission/export**. Any *mandatory* responsibility co-located in the same interceptor (ctx injection, trust-boundary normalization / spoofed-caller-header stripping, panic recovery, redaction) MUST still run, or that adapter fails closed. A blanket noop that also skips those lets forged context survive (security) or a panic crash the pod (availability).
  - **Do not fail fast.** "Fail loud on misconfig" is the right instinct for *business* config but **wrong for a cross-cutting observability layer**: a wiring error in telemetry must never crash or block the host service. This is the trap that repeatedly gets shipped. A service that *looks* wired but emits nothing feels worse than a crash, and that tempts people to fail fast. Resist it. Surface the misconfig through a loud startup diagnostic / degraded health signal instead ("fail-open" is not "fail-silent", as above), not by aborting the host.
  - **Exception**, per the classification above: an unwired **mandatory control / source-of-record** adapter (audit / policy / metering) must NOT silently become a pass-through noop. It fails closed or blocks startup. Failing open on its own misconfiguration is for the *optional-telemetry* layer.
  - **Firing gate — every adapter MUST carry a construct-unwired test.** Build the adapter/server with a nil/unwired runtime, drive one request, and assert both (a) **no panic** at construction or request time, and (b) the outcome that fits the classification:
    - An *optional-telemetry* adapter passes the request through **and emits a visible degraded diagnostic / health signal**. A silent green with telemetry dropped masks the wiring error and blinds SLO/rollback. Any co-located mandatory responsibility (ctx inject / spoofed-header strip / recovery) still runs.
    - A *mandatory control/source-of-record* adapter fails closed / blocks startup, never a silent pass-through.

    The absence of this one test is what repeatedly lets a fail-fast-on-nil-runtime bug ship.
- **Per-host runtime state must be thread-safe and stable-identity-keyed.**
  - State you keep per host object (per DB engine / connection / channel — counters, active-span maps, generation ids) is touched concurrently by the host's own threads/goroutines. Guard it with a lock / atomic / concurrent registry, never a plain shared map read-modify-written without synchronization.
  - Do **not** use a thread-local. A span opened on one thread/goroutine and finished on another can't find thread-local state, which leaks spans and corrupts metrics. Thread-local is only for true per-thread scratch that never crosses the host's lifecycle.
  - Key it by the **live host object in a registry that releases the entry on close/GC**: a synchronized `map[*Host]` with explicit delete, or a weak-keyed registry. Do NOT key it by a raw numeric `id()` / address that you retain *after* the host is closed/collected. The runtime reuses those values, so a retained stale id attributes one engine's telemetry to a different later engine (silent cross-attribution).
  - Either way, **release the state when the host is closed/collected** (the registry's own release, or an explicit close/dispose hook), or it leaks for the process lifetime.

Verification:
- Inject a failure into the *k*-th hook registration and assert (a) and (b).
- (a) None of **your** hooks remain installed, and no other owner's hooks were touched (no partial or foreign-state corruption).
- (b) The outcome fits the classification. For an **optional-telemetry** hook, the host operation still succeeds **with a visible degraded-telemetry signal**. For a **mandatory-control / source-of-record** hook (security / auth / audit / metering), the host operation instead **fails closed, enters degraded-deny, or buffers + replays the record before proceeding**. Asserting "host still succeeds" for those would validate an unmetered / unauthorized action.
- (c) Run install twice against one host and assert that no duplicate hooks accumulate.

## Per-request instrumentation lifecycle (request-scoped, not per-request-leaky)

The install-time rules above wire hooks once; these govern what each instrumented request does. Recurring cross-stack bugs, fixed repeatedly in both Go and Python adapters, cluster here:

- **Bind the boundary span + correlation id INTO the context the handler sees.** It is not enough to start a server span / generate a `log_id` at the adapter boundary. Write them into the request `context` that the handler and its outbound clients actually read (Go `context.Context`, Python contextvars / ASGI scope). Otherwise downstream logs and outbound propagation silently lose correlation (orphan logs, broken trace-id chains). `ctx_inject`, first in the chain (above), is the place for this; the boundary span + log_id must land in that same place. The binding is strictly request-scoped: never let one request's ctx values into another's.
- **Reset per-request propagation state between requests — skipping this is an isolation/correctness bug, not a hygiene issue.**
  - **Storage.** Carry propagation state (lane, caller identity, log_id, baggage) in **concurrency-domain-local** storage: Go `context.Context`, or Python `contextvars` with token restore (keep the `set()` token, `reset()` it). Do **not** use a bare thread-local or process-global. In an async/coroutine or goroutine-pooled server the same OS thread interleaves many requests, so a thread-local lets request B overwrite request A mid-flight (cross-tenant), and sequential tests won't catch it. Thread-locals are safe only in a true thread-per-request runtime.
  - **Clearing.** Clear the state at request end, and clear inbound caller metadata *before* you stamp your own. Otherwise a reused worker makes request N+1 inherit request N's lane / caller / trace. That is **cross-request / cross-tenant leakage**: the wrong tenant in logs, a `prod` lane bleeding into a test request, a forged caller surviving.
  - **Request end** is the **real** terminal transition, not merely handler return. When the response is streamed / hijacked / handed off to a writer that outlives the handler, a `defer` reset at handler return clears state **while the request is still in flight**, and the handoff then propagates a wrong/default tenant. Snapshot an immutable per-request context into the handoff, and reset only after the terminalizer (below) fires.
  - The reset must run on **every** terminal path (success, error, panic, early return).
- **Streaming responses need exactly-once terminal-state instrumentation on EVERY exit path.**
  - **Why `defer` is not enough.** When the streaming body is produced **after** the handler/middleware returns (an ASGI middleware returning a streaming response, a connection hijack, or a background/handed-off writer), the response outlives the handler, so a unary-style `defer span.End()` fires too early (or never). When the send loop stays *inside* the handler, `defer` fires at the real terminal path and is fine; the risk is the deferred/handed-off case.
  - **One terminalizer.** Route every terminal transition through a **single exactly-once terminalizer** (`sync.Once` / CAS / state machine). It finishes the span, emits completion metrics once, **and releases the per-stream request snapshot / buffers / carrier**. That is the immutable context handed off above; if it is not released, it retains caller/tenant/baggage and grows memory for the connection's lifetime. Overlapping signals (disconnect + write error + cleanup) must not double-end the span or double-count metrics; record the extras as secondary attributes.
  - **Classify by cancellation origin.** Only a genuine **client** hangup is a benign non-error disconnect. A **server deadline/timeout**, write failure, or panic is a server-side failure and must count as one; otherwise real timeout/backpressure failures hide as benign disconnects.
  - Bound any per-stream buffering. Without these rules, streams also leak spans and goroutines/tasks and skew metrics.

Verification:
- (a) Fire two requests on one reused worker, **sequentially, and interleaved concurrently** (async). The first sets a lane/caller and the second sets none. Assert that the second never observes the first request's lane/caller/log_id and gets a **fresh** request-scoped log_id (generated if none inbound, per `ctx_inject`).
- (b) Instrument a streaming endpoint.
  - (i) Force a **client** disconnect mid-stream → the span is finished exactly once and classified as client-disconnect (not 5xx), with no span/goroutine/task **or retained per-request snapshot/carrier** leak.
  - (ii) Force a **server deadline/timeout** → it is classified as a server-side failure (counts as error), and the span ended exactly once.
- (c) Assert that a handler-emitted log carries the boundary log_id and trace-id.
