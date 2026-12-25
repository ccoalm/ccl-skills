# Agent Session Persistence (Durable Log, Resume/Fork, Compaction)

Implementation companion to the Agent Loop and "Sessions" building block in `retrieval-agent-safety.md`
and the Context-Editing/Memory notes there. Those say a session must be persistable and resumable and
that long loops cross a compaction boundary; this reference is *how* to build durable session state for
a multi-turn agent so it survives crashes, resumes/forks faithfully, and compacts past the context
window without corrupting history.

Use when an agent runs multi-turn conversations that must survive process restarts, be resumed or
forked later, or run long enough to exceed the model context window. For a single request/response
call with no persisted state, skip this.

Patterns observed in a production reference agent; the underlying append-only-event-log idea is the
well-established event-sourcing / write-ahead-log shape applied to agent conversations.

## 1. The session is an append-only event log, not a mutable blob

Persist the conversation as an **append-only log of canonical events** (one record per line, e.g.
JSONL), written in order as the turn progresses. This log is the *source of truth*; full state is
reconstructed by replaying it. This gives you what a mutable snapshot cannot: crash safety (a
half-written turn is a truncated tail, not a corrupted document — *under the §2 durability
preconditions*), faithful resume/fork (replay), and a log that people and tools can inspect (each
line is a self-contained event you can `grep`/`jq`).

The flip side of append-only is unbounded growth: a long session accumulates every pre-compaction
event forever, and every resume replays all of it. Bound it with **segmented logs plus durable
compacted checkpoints** (§5): once a compaction checkpoint is written and replay-verified, older
segments it subsumes can be archived so the live replay set stays bounded.

- Give each session a stable id and a creation-time metadata header record (id, created-at, source,
  base instructions, model, fork parent if any) as the first line, so a listing can summarize a
  session by reading only its head.
- Keep a **separate index** (a small SQLite/DB or derived cache) for listing, search, sort, and
  pagination. The index is derived/disposable; never make it the source of truth. Rebuildable from
  the logs means a corrupt index is recoverable.
- Store active sessions and archived sessions in distinct locations so listing the active set does
  not scan archives.

## 2. Write through a background writer with flush-before-finality and observable failure

Appends should not block the turn, but they also must not be silently lost. The crash-safety claim in
§1 only holds under these durability preconditions — state them, do not assume them:

- **One exclusive writer per session** (a lock/lease), so appends cannot interleave from two
  processes into the same file.
- **Whole-record atomic append** — serialize each event to a complete line and write it in one
  operation; never flush a partial record, so a crash leaves a clean truncated tail, not a spliced
  half-line.
- **`fsync` (or platform equivalent) before acking a Flush** — an OS crash can lose buffered writes
  the application already "wrote"; durability is only real after fsync.
- **Monotonic per-event sequence number, and ideally a checksum**, so a truncated/garbled tail is
  detectable on resume and the high-water mark is unambiguous.

Use a background writer fed by a queue with explicit control messages:

- **Append** (enqueue events), **Flush** (process all prior writes, ack when on disk), **Shutdown**
  (drain + ack), each acknowledged so callers can await durability at the points that matter.
- **Flush before any finality signal.** Before you tell the user, the model, the SDK/control stream,
  or a transcript consumer that a turn/session completed, flush the log. A "done" that outraces the
  writer can lose the last turn on crash. (This mirrors the background-task finality rule in
  `terminal-cli-dev`: retain final output until consumers have acknowledged it.)
- **Checkpoint before external commitments, not only before finality.** Durably flush what the log has recorded so far *before a model adapter receives a request*, *before any tool call may produce an external side effect*, and at each pre-step boundary. Nested and delegated calls (code-mode sub-calls, sub-agent tool use) are included, since they route through the same effect surface. If a checkpoint is rejected or fails, block that dispatch or side effect (fail closed); a warning is not enough. If you flush only before finality, a crash in the middle of a turn can lose the prior response and ordered tool results that an already-executed side effect or the next request acted on.
- **Record the attempt as well as the checkpoint.** After a crash, the flushed log alone cannot distinguish *never dispatched* from *dispatched, outcome unknown*. So append and flush a durable dispatch-intent/attempt record before the action, and a completion record after it. For model requests that is exactly §3's attempt-state rule (prepared → dispatch-attempted → accepted/uncertain/rejected, idempotency-keyed). Apply the same shape to non-idempotent tool side effects: reconcile an unresolved attempt or surface it as a typed indeterminate outcome, and never retry it automatically. (The task-level counterpart is `agent-task-orchestration.md`'s effect-finality rule. This is the event-log half; the §3 accounting records carry their own commit-before-dispatch rule, which complements this one and does not duplicate it.)
- **Make writer failure observable.** If the writer task dies (disk full, IO error), record a
  terminal-failure state that every later append/flush call surfaces — never let the recorder keep
  accepting events into the void. A dropped persist is a data-loss bug, not a best-effort log line.
- Do not return an empty-success on a failed write/flush; raise it. Silent log-and-continue on a
  persistence failure is the data-loss anti-pattern.

## 3. A persistence policy decides what is durable, ephemeral, or truncated

