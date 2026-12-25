# AI Service Wiring Patterns

Use this when you implement Python code around LLM/RAG/inference calls, after `llm-inference-integration` has defined the inference behavior.

## Wiring

- Keep provider adapters separate from route handlers and domain orchestration.
- Add timeouts, retries, rate limits, circuit breakers/backpressure, and cost/usage logging where needed.
- Handle streaming with cancellation, heartbeat, and terminal error events.
- Persist request, response, citation/source, and audit metadata only according to product privacy rules.
- For CPU/GPU-heavy local inference, isolate concurrency and memory limits.
- Use fakes for provider tests and mark live provider tests explicitly.

## Streaming And Session Mechanics

- Reject a new turn while a prior turn for the same session/conversation is in flight. Check and claim the session at the boundary (lock or idempotency marker) and return a typed busy error; do not silently interleave two generations into one conversation state.
- Persist partial state (partial transcript, token counts) on a timer during long streams, so that after a crash mid-stream you can resume, or at least account for the cost. The cadence is a product decision; the mechanism belongs here.
- Close stream readers deterministically on every exit path (client disconnect, deadline, terminal error) with async context managers or cancellation handlers. Otherwise provider connections leak until the pool is exhausted.
- Record token/cost usage after completion, or on terminal failure with the partial count, never only at request start. Tie the usage record to the same request/session id that the logs carry.
- Mark terminal vs recoverable stream states explicitly (completed / cancelled / provider-error / resumable); a consumer that cannot distinguish them retries unresumable streams.

## Do Not

- Encode prompt policy, retrieval strategy, evaluation rubric, or model routing here; route those decisions to `llm-inference-integration`.

## Service Registration Readiness and Inference-Host Boundaries

- For service registration, model serving, or worker bootstraps, verify readiness before registration, publish environment/version/routing metadata, and make shutdown/polling loops bounded and testable.
- For Python-hosted inference or long-running service hosts, separate HTTP ingress, request routing, handler/model execution, SDK registration, and generated deployment config. Treat generated serving configs, model packages, debug downloads, and runtime outputs as artifacts, not source templates.
