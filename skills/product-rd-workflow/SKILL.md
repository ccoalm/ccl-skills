---
name: product-rd-workflow
description: "加新功能 / 新需求怎么做 / 技术方案 / 选型 / 可行性与工作量评估 / 项目分析 / 多阶段重构 / 推倒重来 / 重新开发 / 完全重新开始 / 清除代码重来 / redo from scratch / 继续之前的重构或开发 / 方案通过开始实现 / 功能下线 / spec·PRD 内容写错要改对 → 端到端研发流程入口：分类、方案、实现 gate、跨端统筹，以及没有对应语言技能时的服务边界。end-to-end product R&D router."
---

# Product R&D Workflow

A summary here never narrows its reference, and naming a reference or an owner is not loading it.

## Entry

- **Entry precedence.** For any product idea, feature delivery, release, cross-cutting refactor, or restart/redo of an in-flight delivery, invoke this workflow first. A named stack/execution skill, or a process skill (brainstorm, plan-writing, TDD) suggested by any prompt, package or listing, does not replace this entry or waive a gate not already covered; only a host-authored preflight runs first. Call such a skill inside the stage it serves; an external one never becomes a required gate or blocks delivery. An opt-out must be stated as one. **Precedence order:** explicit user instruction > this workflow's stage/gate ownership > optional-package defaults.
- **Go straight to the owning skill instead** for a narrow stack fix or diff review, a security-only audit, a single-symptom defect (→ `defect-diagnosis`), a retro or skill-edit question (→ `skill-extraction-workflow`), or a process skill the user names as the primary action, returning here when it hands off to a delivery stage. Before implementing, a narrow fix on step 4's shared-gate surfaces, wherever they live, re-enters that rule.
- **Restart/redo**: re-classify and re-establish the plan; "重来" discards code, not the design/spec, unless the user opts out of the design.
- **Implementation entry / re-entry gate (active plan/spec required by default).** "Start development" first establishes the current specs, plans or task docs (read back or just produced, checked against reality), then codes against them. Only an unmerged plan/spec on the active delivery branch is the baseline; anything else needs recorded user selection. A bare "continue" is not a waiver: context summaries, compacted memory, and previous-response residue are not establishment. Resumed workers re-verify the plan before editing.
  - Before the **first implementation edit**, record the implementation boundary: baseline, scope, owners loaded in-session, and every pre-code gate triggered or `not-applicable` with a reason. **Load `references/implementation-entry-reentry-gate.md` first**: every owner-naming field follows its invoke bar — delegation being plausible at all loads `multi-agent-delegation`, including when you record `local`. Reaching the first implementation edit without this boundary record is a process defect. At closeout, walk the same file's §Closeout Backstop: a triggered owner that was never loaded keeps the slice incomplete until its post-hoc audit is recorded.
- **Concurrent sessions** on one repository: one worktree and branch each before any edit (`worktree-isolation`).

**Continuation-proposal output contract (session-wide for product delivery).** Use `proposed-next: <action and scope>` for a next action, `proposed-next: none — status only` for a status-only handoff, or `proposed-next: done — <evidence>` once every task is finished with no decision pending and nothing running. A missing, repeated, or conflicting marker triggers intent recovery, not a stop. Markers never grant authority.

## Workflow

At each stage boundary, walk `references/delivery-lifecycle.md` §Stage-Entry State Checklist. When 2+ slices look independent or work goes to a worker, load `multi-agent-delegation`: it decides serial or parallel and owns worker verification.

1. Classify the work.
   - **Diagnostic spec-match baseline gate**: when a request combines a diagnostic verb with a spec-match semantic, do NOT treat the user's single-utterance description as the authoritative spec — identify and record the evaluation baseline source before any judgment or change (`references/diagnostic-spec-match-gate.md`).
   - `feature-risk-router` is required for permission/access, money/quota, write-finality, data migration, cross-service API contract, AI inference/evaluation, release-ops, or unclear risk or verification scope.
   - Product shaping records an acceptance-coverage matrix: one point per independently-failable behavior or risk, each with an observable check (`references/delivery-lifecycle.md` §Product Shaping Checklist).
   - High-risk resilience gating: when a feature touches money, billing, quota, permissions, tenant/user data isolation, privacy, high-impact AI answers, write-finality risk, repeated submission, async job finality, or incident explanation, require an explicit resilience gate before implementation or launch (load `references/high-risk-resilience-gates.md`, also for a failure in these classes); product defines the visible degradation or refusal before engineering ships it.