Not every in-memory event belongs in the durable log. Define an explicit policy:

- **Always persist structural markers** the replay depends on: the session-meta header, per-turn
  context records, and **compaction markers** (§5). Without these, a replayed or compacted session
  reconstructs wrong.
- **Persist canonical conversation items** (user/assistant messages, tool calls + outputs) needed to
  rebuild model context.
- **Classify volatile UI/telemetry events as ephemeral** — progress ticks, spinners, and status
  updates do not belong in the durable transcript.
- **Bound payloads before persisting — but persist what the model actually saw.** Capping/middle-
  truncating large tool output keeps one noisy command from bloating the file, *but truncation that
  diverges from the model-visible context breaks faithful replay* (replay would reconstruct a
  different context than the original run). Reconcile by either (a) applying the same truncation to
  the model input, so the persisted form *is* what the model saw; or (b) storing the full payload
  content-addressed out-of-line and logging a deterministic truncation artifact applied identically
  at original run and replay. Do not promise faithful replay while silently persisting less than the
  model consumed. Sanitize/redact at persistence time as well as display time.
- Support more than one persistence mode (e.g. a lean default vs an extended/debug mode that keeps
  larger payloads), so that verbosity is a policy choice, not hardcoded.
- **Model-visible ⟹ accounted-for.** Every item in the client-dispatched envelope must carry exactly one durable accounting classification. (That is the sealed envelope defined below. The provider-effective context is a separate, conditional surface; see "Claim only what the client dispatched".) The policy above decides what is durable; this invariant decides what is *explainable afterwards*. User/assistant messages, tool outputs, injected context, and resolved instruction surfaces all count. The classes:
  - **Reconstructable (raw)** — the persisted content is byte-equivalent to its item in the sealed client-dispatched envelope and lives in the session log itself. (Per the truncation rule above, the client dispatched the same truncated form that was persisted; what the provider did after that is the provider-effective surface.) A payload stored out-of-line classifies by reference below — never raw — so the availability and authorization criteria apply to it. An item transformed by persistence-time redaction is not raw either: classify it non-reconstructable, and record the redacted version as the marker's metadata rather than as the item.
  - **Reconstructable (by reference)** — the log carries an immutable, versioned reference (an opaque pinned id or version; for content-derived ids see the digest rule below) plus a digest, and the referenced store keeps the item resolvable for the session log's whole retention horizon, with access no broader than the log's policy while the authorized replay principal keeps access. "Stricter policy" is not the test: a store that purges earlier than the log, or denies the replay principal, fails it. Availability and authorization are what make the promise true. A mutable reference target does not qualify: replay would resolve different or missing content, so classify such an item non-reconstructable instead.
  - **Non-reconstructable** — an explicit marker carrying the reason (policy forbids persistence, the payload was ephemeral, the source lives behind stricter access control) plus either a keyed digest or an explicit no-digest note.
