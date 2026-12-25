# Agent turn lifecycle & task supervision

Reusable mechanics for the layer **above** a single model call and **below** durable session storage: how an agent runtime supervises one in-flight unit of work (a "turn"/"task"), drives the sample→act→sample loop until the model stops asking for tools, and handles interruption, mid-flight steering, error taxonomy, and ordered finalization.

Use this when building or reviewing an agent runtime's turn driver. It is orthogonal to:
- `agent-session-persistence.md` — owns the append-only event log (the *what was recorded*); this file owns the *turn/task lifecycle* (the *how a turn runs and ends*).
- `agent-command-sandbox.md` — owns approval→sandbox→escalation for one tool execution; this file treats a tool call as an opaque step in the loop.
- `agent-tool-dispatch.md` — owns the tool registry/router/parallel execution; this file owns when the loop dispatches and how it consumes results.
- `agent-lifecycle-hooks.md` — owns the hook event surface; this file owns where in the lifecycle each hook is consulted.

## The turn/task model

Model the active unit of work as a supervised async task with a small, explicit contract:

- **identify** — a task kind for telemetry/UI (regular turn, review, compaction, user-shell, etc.).
- **run** — drives the turn to completion or cancellation; streams protocol events; returns the optional final assistant message.
- **abort** — cleanup hook invoked after cancellation (default no-op).

Keep the contract this small. Variant behaviors (review mode, plan mode, compaction-as-a-task) are different task *implementations*, not branches inside one mega-function.

### Single active turn invariant

Enforce at most one active turn per session. **Preempt-vs-queue is a policy choice**: a new turn can either cancel the in-flight one (a "replaced" preemption) or be serialized behind it. Whichever you choose, the invariant is that only one turn mutates history at a time; never let two race over shared history. Codex-style preemption (cancel-then-start with a distinct "replaced" reason) makes "user sends a new message while the agent is working" deterministic; a queue makes it lossless-but-delayed. Pick one deliberately.

- Hold the active-turn slot behind a lock; install a new task only via an atomic compare-and-set on that slot (check-then-act across two separate reads can double-start a turn under concurrent submitters / mailbox writers).
- Track per-turn state (token usage at turn start, tool-call count, citation flags) separately from the task handle so finalization can compute per-turn deltas.

### Cancellation as a token tree

Use a hierarchical cancellation primitive: session token → child per task → child per sampling request. Cancelling the parent cancels everything below; cancelling one sampling request leaves the task able to continue. Every long await inside the loop must be cancellation-aware (race the work against the token) so an interrupt takes effect within milliseconds, not at the next natural boundary.

## The sample→act loop

The core driver is a loop around a single model sampling request. Per iteration:

1. **Drain pending input** into history before building the next request. The turn's *originating* input must already be recorded in history before the first sample; that is the supervisor's job at turn start, not the drain's. This per-iteration drain is only for input that queued *during* the turn (mid-turn steering). *Defer* the drain in two cases, so that it doesn't fire when there's nothing new or when it would split a sequence:
   - (a) the first iteration, since the originating input is already in history and no mid-turn steering can exist yet;
   - (b) immediately after a mid-turn compaction, so the model/tool continuation resumes before new steering is injected.

   Get this ordering wrong and you either re-inject the first message at the wrong point or interleave steering into a half-finished tool sequence.
2. **Build the request** from current history projected for the model's input modalities.
3. **Run one sampling request** (its own retry sub-loop, see below).
4. On success, decide **follow-up**: `needs_follow_up = model_requested_tools_or_continuation OR there_is_pending_substantive_input`. Pending input matters — user steering that arrived mid-turn forces another sampling pass even if the model thought it was done. Exclude pure *control* inputs (cancel/stop/interrupt) from this condition: a queued stop must end the turn, not trigger a fresh model call.
5. If a context-token limit is reached *and* follow-up is needed, run **mid-turn compaction** before continuing. Do so only at a protocol-safe boundary, never across an open tool-call transaction (a model message that requested tool calls whose results are not yet all recorded). Compacting mid-transaction can drop or reorder the tool-call/tool-result pairing and corrupt the next request. Termination relies on compaction dropping well below the limit; enforce it, don't assert it. Cap compaction retries within a turn. If a single irreducible message (one user/tool item larger than the floor) still exceeds the limit after the cap, fail the turn with a typed context-overflow error rather than looping. See `agent-session-persistence.md` compaction rules.
6. If no follow-up: run **stop hooks**. A stop hook may *block* completion (inject a continuation prompt and loop again — guard against a block with no prompt) or *allow* it. Then run any legacy after-turn hook, then break.
7. Otherwise `continue` to the next sampling request.

