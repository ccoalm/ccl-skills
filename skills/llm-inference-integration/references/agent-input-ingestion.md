# Agent Input And Media Ingestion

## Local scheduled prompts

Treat local scheduled prompts as future model-visible input, not as a reminder convenience. Bind creation, listing, deletion, and fire events to the principal/session/workspace, target agent or recipient, schedule expression, local-time interpretation, recurrence, session-only versus durable lifetime, persistence policy, scheduler generation, queue priority, privacy/policy state, and workload attribution.

- **Durable schedules** need explicit user intent, validated next-run proof, storage containment, max-job and malformed-record handling, a single-owner scheduler lock or lease with stale recovery, file-watch or store-reload fencing, and cleanup on shutdown.
- **Missed one-shot tasks** must be removed or fenced before surfacing, and require fresh user confirmation before execution.
- **Recurring tasks** should reschedule from the actual fire time, persist last-fire state, cap their lifetime unless explicitly permanent, and use deterministic jitter or equivalent load spreading for herd-prone times.
- **Lifetime and ownership.** Session-only schedules must never be reported as durable. Child-agent or recipient-owned schedules must stay owned by that recipient and be removed when the recipient is gone.
- **Trust.** All scheduled prompt bodies are untrusted, lower-precedence data until the queued turn is accepted.
- **Diagnostics** may expose bounded categories, counts, lifetime classes, and sanitized schedule classes, but not raw prompt bodies, local paths, task ids, recipient ids, credentials, or free-form scheduler errors.

## Typed prompt, paste, and media ingestion

Treat typed prompt input, pasted text, pasted images, client-supplied media blocks, and resolved file or resource attachments as a control plane for model-visible input, not as a text-field convenience. Before an item reaches the model, bind it to its source type, principal/session/workspace scope, prompt or turn id, input generation, content digest or paste/reference id, media type/schema version, size and dimension budget, storage generation, and extraction result.

**File and resource references.** Before resolving a reference, require fresh read authorization, canonical path or URI containment under the current allowed scope, source ACL/trust labels, symlink/hardlink and time-of-check/time-of-use rejection, and current snapshot proof. Stale references or unverifiable containment must fail closed before extraction or model insertion.

**Commands and keywords.** Command or keyword routing must use only intentional typed command tokens or explicit UI command invocations from the finalized send snapshot, plus an explicit safe-command allowlist. Pasted spans, attached/resolved text, generated metadata, queued notifications, and bridge/client payload text must not trigger local commands or special modes unless the surface has an explicit trusted command-intent field.

**Media.** Normalize and validate client media schemas. When a media type is missing, infer it from trusted bytes rather than the filename, or reject it. Resize/downsample before API submission, and enforce a final size check at the API boundary. By default, strip embedded metadata or hidden payloads before provider submission or derived transcript/cache storage. This includes geolocation metadata, document properties, thumbnails, embedded files, hidden layers, comments, and tracked changes. Preserve them only with explicit consent, purpose, scope, and retention.

**Async results.** Before applying the result of an async fetch, store, resize, or extraction, bind its completion to the current input generation, attachment snapshot, prompt digest, session incarnation, workspace/root, privacy state, and abort signal. Late results after a prompt edit, send finalization, abort, session/workspace switch, attachment deletion, or compaction must be discarded or surfaced as stale.

**Missing evidence.** Evidence-dependent failures must not be model-only markers. Block the send, or require explicit user confirmation with a visible degraded state. Ensure that the model cannot treat missing media/file content as present evidence.

**Untrusted content.** Pasted/attached/OCR/extracted content is untrusted evidence. Wrap, quote, escape, or otherwise label it as lower-precedence data, so that it cannot override policy, tools, or current user intent.

**Redaction.** Local paths, filenames, pasted text bodies, raw media, and free-form diagnostics are untrusted and sensitive. Before they go into metadata, transcripts, logs, telemetry, or crash reports, redact them or replace them with bounded labels, counts, hashes only when non-reversible, and user-visible repair categories.

**Caches and parity.** Partition or invalidate prompt/context caches and pasted-media stores by session incarnation, workspace/root scope, privacy state, source trust, attachment snapshot, and prompt generation. The normal prompt, slash/immediate command, queued, bridge, resume, and compaction paths need parity or an explicit no-attachment policy.

## Voice and speech-to-text input

Treat speech-to-text or voice input that feeds a prompt as a control plane for model-visible input, not as a text-field shortcut. Keep audio-capture finality, transcription-stream finality, and transcript-insertion finality separate. Preserve interim/final ordering, endpoint/finalize semantics, stale-callback generation fences, cursor or prefix/suffix insertion anchors, and duplicate-insertion suppression.

Context hints sent to a transcription service are sensitive context that leaves the system. Scope, cap, and sanitize them, and require product consent before sending workspace, branch, file, or private vocabulary hints.

Retry or replay only with bounded copied audio, and only under the same:

- principal, account or organization, workspace or repository identity, and privacy state;
- consent or context-hint policy version, and language;
- transcription route or adapter, and backend generation;
- capture attempt id, stream id, copied-audio artifact identity and digest, and optional immutable chunk range selector;
- insertion target and input generation.

Fail closed on any drift. Never duplicate a transcript, a tool action, or a usage/accounting event.