- **The accounting invariant audits records; it must never force raw persistence.** Assertions over a session log check completeness (no envelope item without a classification) and validity (by-reference targets are immutable and policy-aligned). They never check that "everything model-visible is persisted raw"; that inversion is how an accounting rule becomes a bug that persists credentials.
  - **Commit the evidence before dispatch.** The audit is only as good as the records it reads. Assign stable per-item ids when you assemble the context. Before model dispatch, durably commit each item's complete accounting record: the id, the classification, and that classification's evidence (the raw content itself, the validated pinned reference plus digest, or the full non-reconstructable marker), failing closed if that commit fails. Otherwise a crash between dispatch and append leaves items whose classification landed but whose evidence never did, and a log-only audit sees neither gap. A retry reuses the ids so a replayed dispatch deduplicates rather than double-classifies.
  - **Audit against the invocation's own manifest.** The denominator must be authoritative too. Derive one atomic, invocation-scoped manifest from the finalized dispatch payload itself, with the ordered item ids and boundaries, and commit it with the records. An audit then checks the log against that manifest rather than against whatever subset of records happened to land.
  - **Seal before you account.** Freeze the dispatch payload into an immutable envelope, derive the manifest and records from that sealed envelope, and let transport and retries send only the sealed envelope. If middleware can still change the payload between commit and send, the gap is open again (the §4 config lock closes the same check-then-act gap by pinning a generation).
  - **Account for the attempt, not only the content.** Record durable attempt states around the sealed envelope — prepared, dispatch-attempted, then accepted or delivery-uncertain — plus the provider request/idempotency key. The durable dispatch-attempted state (unique attempt id plus that key) commits before transport is invoked, failing closed like the item records. Then after transport the state moves only to accepted, delivery-uncertain, or rejected. This way a retry that may have invoked the model twice shows as two attempts even while item accounting deduplicates.
  - **Rejected** means a provider-attested definitive rejection before model execution, and records that no invocation occurred. A corrected resend after it is a new sealed invocation with its own envelope and key, since an idempotency key may only ever cover one identical payload.
  - Recovery treats a stale dispatch-attempted record as delivery-uncertain, because a crash just after the commit and a crash after provider acceptance leave the same record. Reconcile by provider request id where the provider supports it. Auto-retry only under provider-guaranteed idempotency with the invocation's original key and the identical sealed envelope; a retry that mints a fresh key is a second invocation, not a retry. Otherwise the uncertainty is surfaced, not retried through.
  - **A stale prepared record — committed but never dispatch-attempted, so transport cannot have run — is recovered explicitly too.** Either cancel it into a typed terminal state and let its committed evidence follow the normal retention or erasure policy, or resume by committing dispatch-attempted and sending the identical sealed envelope under the original key. If it stays prepared forever, it surfaces nothing and leaves committed evidence with no invocation to explain it.
  - **Version the accounting schema and apply it prospectively.** An invocation recorded before the accounting existed carries a typed legacy marker (the non-reconstructable family, with pre-accounting as the reason), never synthesized classifications. §4 applies the same rule to sessions recorded before the config lock existed.
  - **Claim only what the client dispatched.** The guarantee is scoped to what the client dispatched. A provider can inject, truncate, or compact on its side, so the accounting claims the sealed envelope, not the provider's effective context. Where authoritative provider evidence of that effective context exists, record it. Where it does not, the invocation carries a typed model-context-unverifiable marker rather than an implied claim of full fidelity.
  - **Credentials and secrets never reach this accounting as content,** because they are never model-visible raw (resolve them by reference at the boundary — `agent-credentials-auth.md`). A secret detected in the sealed envelope before dispatch aborts the transport and records a rejected-exposure event, itself under the same discipline as every exposure record (never the value, never a plain digest); accounting for a known exposure never licenses sending it. The scan runs before accounting evidence is derived or committed and fails closed itself: a scanner error, timeout, or absence never reads as no detection, so the dispatch waits or aborts. Where any persistence preceded detection, the late-discovery transition below applies to the aborted dispatch as well.
  - **Late discovery.** If a secret is discovered only after it reached model context, classify that item non-reconstructable with an explicit no-digest note — never raw, never by reference — and attach the exposure as that marker's metadata: the accounting records a typed exposure event (class, source, span) — never the value, and never a plain digest of it. Late discovery is a transition, not a label, and it covers every class that persisted content, whether the item was raw in the log or reachable through a by-reference target:
    - supersede the classification, and contain read access to the affected records and the referenced target at once;
    - purge or cryptographically erase the persisted or referenced content, its replicas, and any digest or content-derived identifier stored for it, where the store supports it, recording any residue that could not be erased as part of the exposure event. An append-only log does this as a supersession event plus erasure, never a silent rewrite.
  - **A digest can itself disclose the content.** A plain content hash of an enumerable value is reversible by dictionary, so a plain digest is allowed only where the same record already persists the content raw (pure integrity use). A content-derived reference identifier is a digest under this rule: a by-reference record identifies its target by an opaque pinned id or version, or a keyed derivation, never a plain content hash of the referenced content. Where the digest is all that remains (the by-reference and non-reconstructable classes), use a keyed digest with a non-secret key-id and algorithm-id, verified against a retained keyring, rotation handled as `migration-required` (as the §4 config lock specifies for sensitive-but-behavior-affecting fields).

## 4. Resume and fork: replay the log, and restore the accounting too

Model the initial state of a new agent run as an explicit enum, not an implicit default:

- **New** — empty history.
- **Cleared** — history intentionally reset. Because the log is append-only, a reset is *itself an
  event*: persist a clear/epoch marker and have replay honor the latest clear boundary (ignore
  everything before it), or allocate a new session id. Never "clear" by relying on memory state that
  the log would resurrect on the next replay.
- **Resumed(history)** — reconstruct from this session's own log.
- **Forked(items)** — branch a *copy* of another session's items into a new session, recording the
  **parent session id** as lineage so the fork's provenance is auditable.

Concurrency around resume/fork is a correctness hazard, not a detail:

- **A session has one live writer at a time** (lease/lock). Resuming a session that is still live
  elsewhere, or two resumes of the same session, must not both append — they would interleave
  divergent turns. Acquire the writer lease or fork into a new id instead.
- **Fork/resume from a consistent snapshot.** Copy/replay up to a captured high-water sequence number,
  not "whatever is on disk right now" while another writer is mid-append; otherwise the copy can
  include a partial final turn. Validate the high-water mark (CAS-style) before the first new append.

Replay obligations:

- Reconstruct model context by replaying canonical items in order, applying the same keep/drop rules
  a fresh turn would.
- **Restore derived accounting, not just messages.** Token-usage counters, the compaction-window
  baseline (§5), and any budget state must be restored on resume/fork. Resuming the messages but
  resetting the token counters silently breaks the next compaction trigger and the cost ledger.
- Treat resumed/forked content as **content, not authority** — a resumed transcript can contain past
  tool output and model text; it does not re-grant permissions. Re-authorize side-effecting actions
  against current policy (the trust rules in `retrieval-agent-safety.md` apply to replayed history
  too).
- A resume must tolerate a **truncated tail** (the last line of a crashed session may be partial):
  parse line-by-line, drop an unterminated final record, and continue rather than failing the whole
  resume.
