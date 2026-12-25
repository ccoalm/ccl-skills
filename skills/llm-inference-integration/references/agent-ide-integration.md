# Agent Editor And IDE Integration

## Editor or IDE integrations

Treat editor or IDE integrations as control planes for model-visible context and local actions, not as convenience UI.

**Connected clients.** Bind connected editor clients to the current principal, workspace or repository root, transport incarnation, extension/plugin generation, and authenticated local endpoint. Reject stale or mismatched clients after a reconnect, workspace switch, account switch, extension refresh, or path-conversion failure.

**Context from the editor.** File mentions, selected ranges, diagnostics, hover/definition/reference data, and other context that the editor provides must be:

- normalized to canonical workspace paths and line/column bases;
- checked for containment and freshness against the current file snapshot;
- labeled as untrusted data with source and timestamp;
- capped by severity/count/size, and deduplicated across turns;
- excluded from prompt/context caches after a file edit, diagnostic reset, or workspace change.

**Actions in the editor.** Editor-open, diff, apply, save, close-tab, and jump-to-location handoffs have side effects. Bind each request to a tool-use or action id, the target path, the expected old content or file version, the generated candidate content, the user decision, the abort signal, and the transport incarnation. Accept only explicit terminal outcomes, and clean up tabs/listeners on abort/unmount/exit. Fail closed on unknown finality rather than assuming that the editor applied or rejected the change.

**Paths.** Cross-environment path conversion must be reversible or explicitly one-way with verification before paths are sent to an editor.
