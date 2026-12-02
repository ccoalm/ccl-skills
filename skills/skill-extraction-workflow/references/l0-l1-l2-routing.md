# L0 / L1 / L2 Routing — Risk-Tiered Extraction Paths

Phase 1 material for the risk-tiered extraction model (design source: `docs/skill-extraction-optimization-design.md`). This reference defines the **five-step analysis front door** and the **three landing paths** (L0 / L1 / L2). It does NOT weaken any existing gate: R0, dual-track review, provenance isolation, the routing analyzer, and `check-ccl-skills.sh` stay exactly as the Core Rules define them. The tiers only decide *gate strength*, never *gate existence*.

## L0 / L1 / L2 is a risk VIEW over the canonical gates, not a second gate set

The tiers are a **risk-tier router** onto the canonical dual-track / shared-skill gates — a way to read "how strong must the gates be for this change", never a parallel or competing set of canonical rules. The canonical definitions (what `wording-only` means, when challenge may be skipped, what independent review and behavioral evidence require) live in `dual-track-review-gate.md`; this file points at them and must not restate or fork them.

| Tier | Canonical classification it maps to | Canonical gate owner |
|---|---|---|
| L0 | Not a shared-skill landing (private scratch / route / backlog only); never lands skill content | n/a — leaves the shared tree, so no canonical gate runs |
| L1 | Non-wording, non-routing shared-skill change | `dual-track-review-gate.md` (review required; challenge + behavioral evidence required for any non-wording change) |
| L2 | High-risk shared-skill change (routing surface, R0, authorization, validation standard, user sovereignty, cross-owner gate, eval runner/task-bank) | `dual-track-review-gate.md` + routing analyzer (`eval-routing.md`); same mandatory gates plus behavioral regression |

The wording-only / challenge-skip question is owned in ONE place — `dual-track-review-gate.md`'s canonical wording-only criterion + deterministic scope check. The tiers never define their own skip path.

## Five-step analysis (五步分析法) — the prerequisite, not a substitute for the tiers

L0 / L1 / L2 answer "which path", not "did I analyze". Run the five steps FIRST; the tier is the output of step 4, and step 5 must be written back to closeout.

| Step | Question it must answer | Primary output | Link to the gates |
|---|---|---|---|
| 1. 定义问题 (define the problem) | What failure / drift / recurring friction must this prevent? Is it even a skill/process problem? | problem statement + explicit non-goals | Decides whether to extract at all; an ordinary bug routes to `defect-diagnosis`, pure wording routes to `tighten-doc` |
| 2. 收集证据 (collect evidence) | What is first-hand evidence vs second-hand judgment or model inference? | evidence card / source register | No first-hand evidence ⇒ no RCA; even L0 records the evidence gap |
| 3. 归因抽象 (attribute & abstract) | What is the root cause? Can it abstract into a reusable pattern? Does an existing owner already cover it? | RCA + reusable pattern + owner map | Default to merge/route; do not promote a one-off event into a hard rule |
| 4. 分层决策 (tier decision) | discard, route, L0 capture, L1 standard change, or L2 high-risk change? | L0/L1/L2 verdict + gate checklist | Sets the strength of R0, dual-track, behavioral evidence, routing eval; a failure-class reusable lesson cannot be demoted to an L0 backlog |
| 5. 验证闭环 (close the verification loop) | How do we prove no leakage, no drift, and that agent behavior improves? | R0 result, review/challenge, behavioral cases, rule-budget note, closeout | Both doc-compliance and behavioral effect must be re-checkable; "review ok" alone is not closure |

The tiers sit downstream of this: L0 is the lightweight result of steps 1–4 (not a landing proof); L1 enters the standard shared-skill change gates from step 4; L2 enters the high-risk gates from step 4; step 5 writes verification evidence back to closeout for later audit.

## Path selection at a glance

```
experience / failure / retro / external benchmark
        │
        ▼
   five-step analysis
        │
 reusable AND a skill/process problem?
   │no                       │yes
   ▼                         ▼
 discard / route        evidence card / source register
 to original owner            │
                       L0 / L1 / L2 tier decision
```

## L0 — Capture Card / 轻量经验卡

Use L0 when ALL hold:

- a single small process lesson;
- not yet sure it is worth a shared-skill change;
- does NOT touch `description`, triggers, Skip, redirect, or any owner gate;
- adds NO new hard rule;
- no sensitive source text or real project detail would enter a shared document.

**L0 is not a bypass channel.** Two hard limits:

- **Storage**: an L0 evidence card lives ONLY in per-host scratch / a private alias. The moment a card or its conclusion enters `skills/**`, a skill reference, a loading instruction, or this repo's plugin behavior surface, it is no longer L0 — it must take the shared-skill gates (L1 or L2).
- **Failure-class escalation**: a reusable lesson exposed by a *failure class* — routing miss, shallow retro, validation gap, wrong-ownership, missed gate — does NOT go to L0 `backlog`/`discard`. It MUST upgrade to L1/L2 and land at least one durable prevention point in this workflow or the owning target.

An L0 verdict is exactly one of: `discard` (not reusable), `route` (back to the original owner), `backlog` (revisit once a second piece of evidence appears), `upgrade-to-L1/L2` (enter formal extraction). L0 never claims "the skill is fixed" — it only captures and routes.

## L1 — Standard Skill Change / 标准技能变更

Use L1 for a non-routing, non-wording shared-skill change: add/modify a reference; add a template, checklist, or rubric; clarify one skill's internal process — without changing the routing surface or the user-authority boundary.

Any shared-skill landing — L1 or L2 — must clear the **three mandatory gates the Core Rules own**. A tier is never a lighter version of them:

- **R0 zero-hit leakage audit** — the automatic `audit_cmd`, zero hits across every leakage category (`references/r0-leakage-audit.md`). A sanitize/grep pass is *input* to R0, never a substitute for it; an informal sanitize does not satisfy R0.
- **dual-track review** — independent review + adversarial challenge (`references/dual-track-review-gate.md`).
- **provenance / lifecycle isolation** — project provenance stays in per-host scratch / private alias; the shared tree (incl. commit / branch / MR record) carries only label-based capability rules (`references/extraction-lifecycle-handoff.md`).

L1 then adds:

- charter;
- an evidence card or a short source-register table;
- sibling-map / owner-map (incl. the impact-chain row when an upstream-owner skill changes);
- a **behavioral-evidence row** — defer the exact status model to `references/dual-track-review-gate.md`;
- a closeout validation row recording each gate / track's command, result, and disposition;
- `check-ccl-skills.sh` + `git diff --check`.

**No-downgrade rule.** L1 is the path for non-wording shared-skill changes; it is NOT a shortcut that lowers existing gates. Every shared-skill landing keeps the **independent review row**, and a non-wording-only change always requires **challenge + the behavioral-evidence row** — those cannot be dropped. Whether an edit qualifies as `wording-only` (and may therefore skip challenge) is decided **only** by the canonical wording-only criterion + deterministic scope check in `references/dual-track-review-gate.md`; this file does not restate or fork those conditions. The author may not self-certify the classification, and an LLM independent review is hypothesis-grade, not a verdict (`references/review-rubric.md`), so review alone never downgrades a change to wording-only. The conclusion carried here: if the canonical deterministic scope check cannot prove the edit is purely typo / grammar / formatting / synonym with no meaning change, challenge stays required, and any reviewer-flagged or unconfirmed meaning / scope / trigger / routing / validation / acceptance change re-arms challenge + the behavioral-evidence row.

Escalate L1 → L2 whenever the change touches a routing surface, R0, authorization, the validation standard, user sovereignty, a cross-owner gate, or the eval runner / task-bank.

## L2 — High-Risk Route / 高风险变更

Use L2 when the change touches any of:

- `description`, triggers, `Use when`, `Skip`, redirects;
- bootstrap / owner routing;
- R0, sanitization, provenance, user authorization, merge policy, or a verification gate;
- default development behavior or a cross-skill lifecycle gate;
- the eval runner / task-bank / routing-decision logic.

L2 inherits the **three mandatory gates** above (R0 zero-hit audit, dual-track review, provenance / lifecycle isolation) — automatic R0 is the landing gate for **any** shared-skill landing, not an L2-only step. When the automatic R0 command is unavailable, the landing records the result as `inconclusive` / `manual-only residual risk` and treats the manual fallback as NOT an R0 pass (`references/r0-leakage-audit.md`); L2 additionally records that residual risk explicitly at closeout. On top of the mandatory gates, L2 adds:

