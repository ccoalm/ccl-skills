# Platform infrastructure: connectivity, observability, release and rollback

> **When to come here**: you want to know how services call each other, how to see what they do in production, how to release and roll back safely, or whether a release needs a gradual rollout and which gates it must pass.
>
> **Architecture inside a service (HTTP, RPC, database, queues) belongs to the backend architecture skill. What happens between services at run time belongs to the three platform skills on this page.**

## The three platform skills

| Skill | The question it answers |
|---|---|
| [`platform-service-connectivity`](../skills/platform-service-connectivity/SKILL.md) | How does a request reach another service safely, across service and environment boundaries? Mesh, service discovery, mTLS, retries, timeouts, circuit breaking, request budgets (how much time a request has left, retries included), routing traffic across environments (by lane, canary or shadow traffic; lanes are explained below), and the client and server middleware that propagates correlation IDs |
| [`platform-observability`](../skills/platform-observability/SKILL.md) | Can you see the change in production? Logs, metrics, distributed traces, links between logs and traces, dashboards, alerts, on-call, SLI/SLO, error budgets, which fields must be propagated, and which middleware must be wired in automatically |
| [`platform-release-engineering`](../skills/platform-release-engineering/SKILL.md) | Can the change go safely from build to live traffic, and can you take it back? Environments and lanes, gradual rollout, blue-green, mirror/shadow, promotion gates, the rollback playbook, secret distribution, dynamic and static config, image builds, multi-cluster and multi-region setups |

Before any release, [`feature-risk-router`](../skills/feature-risk-router/SKILL.md) sets the risk tags, says whether the release needs a gradual rollout, and names the gates that must run. It does not run them itself.

**Designing how releases work is a different job from shipping one:**

- How to roll out gradually, how to roll back, how to design promotion gates → `platform-release-engineering`
- Shipping this version: the release scope, the merge to main, the tag, the production build, the evidence from the pipeline, the handoff of long waits to a watcher (a read-only check with a time limit that follows a build or rollout), and the reset of dev, test and similar branches afterwards → [`release-coordination`](../skills/release-coordination/SKILL.md)
- Writing the launch document or release notes → [`release-doc-writer`](../skills/release-doc-writer/SKILL.md)

## Inside a service or between services

This is what people most often mix up. Use the chart to find the right skill:

```mermaid
flowchart TD
  Q["Your question"] --> D{"Is it about the inside of a service, or about what happens between services?"}
  D -->|"inside: layers, tables, how to use queues"| ARCH["software-architecture"]
  D -->|"between services"| W{"Which part?"}
  W -->|"reaching another service safely: discovery, mTLS, timeouts, retries, circuit breaking, request budget"| CONN["platform-service-connectivity"]
  W -->|"seeing the change in production: logs, metrics, traces, alerts, SLO"| OBS["platform-observability"]
  W -->|"increasing traffic safely and rolling back: gradual rollout, promotion gates, rollback, config"| REL["platform-release-engineering"]
```

For a contract that crosses languages, between services or between a service and a client, use `software-architecture`. The side whose boundary changes owns the contract.

## Releasing a change

| Step | What to do | Skill |
|---|---|---|
| Risk level | Set the risk tags and the required gates, and decide whether to roll out gradually | feature-risk-router |
| Connectivity | For a new service or call, set up discovery, mTLS, timeouts, retries, circuit breaking and the request budget | service-connectivity |
| Observability | Before launch, confirm that logs, metrics and traces are complete, key fields are propagated, and alerts and SLOs are in place | observability |
| Rollout | Decide on the environment or lane, the share of traffic, the promotion gates, the rollback plan and how config is distributed | release-engineering |
| Rollback | Pause or roll back as soon as a threshold is crossed, following the playbook | release-engineering |
| Shipping | Confirm the release scope, merge to main, tag, build for production, collect the evidence from the pipeline, reset dev, test and similar branches afterwards | release-coordination |
| Launch document | Write down the release scope, the list of changes and the verification evidence | release-doc-writer |

The chart shows the same path with the two gates that **stop the release**:

```mermaid
flowchart TD
  C["A change is about to launch"] --> G0["Set the risk level with feature-risk-router: tags, required gates, whether to roll out gradually"]
  G0 --> CONN["Connectivity: a new call gets discovery, mTLS, timeouts, retries, circuit breaking and a request budget"]
  CONN --> OBS{"Can you see it? Logs, metrics, traces, key fields propagated, alerts and SLO"}
  OBS -->|"no"| STOP1["Do not release what you cannot see"]
  OBS -->|"yes"| RB{"Is there a rollback plan?"}
  RB -->|"no"| STOP2["Do not start the rollout: without a way back, do not add traffic"]
  RB -->|"yes"| REL["Release: environment or lane → share of traffic → promotion gate (looks at SLIs, not at a timer) → config distribution"]
  REL --> MON{"Rollback threshold crossed?"}
  MON -->|"yes"| ROLL["Pause or roll back, following the playbook"]
  MON -->|"no"| DONE["Promote to full traffic"]
```

