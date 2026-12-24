# Platform infrastructure (connectivity · observability · release and rollback)

> **When to come here**: you want to know how services call each other, how to observe them, how to release and roll back safely, or whether a release needs a gradual rollout and which gates it must pass. Three platform skills cover this, plus one risk gate that applies to all of them.
>
> The boundary in one sentence: **architecture inside a service (HTTP/RPC/DB/queues) belongs to the backend architecture skill; the runtime between services (connectivity / observability / release) belongs to the platform skills.**

## What each of the three skills owns

| Skill | The question it owns |
|---|---|
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | How does a request reach another service safely, across services and environments: mesh, service discovery, mTLS, retries/timeouts/circuit breaking, request budgets, traffic shaping across environments (lane/canary/shadow), client and server middleware that propagates correlation |
| [`platform-observability`](../skills/platform-observability/SKILL.md) | Can you see the change in production: logs, metrics, distributed traces, linking logs and traces, dashboards, alerts, on-call, SLI/SLO, error budgets; which fields must be passed through and which middleware must be connected automatically |
| [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | Can the change go safely from build to traffic, and can you take it back when something goes wrong: environment/lane matrix, gradual rollout, blue-green, mirror/shadow, promotion gates, rollback playbook, secret distribution, dynamic and static config, image builds, several clusters or regions |

One gate applies to all three. Before a release, [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) decides the risk tags, whether the release needs a gradual rollout, and which gates must run. It names the gates; it does not run them.

**One owner designs how releases work; another ships a particular release**:

- How to roll out gradually, how to roll back, how to design promotion gates → `platform-release-engineering`
- Actually shipping this version (release scope, merge to main, tag, production build, pipeline evidence, handoff to the watcher, reset afterwards) → [`release-coordination`](../skills/release-coordination/SKILL.md)
- The text of the launch document or release notes → [`release-doc-writer`](../skills/release-doc-writer/SKILL.md)

## The boundary: what belongs to the platform, what to service architecture

People most often mix up "inside a service" and "between services". Find the owner with this chart:

```mermaid
flowchart TD
  Q["A question"] --> D{"Inside a service, or the runtime between services?"}
  D -->|"inside: layers / DB tables / how to use queues"| ARCH["software-architecture"]
  D -->|"between services"| W{"Which side?"}
  W -->|"how to reach another service safely: discovery / mTLS / timeout, retry, circuit breaking / request budget"| CONN["platform-service-connectivity"]
  W -->|"is the change visible in production: logs / metrics / traces / alerts / SLO"| OBS["platform-observability"]
  W -->|"can you ramp up traffic safely and roll back: gradual rollout / promotion gates / rollback / config"| REL["platform-release-engineering"]
```

Contracts across languages: use `software-architecture`. The side whose boundary changes owns the contract.

## The flow at a glance (releasing a change)

| Stage | What to do | Owner |
|---|---|---|
| Risk level | Risk tags + required gates + gradual rollout or not | feature-risk-router |
| Connectivity | A new service or call: discovery, mTLS, timeout/retry/circuit breaking, request budget | service-connectivity |
| Observability | Before launch, confirm that logs/metrics/traces are complete, key fields are passed through, and alerts and SLOs are in place | observability |
| Rollout | Environment/lane, rollout share, promotion gates, rollback plan, config distribution | release-engineering |
| Rollback | Pause or roll back as soon as a threshold is hit, following the playbook | release-engineering |
| Shipping | Confirm the release scope, merge to main, tag, production build, pipeline evidence, reset afterwards | release-coordination |
| Launch document | Write down the release scope, the list of changes and the verification evidence | release-doc-writer |

The table lists the steps in order. The chart below adds the two **blocking gates**:

```mermaid
flowchart TD
  C["A change is about to launch"] --> G0["Risk level with feature-risk-router: risk tags + required gates + gradual rollout or not"]
  G0 --> CONN["Connectivity: a new call gets discovery / mTLS / timeout, retry, circuit breaking / request budget"]
  CONN --> OBS{"Observability in place? Logs / metrics / traces / key fields passed through / alerts + SLO"}
  OBS -->|"no"| STOP1["Not released: if you cannot see it, it does not go out"]
  OBS -->|"yes"| RB{"Rollback plan in place?"}
  RB -->|"no"| STOP2["No gradual rollout: without a way back, traffic does not grow"]
  RB -->|"yes"| REL["Release: environment / lane → rollout share → promotion gate (looks at SLIs, not at time) → config distribution"]
  REL --> MON{"Rollback threshold hit?"}
  MON -->|"yes"| ROLL["Pause / roll back, following the playbook"]
  MON -->|"no"| DONE["Promote to full traffic"]
```

## Platform defaults: this is how it already works, so you do not build it yourself

People get this wrong in two ways. Some build inside a service what the platform already provides. Others assume that something "should be there" when it has to be declared.

| What | The default | What you do |
|---|---|---|
| Is a service in the mesh? | **Yes, by default** (opt-out, not opt-in); pods get the sidecar automatically | To leave it, state it explicitly with a reason; doing nothing does not keep you out |
| Encryption between services | **The mesh enforces mTLS**; an application cannot turn it off | No plaintext HTTP/gRPC between services. Local development may skip the mesh, but build and staging paths always test with it |
| How service discovery works | **There is no default**: the platform explicitly chooses one and writes it down (registry / native k8s / a mix) | Use the one that was chosen; do not set up another |
| Logs / metrics / traces | **The framework connects them by default**; a new service writes **zero** lines of observability boilerplate | If something is missing, add it to the framework, not to your own service |
| Sensitive information | Logs are redacted **when they are emitted**, not scrubbed after they are stored | Logs are durable; a secret that has been emitted is leaked forever. Token-like request headers are redacted by default |
| Where secrets come from | From the secret store, at deploy time or run time | **Never commit them to the source repository** |
| Build outputs | The same `source@commit + version` → the same image | In production, **never use a floating tag** (`latest`, a branch name); use an immutable version or digest |
| Everyday deployment | The declarative path (control plane API or GitOps) | `bash deploy.sh` is allowed only for the one-time bootstrap of a cluster. If a service still relies on a script for everyday releases, that is an audit and rollback risk; mark the service for migration |
| Rollback | **The same control plane** as a forward release: one command, back to a steady state in minutes | The target is the last known good version (image digest + config snapshot). If you need a separate rollback tool, something is wrong with the release model itself |
| High-impact changes | The approval record is **part of the release path**, not a step before it | Create the approval record first; the deployment interface requires it for production deployments, schema migrations, mesh policy and IAM changes. It names the reviewers, the risk level, the rollback plan and the observability evidence they looked at |

> A `lane` is more than another name for an environment. Traffic is routed across environments **by lane**, and **a release goes out by lane**. A real platform runs far more lanes than prod / staging / dev. Each person's development lane, the lane for each test run, canary slices and shadow traffic are all lanes, and each has an owner and an expiry time.

The table shows only the rules that newcomers miss most. For the full set, read the Non-Negotiable Rules section of each skill's SKILL.md.

## Key discipline

- **You must be able to see a change before you release it**: if observability is missing and you cannot see how the change behaves in production, do not let it through.
- **The rollback plan comes before the gradual rollout**: if there is no way back, do not start one.
- **Keep dynamic and static config apart**: if a default changes behavior, or if there is a migration, go through release-engineering.
- **Timeout budgets shrink along the call chain**: timeout of a downstream call, including its retries and backoff = the caller's remaining time − a safety margin. Each hop further downstream gets less and never starts again with the full budget, so that one slow service does not bring down the whole chain.
- **Pass the lane through every hop** (including queue boundaries): do not hard-code a cluster URL to get around lane routing, or traffic from different environments will mix.
- **Promote on SLIs, not on time**: connect the SLI query to the promotion gate and refuse promotion when the SLI is not met. "Wait 30 minutes, then add traffic" is a guess.
- **The edge does not trust external routing or correlation headers**: the gateway derives lane and routing keys from the **authenticated identity** and does not trust values from outside (otherwise anyone outside could forge a lane header and slip into the gradual rollout). It checks the shape of an incoming log-id and creates a new one if it is missing or malformed. Every later hop passes the log-id on unchanged.
- **Retries need idempotence**: each retry of a cross-service call or write can repeat its side effects, so writes must be idempotent.
- **High-risk changes** (money / permissions / data isolation / writes to a final state): once feature-risk-router has tagged them, do the scenario matrix and the drill that the high-risk resilience gate of `product-rd-workflow` asks for.

## Further reading

- The SKILL.md of the three skills (links above) + [`feature-risk-router`](../skills/feature-risk-router/SKILL.md)
- [Backend service development](backend-dev-handbook.md) (architecture inside a service)
- [Delivering features and refactors](feature-delivery-handbook.md)
