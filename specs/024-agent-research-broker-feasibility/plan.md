# Agent Research Broker: is the architecture feasible?

Status: `final architecture feasibility — implementation not authorized; Phase 0 gate not satisfied`

This document describes an architecture in which a host such as Codex, Claude or ChatGPT starts a research task through a third-party MCP, a CLI or a browser entry point. A broker then runs the task with Codex CLI, Claude CLI, a model API or a controlled browser worker. It does not authorize implementation, release or writes to production.

## 1. Conclusion

It is feasible. No agent controls another client directly. The stable boundary is this division of roles:

- MCP, the CLI and the browser plugin are only entry points.
- The Agent Research Broker is responsible for identity, authorization, tasks, state, execution limits, evidence and recovery.
- Worker adapters call Codex CLI, Claude CLI, a model API that the service hosts, or an optional controlled browser worker.
- A worker's own report does not prove that a task is done. The broker must read the source or the external state back itself.
- Users pay for their own local CLIs. Only model APIs hosted by the service fall under the broker's cost control.

Recommended MVP: get a local, read-only flow working from end to end first, then open remote MCP. The browser worker stays optional, and personal ChatGPT or Claude web sessions are not automated.

## 2. Architecture

```mermaid
flowchart LR
    U[User] --> LC[Codex / Claude Code / Claude Desktop]
    U --> WC[Claude Web / ChatGPT Web]
    U --> OC[Other clients]
    LC --> LM[Local MCP / CLI]
    LC --> RM[Remote MCP]
    WC --> RM
    OC -. no native MCP .-> PI[Browser entry plugin]
    PI --> RM
    LM --> B[Agent Research Broker]
    RM --> B
    B --> P[Identity and policy]
    B --> S[Task state]
    B --> E[Evidence issuer]
    B --> A[Worker adapters]
    A --> C[Codex CLI]
    A --> CL[Claude CLI]
    A --> API[Service Model API]
    A -. optional .-> BW[Browser worker]
    C --> R[Structured result]
    CL --> R
    API --> R
    BW --> R
    R --> E --> S
```

A web page or browser plugin cannot directly call a CLI or process on the user's computer. Every local process and vendor call accepts only an execution grant that the broker issued to a separate worker identity.

## 3. Where tasks start

| Client | How it connects | Limits |
| --- | --- | --- |
| Codex / Claude Code | Local MCP or CLI | Talks to the broker on the same machine |
| Claude Desktop | Local or remote MCP | Local MCP for local resources, remote MCP across devices |
| Claude on the web | Remote MCP connector | The broker must offer HTTPS and OAuth |
| ChatGPT on the web or as an app | Remote MCP app | Depends on the account, workspace, administrator policy and what the client supports; test it before release |
| Client without native MCP | Browser plugin or separate CLI | Entry only. `PLUGIN_INGRESS` has no permission to execute and must go through the broker |

The browser entry and the browser worker are two separate identity domains:

- `PLUGIN_INGRESS` can only submit and query tasks. It cannot get a worker lease or an `execution_grant`.
- If the Phase 4 native host is to run tasks, it must run under a worker identity registered separately.
- Only the controlled worker management process can register a worker. Credentials from the entry domain cannot register, approve or be exchanged for a worker identity.

## 4. Workers and who pays

| Mode | Who pays | What the broker does |
| --- | --- | --- |
| `USER_CLI` | The user's account or subscription | Reserves nothing, deducts nothing and promises no cost cap. It limits only recursion, concurrency, timeouts and cancellation |
| `MANAGED_API` | Credentials hosted by the service | Checks the quota and reserves the maximum exposure before a call, then settles on authenticated, deduplicated usage, such as the vendor's bill (§8). The plan does not say how usage is authenticated |

`MANAGED_API` must satisfy these rules:

- The adapter can calculate the maximum exposure from the model price and a hard request limit.
- The maximum exposure is the sum of the limits of all fan-out branches, frozen when the reservation is made. To add or enlarge a branch during execution, first extend the reservation with a successful compare-and-swap (CAS). When branches compete for the same remaining budget, only the one whose CAS succeeds may run; the others are refused or apply for a new reservation.
- With no quota, no calculable maximum exposure or no way to verify usage, dispatch is forbidden.
- If a root task enters `FAILED` or `CANCELLED` before it gets a lease, because dispatch failed, the adapter was disabled or the lease deadline passed, the whole reservation is released as zero usage.
- When a task that had a lease reaches any final state, it is settled on authenticated usage, or on the maximum exposure if there is none.
- A bill that arrives later can only correct the amount downwards, and applying the same bill twice changes nothing. It cannot raise a settled amount or change the final state.
- If a bill exceeds the calculated limit, record `BILLING_INVARIANT_BREACH`, disable the adapter and hand the case to a person. The tenant's quota must not be raised silently to cover it.

