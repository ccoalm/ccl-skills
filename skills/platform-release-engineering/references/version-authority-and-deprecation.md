# Version authority and deprecation timing

This page holds the two cross-repo version decisions that the `## Decision Points` one-liners
route here. `product-rd-workflow`'s spec/repo-contract sync gate cross-refs this;
this skill owns the layered version model and the rollout-timing decision.

## Cross-repo integration layer: deploy repo vs dedicated integration repo

Keep ONE authoritative source of version combinations per system. It may encode scoped combinations (per env/region/channel/ring, e.g. during canary/blue-green/staged rollback), but not duplicated manifest copies per env/region/branch. Add a cross-stack e2e gate that **resolves versions from that manifest**. With test versions that are written by hand or overridden by CI, the manifest is authoritative in name only.

By default, co-locate both with the rollout owner, usually in the deploy repo. The contract/spec repo stays free of manifest churn; a read-only contract→combination pointer is fine there. Roll the manifest back **in lockstep** with deploy config, or later e2e/audit validates a phantom combination. Even co-located, keep the version manifest and the env/deploy config in separate areas: each is the truth about something different.

Split out a dedicated integration/meta repo when ANY of these triggers fires:

- the e2e combination matrix (old↔new, N-1) gets heavy;
- the integration cadence diverges from deploy;
- the manifest needs independent versioning;
- co-location would force cross-stack contributors into the deploy repo's sensitive access scope;
- external consumers (SDK / downstream / customer deploys / audit) must read the authoritative version combinations;
- audit, cross-org or supply-chain governance needs an isolated owner.

## "Where the version number lives across repos" (version-authority layering)

Version management is layered. Each layer has one owner and one change mode:

1. **Contract version:** the tag. It is immutable; versions accumulate.
2. **Version combination:** the manifest. It holds the current state and is updated in place.
3. **Consumer pin:** the dependency declaration. It holds the current state.
4. **Repo-local agent contract:** `AGENTS.md`. It holds version-independent rules and a pointer to the authority. It **must not copy the authoritative current pin**, which drifts on the next bump.

There is one narrow exception. **Non-normative historical artifacts** (audit / release-note) and **generated artifacts with a checked generation source** MAY inline a version, labeled `generated/as-of <authority> @ <ref/date>` with its owner and its refresh/generation path. But if anything consumes the artifact for a **current** decision, it must resolve the authority at use-time or pass a freshness gate (source ref + generation command + owner + max-age/refresh + CI check). The exception is not a license to copy the current pin into any doc and call it a snapshot. `product-rd-workflow`'s spec/repo-contract sync gate cross-refs this.

**Current-state layers need a standing drift check, not same-batch discipline.** Immutable tags do not *drift*. The only layers that do are the `update-in-place` layers above (the combination manifest and consumer pins) and any agent/human status doc that restates them. "Update it in the same delivery batch" is a discipline rule that silently fails across sessions and teams: components move on, while the manifest or status doc keeps asserting an old combination. For example, a status doc still names an old contract version as "what mainline tracks" long after mainline advanced.

Do not rely on an agent or person remembering to reconcile. For a manifest/status doc that is **decision-bearing across components, repos, lanes, or external consumers**, add a **standing mechanical drift check**: a CI/script fitness function, whose mechanics `testing-strategy` owns. A tiny single-repo doc that is barely more than a local lockfile can use a lighter local script or defer the gate.
  - **The gate is only decidable if the doc TYPES each value.** Otherwise it cannot tell intentional lag from staleness, and it will flag legitimate `stable` lag.
    - A *verified-combination pin* (e.g. `stable`) MAY lag head by design. That is **not drift**.
    - A *"current / latest / tracks-head" claim* MUST equal reality. Staleness there **is** drift.
    - Each value declares its authority target: which component `VERSION` / conformance pin it must match. Prefer **deriving** the "current/tracks" claims over writing them by hand. A hand-maintained current value without a declared type/authority is itself a finding.
  - **The check resolves each pin against its declared authority and emits explicit verdicts:** `match`, `drift`, `unresolvable` (deleted-or-moved ref, auth/network), `non-immutable-pin` (a branch where a tag/SHA was required) or `circular-authority` (the "authority" is the same doc being checked).
    - Only `drift` and `non-immutable-pin` block.
    - `unresolvable` is a flake/triage signal, **not** automatically drift: a transport failure must not block a good release.
    - `circular-authority` **fails loudly** and never self-passes.

  This is the enforcement mechanism for the layered model. "Must not copy the pin" removes copies; the typed drift check catches the remaining current-state layer mechanically instead of relying on memory.

## "When can the producer drop an old contract version?" (deprecation timing for consumers you don't control)

A consumer whose upgrade you do **not** control synchronously (a store-reviewed mobile app, an externally distributed SDK, a customer-deployed service) does not upgrade on the producer's deploy schedule. So the backward-compatibility hold for its pinned version must key off a **real adoption/telemetry signal** (observed traffic on the old pin, store-adoption metric, consumer ack), not a date the producer picked for convenience.

A `stale-after <date>` field is only a **placeholder** until that signal exists. It says "revisit by this date"; it does not authorize dropping the old version. Sunsetting on the placeholder date alone, before adoption data shows the lagging consumers have moved, breaks live clients you cannot hotfix. Hold the old version, instrument old-pin usage, and let the signal (not the calendar) close the window.

But lack of a signal is **not** a license for an unowned indefinite hold either. If no reliable adoption signal can be obtained, the sunset still proceeds through an explicit EOL decision, which includes:

- documented consumer notice/outreach;
- a minimum support window;
- owner risk acceptance;
- a rollback/kill-switch plan; and
- the best available proxy evidence (store-release/adoption, SDK version telemetry, customer ack, or a contractual deprecation policy).

testing-strategy's "approved compatibility window" owns the contract-test side; this skill owns the rollout-timing decision.