2. Route responsibilities.
   - Product requirement artifacts: route clarification to `requirement-intent`, current-state evidence to `requirement-baseline`, scope to `requirement-scope`, and Ready-only PRD assembly to `requirement-doc-writer`; this workflow owns the `PRD Ready` / `PRD Not Ready` verdict, which "只写个 PRD / 不走流程" still needs; load `references/stage-classify-and-route.md` §Workflow step 1 before issuing it.
   - For research groundwork behind a selection or assessment decision, call `multi-perspective-research`; the verdict stays here.
   - Architecture: a backend design must load `software-architecture` before drafting.
   - Development routing: `app-cross-platform-dev` (Flutter, React Native, iOS, Android), `miniapp-product-dev`, `web-react-dev`, `go-microservice-dev`, `python-service-dev`, `nodejs-service-dev`, plus `typescript-dev` for any TypeScript. `terminal-cli-dev` owns terminal/TUI surfaces and the command/subcommand/flag/help contract, even when nothing is rendered; other CLI/tooling work must go to the service skill for its language (Go, Python, Node.js), and to `terminal-cli-dev` when there is none.

3. Plan and design; depth scales to risk. Before a multi-step plan, design, task breakdown or the first implementation edit, load `references/stage-plan-and-design.md`.
   - **Technical design gate.** Work that spans repositories, or 2+ accountable teams, deployable clients or contract/API consumers, or has an external contract/API consumer, or is high-risk per High-risk resilience gating, gets a review-altitude technical design before the task breakdown or code: contract impact, rejected alternatives, failure modes and high-risk handling. Exemption needs a short risk inventory; unknown consumer or risk scope escalates to `feature-risk-router`.
   - **Owner-dispatch firing gate (non-exempt multi-owner designs only):** the complete owner set is recorded as an owner-dispatch map that gates **the START of design-substance production, not only design completion** — build it and load its owners BEFORE drafting any design doc / test plan / architecture decision, and re-confirm it before the first implementation edit (`references/dispatch-owner-skills.md`).
   - Load `references/design-review-gate-mechanics.md` before the design's independent review, before merging a triggered diff, and after any post-review change, tests/docs included, which triggers a full-scope rerun. Required human sign-off comes before merge/launch, never before implementation. Explicit stricter rules still bind. **Mechanism-operability check** fires whenever the design proposes new mechanical enforcement or verification machinery, **and again when a landing withdraws or downgrades the evidentiary claim an existing mechanism rests on**: load it before either.
   - **Spec / repo-contract sync gate**: a changed stable boundary updates its spec, ADR or `AGENTS.md` in the same slice. Load `references/sync-spec-repo-contract.md` before any edit to those documents, and whenever the slice touches any upstream-owned value set or asserts the upstream is silent; cite the access-controlled pointer + revision, not the copied value.

4. Enforce quality gates.
   - Before the first implementation edit, a complete/fixed/passing claim, commit, push or merge request, load `references/stage-quality-and-landing.md`.
   - Never mark work complete because a workaround hides the issue; never delete, skip, or weaken a failing test to pass; never fabricate verification, review status, or links.
   - For behavior changes, test-case-first is the default gate: write the test case before implementation, map it to a layer and command, and run it RED before coding; if code changed first, stop, add the missing test-case register, and do not claim TDD. Every code change runs at least one relevant test layer before completion; behavior-neutral changes record `not applicable: behavior-neutral/docs/config-only`.
   - For behavior-changing delivery, or one claiming the refactor/mechanical exemption, functional completeness and structural minimality are independent gates and gaps block `complete`: load `references/implementation-completeness-and-minimality.md` before implementation and again before a completion claim.
   - Before coding any visible UI change, load `references/design-routing-and-readiness.md` and its canonical `../product-ui-ux-design/references/delivery-contract.md`; create the full Design brief or valid low-risk copy-only record and obtain Test Phase 0. Non-rendered client changes record `visible surface: no` and the reason.
   - Never claim complete, fixed, or passing without fresh evidence from the current turn — load `references/delivery-lifecycle.md` §Completion Evidence Gate before that claim or any independent review; external review is the backstop for what the audit missed, never its substitute.
   - After code/test edits, deep self-review in the main agent, then invoke `code-review` automatically before completion. Timeout, empty, or inconclusive review stays pending, never passed.
   - For product/spec normalization, standards-to-health-gate work, or any change to a shared deterministic gate/verifier or to shared or cross-repo contract, status, version, release or compatibility semantics, this workflow classifies the artifact before implementation, then routes it through `feature-risk-router`'s `shared-gate` decision before shared push or merge (`references/shared-gate-artifact-classification.md`).
   - Before sharing, publishing, syncing, committing, or opening a merge request for a deliverable doc (any human-readable artifact for another reader), run `tighten-doc` on it this turn with a one-line evidence note, or record a user-directed or blocker waiver.
   - Every landing label, MR-ready included, needs matching evidence; a required gate passes only at `success`, `not-applicable`, or `not-required`. Merge, push to the default branch and cleanup need the user's explicit merge instruction, never risk acceptance or an open merge request (`worktree-isolation`).