## 5. Task protocol

The broker offers four asynchronous tools:

- `task.start(TaskEnvelope, idempotency_key)` creates or reuses one root task and returns its `task_id`.
- `task.status(task_id)` returns, after an authorization check, the progress, phase, execution limits, any managed budget and the recovery state.
- `task.cancel(task_id)` asks for cancellation. An accepted request does not mean the task has stopped.
- `task.result(task_id)` can be read only in a final state. It returns the `ResultEnvelope` and the broker's evidence.

Idempotency:

1. The key is bound to the authenticated user and tenant.
2. The broker computes a digest of the normalized request.
3. The same key with the same digest returns the original `task_id`. The same key with a different digest returns `IDEMPOTENCY_CONFLICT`.
4. One database transaction writes the idempotency record, the root task, any managed API reservation and the outbox event.
5. After the commit, an idempotent dispatcher publishes exactly one worker job with its `attempt_id` and `generation`.

Every `task.status`, `task.cancel` and `task.result` request must be checked against the authenticated user and tenant in the root record. Access from another user or tenant always returns `NOT_FOUND`. It must not reveal whether the task exists, and it cannot read or cancel the task or get its evidence.

Closing the chat, switching to another authorized client or restarting the broker must not lose the task or make the user describe the goal again.

## 6. Execution grants and evidence

```mermaid
sequenceDiagram
    participant H as Host Agent
    participant I as MCP Entry
    participant B as Broker
    participant P as Policy
    participant W as Worker
    participant E as Evidence Issuer
    H->>I: task.start(TaskEnvelope, idempotency_key)
    I->>B: authenticated request
    B->>P: identity, execution limits, billing mode
    P-->>B: allow / reject
    B->>B: deduplicate atomically by key + request digest
    B-->>H: task_id
    B-->>W: queued job + attempt/generation
    W->>B: acquire_lease(attempt, generation)
    B->>B: check fence + CAS QUEUED→RUNNING
    B-->>W: execution_grant / reject
    W->>W: verify the grant, then call the CLI / API
    W-->>B: worker_claim
    B->>E: read source and state back independently
    E-->>B: broker_evidence
    B->>B: persist the final state and result
    H->>B: task.status / task.result
    B-->>H: ResultEnvelope
```

Before its first local process or vendor call, a worker must get a short-lived `execution_grant`. The grant is bound to the authenticated user and tenant, the root task, the attempt, the generation, the worker identity and a validity period. The launcher and the API adapters refuse entry identities and any grant that is missing, expired or does not match.

The local launcher is not a root of trust. The broker accepts a `worker_claim`, execution event or callback only if it matches a grant that the broker issued. Results from running without a grant, replaying an old one or bypassing the launcher are refused and recorded as unauthorized or orphan events. They cannot change the final state or the settlement.

A worker can submit only a `worker_claim`, raw events and candidate artifacts. The evidence issuer signs `broker_evidence` only after reading back from a source that the worker cannot write to, or from external state with its own signature or proof. The plan does not name that source for each kind of worker. A local file, page or read-back target that the worker wrote cannot prove the worker's claim. Without independent evidence the task becomes `EVIDENCE_INCOMPLETE` and must not be reported as a success.

## 7. States and what the result returns

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    QUEUED --> FAILED: dispatch failed or lease deadline passed
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> EVIDENCE_INCOMPLETE
    RUNNING --> CANCEL_REQUESTED
    RUNNING --> UNKNOWN_FINALITY: lease expired with no final report
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> UNKNOWN_FINALITY: lease or cancel deadline passed with no final report
    UNKNOWN_FINALITY --> RESOLVED_CANCELLED: independent evidence of cancellation
    UNKNOWN_FINALITY --> RESOLVED_SUCCEEDED: independent evidence of success
    UNKNOWN_FINALITY --> RESOLVED_FAILED: independent evidence of failure
    UNKNOWN_FINALITY --> RESOLVED_FAILED_UNVERIFIED: no evidence by the deadline
