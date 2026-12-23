# Platform infrastructure (connectivity · observability · release and rollback)

> **When to come here**: how services call each other, how to observe them, how to release and roll back safely, and whether a release needs a gradual rollout and which gates it passes. Three platform skills, plus the risk gate that cuts across them.
>
> The boundary in one sentence: **architecture inside a service (HTTP/RPC/DB/queues) belongs to the backend architecture skill; the runtime between services (connectivity / observability / release) belongs to the platform skills.**

## What each of the three skills owns

| Skill | The question it owns |
|---|---|
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | How does a request reach another service safely, across services and environments: mesh, service discovery, mTLS, retries/timeouts/circuit breaking, request budgets, traffic shaping across environments (lane/canary/shadow), client and server middleware that propagates correlation |
| [`platform-observability`](../skills/platform-observability/SKILL.md) | Is the change visible in production: logs, metrics, distributed traces, linking logs and traces, dashboards, alerts, on-call, SLI/SLO, error budgets; which fields must be passed through and which middleware must be connected automatically |
| [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | Can the change go safely from build to traffic, and come back when something goes wrong: environment/lane matrix, gradual rollout, blue-green, mirror/shadow, promotion gates, rollback playbook, secret distribution, dynamic and static config, image builds, several clusters or regions |

The gate that cuts across: [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) decides the risk tags before a release, whether it needs a gradual rollout, and which gates must run. It names the gates; it does not run them.

**The "mechanism" of releasing and "this one release" have two owners**:

- How to roll out gradually, how to roll back, how to design promotion gates → `platform-release-engineering`
- Really shipping this version (release scope, merge to main, tag, production build, pipeline evidence, handoff to the watcher, reset afterwards) → [`release-coordination`](../skills/release-coordination/SKILL.md)
- The text of the launch document or release notes → [`release-doc-writer`](../skills/release-doc-writer/SKILL.md)

## The boundary: what belongs to the platform, what to service architecture

"Inside a service" and "between services" are mixed up most often. Find the owner with this chart:

```mermaid
flowchart TD
  Q["A question"] --> D{"Inside a service, or the runtime between services?"}
  D -->|"inside: layers / DB tables / how to use queues"| ARCH["software-architecture"]
  D -->|"between services"| W{"Which side?"}
  W -->|"how to reach another service safely: discovery / mTLS / timeout, retry, circuit breaking / request budget"| CONN["platform-service-connectivity"]
  W -->|"is the change visible in production: logs / metrics / traces / alerts / SLO"| OBS["platform-observability"]
  W -->|"can traffic grow safely and come back: gradual rollout / promotion gates / rollback / config"| REL["platform-release-engineering"]
```

Contracts across languages: route to the architecture skill on the side whose boundary changes.

## The flow at a glance (releasing a change)

| Stage | What to do | Owner |
|---|---|---|
| Risk level | Risk tags + required gates + gradual rollout or not | feature-risk-router |
| Connectivity | A new service or call: discovery, mTLS, timeout/retry/circuit breaking, request budget | service-connectivity |
| Observability | Before launch, confirm that logs/metrics/traces are complete, key fields are passed through, and alerts and SLOs are in place | observability |
| Rollout | Environment/lane, rollout share, promotion gates, rollback plan, config distribution | release-engineering |
| Rollback | Pause or roll back as soon as a threshold is hit, following the playbook | release-engineering |
| Shipping | Confirm the release scope, merge to main, tag, production build, pipeline evidence, reset afterwards | release-coordination |
| Launch document | Release scope, list of changes and verification evidence, written down | release-doc-writer |

The table is a linear order. The chart below shows the two **blocking gates** (no observability, no release; the rollback plan comes before the gradual rollout):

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

There are two common misunderstandings: building again inside a service what the platform already provides, or the reverse, assuming that something "should be there" when it has to be declared.

| What | The default | What you do |
|---|---|---|
| Is a service in the mesh? | **Yes, by default** (opt-out, not opt-in); pods get the sidecar automatically | To leave it, state it explicitly with a reason; doing nothing does not keep you out |
| Encryption between services | **The mesh enforces mTLS**; an application cannot turn it off | No plaintext HTTP/gRPC between services. Local development may skip the mesh, but build and staging paths always test with it |
| How service discovery works | **There is no default**: the platform explicitly chooses one and writes it down (registry / native k8s / a mix) | Use the one that was chosen; do not start your own |
| Logs / metrics / traces | **The framework connects them by default**; a new service writes **zero** lines of observability boilerplate | If something is missing, add it to the framework, not to your own service |
| Sensitive information | Logs are masked **at the moment they are emitted**, not cleaned after storage | Logs are durable; a secret that has been emitted is leaked forever. Token-like request headers are masked by default |
| Where secrets come from | From the secret store, at deploy time or run time | **Never commit them to the source repository** |
| Build outputs | The same `source@commit + version` → the same image | Production **uses no floating tag** (`latest`, a branch name); use an immutable version or digest |
| Everyday deployment | The declarative path (control plane API or GitOps) | `bash deploy.sh` is allowed only for the one-time bootstrap of a cluster. A service whose everyday release still relies on a script is an audit and rollback risk; mark it for migration |
| Rollback | **The same control plane** as a forward release: one command, back to a steady state in minutes | The target is the last known good version (image digest + config snapshot). If you need a separate rollback tool, the model itself has a problem |
| High-impact changes | The approval record is **part of the release path**, not a step before it | For production deployments, schema migrations, mesh policy and IAM changes, the deployment interface requires an approval record first (with reviewers, risk level, rollback plan and the observability evidence that was checked) |

> A `lane` is not just "another name for an environment". It is **the standard primitive for routing across environments**, and **the unit of release**. A real platform runs far more lanes than prod / staging / dev: a development lane per person, a lane per test run, canary slices and shadow traffic are all lanes, each with an owner and an expiry time.

The table shows the parts of the three skills' non-negotiable rules that newcomers miss most, not all of them. The full set is in the Non-Negotiable Rules section of each SKILL.md.

## Key discipline

- **A change must be visible before it is released**: without observability (you cannot see how the change behaves in production), do not let it through.
- **The rollback plan comes before the gradual rollout**: without a way back, no gradual rollout.
- **Keep dynamic and static config apart**: a default that changes behavior, or a migration, goes through release-engineering.
- **Timeout budgets shrink along the call chain**: upstream timeout = the caller's deadline − a safety margin, shorter the further downstream, to prevent an avalanche.
- **The lane goes through every hop** (including queue boundaries): do not hard-code a cluster URL to get around lane routing, or traffic from different environments mixes.
- **Promotion looks at SLIs, not at time**: connect the SLI query to the promotion gate and refuse promotion when it is not met; "wait 30 minutes, then add traffic" is a guess.
- **The edge does not trust external routing or correlation headers**: the gateway derives and checks lane and log-id from the **authenticated identity** and does not trust values from outside (otherwise anyone can forge a lane header and slip into the gradual rollout). The log-id is created at the edge and passed through unchanged.
- **Retries need idempotence**: a retried cross-service call or write multiplies repeated side effects, so writes must be idempotent.
- **High-risk changes** (money / permissions / data isolation / writes to a final state): once feature-risk-router has tagged them, follow the high-risk resilience gate of `product-rd-workflow` through the scenario matrix and the drill.

## Further reading

- The SKILL.md of the three skills (links above) + [`feature-risk-router`](../skills/feature-risk-router/SKILL.md)
- [Backend service development](backend-dev-handbook.md) (architecture inside a service)
- [Building a requirement, adding a feature, refactoring](feature-delivery-handbook.md)
