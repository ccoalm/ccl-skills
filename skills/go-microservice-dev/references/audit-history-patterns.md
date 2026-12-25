# Audit And History Patterns

Use this when implementing audit logs, operation records, resource history, or change tracking.

## Audit Record Shape

- Capture actor, service identity, resource scope, resource id, operation name, operation type, request id, trace or log id, timestamp, result, and canonical error code.
- Store safe before/after summaries or field-level diffs when needed.
- Never store raw secrets, tokens, passwords, signatures, or credentials.
- Serialize params and data through redaction helpers; avoid dumping whole request or response objects.
- Use stable operation names rather than function names that change during refactors.

## Write Path

- Audit writes for critical operations should be in the same transaction or outbox as the state change when correctness depends on them.
- Best-effort audit is acceptable only when explicitly non-critical. Recover from panics and emit failure metrics or logs.
- Async audit writers need a bounded queue, retries, a backpressure or drop policy, and a flush on shutdown. For any async side-path (audit, ledger, usage reporting), the design that works has four parts that belong together:
  1. **A detached context** that carries only whitelisted correlation fields and the durable work-item identity. Never make a wholesale `context.WithoutCancel` copy: it carries request auth/session/secret values into work that outlives the request. The worker runs under the service identity. Derive the context only at the accept boundary, for an already-accepted work item, and give it its own bounded deadline.
     - For records of the service's own mutations that can be rolled back, the accept boundary is a successful durable commit, or a same-transaction/outbox row that commits and rolls back atomically with the mutation.
     - Before that boundary, caller cancellation suppresses side-path work, and no detached work may be enqueued for a commit that is still in flight: a `Commit()` that fails, rolls back, or has an unknown outcome after connection loss must never leave behind a detached record that was already fired off.
     - Idempotent reconciliation of an unknown outcome is possible only if a durable intent/reconciliation key was written with or before the mutation; the outbox row is exactly that key. For audit/billing-relevant records, post-commit async capture without such a durable key is not allowed, unless unknown commit outcomes are impossible or reconciliation is provable from durable authoritative state.
     - After that boundary, capture is mandatory and does not depend on the caller still being connected.
     - Records of external side effects that can NOT be rolled back (a provider call that already consumed quota/tokens) invert the order: write a reservation/outbox row for each attempt, before or independently of the local outcome, with idempotent reconciliation. Gating them on the local commit drops charges that already happened.
  2. **A bounded semaphore/queue.**
  3. **Shutdown ordering.** Check the `closed` flag and call `wg.Add` under one lock, and have `Close` set the flag under the same lock. `Close` must release the lock before it calls `wg.Wait`, and worker `Done`/flush paths must not need that lock, or shutdown deadlocks.
  4. **A loss policy matched to the data class.** An explicitly accepted bounded-loss policy, paired with a reconciliation/repair job, is valid only when there is a tested source from which lost records can be rebuilt idempotently. For billing/ledger/usage data with no such source, use a same-transaction outbox or backpressure instead of dropping records.
- Audit write errors should be observable even when they do not fail the main request.

## Query Path

- Audit query APIs need resource-scope authorization, pagination, time range filters, and redaction on read.
- Default ordering should be deterministic, usually newest first with a stable tie-breaker.
- Large audit tables need a partitioning, retention, or archive strategy before a high-volume launch.

## Tests

- Test redaction, critical write rollback behavior, best-effort write failure, panic recovery, pagination, scope filtering, and time range boundaries.