```

| Kind | States | `task.result` |
| --- | --- | --- |
| Not final | `QUEUED`, `RUNNING`, `CANCEL_REQUESTED`, `UNKNOWN_FINALITY` | Returns `NOT_TERMINAL`; the client keeps calling `task.status` |
| Final, success | `SUCCEEDED`, `RESOLVED_SUCCEEDED` | Returns the result and the broker's evidence |
| Final, no success | `FAILED`, `EVIDENCE_INCOMPLETE`, `CANCELLED`, `RESOLVED_CANCELLED`, `RESOLVED_FAILED`, `RESOLVED_FAILED_UNVERIFIED` | Returns the state, the reason and any evidence, but no successful result |

Cancellation:

- Before a lease: write `CANCELLED` and the attempt/generation fence atomically. A job already published can no longer get a grant, and `MANAGED_API` releases the whole reservation as zero usage.
- After a lease, when the stop is confirmed: enter `CANCELLED`, and settle managed usage by the rule for final states.
- After a lease, when the stop cannot be confirmed: enter `UNKNOWN_FINALITY`. Automatic retry is forbidden.
- `CANCEL_REQUESTED` must persist a cancel deadline. If the lease or that deadline passes with no final report, the sweep or a status call moves the task to `UNKNOWN_FINALITY` with a CAS.
- Cancelling again in `UNKNOWN_FINALITY` only adds an audit entry and returns the current state. It cannot change the state to `CANCELLED` or lower the maximum exposure to zero.
- Only independent evidence from the evidence issuer leads to the three verified `RESOLVED_*` states. A worker's claim cannot.

## 8. How a task always reaches a final state

`UNKNOWN_FINALITY` must carry a persisted `finality_deadline`, a durable sweep entry and a renewable reconciler lease. Reaching a final state does not depend on any one reconciler staying alive:

- The durable sweep, a `task.status` read or any broker instance can move an overdue task on with a CAS.
- When a reconciler lease expires, the reconciliation work must be queued again; the task itself does not run again.
- If there is still no evidence at the deadline, the task becomes `RESOLVED_FAILED_UNVERIFIED` and its execution lock is released.
- `USER_CLI` causes no cost action in the broker. `MANAGED_API` is settled by the rule for final states.

Every worker claim, execution result and callback must carry the root, attempt and generation. The broker accepts only a generation that is current, not fenced and compatible with the state. All others are recorded as orphan events and cannot change the final state or the settlement.

Reconciling results and reconciling bills are separate. An authenticated, deduplicated vendor bill can lower the cost, but it cannot turn a failed or cancelled task into a success.

## 9. Phases

```mermaid
flowchart LR
    P0[Phase 0<br/>Protocol and failure probes] --> P1[Phase 1<br/>Codex + Claude CLI]
    P1 --> P2[Phase 2<br/>Remote MCP clients]
    P2 --> P3[Phase 3<br/>Service Model API]
    P3 -. optional .-> P4[Phase 4<br/>Browser worker]