## What the platform already does for you

People go wrong here in two ways. Some build into a service what the platform already provides. Others assume that something is there when they have to declare it.

| Topic | How it works by default | What you do |
|---|---|---|
| Joining the mesh | **Every service is in it** unless it opts out. Pods get the sidecar automatically | To leave, say so explicitly and give a reason. Doing nothing does not keep you out |
| Encryption between services | **The mesh enforces mTLS**, and an application cannot turn it off | No plaintext HTTP or gRPC between services. Local development may skip the mesh, but build and staging pipelines always test with it |
| Service discovery | **There is no default.** The platform chooses one explicitly (a registry, native k8s or a mix) and writes it down | Use the one that was chosen; do not set up another |
| Logs, metrics and traces | **The framework wires them in.** A new service writes **no** observability boilerplate | If something is missing, add it to the framework, not to your own service |
| Sensitive information | Logs are redacted **when they are written**, not cleaned up after they are stored. Request headers that look like tokens are redacted by default | Remember that logs are kept. A secret that was logged once is leaked for good |
| Secrets | They come from the secret store, at deploy time or run time | **Never commit them to the source repository** |
| Build outputs | The same `source@commit + version` always gives the same image | In production, **never use a floating tag** (`latest`, a branch name). Use an immutable version or digest |
| Routine deployment | Declarative, through the control plane API or GitOps | Use `bash deploy.sh` only for the one-time bootstrap of a cluster. If a service still needs a script for routine releases, that is a risk for audit and rollback; mark it for migration |
| Rollback | Through **the same control plane** as a release: one command, back to a steady state within minutes | Go back to the last known good version (image digest + config snapshot). If you need a separate tool to roll back, something is wrong with how you release |
| High-impact changes | Approval is **part of the release path**, not a step before it. The deployment API does not run a production deployment, a schema migration, or a change to mesh policy or IAM without an approval record | Create the approval record first. It names the reviewers, the risk level, the rollback plan and the observability evidence they looked at |

> **What a lane is.** A lane is a labeled set of running instances that you can deploy to and route to separately. A request that carries a lane's label goes to that lane's instances. Each environment documents what happens when a service has no instances in that lane: the request falls back to another lane, or it fails with a 503 where the lane is mandatory, as for the safety of a canary. A canary lane gets either the requests that carry its label or a share of all traffic, and a shadow lane gets copies. So a lane is more than another name for an environment: traffic is routed across environments **by lane**, and **releases go out by lane**. A real platform has far more lanes than prod, staging and dev. Each developer's own lane, the lane for each test run, canary slices and shadow traffic are all lanes, and each has an owner and an expiry time.

These are only the rules that newcomers miss most. For all of them, read the Non-Negotiable Rules section in each skill's SKILL.md.

## Rules to follow

- **Do not release what you cannot see.** If observability is missing and you could not tell how the change behaves in production, do not let it through.
- **Plan the rollback before the gradual rollout.** Without a way back, do not start.
- **Keep dynamic and static config apart.** Static config is built into the image. Dynamic config comes from a config center and can change without a restart. If a default changes behavior, or if there is a migration, use `platform-release-engineering`.
- **Shrink the timeout at every hop.** The timeout of a downstream call, including its retries and backoff, is the time the caller has left minus a safety margin. No hop resets it to the full budget. Otherwise one slow service can bring down the whole chain.
- **Propagate the lane through every hop**, including queues. Do not hard-code a cluster URL to get around lane routing, or traffic from different environments will mix.
- **Promote on SLIs, not on a timer.** Connect the SLI query to the promotion gate, and refuse to promote when the SLI is not met. "Wait 30 minutes, then add traffic" is a guess.
- **At the edge, do not trust routing or correlation headers from outside.** The gateway derives lane and routing keys from the **authenticated identity**. Otherwise anyone could forge a lane header and send themselves into a gradual rollout. It checks the format of an incoming log-id, the correlation ID of the platform, and creates a new one if it is missing or malformed. Every later hop propagates the log-id unchanged.
- **Retries need idempotence.** Each retry of a call or write to another service can repeat its side effects, so writes must be idempotent.
- **For high-risk changes** (money, permissions, data isolation, writes that set a final state), first run `feature-risk-router` to get the risk tags. Then write the scenario matrix and run the drill that the high-risk resilience gate of `product-rd-workflow` asks for.

## Further reading

- The SKILL.md of the three skills above and [`feature-risk-router`](../skills/feature-risk-router/SKILL.md)
- [Backend service development](backend-dev-handbook.md) (architecture inside a service)
- [Delivering features and refactors](feature-delivery-handbook.md)
