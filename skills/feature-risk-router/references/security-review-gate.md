# Security-Review Gate

Conduct rules for the **security-review gate label** in `feature-risk-router`. This is a router label, not a skill route; this repo does not define a CCL skill named security-review. This file owns the gate's **status** and **safety boundary** only; it does NOT define a security-audit method (no checklist, phase catalog, or report schema lives here — that is the method layer, owned by a dedicated security skill or a professional firm).

## Gate statuses (exactly one)

The security-review gate is in exactly one state. This router can never set `passed`.

- **not-applicable** — **change-triggered arm only**: `security posture unchanged` is recorded with every posture-change blocker ruled out (see "Co-applies" below). An explicit audit / threat-model / pentest request is never **not-applicable** — it is at least **pending-dedicated-review**.
- **pending-dedicated-review** — the gate applies and no accountable security owner has completed it. **The inline first-pass triage and any external-recipe run (e.g. `gstack-cso`) land HERE — this is the ceiling for anything this router can produce.**
- **passed** — set ONLY by a named accountable security owner or a professional review. Never set by the inline pass, by an external recipe's output, by model judgment, or by a risk acceptance.

## Delivery actions

Record the first-pass findings, residual risk and gate status. A triage stop reason limits the audit claim. It does not create a human approval for branch delivery.

- For each external write, identify the action and its actual effects. Honor restrictions in the request, governing repository contract and platform rules at the step they cover. A required dedicated pass before push holds the push. Approval required only before opening a PR holds that PR. Naming a reviewer for merge does not hold either step.
- Use the applicable skills to run local checks and obtain independent reviews yourself. Once they pass on the current candidate, continue authorized feature-branch pushes, PR creation and CI follow-up without waiting for a signature. A general local review condition does not require specialist approval. Continue unrelated work even when one step is held.
- Keep merge, release and exposure decisions separate. If a push itself deploys or exposes data, apply those gates before pushing. Stop Rules still apply. Shipping with a pending gate requires a separate recorded risk-owner decision where an exception is allowed. It leaves the status **pending-dedicated-review**. Neither triage nor a recipe can grant that exception or waive required approvals.

- When the requester is the only accountable person (`agent-context/session-policy.md` "The requester is the only accountable person"), the requester owns the launch risk decision. Do not invent a security owner or team. Name the held action and finish all other authorized work, including local reversible steps.

## Method ownership

Check for an applicable dedicated security skill and use it within the authorized scope and read-only limits. Report what it actually verified. Running a skill cannot confer independent approval. There is no ccl-owned security-audit *method*. The router owns only the gate's status and how the review is conducted safely.

- If an external security-review recipe is available in the current session (for example `gstack-cso` — **external / reference-only, not a CCL owner and not a pass authority**), use it as the supplemental operational method. Its output is method *evidence* that informs the gate; it does not by itself move the gate to `passed`, and its absence does not lower the bar.
- With no such recipe, the most you may run is a bounded read-only **first-pass triage** — OWASP-Top-10 / STRIDE used only as a lens to surface obvious questions and findings, not as a comprehensive method or coverage claim.

## The inline first-pass is triage-only, never a completed review

- For any case where the tag applies, the inline pass status is **pending-dedicated-review** (with `stop reason: dedicated security owner / professional review required` for an explicit audit / pentest / threat-model request, a sensitive or production system, a new trust boundary, or secret handling). It never satisfies the gate.
- Never emit "secure", "audit passed", or a standalone "no findings" as audit completeness from the inline pass. "No findings in a bounded first pass" is not "the system is secure."

## Read-only conduct — this router never runs exploit tests

Verify by code-tracing and guardrail inspection only. Never use a live exploit, real or production-like credentials, a destructive / privileged / irreversible action, or production mutation as verification — the same boundary as `testing-strategy`'s runtime auth-boundary rule. Production or production-like credentials and any production mutation are **always invalid** here, not merely "stop and confirm".

This router never conducts an exploit test itself. A genuine exploit test is a separate, dedicated exercise — generic "audit / pentest this" wording is **not** authorization for one. It may proceed only when routed to a dedicated security / `testing-strategy` owner AND with explicit current-turn authorization naming: target environment, synthetic tenant / account / credentials, allowed actions, a non-production / sandbox boundary, no real external side effects, rollback / stop conditions, and the responsible owner. Any missing field, or any production / production-like target, → stop.

## Subordinate to Stop Rules; co-applies with other tags

- The security-review gate **never de-escalates** another risk tag or a Stop Rule. If security / privacy assumptions, the identity model, external permissions, or local-verification authority are unclear, STOP and ask (per the router's Stop Rules) before treating any review gate as passed. The inline pass may only collect questions and evidence; it must not self-resolve the assumption.
- It **co-applies** with `permission-access`, `external-integration`, `release-ops`, and `ai-action`; those tags do not suppress it. The omit (`not-applicable`) path is for the **change-triggered arm only** — an explicit audit / threat-model / pentest request is never omitted. Mark the change-triggered arm `not-applicable` only after explicitly recording `security posture unchanged` and ruling out a new / altered trust boundary, untrusted-input surface, sensitive sink, auth / authorization semantics, data visibility, secret handling, hardening, or vulnerability-fix intent. It is the security-posture lens, not a duplicate of the per-surface tags.

## Finding shape and sub-routing

- Normalize every finding per the shared review-finding standard (`skill-extraction-workflow/references/review-finding-standards.md`): failure_path + impact + evidence + smallest_fix; reject speculation and noise.
- Sub-route depth to existing owners: test / proof evidence → `testing-strategy`; LLM / agent security → `llm-inference-integration`; release / rollout security → the platform owners; classifying a specific change's risk stays in `feature-risk-router`'s other tags.