```

| Phase | Delivers | New gate / artifact | Rough estimate for one person |
| --- | --- | --- | --- |
| Phase 0 | Protocol, idempotency, billing modes, state machine, reconciler, named failure probes | `arb-phase0-gate` / `arb-phase0-probes.json` | 3–5 days |
| Phase 1 | Local MCP/CLI, Codex and Claude CLI workers | `arb-phase1-gate` / `arb-phase1-probes.json` | 1.5–2.5 weeks |
| Phase 2 | Remote MCP, OAuth, asynchronous task API, tasks started from Claude and ChatGPT on the web | `arb-phase2-gate` / `arb-phase2-probes.json` | 1–2 weeks |
| Phase 3 | Worker for the hosted model API, concurrency, rate limits, cost control | `arb-phase3-gate` / `arb-phase3-probes.json` | 3–5 days |
| Phase 4 | Browser extension, native host, worker under human supervision | `arb-phase4-gate` / `arb-phase4-probes.json` | 1–2 weeks, optional |

The phases must run in order:

- The Phase 0 gate blocks Phases 1 to 4.
- Before Phase N starts, its own named probes must be defined, its gate must produce an artifact bound to the candidate, and all gates of Phases 0…N−1 must have passed. An empty gate or a reused Phase 0 artifact does not count.
- Every `arb-phaseN-probes.json` follows the rules in §10: an immutable CI run, the build origin, a digest check, and reading back from the run or rerunning it. It also records `implementer_identity` and `adjudicator_identity`. If the two overlap, the gate must fail.
- Phases 1 to 4 must also be confirmed by an independent reviewer or a human risk owner who did not implement them. The implementer cannot judge their own work in any role.

## 10. Phase 0 failure probes

| Probe | Injected failure | What must be observed |
| --- | --- | --- |
| `P0-IDEMPOTENCY-01` | The transaction commits, the first response times out, and the same key is retried | One root and one job; the managed API reserves once |
| `P0-IDEMPOTENCY-02` | Different users and tenants reuse one key | Each gets its own root. Neither is given the other's `task_id` or learns that the key was reused |
| `P0-AUTHZ-01` | Another user and another tenant call status/cancel/result with a valid `task_id`, compared with an id that does not exist | All return the same `NOT_FOUND`; no state change and no leak of result or evidence |
| `P0-GRANT-01` | `PLUGIN_INGRESS` asks for a lease or grant, or tries to register, approve or obtain a worker identity | All refused; no worker identity, local process or vendor call |
| `P0-GRANT-02` | A registered worker submits a missing grant, an expired one, and ones that do not match the user, tenant, root, attempt or generation | All refused; no local process or vendor call |
| `P0-GRANT-03` | A worker runs without asking for a grant and submits a claim or event | The broker refuses and persists an unauthorized/orphan event; final state and settlement unchanged |
| `P0-QUEUE-01` | Dispatch fails, or a job never gets a lease before the deadline | `FAILED`, and the job is fenced; no grant; the managed API releases the whole reservation as zero usage |
| `P0-CANCEL-01` | Cancel after the outbox event is published and before the worker gets a lease | `CANCELLED`; the job gets no grant; the managed API settles at zero |
| `P0-CANCEL-02` | Cancel repeatedly in `UNKNOWN_FINALITY` | The state does not become `CANCELLED` and the maximum exposure does not drop to zero; the rules on stop evidence and the deadline still apply |
| `P0-FINALITY-01` | Kill the reconciler and move past the deadline | The sweep or a status call makes the final CAS, releases the execution lock and settles the maximum exposure |
| `P0-FINALITY-02` | Inject independent evidence of success, failure and cancellation, and a worker claim alone | The evidence issuer produces the three matching final states; a claim alone changes nothing |
| `P0-FINALITY-03` | A worker with a lease disappears in `RUNNING`, with and without a pending cancel request | After the lease or cancel deadline the task enters `UNKNOWN_FINALITY`, then reaches a final state through evidence or the last deadline and is settled |
| `P0-ORPHAN-01` | Inject results into a generation that is fenced, not current, or already final | Each leaves a persisted orphan audit event; results do not change the final state or settlement |
| `P0-SETTLE-01` | Cover every final state after a lease, then inject lower, duplicate and over-limit bills, and fan-out branches that exceed the frozen reservation in sequence and in parallel | Without authenticated usage, the maximum exposure is charged. A lower bill only corrects downwards, a duplicate is not charged again, and an over-limit bill disables the adapter and persists the breach. Of competing branches, only the one whose CAS succeeds is dispatched |
| `P0-EVIDENCE-01` | A worker forges a read-back target that it can write, and claims success | The evidence issuer refuses to sign; the task ends in a final state without success |
| `P0-HOP-01` | A worker identity calls `task.start` to create a recursive root, or submits `max_hops>1` | Refused; no root, job or cost reservation |
| `P0-REDACT-01` | Inject synthetic secrets into input, worker output, pages, artifacts, read-backs and evidence | They are filtered before anything is persisted and before `task.result` returns; the original text is in no store, log or response |

The CI job `arb-phase0-gate` must generate `arb-phase0-probes.json`; a hand-written file cannot replace it. The file records the immutable CI run id, the candidate SHA, the build origin, `implementer_identity`, `adjudicator_identity`, all probe results, references to the evidence, and digests. An independent adjudicator must read the artifact from the CI run or rerun it, and check the digests; looking at a file of the same name in the repository is not enough. If the two identities overlap, the gate fails.

The Phase 0 gate passes only when every probe passes on the same candidate and an independent reviewer or human risk owner who did not implement it has confirmed this. The implementer cannot judge their own work in any role.

No implementation or probe artifact exists yet. The probes above are an acceptance contract, not evidence that anything passed.

## 11. Security and non-goals

Hard limits:

- The remote entry must use HTTPS and OAuth. The broker binds the user, tenant, client and `task_id`, and does not trust an identity that a host reports about itself.
- Host and worker identities are separate. Whoever calls `task.start` can only lower the root's limits on depth, attempts, concurrency and timeouts.
- Input, pages, output, artifacts, read-backs and evidence are filtered before they are persisted and before they are returned.
- The MVP is read-only, for one user, local first, and does not support unattended CI.
- A future worker that writes needs its own policy for authorizing actions, compensating for them and leaving decisions to a person.

This plan does not:

- implement the broker, an MCP server, an adapter, a browser extension or the Phase 0 probes;
- automate a personal ChatGPT or Claude web login;
- let a worker create further root tasks. The default is `max_hops=1`, a worker that submits a higher value is refused (`P0-HOP-01`), and the broker compares models by fanning out in parallel;
- authorize writing, sending, buying, production changes, releases or deployments.

## 12. Review and evidence

Risk tags: `docs-only`, `api-contract`, `permission-access`, `write-finality`, `ai-output`, `external-integration`, `security-review`.

An independent review and a challenge (a second review that tries to break the plan) found these failure classes:

| ID | Failure class | Where the plan now handles it, and the probes that could show it does not |
| --- | --- | --- |
| `ARB-F01` | Retry after a timeout; keys or tasks leaking across tenants | §5; `P0-IDEMPOTENCY-01/02`, `P0-AUTHZ-01` |
| `ARB-F02` | The entry, a worker or the local launcher bypasses authorization | §3, §6; `P0-GRANT-01/02/03` |
| `ARB-F03` | A queue, a lost worker, a pending cancel or a crashed reconciler leaves a task without a final state | §7–§8; `P0-QUEUE-01`, `P0-FINALITY-01/03` |
| `ARB-F04` | A cancel, a repeated cancel or an orphan generation rewrites the final state or settlement | §7–§8; `P0-CANCEL-01/02`, `P0-ORPHAN-01` |
| `ARB-F05` | Costs of user CLIs and hosted APIs are mixed up, or fan-out exceeds the reservation | §4; `P0-SETTLE-01` |
| `ARB-F06` | A worker claim, a self-written read-back target or missing evidence is taken for success | §6–§7; `P0-FINALITY-02`, `P0-EVIDENCE-01` |
| `ARB-F07` | Recursive roots, sensitive data or the browser boundary get out of control | §3, §11; `P0-HOP-01`, `P0-REDACT-01` |
| `ARB-F08` | An empty gate, a forged artifact or an implementer judging their own work | §9–§10; a gate and artifact per phase, CI run provenance, and an adjudicator who is not the implementer |

Review evidence before a commit is named `arb-spec-review.json`:

- A controlled review job must produce it, and it must be kept unchanged in an immutable task artifact.
- It binds at least the CI run id, build origin, `review_chain_id` (the review and challenge of one candidate), `candidate_sha256`, `packet_sha256` (the material sent to the reviewer), `implementer_identity`, `reviewer_identity` and `status`.
- A reviewer who is not the implementer must read it from that run or rerun it, and check the digests. If the identities overlap, or only a file of the same name in the repository exists, the review does not pass.
- The review prompt and result must explicitly cover how `ARB-F01` to `ARB-F08` are handled, and the completion report must cite the artifact and the candidate SHA.
- A class counts as handled only when the same candidate has `status=passed` and no finding for it. A hand-written summary cannot replace the original result.

This change is `not-applicable: docs-only`. It adds a feasibility document and changes no skill, script, plugin, runtime or release behavior.

## 13. Official sources

- [OpenAI Codex MCP](https://developers.openai.com/codex/mcp)
- [OpenAI Codex non-interactive mode](https://developers.openai.com/codex/noninteractive)
- [OpenAI Plugins and MCP](https://developers.openai.com/)
- [Anthropic Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [Anthropic Claude Code headless mode](https://code.claude.com/docs/en/headless)
- [Anthropic remote MCP connectors](https://support.anthropic.com/en/articles/11175166-about-custom-integrations-using-remote-mcp)
- [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)

Checked on 2026-08-16.