5. Close the loop: lessons go to `skill-extraction-workflow`, then the gate below.

### Pre-Final Continuation Gate

Run this gate before finalizing a product R&D turn after any delivery slice lands, on any explicit continuation request, and on every reply step 6 covers. Load `references/pre-final-continuation-gate.md` (full text) before confirming a landing, continuing a slice, calling a deferral terminal, or stopping with work or evidence outstanding.

1. Confirm the landing state from real evidence (remote sync, merge request, CI, review status, status-doc sync, dirty worktree) before reading any document; for the remote-backed default, fetch/update the target ref from its remote immediately before classifying the slice landed. Content equivalence never proves a slice landed. No landing claim, no landing check.
2. Derive the next slice from the status source, acceptance items or the user's instruction, after reconciling that source with step 1; repair a contradicted source first, and never derive from it or from a git-log/grep scan.
   - **Deferred-evidence continuation check (`DFE-CONT`).** When real/runtime evidence is due yet deferred, blocked, skipped, or replaced by local/mock verification: Report deferred real evidence as `interim`, never complete. Only a cited **non-agent** anchor makes the substitution terminal, never agent-written status text. While it is outstanding, never continue past the pending gate or add verifier/test hardening only because it is missing.
   - **Affirmative-assent binding rule**: load `references/pre-final-continuation-gate.md` §Assent binding when recovering a short reply; self-classifying the reply or marker away is never an exit from carrying out an already-clear request.
3. Continue an owned, verifiable, low-risk slice within authority. Necessary fixes, tests and review inherit task authorization. Small tests and routine development/test-environment operations use configured access directly: no per-run approval or invented cost cap; explicit user limits and high-impact boundaries still govern.
4. Stop only for an explicit stop/pause instruction, a user-requested status-only answer, a concrete blocker for the affected action, or no safe authorized work remains. Block materially differing viable approaches (none dominant-and-reversible) and a fix lacking evidenced cause. With one dominant reversible approach and no applicable stop condition, do not stop at a recommendation: deliver a tested reviewable draft. **Scope each blocker to its dependent action or claim.** An unproven cause blocks the speculative patch, not available diagnosis. Before ending, do available in-scope diagnosis, remediation or independent work, and poll any finite step you started to its result, never reporting it as running. Quality-gate failures require diagnosis and available related behavior-preserving cleanup before escalation (`references/refactoring-discipline.md`). Never bypass the blocked gate, invent a pass, widen scope or add unrelated hardening.
5. If stopping, state the concrete stop reason and the exact evidence checked. Do not send a completion-only, solved, fixed, or fully-closed final response after a merge/sync while a required review/challenge is pending or inconclusive; report interim or blocked with the next unblock step. Ask one concise question only for ambiguity or missing authority.
6. Every user reply immediately following an assistant message that states or implies a next action requires a visible `continuing:` or `blocked:` outcome before finalizing: on its own line, `continuing: <action and scope>`, executed in the same turn, or `blocked: <action and scope> — <specific blocker>` when no authorized work can proceed; `proposed-next:` never replaces it. An explicit continuation request needs the same line. For short assent, if the original proposal cannot be recovered verbatim, select `blocked:` and ask.

### Feature Deprecation

For a sunset, downscoped or replaced feature, load `references/feature-deprecation-cascade.md` before any TC status change, TC/test/code deletion or `complete` label, and run its cascade in order. A deprecation slice is `complete` only when steps 2–7 each have evidence.

## Load When

| Before or when | Load from `references/` |
| --- | --- |
| "分析项目", "review this repository/codebase", even after a setup step; before deep reading or fixes: this workflow owns the whole assessment, a stack skill one row | `stage-classify-and-route.md` §Existing Project Assessment |
| Quality program or baseline (before any refactor), AI/algorithm launch, developer-facing surface, tips, nudges, release notes or update notices, changed upstream guidance, an artifact shared beyond this project, or any rule left open here | `stage-classify-and-route.md` |
| R&D standards, spec or guideline doc family (wording only → `tighten-doc`) | `rd-standards-doc-family-checklist.md` |
| A requested external requirement record | `stage-plan-and-design.md` |
| A spec, plan, requirement, status, launch or task card, or retrospective, or text derived from one, crosses the trusted boundary: worker prompt, commit, merge request, release note, doc | `artifact-egress-confidentiality.md` |
| Multi-repo delivery (also `cross-repo-coordination.md`), or a branch, merge request, pipeline, release or deployable state changes; before a done or merge claim or the next slice | `status-tracker-sync.md` |
