# Agent Task Orchestration

## Product/runtime agent tasks as a control plane

Treat product/runtime agent tasks as a control plane, not as ad hoc promises or UI-only state. Every foreground, background, worker, remote, or in-process task needs:

- a stable task id, task type, parent/session identity, user intent summary, capability/permission scope, and tool-use or request correlation id where applicable;
- start/end timestamps, terminal status, output location and read offset, notification state, cleanup owner, and resumability policy.

A durable task list or checklist is part of the same model-visible state:

- Bind its storage namespace to principal/session/team/workspace scope, and sanitize storage keys.
- Preserve monotonic task identity across deletion or reset.
- Serialize create/update/delete/claim operations with list-level or task-level locks as appropriate.
- Validate the task schema before use.
- Distinguish missing, malformed, blocked, already-owned, already-completed, busy-owner, and deleted tasks instead of treating them as empty success.

Output for backgrounded work must be isolated from the foreground transcript unless explicitly merged. Task result insertion must preserve ordering, provenance, and finality.

Bind every model-visible task summary, suggestion, queued attachment, and speculative response to the task id, output generation or digest, read cursor, progress/event id, notification generation, retention generation, session incarnation, and privacy/source-scope labels. Invalidate or revalidate it after:

- any output append, truncation, or eviction, progress movement, or read-offset change;
- a background state change, completion notification, stalled-prompt notification, or stop/kill event;
- a checklist create/update/claim/delete, dependency change, owner change, or watcher refresh;
- any tuple drift.

## Task state transition safety

Task state transitions must be monotonic and race-safe. Only running or pending tasks may accept progress, injected messages, or shutdown requests. Terminal tasks must reject late output, late approvals, late user messages, duplicate completion, duplicate notification, and stale poll results.

Checklist/task-list transitions need the same finality:

- A task may be claimed only after unresolved blockers and existing owners are checked under the current list generation.
- Dependency updates must reject cycles, dangling or deleted-task edges, cross-list or cross-namespace edges, and stale blocker snapshots before claim or completion.
- Ownership assignment, dependency edges, creation hooks, and completion hooks must either commit atomically or surface a non-completion result. They must not leave half-created, falsely completed, wrongly assigned, or partially notified tasks.

Watchers and polling loops must debounce file or storage events, avoid per-turn watch churn, and fence hide/reset timers by the task-list generation they were scheduled for. They must release claims when prompt submission fails, and fall back to polling or an explicit refresh when storage notifications are missed.

A multi-step checklist that closes without any verification item should surface a bounded verification nudge rather than letting the final response become the only evidence of completion.

Cancellation needs a typed result that distinguishes user stop, parent abort, dependency failure, timeout, and unsupported task type. Parent task cancellation must abort child workers and clean up their owned background processes, queued notifications, credentials, and output handles without killing unrelated tasks.

## Background and remote task recovery

Background and remote task recovery must fetch fresh authority before resurrection. Persist only the metadata needed to reconnect. On resume, re-check the live status, session generation/incarnation, principal/workspace scope, command/request intent, and authorization policy before re-registering a task. Archived, missing, unauthorized, or terminal remote work must not be resurrected.

Pollers must use cursors or event ids, delta append, stable-idle or heartbeat debouncing, a bounded timeout, and fencing against in-flight stop/kill races, so that a stale poll cannot overwrite a terminal state or emit a second completion.

Before a resumed, retried, or replacement worker performs any write, tool action, remote call, or other external side effect, bind it to a task id, execution-attempt id, effect id or idempotency key, and authorization tuple. Record durable prepared/committed/failed/unknown finality. Resume must reconnect or reconcile committed and unknown effects, not re-execute them, unless there is durable proof that no side effect committed.