**Bound the outer loop.** A stop hook that always blocks, or a source that continuously re-queues pending input, can spin the loop forever. Cap total turn iterations and, separately, consecutive stop-hook continuations. When a cap is reached, break with a typed "max iterations" outcome. Compaction making real headroom is necessary for termination but not sufficient — the iteration cap is the backstop.

Return the last assistant message to the supervisor for uniform finalization.

### Sampling-request retry sub-loop

The inner request is itself a bounded retry loop (a runtime-configured max-retry count by error class — providers rarely advertise a runtime retry budget) over the streaming response. Classify stream errors before retrying: a cancelled token is a clean abort, a stream that closed before the terminal "completed" event is retryable, a malformed request is terminal. A turn-scoped client session may be reused across retries to preserve sticky routing / connection state. But **rebuild it when the failure implicates the pinned route or connection itself** (connection-level errors, a route returning persistent failures). Otherwise retries re-pin a poisoned upstream and burn the whole retry budget on a dead path. See `llm-client-gateway.md` for the full failure-classification taxonomy this defers to.

**Do not commit or act on partial stream output before retrying.** A stream may close mid-response after it has already emitted assistant text or, worse, tool calls. A naive retry then re-runs the request and can double-dispatch those tool calls (duplicated side effects) or duplicate assistant text in history. Buffer streamed deltas as *uncommitted* until the terminal "completed" event; only then record assistant items and dispatch tool calls. On a retryable mid-stream failure, discard the uncommitted partial before retrying. If your runtime must dispatch tools from a stream that can still fail, dedupe dispatch by provider response id + tool-call id so a retry cannot execute the same call twice. This is the loop-level counterpart to the idempotency rule for external effects below.

## Error taxonomy at the loop level

Distinct outcomes need distinct handling — do not collapse them into one error path:

- **Aborted** → break silently; the abort is reported via its own lifecycle event, not as an error.
- **Poisoned input** (e.g. an invalid/oversized inline image the provider rejects) → sanitize the offending content *in history* (replace it with a placeholder) and retry under a small bounded attempt count. Only surface a user-facing error if sanitization can't recover. This keeps one bad attachment from wedging the turn permanently, and the bound prevents a sanitize-retry loop if the provider keeps rejecting.
- **Usage/quota limit** → emit the error lifecycle event *and* propagate a typed "limit reached" signal to any higher-level goal/budget runtime; do not silently swallow.
- **Other errors** → emit the error event but leave the session resumable (let the user continue the conversation); do not tear down the session.

## Interruption & ordered finalization

There are two distinct terminations; keep their paths separate. **Cancellation** (user interrupt, or a "replaced" preemption) tears the task down mid-flight and is reported via the abort lifecycle event. **Terminal error** (the error arms above) ends the turn but leaves the session resumable and is reported via the error event. They share the flush-before-finality rule but differ in cleanup: only cancellation hard-aborts an in-flight task and records an interrupted-turn marker; a terminal error lets the current step finish unwinding normally. Do not route an error through the cancellation hard-abort path (you'd kill a task that was already returning) or a cancellation through the error path (you'd emit an error event for a deliberate stop).

The cancellation path:

1. Cancel the task's token.
2. Wait a **bounded grace window** for the task to observe cancellation and unwind cleanly, *then* hard-abort the handle if it hasn't. The grace step exists so an in-flight approval/tool wait doesn't surface as a spurious model-visible rejection after the abort. Tune the window per runtime (a small fixed value on the order of ~100 ms is typical); it is a tradeoff between interrupt latency and clean unwind, not a universal constant.
3. **Make the hard-abort safe against mid-write data loss.** A hard abort can land while a tool is in the middle of a write to durable history or of an external side effect, leaving a half-written record with no terminator. Do not rely on the timer alone. Make history writes transactional/atomic (a torn write is discarded or completes, never persists partial), or only hard-abort at cancel-safe checkpoints. And snapshot/flush any pending in-flight history items the aborted task owned *before* the hard-abort; otherwise step 4's marker flushes after those items were already lost.
4. Run the task's `abort` cleanup. Keep this cleanup **bounded and cancellation-independent**: it must not await a lock the hard-aborted task may still hold, nor block on the killed task/tool, or the supervisor deadlocks and the turn never finalizes. Give cleanup its own timeout.

   Note that grace-then-hard-abort only protects *durable history* writes. Non-transactional **external** side-effects (a network POST, a remote mutation) can be left half-applied or double-applied across abort/retry. Make such effects carry idempotency keys (at-least-once safe) so an interrupt or retry can't double-apply them. The turn loop cannot make a non-idempotent external call safe.
5. For a cancellation, record an **interrupted-turn marker** in history that carries the *reason* (user-interrupt vs replaced/superseded) *before* emitting the abort event, so the next turn's model — and a forked/branched continuation — sees that the previous turn was cut off and why.
6. **Commit all terminal-relevant records in one ordered durable flush before emitting finality.** This includes the final assistant message, the interrupted/error marker, and any last history items — not just the completion event. Some clients re-read the log synchronously on receipt of the finality event; if the event is flushed but a preceding record was only buffered, the client sees a terminal event with a truncated transcript. Order: durably commit the record set, confirm the flush landed, *then* emit finality. Non-negotiable for any terminator (complete, abort, error).

### Finalization on success

Finalize uniformly from the supervisor (the spawn site), not scattered across task implementations, so every task kind shares one lifecycle. **Process queued input and decide the idle-wake under the same session lock that clears the active-turn slot.** Do not clear the slot, release the lock, then process leftover input. If you release the lock in between, an idle-wake (or a concurrent submission) can claim the freed slot and start a new turn *before* the prior turn's queued input is appended. That input then lands in the wrong turn or races history. Steps, all within the finalization critical section:

- Detach/clear the active-turn slot via compare-and-set on the stored turn-state identity (a stale finalizer must not clear a newer turn).
- Process any input that queued during the turn (re-run input hooks on it) before the slot becomes claimable.
- Compute **per-turn token usage** as `total_at_end − total_at_start`, clamped non-negative per field for display; emit it to telemetry and analytics keyed by turn id + thread id. Per-turn deltas (not cumulative totals) are what make cost/latency dashboards answer "which turn was expensive". The single-active-turn invariant is what makes the snapshot-difference correct. If your runtime ever allows concurrent turns or background usage on the same counter, accumulate usage from each response stream instead, since a shared global would mis-attribute concurrent consumption. Clamp only the displayed value. When `end < start` (a provider counter reset or lost accounting), also emit an anomaly signal rather than silently recording zero, or accounting bugs hide forever.
- Emit the terminal completion event with completed-at, duration, and time-to-first-token.
- If the session is now idle, run idle-lifecycle hooks and consider waking for queued background work.

### Idle wake / mailbox

Let an idle session start a fresh turn when background work is queued (a mailbox item marked "trigger a turn"). Gate it: only when the session is genuinely idle and only when a trigger item exists. Make the idle-check-and-claim a single atomic compare-and-set on the active-turn slot, not two separate reads; a check-then-act here double-starts turns when several mailbox writes or wake signals arrive concurrently. **Atomically claim (lease or state-transition) the trigger item before starting the turn**, so the item is consumed exactly once. Otherwise a started turn that produces no new trigger leaves the same item visible, and the session wakes itself again in a tight empty-turn loop. This is how an agent resumes autonomously after an interrupt drained pending work, without spinning when there's nothing to do.

## Anti-patterns