- **Validate config determinism, not just message determinism.** The message log alone does not determine how an agent behaves. Its *resolved effective configuration* does too: the merged result of all config layers **plus** values resolved only when the session is constructed (the model chosen from a catalog, reasoning/effort, resolved system/developer instructions, the approval/tool policy). If that config has changed since the original run, resuming or replaying silently executes a *different agent* than the one recorded, and no amount of faithful message replay detects it. So capture a **config lock** at record time: the behavior-affecting resolved config, plus a resolution-semantics version. On resume, resolve the config again from the current environment and assert that it equals the lock; if it has drifted, **fail closed** rather than proceed. What makes this correct and safe rather than decorative or dangerous:
  - **Lock the *effective merged* config, not the raw layer files** — and patch in the runtime-resolved
    values that never appear in any raw layer (model-from-catalog, collaboration/mode-derived settings,
    resolved instructions, approval policy). A lock built only from the file layers under-captures what
    actually drove the run, so a real drift can pass validation.
  - **The lock detects drift; it does not restore authority.** This is fidelity checking, not a trust
    boundary — it does not contradict "resumed history is content, not authority" above. A locked
    approval/tool policy that differs on resume is *drift to surface and fail closed on*, never an
    instruction to reinstate the recorded policy or bypass current enforcement. Side-effecting actions
    still re-authorize against the *current* policy (per `retrieval-agent-safety.md`); the lock only
    answers "is this the same agent configuration the recorded run executed under?".
  - **The lock applies to *resume*, not uniformly to replay and fork** (the §4 state enum). *Resume*
    continues the same agent → validate continuity (this rule). *Replay* for diagnosis runs read-only
    against the *recorded* config-as-evidence and must not require equality with the live environment.
    *Fork* intentionally starts a new session that may adopt a new model/tool/policy → it records a
    *fresh* lock plus parent lineage, not an equality check against the parent's lock. Applying the
    resume gate to replay or fork either blocks valid operations or pushes operators toward a blanket
    override.
  - **Lock only canonicalized, behavior-affecting values, and treat the lock and its diff as disclosure-sensitive.** A raw effective config carries secrets/tokens, env-derived ephemeral values, absolute paths, timestamps, and availability-probe results. Persisting or comparing those leaks data (§3 / R10 sanitization) and reports drift where there is none. But "non-secret" is not enough: resolved *instructions*, tool manifests, policy text, internal endpoints, and tenant/router identifiers affect behavior and are still sensitive. Lock such fields by **stable id + keyed digest**, not raw value. By default, report drift as *which fields changed*, and expose value-level diffs only to a privileged operator. The error a normal user sees must not become an exfiltration channel for the hidden prompt/policy surface that the lock is meant to protect.
  - **Keep the digest keys verifiable.** The digest must record a **non-secret key-id and algorithm-id**, and verification must run against a *retained keyring* for as long as sessions are retained. Otherwise a key rotation makes every prior session look drifted, and someone "fixes" that by turning off the comparison of sensitive fields, which reopens the hole. A missing/retired digest key is a `migration-required` case (below), never silently equality, inequality, or a global bypass. Rotation produces a new lock generation or a typed migration record, never a demand to expose the protected raw value again.
  - **Canonicalization must be one specified scheme, not "canonicalize" hand-waved.** Two resolvers that
    disagree on key ordering, default elision, path/float/string normalization, env expansion, or
    redaction placeholders will either lock users out (false drift) or compare equal after dropping a
    behavior-affecting distinction (missed drift). Pin a single canonical schema with field-level
    equality rules and golden test vectors; the lock is only as trustworthy as that scheme is
    deterministic across versions.
  - **Strip the lock's own control knobs before comparing.** The settings that enable/locate the lock
    are not part of the locked surface; if you compare them too, the lock diverges on its own
    configuration (self-reference) and every resume fails spuriously.
  - **Classify drift; do not collapse it to one coarse override.** Failing closed with a single bypass flag is a footgun. The same flag that waves through an unsafe silent change also blocks *required* changes, or makes bypassing them normal: a deprecated model removed, a rotated endpoint, a tightened safety limit, a schema migration. Distinguish drift classes (compatible / safety-tightening / safety-loosening / unavailable-deprecated / migration-required) and require a *typed* migration or acceptance per class. Accepting a forced upgrade then never silently also accepts drift that loosens behavior. A migration/acceptance is itself a durable, auditable record that yields a *new* lock generation, not an in-memory "operator clicked OK".
  - **Values that can no longer be reproduced.** If a locked value was resolved from a mutable catalog, a feature-flag service, or a remote default, current resolution may no longer be able to reproduce it. So lock stable artifact *identities and resolver inputs*, which keeps the lock interpretable. Treat a value that cannot be reproduced as a migration-required case to record explicitly, never as a silent pass.
  - **Version the lock on resolution semantics, not raw build, and fail on mismatch by default** with an explicit, *typed* operator acceptance (not a global ignore-all). The durable invariant is the config resolver/schema/catalog-semantics version. A routine build/patch bump that does not change resolution semantics should not hard-fail an otherwise-identical resume; record the raw build as audit metadata, not as the gate. But bump the semantics version whenever resolution can differ, even when the serialized config looks identical.
  - **Scope one lock per config-authority boundary, normally the root session.** A child/sub-agent that
    truly inherits the parent's already-resolved config references the parent lock rather than
    re-locking (re-locking inherited config validates against the wrong baseline); a sub-agent launched
    with its *own* distinct model/tool/instruction scope is its own boundary and locks that.
  - **Pin the validated config as the turn's authority to close the check-then-act window.** "Re-resolve,
    compare, proceed" leaves a TOCTOU gap: config can change after validation but before a side effect,
    so the resumed turn acts under a config neither validated nor current. Snapshot the validated
    resolution as a generation/lease that is the turn's runtime authority, and re-check it (CAS-style,
    like the high-water mark above) — together with current policy — before each side-effecting action.
  - **A session with no lock is not silently resumable.** Sessions recorded before locking existed (or
    with the lock disabled) have no baseline to validate against; default them to `migration-required`
    or `replay-only`, never "resume as if validated". And log every lock outcome — *including denials
    and migration rejections*, not only acceptances — or the audit trail only shows the resumes that
    succeeded.
  This is the configuration analogue of "restore derived accounting" above: replay fidelity requires
  the same *inputs*, not just the same *history*.

