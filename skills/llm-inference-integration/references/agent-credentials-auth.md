# Agent Credentials And Local Authorization

## Credential, token, and control-plane secret handling

Credential material, session tokens, and control-plane secrets must never enter model-visible context, transcripts, tool-call payloads, reconnect history, persisted session state, logs, telemetry, or crash reports. Redact at the emission boundary and route cross-service log/trace field policy to `platform-observability`.

## Browser-launched local authorization flows

Browser-launched local authorization flows are control planes for runtime credentials, not login UI plumbing.

**Bind each authorization code to the exact flow attempt.** The binding covers:

- provider or authorization-server identity, client or client-registration identity, and audience/resource identity;
- auth source, auth-policy generation, and storage backend or cache namespace;
- verifier/challenge, CSRF state, redirect URI, callback listener identity, callback path, and manual versus automatic mode;
- the requested scope set, and the principal/account/tenant/organization/workspace tuple with explicit none markers;
- callback attempt id, callback transport generation, credential generation, policy/capability generation, abort signal, and token-exchange attempt id.

**Callbacks.** Reject a callback that is missing, duplicate, late, stale, canceled, timed out, or failed; that has the wrong state, path, host, port, mode, or tuple; or that arrives after the flow has succeeded. Close the listener and resolve any pending browser response exactly once on success, failure, manual-code fallback, timeout, abort, or process shutdown.

**Caches.** These rules apply to the token, refresh-token, account, scope, subscription/entitlement, profile, remote-config, telemetry-targeting, connector-header, prompt/context, tool-schema, runtime, and model-visible capability caches:

- Make them single-flight where needed.
- Invalidate or generation-fence them after login, logout, account switch, re-enrollment, scope drift, token-file or secure-storage drift, token revocation, refresh failure, entitlement drift, profile correction, discovery change, auth-source drift, privacy/trust change, or storage-namespace drift.
- Update them without letting a transient profile-fetch failure clobber a known-good account or entitlement field.

Preserve the previous profile/account/entitlement cache only for explicitly non-authoritative transient failures, never to override a newer deny, opt-out, logout, account switch, revocation, or trust downgrade.

**Changes before commit.** Every token exchange, refresh, profile fetch, entitlement fetch, config rebuild, telemetry callback, and cache write must carry the current auth/session/cache generation, and must drop or fail closed if the tuple changed before commit.

**Refresh.** Where possible, re-read the stored token after taking the lock, and use the newest one. On an invalid grant, re-check storage before clearing credentials. Retry only transient failures, with bounded retries. Never elevate scope when the required scope has changed.

**Unauthorized responses.** A credentialed request that receives an unauthorized response must re-read and revalidate current storage before clearing credentials, prompting for login, or retrying under a stale credential generation. Another process may already have refreshed or revoked the token set.

**Telemetry and analytics** paths must degrade or fall back without using expired, unsupported, or tuple-mismatched credentials, and without changing model-visible capability state.

**Any change in the auth-fact tuple is a policy change,** including scope expansion during refresh. Revalidate the account tuple. Clear or generation-fence the prompt/tool/runtime/model-visible auth caches that depend on auth facts. Require fresh execution-time authorization for model-visible capabilities.

**Diagnostics** may expose bounded outcome categories, grant class, storage class, retry/lock counts, cache outcome, and sanitized error class. They must not expose callback URLs, codes, state, verifier/challenge values, access or refresh tokens, headers, cookies, profile or entitlement payloads, account emails, stable user or organization identifiers, local ports for live listeners, endpoint details, credentials, or free-form provider responses.

## Remote-session refresh and reconnect

Remote-session refresh and reconnect paths must be single-flight per session when a refresh changes the server-side session generation, worker epoch, lease, credential, or sequence state.

**Scheduling.** Treat token refresh scheduling as a session control plane. Bind every scheduled, immediate, follow-up, and auth-failure refresh to the session id, session incarnation, credential generation, transport incarnation, refresh attempt id, expiry or TTL source, abort/teardown generation, and sequence high-watermark.

**Only one refresh at a time.** A proactive refresh and an auth-failure recovery must not both mint credentials, rotate credentials, renew leases, replace transport credentials, or advance the server-side generation. Claim mutual exclusion before any remote fetch that can change credentials, lease, epoch, sequence, or transport incarnation.

**Expiry and TTL.** When a JWT's expiry cannot be decoded, or an opaque token is refreshed, preserve an existing valid refresh chain rather than cancel it. Explicit TTL scheduling needs floors/caps that prevent tight loops and buffer-vs-delay inversion.

**Failures.** Missing access tokens, refresh errors, and credential-fetch failures need bounded retry, a terminal degraded state, and metadata-only diagnostics, not unbounded timers or model-visible credential details.

**Late results.** An async refresh that completes late, after a reschedule, cancel, teardown, session/workspace/account/privacy drift, or generation mismatch, must not deliver credentials, rebuild the transport, re-arm timers, or mutate baselines.

**Rebuilding the transport.** Any refresh that changes transport credentials or the server epoch must rebuild the transport under a new incarnation. It must carry forward only a verified sequence high-watermark, gate queued writes and history flushes during the swap, drain only into the matching rebuilt transport, and fail with visible uncertainty if final delivery is unknown.

**Shutdown.** Shutdown-archive, terminal-result, and final-history flushes that hit expired credentials need at most a bounded, generation-fenced credential refresh/retry within the shutdown budget. If durable archive or delivery proof is not observed before cleanup closes the transport, report unknown finality rather than delivered success.