- a full charter;
- full provenance / source register;
- sibling-map / impact-chain;
- **behavioral regression** — at least one should-trigger AND one should-not-trigger case; this is the L2 routing / behavioral-regression minimum, and the exact status model is deferred to `references/dual-track-review-gate.md`;
- the **Tier-1 routing analyzer** when a routing surface is touched (`references/eval-routing.md`);
- closeout recording findings, disposition, and residual risk.

For L2, a clean LLM review is not sufficient on its own — the mandatory gates, deterministic checks, and behavioral regression must also pass (see `references/review-rubric.md`).

## Anti-misuse guardrails

| Risk | Guardrail |
|---|---|
| Tiers misused to downgrade a gate | Touching routing / R0 / authorization / validation standard forces L2; L1's no-downgrade rule keeps challenge + behavioral evidence required on any meaning change |
| L0 becomes an unverified conclusion | L0 may only `capture` / `route` / `backlog` / `upgrade`, never claim landed; failure-class lessons cannot stay at L0 |
| Tiers replace analysis | The five-step analysis is the front door for every path; the tier only sets gate strength, it does not replace problem definition, evidence, RCA, or the verification loop |

## Owner-Generalization, Target-Output, Impact-Chain & Complete-Set Gates (Relocated Detail)

- Plausible owners include product workflow, testing, design, web/app/miniapp, backend stack, release, observability, security, `test-artifact-management`, and this workflow; if a lifecycle stage has no owner, state the no-output reason rather than silently omit it. At closeout the **actual diff must match the map**: `updated` rows have a real diff; `unchanged`/`routed`/`not-applicable` rows name the reason; any `pending` row blocks a complete claim. A passing static script (`validate-skill.sh` / `check-ccl-skills.sh`) does NOT prove the map ran, and independent review must block when the map is absent. Record the map **durably** — not in chat, PR text, commit message, or edits inside the target skill text; preferred format `owner | direction(upstream/downstream/sibling) | status | changed-file-or-reason`. One combined map covering the relevant directions (lifecycle owners, upstream/downstream, siblings) satisfies all the per-axis gates below at once. Wording-only edits use a one-line map (only spelling/grammar/formatting changed; all meanings, routing, and validation requirements unchanged). A source carrying both design judgment and implementation mechanics must update or explicitly skip BOTH the design and the dev skill. The impact-chain and sibling-stack maps below are scoped subtypes of this one obligation, not separate obligations.
- **Classify each candidate target's editability before editing** (the user's "our/CCL/shared skill" challenge triggers this): mark each `editable CCL target`, `reference-only external/system skill`, `local/private note`, or `discarded`. External/system skills may guide method or routing but are not landing targets for reusable CCL behavior unless explicitly ccl-owned or vendored in the current repo and passing the normal shared-skill gates; otherwise route the lesson to CCL workflow text, a local/private note, or an upstream issue/PR — do not locally edit the installed external/system package. If a prior map treated a reference-only skill as editable, correct the map first, record the routing miss, and land the prevention in the smallest ccl-owned skill.
- "Architecture/design owns X" without the concrete rule the downstream skill must apply is incomplete — a dev-only fix is incomplete when the root cause includes who owns the decision/exception/migration/acceptance gate — and an upstream-only fix is incomplete when future agents still lack concrete coding/testing/verification instructions. For upstream-owner changes this is the durable **impact-chain map** stored in `references/source-register.md` (`upstream rule | downstream owner | expected executable behavior | status(updated/unchanged/routed/not-applicable) | evidence`; empty template rows, header-only tables, or free-text paragraphs count as absent); it must include at least the directly affected implementation skill(s), testing/review owner, and product-workflow owner unless each is explicitly `not-applicable` with a reason. `scripts/check-ccl-skills.sh` machine-enforces it for the curated upstream-owner list plus `*-architecture` and `platform-*` entrypoints and MUST block merge when no non-empty source-register row exists; when you add or reclassify an upstream-owner skill, update that script list in the same PR or record why it is outside the automated gate.
- **Stack-specific edits need a sibling-generalization mini-map before editing** (source stack, sibling stacks, shared workflow owner, per-sibling `update` / `unchanged` / `route-to-shared`, and reason). A lesson from one service stack may be generic backend practice that also belongs in a sibling (e.g. a Go-service lesson that is generic also belongs in the Python-service skill); land a language-agnostic rule in the smallest common workflow/testing/architecture skill, and record why a sibling was left unchanged when the rule is genuinely stack-specific. Missing this mini-map is a process failure even if a broader map is later reconstructed; the work is not complete until the durable source map names the mini-map decisions plus any upstream/downstream owner-chain checks (per the map-every-owner rule at the start of this section, a passing static script does not prove these gates ran).
- **Owner-generalization map must include installed external skill packages**, not only ccl-internal skills.
- When the agent's current session's available-skills list contains additional installed packages (e.g. process-discipline skill families like `superpowers:*`, concrete-tooling families like `gstack-*`, vendor-provided skill packs, or any other third-party skills shown in this session's list), each lifecycle stage in the owner map MUST also consider those packages as plausible canonical owners.
- The recurring failure shape: extracting content into a CCL skill that duplicates an installed external skill (a "shipping" section in product-rd-workflow that re-implements what `gstack-ship` already does; a "brainstorm before code" rule that re-implements `superpowers:brainstorming`), forking the discipline across two surfaces and creating silent drift.
- Method: scan the current session's available-skills list before building the owner-generalization map; for each lifecycle stage, name the external-skill candidate alongside the ccl-skill candidate; route to the external skill when it owns the operational recipe and keep the CCL skill as the gate-keeper / cross-cutting rule layer.
- When external packages are absent in a teammate's environment, the CCL skill's principle wording must stand alone (no broken `superpowers:*` / `gstack-*` references in executable guidance) — name them as "if installed, route to X; otherwise apply the principle inline".
- When a user correction or self-check exposes one missed extraction dimension, sibling owner, or lifecycle stage, scan the immediate neighbors on the same axis before landing the fix. Reuse existing machinery: target-output map for lifecycle, sibling-generalization mini-map for stack/owner, and the source type's dimension enumeration for judgment axes. Do not invent new axes per task and do not walk beyond immediate neighbors. Land only the smallest needed updates and record one line per neighbor as `update`, `unchanged`, or `routed`. The trigger is a discovered miss, not every extraction.
- For a class-wide routing or trigger change, first write an **explicit, narrow, source-backed class predicate** (from how the user/source phrased the class — not an expansive inference from examples; if the predicate is ambiguous or huge, downscope or ask, and record non-member exclusions).
- Then the COMPLETE set matching that predicate is the required coverage: enumerate the installed members from the session available-skills list PLUS any referenced repo-present CCL members (absent ones get `install-drift: pending` per the install-drift rule below, never silent omission), and update or explicitly mark each `unchanged`/`routed` in ONE landing before claiming the class closed.
- Landing one member-pair and waiting for the user to surface each remaining member across rounds is the defect this prevents; a repeated same-class miss across rounds is the signal; member-JOIN duty: `references/source-to-skill-extraction.md#member-join-inheritance`.
- Validation gate: the closeout map lists every predicate-matching member with a status, or the class is not closed.
- (Ordinary single-skill edits still use owner/sibling checks, not a full-class sweep.)
- **A referenced ccl-owned/vendored skill not installed in a host is install-drift, not a valid `not-applicable`.** When enumeration reaches a skill that exists in the canonical CCL repo (or is vendored here) and is referenced by the tree but not installed in a host, do NOT mark it `not-applicable: not installed` and move on — that records a symptom as a reason and the skill silently never fires there. Record `install-drift: pending`, surface the exact remediation, and install it ONLY via an approved user/maintainer instruction or the managed install script — do NOT silently create host symlinks or install unprompted (a host mutation changes future routing globally and can point at the wrong checkout). Until installed, that member's coverage stays interim, not omitted. This applies ONLY to ccl-owned/vendored skills; an absent *external/system* package routes to maintainer/upstream, never local install/edit.
- Any extraction beyond wording-only cleanup also needs a provenance-to-target diff before finalizing. A source register, source map, evidence map, target-output row, or task-retrospective event proves only that a mechanism was seen; completion requires naming the target file and the executable rule, recipe, checklist, or acceptance gate that future users will actually apply. If the target is only provenance text, patch the owning skill/reference, route it elsewhere, or downgrade the claim.