- Driving multiple concurrent turns over one shared history (interleaved writes, nondeterministic order). Enforce the single-active-turn invariant.
- Emitting the completion/abort event before the durable flush completes (lost-transcript race).
- Treating "model returned no tool calls" as turn-complete while pending user input exists (drops mid-turn steering).
- One catch-all error arm (abort, quota-limit, poisoned-input, and transient stream errors need different handling and different user-visible outcomes).
- A mid-turn compaction floor that doesn't actually reduce tokens (hot loop). Termination depends on compaction making real headroom.
- Per-task-implementation finalization (drift in what events/metrics each task emits). Finalize once at the supervisor.
- Non-cancellation-aware awaits inside the loop (interrupts that only take effect at the next natural boundary, so "stop" feels broken).
- Recording the interrupted-turn marker *after* the abort event, or not at all (next turn's model has no signal the prior turn was cut off).
- Hard-aborting on the grace timer while a history/side-effect write is in flight, with non-atomic writes (half-written record, no terminator). Make writes transactional or abort only at safe checkpoints.
- No outer-loop iteration cap (an always-blocking stop hook or a steering source that re-queues forever spins indefinitely).
- Check-then-act on the active-turn slot for either preemption or idle-wake (double-started turns under concurrent submitters). Use compare-and-set.
- Committing/dispatching partial stream output before the terminal completion event (a retry double-executes tool calls or duplicates history). Buffer uncommitted, or dedupe dispatch by response + tool-call id.
- Compacting across an open tool-call transaction (drops/reorders tool-call↔result pairing). Compact only at protocol-safe boundaries.
- Clearing the active-turn slot, releasing the lock, then processing queued input or deciding idle-wake (a new turn claims the slot first). Keep finalization's slot-clear + queued-input + idle-wake in one critical section.
- `abort` cleanup that awaits a lock the hard-aborted task holds, or blocks on the killed task (supervisor deadlock). Keep cleanup bounded and cancellation-independent.
- Routing a terminal error through the cancellation hard-abort path or vice versa (wrong event, killed-but-returning task).

## Per-turn model loop finality

Treat each per-turn model loop as a finality state machine, not just as a streaming request.

**Binding.** Bind every loop attempt to the session and incarnation, message snapshot, prompt/context generation, model and tool-schema generation, permission mode and policy generation, queued input or notification snapshot, abort signal and reason, transcript-write generation, usage ledger, and max-turn or task-budget state.

**Persist first.** Persist accepted user inputs, queued inputs, streamed assistant blocks, tool results, progress/control attachments, and compact or recovery boundaries before depending on resume or terminal-result delivery. When the host may terminate immediately, flush buffered writes before reporting a final result.

**Streaming fallback, retry, or abort** must preserve assistant-message and tool-use identity. Discard or tombstone orphan partial messages, and pair every emitted tool call with exactly one terminal tool result. Synthesize bounded error results for queued or in-progress tools when needed. Never leave an orphan tool call in transcript, cache, or protocol output.

**Queue and notification drains** need a stable snapshot, target agent/session scope, consume-once removal only after attachment or delivery, stale/undeliverable recovery as visible uncertainty, and no cross-agent prompt leakage.

**Changed tools or permissions.** If tool execution returns updated context, permissions, or tool lists, refresh the schemas and re-authorize before the next model call.

**Terminal and continuation reasons.** Distinguish user interrupt, submit interrupt, streaming abort, tool abort, hook-stopped continuation, max-turn, budget exhaustion, malformed runtime state, and model/provider error as different terminal or continuation reasons. Record usage and terminal events exactly once.

**Diagnostics** may expose bounded reason categories and counts, but not raw prompts, queued bodies, tool inputs or outputs, local paths, credentials, provider payloads, or free-form runtime errors.

## Foreground-query to background-session handoff

Treat the handoff of a foreground query to a background session as a session and query incarnation transition, not as a UI minimize.

**Handing over.** The foreground loop must stop with a typed handoff reason that is distinct from user cancel or failure. It must then transfer ownership to the background owner with a fresh or explicitly rebound session and query generation, message snapshot, prompt/context generation, permission/policy/tool-schema generation, source-scope labels, and privacy state.

**Queued notifications.** Drain queued task notifications under a stable snapshot before any queue processor can start a replacement foreground turn. Forward them to the background owner exactly once, and consume/remove them only after attachment, delivery, or typed degraded evidence. Deduplicate notifications already emitted into the foreground transcript or message list, without using raw prompt bodies as durable identifiers unless the body is locally scoped, redacted, and never logged. Failed attachment construction, stale queue snapshots, session drift, or owner drift must leave visible uncertainty rather than silently dropping or replaying notifications.

**Coming back.** Foregrounding or resuming a backgrounded query must revalidate the session incarnation, root or workspace, privacy and data residency, policy, permission mode, tool/capability generation, prompt generation, transcript high-watermark, and queued-notification generation before accepting input or inheriting approvals. Stale queued input, task notifications, live credentials, or cached permissions must be rejected or rebound.

A transferred notification must not by itself start a new foreground query, complete a task, or authorize a tool.

Diagnostics may expose bounded handoff reasons, transfer counts, duplicate/drop categories, and stale-reject categories, but not notification bodies, prompt text, queued content, local paths, task or session identifiers, credentials, or free-form runtime errors.

## Progress attachments

Treat progress attachments as model-visible status records with explicit retention semantics.

- **Status ticks.** High-frequency ephemeral status ticks for the same parent operation may replace the prior tick instead of appending when they carry only the current display state. Replacement must be stable across replay and must not create false absence, completion, or work-history claims.
- **Progress trails.** Stateful progress trails that carry nested messages, hook/task history, tool history, or user-relevant milestones must append or merge by a typed state machine, so that UI recovery, transcript replay, and resume do not lose evidence. Preserved stateful progress must stay bounded by retention, compaction, and redaction policy rather than become unbounded logs.

Classify each progress type before persistence. Bind it to the parent operation id, session/incarnation, tool or task identity, transcript-write generation, terminal-result generation, abort signal, and privacy/source-scope labels. Reject late progress after completion, cancellation, a compaction boundary, session/workspace/root/privacy/policy drift, or a parent-operation mismatch.

Terminal progress indicators and OS-level notifications are display side channels owned by `terminal-cli-dev`. They must not be treated as transcript evidence or completion proof.

Diagnostics may expose bounded progress categories, counts, replacement decisions, and stale-drop reasons, but not raw progress bodies, nested message content, tool arguments, local paths, credentials, terminal control bytes, or free-form errors.

## Plan-to-execute handoff

Treat plan-to-execute handoff as a runtime state transition, not as a UI preference.

**Entering planning** must suppress write-capable execution except for explicitly scoped plan artifacts.

**Exiting planning** needs:

- explicit approval provenance, approval request id, and approver/source identity;
- the approved plan content, contained plan artifact identity, immutable plan digest or snapshot generation, and whether the user edited the plan;
- principal/account/tenant/organization scope with explicit none markers when a scope is absent, session/incarnation, workspace, and privacy/data-residency/source-scope authorization;
- permission mode and effective permission state before planning, target execution mode, and policy/capability generation.

**Edits.** If the approved plan is edited in an external surface, write it back, re-snapshot it, and make the implementation use the edited version only. Execution must start from the approved digest or immutable snapshot. Any post-approval content, path, containment, privacy/source scope, or snapshot drift requires re-approval.

**Restoring permissions.** Restore the prior effective permission state only when both of these hold:

- the current gate still permits every mode and rule;
- each cached or persisted approval still matches its original principal/account/tenant/organization/workspace/session/incarnation, working directory, tool source/schema/capability generation, resource scope, revocation floor, and policy generation tuple.

Deny/revocation precedence remains authoritative. Stale, broad, stripped, or dangerous approvals stay stripped unless both the target mode and current policy explicitly permit them. If an automatic or bypass-like mode is disabled, circuit-broken, revoked, or policy-drifted during planning, fall back to the safe default and notify the user.

**Compaction, resume, and forks.** Planning state and plan artifacts must survive compaction, resume, and remote/local handoff only with authorized privacy/data-residency/source-scope labels, minimized or redacted diagnostics, and size bounds. Forked sessions must copy or re-snapshot the plan under the child session identity, and require re-approval unless the approval explicitly covers the child tuple. Stale, missing, or unauthorized plan artifacts require recovery from an authorized snapshot or message history, not silent implementation.

**Teammate or remote approval channels** must accept replies only from the owning approver or control channel. They must bind each reply to the pending approval request, full principal/account/tenant/organization scope with explicit none markers, plan artifact identity, plan digest or snapshot generation, session/incarnation, workspace, target mode, policy/capability generation, and privacy/source-scope authorization. They must reject forged/late/duplicate/stale replies after any tuple drift, preserve rejection counts, and treat ambiguous event-stream finality as pending or failed closed rather than approved.

## Progress reporting as a runtime contract

Progress reporting is part of the runtime contract. Track counters and recent activity from durable events, not from UI text, and classify progress snapshots as summary-only unless they are backed by durable output. Detect stalled interactive/background work separately from slow work, surface a sanitized actionable prompt, and avoid treating a progress ping as completion.

Task summaries, usage, todo state, task-list storage metadata, and worktree/session metadata must be sanitized, bounded, and correlated to the exact task. Do not leak raw prompts, credentials, sensitive paths, task ids beyond the intended audience, teammate or team names, task-list storage keys or paths, assignment payloads, prompt-submit bodies, raw diagnostic strings, raw tool arguments/results/bodies, or unrelated worker output.

Sidecar inference that generates task progress labels or completed-tool labels is a read-only auxiliary path:

- Deny tools and side effects even when preserving cache-key compatibility. Skip or isolate transcript writes.
- Partition or validate cache use by sidecar purpose, effective tool policy, source snapshot digest or generation, and prompt/model version.
- Read a fresh, bounded task/tool snapshot for each run, and filter out incomplete action/result pairs. Treat the snapshot as untrusted prompt data with injection-resistant wrapping, escaping, and size caps.
- Bind the label to the source snapshot and the task or tool-batch identity. Discard late labels unless the current task/tool-batch identity and source snapshot digest or generation still match at apply time.
- Prevent overlapping runs with timer or singleflight cleanup, and abort on stop.
- Treat API errors or empty labels as absent/degraded progress rather than completion. Never let the label replace durable task, tool, permission, or side-effect finality.

## User-away or idle-return recap generation

Treat user-away or idle-return recap generation as a model-visible meta-message boundary, not as a cosmetic notification or conversation compaction.

**When to generate it.** Trigger only from explicit local activity, focus, or idle signals under current product, setting, policy, privacy, and supported-mode eligibility. A timer that fires during an active turn may record pending intent only until a safe turn boundary. Focus return, new user input, session/workspace/root switch, settings or policy drift, privacy change, or abort must cancel or discard stale work.

**What it may use.** The recap source set must be bounded to recent session context and authorized session memory, labeled as a recap of prior context rather than fresh evidence, and wrapped as lower-precedence untrusted data. Generate the recap through a read-only path with no tools, agents, connectors, external side effects, task completion, permission approval, or authority changes.

**When to insert it.** Bind every generated recap to the session id and incarnation, principal/workspace/privacy tuple, last real user-turn identity, message snapshot or digest, input generation, loading or turn-status generation, focus or idle-state generation, feature/settings/policy generation, memory snapshot generation, model/prompt generation, and abort signal. Insert the typed meta/session message only if the same tuple still matches at apply time. Suppress duplicates at least until a new real user turn occurs. Reject empty or failed recaps without transcript pollution, and make any visible degraded state unobtrusive and non-authoritative.

**Diagnostics** may expose bounded categories, counts, and degraded-state reason codes, but not raw prompts, transcript snippets, recap bodies, memory bodies, local paths, session identifiers, exact private-activity timings, credentials, or free-form model/runtime errors.

**Other owners.** Route acceptance of the visible return context to `product-rd-workflow`, dialog or visual hierarchy to `product-ui-ux-design`, terminal focus mechanics to `terminal-cli-dev`, default or remote-eligibility rollout to `platform-release-engineering`, signal schema to `platform-observability`, and stale/noisy/misleading recap incidents to `defect-diagnosis`. Route to security/adversarial review when recap input can carry private transcript, memory, or workspace context.