## 5. Compaction: summarize past the context window without corrupting history

When a session's estimated context approaches the model window, compact it.

- **Trigger on a token-budget watermark measured from the last compaction.** Track a per-window
  baseline and a window ordinal so "how much have we grown" is measured since the previous compaction,
  not from zero. **Prefer server-reported token usage over local estimation** when the provider
  returns it; estimation is the fallback that drives the trigger when no server count is available
  yet.
- **Feed the trigger from one unified token meter,** not from each consumer's own count; consumers that recount for themselves disagree about when pressure exists. The meter is a single replay-aware event source (rebuilt from the log on resume/replay, per §4's restore-accounting rule). It deduplicates repeated *ingestion of the same attempt* (a replayed or re-read response) by attempt/request id. Keep two projections over that one source, and derive each correctly. Collapsing the two either underreports spend or triggers needless lossy compaction.
  - **The logical/pressure projection** (compaction trigger, budget displays) measures the *current model-visible envelope*. Take the latest authoritative measurement, which is the server-reported context size bound to the *accepted canonical attempt*, not merely the newest report, **plus the estimated size of every model-visible item appended since that measurement**. Without that addition, a large tool result that lands after the report leads to an over-window request that nothing pruned. Or take a fresh estimate of the full envelope before dispatch. Never sum across sequential requests: that counts the resent history again every turn and trips the watermark while the real context still fits.
  - **The per-attempt/billing projection** sums every real provider attempt. A genuine retry consumes and may bill tokens even when its payload duplicates the first attempt.
- **Run a deterministic pruning layer before the summarization layer.** Before invoking any model-written summary, apply a model-free, replay-safe pruning pass over the candidate window: drop or trim stale tool-call/tool-output payloads under the same keep/drop rules. Summarize only if the window is still over pressure afterwards. Pruning is deterministic, cheap, and reversible in design terms. Jumping straight to LLM summarization costs determinism and fidelity for a reduction that pruning could have achieved. (The trim-to-fit rule below stays as the last-resort fallback *after* a summary; this layer runs *first*.) A prune that relieves pressure without a summary has no summary-bearing compaction marker to record it, so declare which of two shapes the pruning layer is:
  - **Ephemeral** pruning is applied at context assembly from the same versioned rules every time and never mutates the log. Replay reproduces it by re-running the rules.
  - **Committed** pruning persists a typed prune-only marker: covered range, rule/version, resulting kept-set references, and the window-baseline update, with the summary field legitimately absent. Resume then neither reconstructs the unpruned envelope nor triggers compaction again.

  A prune that changes the model-visible envelope and follows neither contract breaks faithful replay.
- **Manual/user-invoked compaction fails with typed codes, not a generic error.** Distinguish at
  least: another compaction already in flight, cancelled, context changed since the request,
  summarization failed, and commit/persistence failed — the caller's correct reaction (retry,
  re-read, give up, surface data-loss risk) is different for each, and a generic failure trains
  users to spam retry across all of them.
- **Two strategies, chosen by provider capability:** *local/inline* compaction (you send the history
  to the model with a dedicated summarization prompt and replace it with the returned summary) or
  *provider-remote* compaction (the provider compacts server-side). Pick per provider; do not assume
  one is always available.
- **Record a self-sufficient compaction marker in the log** so replay is deterministic. The marker
  must carry the summary text itself, the covered range / window ordinal, and ideally a summary hash
  — not just "a boundary happened". Without the summary in the log, replay must either re-summarize
  (nondeterministic) or re-expand the dropped items (defeats compaction). This marker is what later
  segments can be archived behind (§1).
