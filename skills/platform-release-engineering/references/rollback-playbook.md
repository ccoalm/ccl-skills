# Rollback Playbook

## Rollback by strategy

| Rollout strategy | Rollback mechanism | Time to steady |
|---|---|---|
| Canary (traffic-shift) | Set canary weight to 0; drain | 30s - 2 min (mesh propagation) |
| Blue-green | Switch Service selector / VirtualService destination back | seconds |
| Rolling update | Re-deploy previous image digest | minutes (per-pod replacement) |
| In-place mesh policy | Re-apply previous policy YAML | seconds |
| Config-center flip | Set value back | < 1s (push update) |
| Static config in image | Re-deploy with previous image | minutes |

Choose strategy with rollback in mind. A 2-hour rolling update means a 2-hour rollback.

## The rollback command

```
plat rollback --service=<svc> [--to-version=<v>]
```

Without `--to-version`, rolls to the most recently promoted known-good version (the one that ran before the current).

Behavior:
1. Fetch previous known-good image digest from audit log.
2. Initiate the same workflow as a forward deploy, but with the previous digest.
3. Skip review for rollback (it's restoring known state) — unless the rollback target is itself in a known-bad list (e.g. an old version with a CVE).
4. Wait for steady state; verify with smoke probes.
5. Log the rollback event.

## What "previous known-good" means

A version is "known-good" if:
- It was promoted to 100% traffic for at least N hours without abort.
- No P0/P1 incidents attributed to it during that window.

The audit log filters versions by this. Don't naively pick "the version before this one"; that version might be the one that caused yesterday's incident.

## Data migration rollback

Data migrations are the hard case. Three patterns:

### Pattern 1: Forward-compatible (preferred)

Schema changes are designed so old code can read new schema and new code can read old schema. Then:
- Step 1: deploy schema migration.
- Step 2: deploy code that uses new schema.
- Rollback: revert code only; schema stays. Data is intact.

This is the default for non-emergency migrations. Examples:
- Adding a column with a default → forward-compatible.
- Adding a new table → forward-compatible.
- Renaming a column → NOT forward-compatible directly; do "add new + dual-write + cut over + drop old" over multiple releases.

### Pattern 2: Backward-replayable

Schema changes ship with a forward migration AND a back migration. If you must roll back:
- Run the back migration.
- Revert code.

This is dangerous for migrations that drop columns or merge tables (data loss). Use only when forward-compatibility is impossible.

### Pattern 3: Soft-launched migration

The migration is gated by a config flag. Rollback flips the flag without touching schema.
- Slow to clean up old paths.
- Safe rollback.
- Best for migrations of frequently-changing or risky tables.

## Rollback for mesh policy

VirtualService changes propagate via mesh control plane. Rollback:
- Revert the YAML.
- Mesh reloads (seconds).
- In-flight requests handled by old policy until next conn refresh.

For breaking mesh changes (mTLS trust domain), rollback may require coordinated steps across multiple namespaces. Document the order.

## Rollback for secrets

Secrets that have been rotated cannot be un-rotated (old secret is invalidated at source). If a rotation causes outage:
- Old secret is dead.
- Either: roll forward (deploy code that uses new secret).
- Or: rotate again to a third value, deploy code accepting both.

Plan rotation with rollback in mind: keep N-1 valid for a grace period.

## Drill schedule

A rollback path is not real until you've used it. Schedule:

- **Per-quarter**: pick one non-critical service, deploy a no-op change, rollback through the production path. Time the rollback. Note any manual steps that should be automated.
- **Per-major-platform-change**: any change to the rollback mechanism itself (control plane, mesh, registry) triggers a drill on a sample service.
- **Per-incident-postmortem**: if rollback failed or was slow during an incident, mandate a drill on a similar service within 30 days.

If you cannot drill rollback, you cannot rely on rollback.

## Incident-time rollback decision tree

```
P0 incident, suspected cause: recent deploy
   │
   ▼
Was the change pure code / config? ───── yes ──► rollback first, investigate after
   │ no
   ▼
Was the change a data migration? ────── yes ──► consult forward-compatibility pattern;
   │                                          rollback may be unsafe; consider roll-forward fix
   │
   ▼
Was the change mesh / IAM / secret? ─── yes ──► follow per-domain rollback playbook;
                                                may require coordinated steps
```

Rule of thumb: if rollback is safe and the issue is severe, roll back. Investigation can happen with traffic restored.

## What goes wrong

- Audit log doesn't record digest, only tag → rolling back to "tag" pulls the new image again. Always record digest.
- Previous version's image evicted from registry → rollback target unavailable. Retain at least last 10 deployed digests for every prod service.
- Rollback runs but skips the canary-check task → if the previous version had a latent bug, you deploy it blind. Still run smoke probes after rollback.
- Mesh propagation slower than expected → rollback "succeeded" but some pods still see old policy. Verify via mesh access logs, not just control plane.
- Database migration not forward-compatible → code rolled back but DB now ahead. Service may crash on read. Plan migrations with this in mind.

## Worker-pool drain and orphan reconciliation (R13)

- **Scope & default.** A pool that runs in-flight work — CI/build runners, queue/stream consumers, long-task workers — must be **drained before** a disruptive change (restart, replacement, scale-down of a busy instance, or any reconfig the tool does not document as in-flight-safe). Disrupting a busy pool **aborts or orphans** the work in flight: aborted units surface as spurious failures; orphaned units wedge in a `running`/locked/leased state until a timeout, blocking everything queued behind them. This is the operator-side companion to a service draining its own requests on shutdown — handler bodies (`preStop` hook contents, in-process signal handling) are owned by the service-architecture skills; here you operate the pool and choose the timeouts.
- **Drain = fence admission, then wait under a bounded deadline, then act** — via the tool's graceful path, not a hard kill, verifying each step:
  - Fence admission and confirm it held: cordon/disable the instance, pause queue assignment / autoscaler / coordinator polling, and verify **no new work is admitted after the fence timestamp**. "Stop accepting new work" that is not verified can wait forever while another controller keeps assigning.
  - Wait for in-flight work under a **bounded deadline** using the tool's graceful signal: gitlab-runner `SIGQUIT` ("stop accepting new builds; exit when running builds finish") versus `SIGTERM`/`SIGINT` or a plain container `stop`/`restart`, which "abort all running builds"; k8s rolling restart with a `preStop` drain hook and `terminationGracePeriodSeconds` ≥ the expected longest unit; a consumer group that finishes in-flight messages before exiting. A unit exceeding the deadline is **stuck → triage it**; do not wait unboundedly, and do not silently kill it. `killall`/`pkill` are not graceful — sub-process signals are mishandled for shell/container executors.
  - Fence old↔new so a replacement cannot double-run a unit whose lease/heartbeat lapsed during shutdown (single-writer: lease+epoch, compare-and-set completion, or idempotent commit).
- **"The tool reloads config live" is a per-option claim to verify against the tool's own docs, not a blanket assumption.** A pool may re-read its config file periodically yet not re-apply a given field to already-running work without disruption, or apply it only to future scheduling (e.g. a concurrency-limit change). Verify the specific field is hot-reload-safe before editing it on a busy pool; otherwise drain first.
- **Reconcile after disruption — but prove orphaned and prove safe-to-retry first** (blanket cancel+retry is data-loss-unsafe):
  - Before cancelling, prove the unit is actually orphaned, not merely slow: last-heartbeat age, lease owner, attempt id, worker liveness, log progress. A slow heartbeat / delayed coordinator / partition can make a live job look stuck — cancelling it loses work.
  - Before retrying, require idempotency or fencing: the old attempt may have committed external side effects (deploy, publish, artifact upload, irreversible message) and only lost its status update — blind retry duplicates them. Use an attempt id / dedup key / durable finality marker; when finality is **unknown**, escalate to an operator decision rather than auto-retry.
  - Recurring orphans of the same shape across changes are a **runbook gap, not bad luck** — add the drain/fence step to the procedure instead of normalizing manual retries.
- **Applicability & break-glass** (drain-first is the default, not a universal):
  - A single shared / non-drainable pool may have no graceful signal, or pausing it would block the whole org. Prefer adding temporary capacity, shifting work to another pool, or scope-disabling only the affected tag/project; otherwise get explicit sign-off that the change accepts in-flight job loss.
  - An emergency hard kill (runner holding leaked credentials, corrupting state, or blocking a P0 fix) is an **explicit, approved, recorded** exception, not the routine path: capture the in-flight inventory, stop admission if at all possible, snapshot logs/state, kill with a named approver, mark affected units **unknown-finality**, and reconcile conservatively per the idempotency rule above.
- For a disruptive change to a job-executing worker pool (R13): evidence that admission was fenced (no new work admitted after the fence timestamp), that in-flight work reached zero within the drain deadline (or that the break-glass exception was approved and recorded with affected units marked unknown-finality), that stuck units were triaged, and that any retry of orphaned units passed the freshness + idempotency check.