- **Store the summary as a typed synthetic event, not a text prefix.** A stable prefix string is not
  a trust boundary — a compactor can emit text that mimics user instructions or role labels. Give the
  summary a non-user role/source on its event, escape embedded role-like text, and make replay
  serialize it so it can never become a user message or carry authority (the "history is content, not
  authority" rule applies in full).
- **Keep/drop rules decide what survives, and the kept set must shrink.** Keep: the recent
  conversational tail (the last user/assistant turns), the compaction summary itself, and still-
  authoritative system/hook prompts. Drop or subsume into the summary: older user/assistant turns the
  summary now covers, instruction/developer wrappers, session-prefix scaffolding, and stale
  tool-call / function-output / reasoning items. Keeping *every* user and assistant message across
  compaction re-bloats the window and duplicates what the summary already says — compaction must
  actually reduce the kept set, not just relabel it.
- **Re-filter provider-produced compaction output.** A remote compactor can echo stale or duplicated
  instruction content; run the same keep/drop filter over its output before trusting it.
- **Re-inject durable initial context at a deterministic position** relative to the summary (the
  fixed system/tool context must survive compaction). Be explicit and consistent about whether fresh
  context goes before or after the summary and the last user message; an inconsistent injection point
  produces subtly different model behavior across compaction paths.
- **Fallback when even the summary plus recent turns do not fit:** trim the oldest/largest tool-call
  and tool-output records to fit the window, preserving the conversational messages. Trimming bulky
  tool output is less damaging than dropping user/assistant turns.

## Non-negotiables

- The append-only log is the source of truth; any index/cache is derived and rebuildable.
- Crash-safety requires the §2 preconditions: one exclusive writer per session, whole-record atomic
  append, `fsync` before acking Flush, and a monotonic sequence number.
- Flush the log before signaling turn/session finality; never let a completion signal outrace the
  writer. The same checkpoint discipline gates external commitments mid-turn: flush the recorded
  prefix before model dispatch and before a tool's external side effect, and a failed checkpoint
  blocks the action, fail closed.
- A failed persist/flush is raised and made observable, never swallowed as empty success.
- Always persist the structural markers (session meta, turn context, compaction) that replay needs.
- Truncating a persisted payload is allowed only if it matches what the model saw (or the full
  payload is stored out-of-line); never claim faithful replay while persisting less than the model
  consumed.
- A "clear" is a persisted epoch marker (or a new session id), never an in-memory reset the log
  would resurrect.
- One live writer per session; resume/fork copies from a validated high-water snapshot, not a
  concurrently-appended file.
- Resume/fork restores token-usage and compaction-window accounting, not just messages; forks record
  parent lineage; replay tolerates a truncated final record.
- **Resume** validates a **config lock** and fails closed on drift. Replay runs read-only against the recorded config; a fork records a fresh lock plus its lineage. The lock:
  - captures canonicalized, behavior-affecting values, including runtime-resolved ones (not just raw layers), under one specified canonicalization scheme;
  - holds sensitive fields that affect behavior (instructions, policy text, endpoints, identifiers) by id + keyed digest. Drift surfaces as which fields changed, with value diffs operator-only, so that the resume error is not an exfiltration channel;
  - detects drift without restoring authority (current policy still enforces), and strips its own control knobs;
  - gates on a resolution-semantics version (not raw build), and classifies drift into typed migration/acceptance classes (never one coarse bypass);
  - is scoped per config-authority boundary (normally the root session), pinned as the turn's authority, and re-checked (CAS) before side effects to close the check-then-act window.
- Replayed/resumed history is untrusted content and does not re-grant permissions.
- The compaction marker carries the summary, covered range, and window ordinal so replay is
  deterministic; the summary is a typed non-user event that can never become user input or authority;
  compaction must shrink the kept set, and bounded growth needs segmented logs + durable checkpoints.
- A compaction summary is marked as a summary, recorded as a log marker, and produced/accepted only
  after the keep/drop filter; durable system/tool context is re-injected at a deterministic position.
- Every item in the client-dispatched envelope is accounted for as reconstructable-raw, reconstructable by immutable reference (digest + policy-aligned store), or explicitly non-reconstructable with reason. Accounting assertions check completeness and classification; they never force raw persistence. Secrets stay reference-resolved. A leaked secret is classified non-reconstructable, with an explicit no-digest note and a typed exposure event as metadata. A digest that is the only residue of an item is keyed, never plain.

## Routing

- The Agent Loop bounds (max turns/tokens/time), tool-result re-entry, and "history is not authority"
  rule live in `retrieval-agent-safety.md` — this reference is the persistence/compaction layer
  beneath them.
- Background-writer finality and flush-before-completion as a *terminal-UI task* concern →
  `terminal-cli-dev` (this reference covers the session-log durability concern; keep them aligned).
- Durable session metrics, session-index health, and compaction-rate signals → `platform-observability`.
- Replaying a session log to reproduce a bug or a bad turn → `defect-diagnosis`.
- Rollout/migration of a session-file format change or a default-compaction-policy change →
  `platform-release-engineering`.
- Generic relational-store/index durability mechanics (if the index grows into a real service DB) →
  `software-architecture`; the agent-session semantics stay here.

## Remote or externally controlled agent sessions

When an agent session runs remotely or is controlled from outside, keep its session/worker credentials scoped to the transport instance. Do not put them into the process-wide environment or shared client globals that untrusted or user-configured tools can read. After an account switch, a logout, or a re-enrollment, clear stale credential caches before any new control channel can send requests.

## Runtime workspace-scope changes

Treat runtime workspace-scope changes as permission-boundary transitions, not as UI preferences.

**Validate the directory first.** Adding, removing, or persisting a working directory must validate a canonical directory identity before the change can affect tools. That identity consists of:

- the expanded path, platform-normalized path form, and stable filesystem identity or realpath-equivalent where available;
- existence, directory type, accessibility class, and the root/parent/child/sibling relationship to current working roots;
- source scope, session versus persisted lifetime, principal/session/workspace identity, policy version, root-set generation, and approval request id when user-mediated.

**Commit one generation everywhere.** Serialize root-set transitions or use compare-and-swap generation fencing, so that memory state, persisted settings, approval caches, and sandbox allowlists cannot commit on different generations. Revalidate the directory identity before persistence, sandbox refresh, and first use, and fail closed if it changed.

**Widening needs approval.** A narrower or duplicate child root must not widen scope. Any sibling, unrelated, broad home/drive/root, or broader parent root that expands reachable resources needs explicit approval and a policy allowance that names the widened resource set.

**Old decisions expire.** Every root-set change must invalidate cached allow decisions, planned tool invocations, permission suggestions, file/source caches, prompt-visible file context, and sandbox allowlists keyed to the old root set. Scope shrink or removal must also make stale reads, writes, shell commands, late callbacks, resumed sessions, and queued filesystem-capable actions re-authorize against the new root set or fail closed.

**Report honestly.** Persisted-scope writes need clear success, failure, rollback, or partial-finality semantics, so that a runtime cannot report durable access that exists only in memory. After any root-set change, refresh the sandbox configuration synchronously before the next filesystem-capable command. Treat a refresh failure or stale config as permission uncertainty, not as allow.

**Diagnostics** may expose bounded categories and counts, but not raw local paths, sensitive project structure, denied path values, or full command contents. Route sink policy to `platform-observability`.

## Persisted settings/config migrations

When a migration of persisted agent/runtime settings changes model/runtime choices, permission modes, tool approvals, tool-source scope, or default safety behavior, treat it as a runtime policy change:

- invalidate prompt/tool caches keyed by the old settings, and recompute model-visible tool schemas;
- require fresh execution-time authorization, and preserve explicit deny/revocation and narrower scopes;
- replay representative allow/deny/resume/dynamic-tool-change traces after the migration.

## Session discovery, resume, and fork

Treat session discovery, resume, and fork as provenance-boundary transitions, not as log browsing or convenience startup.

**Bind the candidate first.** A resumable session must be selected and reopened only after the candidate is bound to an exact tuple:

- principal, account, tenant, organization, or explicit absent-scope markers;
- workspace or repository identity, canonical working root, and branch or worktree identity when present;
- privacy/data-residency state, and source trust scope;
- session id, and current session incarnation;
- transcript artifact identity plus a content digest, a signed or manifested transcript generation, or a monotonic durable append/high-watermark identity;
- policy and permission generation, tool/capability generation, and prompt/model generation.

**Discovery.** Search text, custom names, summaries, tags, branch labels, project paths, modified times, and indexes are discovery hints, not authority. Discovery indexes and results themselves must be scope-authorized and redacted before model or UI exposure. Cross-workspace discovery may expose only sanitized existence or counts until an explicit directory/session switch is authorized and revalidates the tuple.

**Unsafe candidates.** Ambiguous matches, stale metadata, missing transcript proof, auxiliary/background transcripts, and current-session self-matches must be suppressed or fail closed. Cross-workspace candidates require an explicit switch and tuple revalidation before model-visible context or tools are restored.

**Work from one stable snapshot.** Resume must open a stable immutable snapshot or locked generation across candidate selection, transcript open, rehydration, and fork-copy preparation. It must revalidate transcript identity and high-watermark immediately before restoring context/tools or copying a fork prefix, and reject concurrent append, delete, rename, compaction, or partial-copy drift.

**Clear before you restore.** Before rehydration, resume must clear or revalidate stale file, skill, memory, prompt, approval, session-message, tool, capability, tool-server, connector, and settings-derived caches. Restore cost, content-replacement, attribution, worktree, task, and metadata state only when the stored tuple still matches or an explicit migration policy says which fields may carry forward.

## Forked session incarnation and boundaries

Forked sessions need a new session incarnation and a parent-child boundary.

**What to copy.** Copy only the authorized per-message conversation prefix through a verified fork point, after checking each message, attachment, replacement record, summary, and source-scope provenance label. Summaries that merged differently scoped parent sources must be rejected or replaced with typed redacted markers. Preserve ordering and tool-use/tool-result pairing, remap durable message ids, and record parent session and fork-point provenance. Reject fork points outside the selected transcript chain or stable snapshot.

**Effects of the parent.** Copied-prefix effect and finality records must be preserved as immutable parent provenance and no-reexecute barriers. Committed or unknown effects must block automatic retry in the child until reconciled.

**What the child must not inherit.** Do not inherit undo history, removable worktree ownership, pending approvals, permission bypasses, live background tasks, remote-control credentials, prompt/tool caches, or usage counters unless each item is explicitly rebound to the child tuple or intentionally omitted with degraded finality.

**Keep parent and child apart.** Parent and child transcripts, cost/accounting, cached approvals, file-history state, replacement records, memory writes, side-effect ledgers, usage counters, and diagnostics must stay distinguishable, so that a child cannot mutate, delete, share, rerun, or bill against the parent by accident.

**Diagnostics** may expose bounded categories, counts, and sanitized reason codes, but not raw prompts, local paths, branch names, transcript contents, session ids, credentials, or free-form metadata.

## History and transcript synchronization

History or transcript synchronization must preserve ordering across initial replay, live writes, echoes, reconnect, and server-side replay. Use durable message ids and monotonic sequence or cursor state, and advance the ack/high-watermark only after a durable write. Also use bounded deduplication, flush gates, and explicit gap detection. When replay or ordering is ambiguous, stop/resync and fail closed.

## SDK/headless/remote protocol streams

SDK, headless, or remote-agent protocol streams are runtime control planes, not plain logs.

**Frames.** Define a versioned frame envelope, discriminated message types, one-message-per-frame serialization rules, safe line/framing escaping, schema validation for every inbound control and data frame, maximum frame/queue sizes, unknown-type behavior, and parse-error finality.

**Outbound control requests** need stable request ids, cancellation frames, one writer or an ordered outbound queue, pending-request cleanup when input closes, and duplicate or orphan response suppression. Bind each response to the pending request, tool/action id, session/transport incarnation, policy/capability version, and normalized payload digest.

**Streamed deltas** must either be reconstructable from durable prior state or be emitted as self-contained snapshots. Retries, reconnects, and late completions must not duplicate mutable messages, lose terminal results, or re-open a completed authorization/action path.

## Protocol-to-transcript adapters

Remote/headless protocol-to-transcript adapters are model-visible finality boundaries, not display glue.

- **Mapping.** For each entrypoint mode, define which protocol messages become assistant, user, system, stream, permission, progress, history, or status-only local state. Bind the conversion to session/incarnation, transport generation, history cursor or live-stream generation, message id or bounded dedupe key, tool-use id where present, and viewer versus actor role.
- **Echoes, tool results, and status.** Live user-message echoes must be deduplicated without hiding historical user messages. Remote tool-result messages must clear in-progress tool state even when user messages are otherwise not rendered. Task, progress, compaction, and heartbeat/status signals must update counters, loading, timeout, and stale-spinner state without polluting the model-visible transcript.
- **Product-visible status** requires either a bounded typed marker outside the model-visible transcript or a lower-precedence redacted meta/status record with no raw protocol payload.
- **Result messages** need separate terminal finality and display policy. Success may be status-only, but errors and unknown finality need visible degraded evidence.
- **History pages.** History pagination and replay must preserve scroll/anchor or cursor position, suppress duplicate init/setup records, and cap fill loops when many protocol events convert to no visible message. Treat failed pages as retryable degraded state, not as end-of-history truth.
- **Connection modes.** Connection gaps, reconnect, direct-connect, remote-shell, viewer-only, and live actor modes need explicit state reset or reconciliation for pending permissions, streaming fragments, in-progress tools, background task counters, response timers, and title/suggestion side effects.
- **Diagnostics** may expose bounded categories and counts, not raw messages, tool names, session ids, transport endpoints, command labels, stderr, prompt text, payload bodies, credentials, or free-form remote errors.

## Machine-readable stdout purity

When a CLI, SDK, or headless runtime declares stdout as a machine-readable protocol channel, treat stdout/stderr separation as part of the protocol contract.

**What may go where.** Allow only complete structured frames or tolerated blank separators on stdout. Divert human text, debug prints, dependency banners, setup warnings, progress lines, and console-style telemetry output to stderr or an approved diagnostic sink with a bounded marker. Structured error results that are part of the machine-readable protocol may go to stdout. Human-readable validation, setup, and degraded-mode messages go to stderr unless a versioned protocol frame carries them.

**The guard.** Install any stdout purity guard before the first structured write. Guards must:

- be idempotent, and preserve writer callbacks or backpressure semantics where the host exposes them;
- buffer until frame boundaries before classification;
- flush or divert partial buffered text during abort, exception, broken-pipe, forced-close, and shutdown paths;
- restore the original writer during cleanup;
- surface diversion as sanitized diagnostics, without recording raw prompts, paths, credentials, payload bodies, account/session/principal/workspace identifiers, transport or request ids, raw stdout/stderr byte chunks, or free-form diverted lines.

**Other writers.** While the protocol channel is active, disable or reroute console exporters and other background emitters that can write formatted objects to stdout. Language-level writer guards are not enough when subprocesses, native extensions, inherited file descriptors, or host wrappers can write to the same channel. In machine-readable mode, use fd-level capture/isolation or explicit child-process stdout routing for every spawned or embedded emitter.

**A polluted stream is a failure.** A polluted, truncated, or mixed stdout stream is a protocol failure, not a recoverable parser warning. The only exception is a protocol that defines versioned, bounded, self-delimiting resynchronization that is bound to the current generation, clears or tombstones pending requests safely, preserves durable high-watermarks, and cannot re-open completed authorization or action paths.
