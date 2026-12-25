#!/usr/bin/env bash
# Semantic-anchor regression for the independent implementation-gate pin families.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO_ROOT="$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null || { cd "$SCRIPT_DIR/../../.." && pwd -P; })"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

assert_contains() {
  local file="$1" text="$2" label="$3"
  [[ -f "$file" ]] || fail "$label: missing file $file"
  grep -Fq -- "$text" "$file" || fail "$label: missing semantic anchor: $text"
}

PRODUCT_SKILL="$REPO_ROOT/skills/product-rd-workflow/SKILL.md"
PRODUCT_REF="$REPO_ROOT/skills/product-rd-workflow/references/implementation-completeness-and-minimality.md"
REVIEW_REF="$REPO_ROOT/skills/product-rd-workflow/references/code-review-checklist.md"
PRE_FINAL_REF="$REPO_ROOT/skills/product-rd-workflow/references/pre-final-continuation-gate.md"
STATUS_REF="$REPO_ROOT/skills/product-rd-workflow/references/status-tracker-sync.md"
TESTING_SKILL="$REPO_ROOT/skills/testing-strategy/SKILL.md"
SCENARIO_REF="$REPO_ROOT/skills/testing-strategy/references/scenario-testing.md"
EXTRACTION_SKILL="$REPO_ROOT/skills/skill-extraction-workflow/SKILL.md"

# The rule BODY lives in the reference; the entrypoint keeps the firing signal
# plus the load pointer. Both sides are pinned: dropping the destination sentence
# loses the rule, and dropping the entry clause or the pointer means nothing ever
# tells the agent to load it — a relocation that keeps only one side is exactly
# the silent-hollowing failure this pair of assertions exists to catch.
assert_contains "$PRODUCT_REF" "Functional completeness and structural minimality are independent gates." "product workflow gate (destination)"
# Replays showed that plans dropped the test-layer table, and agents stopped
# opening the stage references, once both had moved away from where the entry is
# read first. So pin the place as well as the wording.
# assert_between FROM TO TEXT LABEL: TEXT is a whole line, indent included, from line FROM up to line TO,
# and both boundary lines exist.
assert_between() {
  FROM="$1" TO="$2" TEXT="$3" awk '
    index($0, ENVIRON["FROM"]) == 1 { inside = 1 }
    inside && index($0, ENVIRON["TO"]) == 1 { closed = 1; exit }
    inside && $0 == ENVIRON["TEXT"] { found = 1 }
    END { exit !(found && closed) }' "$PRODUCT_SKILL" || fail "$4: not between '$1' and '$2': $3"
}
# Whole lines, not fragments: a fragment stays green when the trigger is narrowed,
# an exception is appended or the rest of the rule is cut.
while IFS= read -r plan_rule; do
  assert_between '3. Plan and design' '4. Enforce quality gates.' "$plan_rule" "plan step keeps its design and testing rules"
done <<'RULES'
3. Plan and design; depth scales to risk. Before a multi-step plan, design, task breakdown or the first implementation edit, load `references/stage-plan-and-design.md`. A multi-step assessment-fix-test request needs a reviewed plan before code.
   - **Technical design gate.** Work needs a technical design, at the level of detail a reviewer needs, before the task breakdown or code if it spans repositories, involves 2+ accountable teams, deployable clients or contract/API consumers, has an external contract/API consumer, or is high-risk under High-risk resilience gating. The design covers interface/contract, architecture and data flow, key decisions with rejected alternatives, failure modes, contract impact, and high-risk handling (idempotency, server-side quota/rate-limit enforcement, concurrency, abuse, rollback). An exemption needs a short risk inventory. If you do not know the consumers or how far the risk reaches, escalate to `feature-risk-router`. A product spec or code-level plan never stands in for it.
   - **Spec / repo-contract sync gate**: when a stable boundary changes, update the spec/ADR that owns it and the nearest repo-local contract (`AGENTS.md` or equivalent) in the same slice. Load `references/sync-spec-repo-contract.md` before any edit to those documents, and whenever the slice touches any upstream-owned value set or claims that the upstream says nothing about something; cite the access-controlled pointer + revision, not the copied value.
   - For any code change, the plan includes a test-layer decision table before implementation (`unit`, `integration/contract`, `E2E/host smoke`, `manual/exploratory`), each row `run`, `add`, `not applicable`, or `blocked` with command and reason; behavior-neutral changes record `not applicable: behavior-neutral/docs/config-only`. Activating dormant code changes behavior (`references/dormant-code-activation.md`).
   - **The plan contains the test cases.** For behavior changes, load `testing-strategy` before writing them, then give the plan this table, one case per row: `| Input or state | Exact result asserted | Layer | Command | Before the change |`. The last column uses the values of that skill's test-case register: `fail` for new behavior, `pass-existing` for behavior that must not change, or `blocked`, `infra-error`, `gap`. Every acceptance point and every risk it touches needs a case: boundary, negative, authorization and data isolation, failure and recovery, repeat or concurrency. A topic such as "covers export" is not a case. A mock never stands in for a real dependency the risk depends on. If a command cannot be known yet, write what will settle it. The risk decides how many rows there are, never which columns.
RULES
while IFS= read -r quality_rule; do
  assert_between '4. Enforce quality gates.' '5. Close the loop' "$quality_rule" "quality step keeps its testing and landing rules"
done <<'RULES'
   - For behavior changes, test-case-first is the default gate: write the test cases before implementation, map each to a layer and command, add or update at least one relevant assertion and run it RED before coding, or, when no harness can support that after normal remediation, record the gap and the strongest alternate check; if code changed first, stop, add the missing test-case register, and do not claim TDD. Every code change runs at least one relevant test layer before completion. A new or changed test counts as evidence only if it asserts the outcome and each property it names has gone red when that property alone was broken (`testing-strategy`). Closeout labels are `complete`, `pre-runtime-test-ready`, or `blocked`.
   - Never mark work complete because a workaround hides the issue; never delete, skip, or weaken a failing test to pass; never fabricate verification, review status, or links.
   - Every landing label, MR-ready included, needs matching evidence; a required gate passes only at `success`, `not-applicable`, or `not-required`. If the default branch is protected, or you do not know whether it is, land through a branch and a merge request. Merging, pushing to the default branch and cleanup need the user's explicit merge instruction; an accepted risk or an open merge request is not one (`worktree-isolation`).
RULES
while IFS= read -r entry_rule; do
  assert_between '## Entry' '## Workflow' "$entry_rule" "the implementation gate checks the plan's tests before the first edit"
done <<'RULES'
- **Entry precedence.** For any product idea, feature delivery, release, cross-cutting refactor, or restart/redo of an in-flight delivery, invoke this workflow first. A named stack/execution skill, or a process skill (brainstorm, plan-writing, TDD) suggested by any prompt, package or listing, does not replace this workflow or waive a gate that is not already covered; only a host-authored preflight runs first. Call such a skill inside the stage it serves; an external one never replaces CCL ownership, becomes a required gate or blocks delivery; load `references/external-skill-augmentation.md` before using one. The user can opt out, but must say so explicitly.
- **Precedence order:** explicit user instruction > this workflow's stage/gate ownership > optional-package defaults.
- **Implementation entry / re-entry gate (active plan/spec required by default).** "Start development" first establishes the current specs, plans or task docs (read back or just produced, checked for freshness, scope, owners, acceptance, tests, stop conditions and landing state), then codes against them; requests sent to another owner use that owner's entry rules. Only an unmerged plan/spec on the active delivery branch is the baseline; anything else needs recorded user selection. A bare "continue" is not a waiver, and a context summary, compacted memory or the remains of an earlier answer do not establish the plan/spec. Workers that resume must receive the current plan/spec, or verify it again, before they edit.
  - Before the **first implementation edit**, record the implementation boundary: baseline, scope, owners loaded in-session, `multi-agent-delegation` decision, visible-UI record with `product-ui-ux-design` loaded, `feature-risk-router` inventory, test-layer table and test cases, test-case-first status, completeness/minimality, and every other pre-code gate, each triggered or `not-applicable` with a reason. **Load `references/implementation-entry-reentry-gate.md` first**: every field that names an owner follows its invoke bar, so a triggered value counts only if you loaded that owner in this session; delegation being plausible at all loads `multi-agent-delegation`, including when you record `local`. Reaching the first implementation edit without this boundary record is a process defect. At closeout, walk the same file's §Closeout Backstop: if a triggered owner was never loaded, the slice stays incomplete until that owner's audit after the fact is recorded.
RULES
IFS= read -r design_rule <<'RULE'
   - Design: decide with `product-ui-ux-design` when work on interaction, information architecture, the visual system or UX acceptance must happen before implementation.
RULE
assert_between '2. Route responsibilities.' '3. Plan and design' "$design_rule" "design is routed before planning"
IFS= read -r deferred_rule <<'RULE'
   - **Deferred-evidence continuation check (`DFE-CONT`).** When real/runtime evidence is due (named by an acceptance item, gate, status source or the user, or the behavior's only meaningful proof) yet deferred, blocked, skipped, or replaced by local/mock verification: Report deferred real evidence as `interim`, never complete. Only a cited **non-agent** anchor makes the substitution terminal, never status text that an agent wrote. While it is outstanding, never continue past the pending gate or add verifier/test hardening only because it is missing.
RULE
assert_between '### Pre-Final Continuation Gate' '### Feature Deprecation' "$deferred_rule" "deferred real evidence stays outstanding"
IFS= read -r deprecation_rule <<'RULE'
For a sunset, downscoped or replaced feature, load `references/feature-deprecation-cascade.md` before any TC status change, TC/test/code deletion or `complete` label, and run its cascade in order; delete a test or symbol only when its code is removed or has no other callers. A deprecation slice is `complete` only when steps 2–7 each have evidence.
RULE
sed -n '/^### Feature Deprecation$/,$p' "$PRODUCT_SKILL" | grep -Fx -- "$deprecation_rule" >/dev/null \
  || fail "deprecation keeps live tests"
# assert_between matches a boundary by prefix, so check the headings in full: a
# heading such as "Load When convenient" would make the table optional.
EXPECTED_SECTIONS="## Load When
## Entry
## Workflow"
[[ "$(grep -E '^ {0,3}##([^#]|$)' "$PRODUCT_SKILL")" == "$EXPECTED_SECTIONS" ]] || fail "the product entry must keep exactly these sections in this order"
# A commented-out or fenced rule keeps its text but is no longer an instruction.
! grep -E '<!--|```|~~~' "$PRODUCT_SKILL" >/dev/null || fail "the product entry must not hold rules in comments or code fences"
while IFS= read -r stage_row; do
  assert_between '## Load When' '## Entry' "$stage_row" "stage load table precedes the Entry section"
done <<'ROWS'
| Before or when | Load from `references/` |
| This page leaves open a rule about the class, owner, entry or scope of the work | `stage-classify-and-route.md` |
| A multi-step plan, design, task breakdown, or the first implementation edit | `stage-plan-and-design.md` |
| The first implementation edit, a complete/fixed/passing claim, commit, push, or merge request | `stage-quality-and-landing.md` |
| A landing, a continuation, a deferral, or a stop with work or evidence outstanding | `pre-final-continuation-gate.md` |
| The user asks for an assessment of a project or codebase ("分析项目", "review this repository/codebase"), even after a setup step. Load it before deep reading, fixes or conclusions. This workflow owns the whole assessment; a stack skill owns only its own row | `stage-classify-and-route.md` §Existing Project Assessment |
ROWS
assert_contains "$PRODUCT_SKILL" "functional completeness and structural minimality are independent gates" "product workflow gate (entry firing signal)"
assert_contains "$PRODUCT_SKILL" 'gaps block `complete`' "product workflow gate (entry firing consequence)"
assert_contains "$PRODUCT_SKILL" "references/implementation-completeness-and-minimality.md" "product workflow pointer"
assert_contains "$PRODUCT_REF" "Requirement / acceptance point | Source decision | Implementation surface | Verification | Fresh evidence | Status" "acceptance closure matrix"
assert_contains "$PRODUCT_REF" "New concept | Current acceptance point or hard constraint | Simpler alternative | Decision" "concept delta matrix"
assert_contains "$PRE_FINAL_REF" "Awaiting work you started yourself is not a stop condition." "continuation gate (self-initiated in-flight work is not a stop)"
assert_contains "$PRE_FINAL_REF" "is in-flight work rather than a handoff: wait for it and continue in the same turn" "continuation gate (in-flight obligation)"
assert_contains "$PRE_FINAL_REF" "Before ending any turn, name the next action; if you can perform it now, the turn is not over." "continuation gate (turn-end firing check)"
assert_contains "$PRODUCT_SKILL" "poll any finite step you started to its result, never reporting it as running" "continuation gate (entry firing signal)"
assert_contains "$PRE_FINAL_REF" "is \`continuing:\`, never \`blocked:\` and never a final response. Poll it to a terminal result" "continuation gate (outcome-contract clause)"
assert_contains "$PRE_FINAL_REF" "has no terminal result to wait for: take its readiness signal and proceed" "continuation gate (persistent-process exception)"
assert_contains "$PRODUCT_REF" "Passing one question never compensates for failing the other." "independent axes"
assert_contains "$PRODUCT_REF" 'An implementer may not silently downscope a point' "no self-downscope"
assert_contains "$PRODUCT_REF" 'hypothetical reuse are not evidence' "no speculative concepts"
assert_contains "$PRODUCT_REF" 'behavior-changing by default and never take any exemption' "exemption surface floor"
assert_contains "$PRODUCT_REF" 'Exemptions are per-axis, not blanket' "per-axis exemption"
assert_contains "$PRODUCT_REF" 'never present generated IDs as source-native' "generated trace IDs"
assert_contains "$TESTING_SKILL" 'acceptance-source lookup' "acceptance source record"
assert_contains "$PRE_FINAL_REF" 'For behavior-changing product delivery, refuse implementation completion without both closure tables.' "completion firing point"
assert_contains "$STATUS_REF" 'A behavior-changing implementation row may become `complete` only when both closure tables are present' "status firing point"
assert_contains "$REVIEW_REF" "Review both negative space and concept delta." "review firing point"
assert_contains "$REVIEW_REF" 'qualify for no exemption' "review exemption floor"
assert_contains "$TESTING_SKILL" "Code analysis may add risk scenarios; it must not define product-delivery completeness." "requirement-first testing"
assert_contains "$SCENARIO_REF" "Requirement-derived completeness" "scenario coverage"
assert_contains "$EXTRACTION_SKILL" "recurring cross-project agent failure" "durable extraction trigger"

# ── Relocated-rule dual-side pins ────────────────────────────────────────────
# Seven entrypoint rules had their mechanics moved into package references and
# their old ledger anchors waived through anchored EXEMPT. That waiver is
# existence-only by design, so on its own NOTHING would notice if a relocated
# rule were later reworded or deleted at its destination — the ledger row keeps
# resolving and the gate stays green. Each relocation therefore gets both sides
# pinned here: the rule BODY at the destination, and at the entrypoint the
# firing signal plus the load pointer that is the only reason an agent ever
# reaches that destination. Dropping either side reds this fixture.
MECHANISM_REF="$REPO_ROOT/skills/product-rd-workflow/references/design-review-gate-mechanics.md"
ENTRY_GATE_REF="$REPO_ROOT/skills/product-rd-workflow/references/implementation-entry-reentry-gate.md"
LIFECYCLE_REF="$REPO_ROOT/skills/product-rd-workflow/references/delivery-lifecycle.md"
SYNC_REF="$REPO_ROOT/skills/product-rd-workflow/references/sync-spec-repo-contract.md"

# The pointer must sit in the SAME entrypoint bullet as the firing signal.
# Asserting each independently over the whole file proves nothing about routing:
# these reference paths occur several times in the entrypoint, so deleting the
# pointer from the relocated bullet would leave a whole-file assertion green
# while that trigger no longer routes anywhere. Entrypoint bullets are one line
# each, so the line carrying the firing phrase is the bounded scope.
assert_same_bullet() {
  assert_same_line "$@"
}

# The real primitive underneath: phrase and pointer must share one PHYSICAL LINE.
# `assert_same_bullet` is the entrypoint-shaped name for it and stays, because
# there a bullet IS one line. Callers outside that shape use this name instead, so
# the assertion advertises the unit it actually enforces rather than borrowing a
# name whose justification ("entrypoint bullets are one line each") does not hold
# for them. The unit matters: it is only a co-location guarantee while the host
# block stays unwrapped, so a caller pointing at prose is asserting that too.

assert_same_line() {
  local file="$1" phrase="$2" pointer="$3" label="$4"
  [[ -f "$file" ]] || fail "$label: missing file $file"
  local line
  line="$(grep -F -m1 -- "$phrase" "$file")" \
    || fail "$label: firing phrase absent from $file: $phrase"
  case "$line" in
    *"$pointer"*) : ;;
    *) fail "$label: firing phrase found, but its own line does not carry the load pointer: $pointer" ;;
  esac
}

# Anchor inside ONE Markdown section, not anywhere in the file. A whole-file grep
# cannot tell a normative rule from a mention of it, so relocating the clause into
# commentary elsewhere in the reference would keep a file-wide check green. The
# section is the heading line through the next heading at any level.
# Co-location within one Markdown PARAGRAPH (blank-line delimited). Prose is
# wrapped by formatters, so binding a prose pointer to a physical line makes an
# ordinary rewrap red the gate while rendered routing is untouched — a false red
# on a shared gate is a real cost, and the guarantee that actually matters is
# that a reader meeting the trigger meets the pointer without leaving the block.
assert_same_paragraph() {
  local file="$1" phrase="$2" pointer="$3" label="$4"
  [[ -f "$file" ]] || fail "$label: missing file $file"
  local para
  para="$(awk -v p="$phrase" '
    BEGIN {RS = ""}
    index($0, p) {print; exit}
  ' "$file")"
  [[ -n "$para" ]] || fail "$label: firing phrase absent from $file: $phrase"
  case "$para" in
    *"$pointer"*) : ;;
    *) fail "$label: firing phrase found, but its own paragraph does not carry the load pointer: $pointer" ;;
  esac
}

assert_in_section() {
  local file="$1" heading="$2" text="$3" label="$4"
  [[ -f "$file" ]] || fail "$label: missing file $file"
  local section
  section="$(awk -v h="$heading" '
    $0 == h {inside = 1; next}
    inside && /^#/ {exit}
    inside {print}
  ' "$file")"
  [[ -n "$section" ]] || fail "$label: section not found or empty: $heading"
  case "$section" in
    *"$text"*) : ;;
    *) fail "$label: text missing from section $heading: $text" ;;
  esac
}

# 1. Mechanism-operability check
assert_contains "$MECHANISM_REF" 'A mechanism failing this check is redesigned or lightened at design time' "mechanism gate (destination)"
assert_contains "$MECHANISM_REF" 'trust-model fit' "mechanism gate leg (destination)"
assert_same_bullet "$PRODUCT_SKILL" 'Mechanism-operability check** fires whenever the design proposes' \
  "references/design-review-gate-mechanics.md" "mechanism gate (entry signal+pointer)"

# 1b. Claim liveness — the mechanism check's SECOND firing point, whose actor is
# whoever withdraws the claim rather than the machinery's author. The design-time
# pins above cannot notice its loss: every one of them stays green with the
# claim-liveness rule deleted, because they assert the design-time legs only. Its
# two halves are pinned separately on purpose — "retire the gate" without the
# obligation walk is the failure that walk exists to prevent, and a reworded
# retirement sentence would keep the first pin green while dropping the second.
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 're-based onto a claim that still holds, or retired, in that same landing' \
  "claim liveness (destination rule)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'obligations it carried that never depended on the dead claim do not die with it' \
  "claim liveness (destination retirement walk)"
# The rule offers TWO dispositions and the walk must cover both. Scoping it to
# retirement alone leaves re-basing free to rewrite the enforcement surface — an
# independent obligation quietly dropped, or the withdrawn claim still enforced
# under a new name, with every other pinned clause satisfied.
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'Neither path is a free edit' \
  "claim liveness (walk covers re-base as well as retirement)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'no component still enforces the withdrawn claim' \
  "claim liveness (a re-base must not carry the dead claim forward)"
# The walk above says "disposition each", and one of the dispositions is giving an
# obligation up. Without the next clause that disposition is self-serviceable, so
# a claim withdrawal becomes a route to delete a permission, data-safety, or
# finality control by writing "accepted" about your own landing. This is the
# highest-consequence sentence in the rule; pin it separately from the walk so a
# rewrite cannot drop the approver while keeping the walk green.
#
# Pin the clause's OBLIGATIONS one by one, not its headline. Three review rounds
# in a row found the same class of gap — an anchor on the sentence stays green
# while a sub-requirement inside it is deleted — so the unit here is "one
# assertion per thing the clause actually requires", and each is mutation-tested
# on its own. The headline and the teeth are independently droppable, which is
# precisely why they are independently pinned.
#
# WHAT THESE PROVE, AND WHAT THEY DO NOT. They prove each obligation is PRESENT
# and lives INSIDE the owning section — that is, they catch deletion, rewording
# away, and relocation into commentary. They do NOT prove the safety SEMANTICS
# survived: a later sentence added to this same section ("except availability
# controls may be self-accepted") leaves every fragment in place and every
# assertion green while gutting the rule. That gap is accepted deliberately, not
# overlooked — closing it needs a normative-block comparator, which reds on every
# legitimate wording edit and defends only against an author who would edit this
# fixture in the same commit. Catching a deliberate weakening is the dual-track
# review's job, not this file's. Do not cite a green run here as evidence that
# the rule still MEANS what it meant.
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'That last disposition is not self-serviceable' \
  "claim liveness (headline: acceptance is not self-serviceable)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'named accountable risk owner' \
  "claim liveness (obligation: a named accountable approver exists)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'routes through `feature-risk-router`' \
  "claim liveness (obligation: escalation route)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'keeps enforcing — retained or re-based — until a' \
  "claim liveness (obligation: enforcement continues until acceptance)"
# The rule binds every abandoned control, with no protected-class list. That is a
# deliberate shape, not an omission: a list is one unlisted class away from
# letting a real control out, and review found exactly that twice. Pin the
# unconditional scope, or a later edit "clarifies" it into an enumeration and the
# assertions above keep passing for whichever classes survive the narrowing.
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'deliberately carries no class list to narrow' \
  "claim liveness (obligation: scope is unconditional, not an enumeration)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'it binds whatever that control protects' \
  "claim liveness (obligation: binds regardless of what is protected)"
# The deferral escape hatch is the rule's own re-entry point for the failure it
# prevents: "pending" with no approver, no end, and no consequence lets the dead
# claim keep charging rent forever, which is exactly the tax being outlawed. Its
# three teeth are pinned individually for the same reason as the clause above.
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'accepted risk with an end, not a note' \
  "claim liveness (deferral: pending is an accepted risk, not a note)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'risk owner accepts the deferral itself' \
  "claim liveness (deferral: owner approves the deferral)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'the first landing that pays the cost' \
  "claim liveness (deferral: bounded by an observable end event)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'the next one that invokes or modifies the mechanism' \
  "claim liveness (deferral: the bound is whoever PAYS, not whoever edits)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'the per-change cost being paid meanwhile' \
  "claim liveness (deferral: the standing cost is recorded)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'escalates through `feature-risk-router` instead of renewing quietly' \
  "claim liveness (deferral: expiry escalates, never renews silently)"
assert_in_section "$MECHANISM_REF" '## Mechanism-operability check' 'about its own landing is not an acceptance' \
  "claim liveness (obligation: self-acceptance is rejected)"
# The entrypoint must advertise the second trigger in the SAME bullet as the load
# pointer, for the same routing reason assert_same_bullet exists above: the actor
# who withdraws a claim never matches the design-time phrasing, so a firing signal
# that lost its pointer would route that actor nowhere.
assert_same_bullet "$PRODUCT_SKILL" 'and again when a landing withdraws or downgrades the evidentiary claim' \
  "references/design-review-gate-mechanics.md" "claim liveness (entry signal+pointer)"
# The shared-skill instantiation reaches the rule only through this pointer; the
# observed failure (round 028) was a shared-skill gate, so losing it re-opens the
# exact path that failed. Co-location is the assertion, not presence: this side is
# ONLY a pointer, so a check on the trigger phrase alone would stay green after the
# destination path is deleted from it — leaving a reader who is told a fifth firing
# point exists and never told where the rule lives, which is the reachability
# failure this whole round exists to close.
assert_same_paragraph "$REPO_ROOT/skills/skill-extraction-workflow/references/dual-track-review-gate.md" \
  'withdraws or downgrades the evidentiary claim an existing gate rests on' \
  "product-rd-workflow/references/design-review-gate-mechanics.md" \
  "claim liveness (shared-skill instantiation pointer)"

# 2. Text-consistency pins for intent recovery and retained boundaries.
assert_contains "$PRE_FINAL_REF" 'even without a `proposed-next:` marker' "assent binding (unmarked recovery)"
assert_contains "$PRODUCT_SKILL" 'A missing, repeated, or conflicting marker triggers intent recovery, not a stop.' "assent binding (format recovery)"
assert_contains "$PRE_FINAL_REF" 'A marker alone never supplies missing authority' "assent binding (authority boundary)"
assert_contains "$PRODUCT_SKILL" 'Scope each blocker to its dependent action or claim.' "continuation (dependent blocker scope)"
assert_contains "$PRODUCT_SKILL" 'An unproven cause blocks the speculative patch, not available diagnosis' "continuation (diagnosis recovery)"
assert_contains "$PRODUCT_SKILL" 'Every user reply immediately following an assistant message that states or implies a next action requires a visible `continuing:` or `blocked:` outcome before finalizing' "continuation (mandatory reply outcome)"
assert_contains "$PRE_FINAL_REF" 'Independent work must neither depend on the pending verdict nor modify the candidate being evaluated.' "continuation (independence boundary)"
assert_contains "$PRODUCT_SKILL" 'Never bypass the blocked gate, invent a pass, widen scope' "continuation (no gate bypass)"
assert_same_bullet "$PRODUCT_SKILL" 'Quality-gate failures require diagnosis and available related behavior-preserving cleanup before escalation' \
  'references/refactoring-discipline.md' "quality gate (entry signal+pointer)"
assert_contains "$PRE_FINAL_REF" 'inspect and perform a safe structural cleanup necessary for the authorized delivery when available, including baseline failures that block it, then rerun the gate and affected tests' "quality gate (remediation before escalation)"
# These pins prove the repair rule and its route survive; they do not prove
# an agent executed repair. F35-F38 are the separate advisory task scenarios.
REPAIR_REF="$REPO_ROOT/skills/product-rd-workflow/references/refactoring-discipline.md"
assert_same_line "$REPO_ROOT/agent-context/session-start.md" 'If a failed check blocks delivery, even a baseline one' 'defect-diagnosis' "quality gate (baseline failure firing route)"
assert_same_line "$REPO_ROOT/skills/defect-diagnosis/SKILL.md" 'Required failures, including inherited debt' 'rerun that check before handoff' "quality gate (entry reruns failed check)"
assert_same_line "$REPO_ROOT/skills/defect-diagnosis/SKILL.md" 'Required failures, including inherited debt' 'Read [repair-before-handoff]' "quality gate (entry loads handoff boundary)"
assert_in_section "$REPAIR_REF" '## Responding to quality gates' 'A baseline comparison establishes attribution; it does not by itself make a delivery blocker unrelated.' "quality gate (attribution is not exclusion)"
assert_in_section "$REPAIR_REF" '## Responding to quality gates' 'extra files or inherited origin alone do not qualify' "quality gate (tradeoff needs consequences)"
assert_in_section "$PRE_FINAL_REF" '## Gate triggers and outcome contract' 'cite the failure output, repair attempts (or evidence that repair is unsafe or outside authority), and residual blocker' "quality gate (blocked requires evidence)"
# Goal-authority retention is static evidence; F39-F40 exercise the separate
# advisory decisions. Host permission mechanisms are not changed by these pins.
assert_same_line "$REPO_ROOT/AGENTS.md" 'Judge authorization by the delivery goal the user has stated' 'When the user authorizes only one step, asks only for status, says to stop or limits the scope, stay within that limit' "goal authority (root scope and stop)"
assert_contains "$REPO_ROOT/docs/npm-release.md" 'Do not ask again for each prerequisite' "goal authority (release follows through)"
assert_contains "$REPO_ROOT/skills/release-coordination/SKILL.md" 'Existing host permission checks and resource-owner requirements still apply' "goal authority (host and resource boundary)"
assert_contains "$REPO_ROOT/skills/worktree-isolation/references/merge-and-teardown.md" 'For fixes, new commits or new MRs/PRs that the agent completes within the authorized goal or batch, refresh the checks, reviews and status first, and do not ask for permission again' "goal authority (repair refreshes evidence)"
assert_contains "$REPO_ROOT/skills/product-rd-workflow/references/refactoring-discipline.md" 'do not ask again merely because it involves refactoring' "quality gate (authorized cleanup)"
assert_contains "$REPO_ROOT/skills/product-rd-workflow/references/refactoring-discipline.md" 'Do not abbreviate meaningful names, remove necessary explanations, pack statements, fragment responsibilities arbitrarily, or change the threshold/history just to satisfy a counter.' "quality gate (readability and metric integrity)"
assert_contains "$REPO_ROOT/skills/product-rd-workflow/references/refactoring-discipline.md" 'Broader redesign and breaking changes retain their scope and approval checks.' "quality gate (scope and compatibility boundary)"
assert_same_bullet "$PRODUCT_SKILL" 'Affirmative-assent binding rule' \
  "references/pre-final-continuation-gate.md" "assent binding (entry signal+pointer)"
assert_contains "$PRODUCT_SKILL" 'self-classifying the reply or marker away is never an exit' "assent binding (entry no-exit clause)"

# 3. Owner invoke bar
assert_contains "$ENTRY_GATE_REF" 'The invoke bar applies to every field that names an owner' "invoke bar (destination)"
assert_same_bullet "$PRODUCT_SKILL" 'delegation being plausible at all loads `multi-agent-delegation`' \
  "references/implementation-entry-reentry-gate.md" "invoke bar (entry signal+pointer)"

# 4. Deep self-audit / walked enumeration
assert_contains "$LIFECYCLE_REF" 'walked enumeration over the properties this delivery asserts' "self-audit (destination)"
assert_same_bullet "$PRODUCT_SKILL" 'external review is the backstop for what the audit missed' \
  "references/delivery-lifecycle.md" "self-audit (entry signal+pointer)"

# 5/6. Upstream-authority no-copy rule and its dependency default
assert_contains "$SYNC_REF" 'The same no-copy rule governs any UPSTREAM AUTHORITY the repo does not own' "no-copy rule (destination)"
assert_contains "$SYNC_REF" 'default to the access-controlled pointer + revision' "dependency default (destination)"
assert_same_bullet "$PRODUCT_SKILL" 'upstream-owned value set' \
  "references/sync-spec-repo-contract.md" "no-copy rule (entry signal+pointer)"
assert_contains "$PRODUCT_SKILL" 'cite the access-controlled pointer + revision' "dependency default (entry variant)"

# 7. Model-visible accounting invariant (agent session persistence, round 030).
# The clause is a security-owner-approved rule whose historical failure modes are
# each a specific sentence: forcing raw persistence (r4), accepting mutable
# reference targets (r5), and leaving a plain digest as the only residue (r6).
# One assertion per obligation, section-bound, for the same reasons as family 1b:
# a sentence-level anchor stays green while a sub-obligation inside it is
# deleted, and a whole-file grep cannot tell a normative rule from a mention.
# The same limits stated there apply here: these pins catch deletion,
# rewording-away, and relocation — not a weakening sentence added beside them;
# that is the dual-track review's job.
PERSISTENCE_REF="$REPO_ROOT/skills/llm-inference-integration/references/agent-session-persistence.md"
PERSISTENCE_POLICY_SECTION='## 3. A persistence policy decides what is durable, ephemeral, or truncated'
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'client-dispatched envelope must carry' \
  "model-visible accounting (invariant: envelope items are the accounted set)"
# Review round 27 (codex) P1: weakening "exactly one" to "one or more" kept
# the lead pin green — the uniqueness quantifier gets its own pin.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'exactly one durable accounting classification' \
  "model-visible accounting (invariant: the classification is exactly one)"
# Review round 3 (codex): the invariant pin alone lets the three class
# DEFINITIONS be deleted or weakened while everything stays green, and the raw
# class needed byte-equivalence semantics (a persistence-redacted item is not
# what the model saw, so calling it raw breaks replay while completeness checks
# pass). One pin per class definition, plus the raw-semantics pair.
# Review round 22 (codex) P1: "byte-equivalent to what the model saw"
# contradicted the provider-effective scoping, which admits consumption is
# unverifiable — raw binds to the envelope item, the only thing the client can
# actually guarantee bytes for.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'byte-equivalent to its item in the' \
  "model-visible accounting (class: raw means byte-equivalent to the envelope item)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'transformed by persistence-time' \
  "model-visible accounting (class: a redacted item does not classify raw)"
# Review round 4 (codex) P1: raw's out-of-line parenthetical re-opened the
# availability hole — an out-of-line store may purge before the log expires or
# deny the replay principal, yet the raw class required neither. Out-of-line is
# by-reference by definition; pinned so the routing sentence cannot be dropped.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'A payload stored out-of-line classifies by' \
  "model-visible accounting (class: out-of-line payloads classify by reference, never raw)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'the log carries an immutable, versioned reference' \
  "model-visible accounting (class: by-reference means immutable versioned reference)"
# Review round 7 (codex) P2: "plus a digest" was droppable — the reference pin
# does not require a digest and the keyed-residue pins only constrain a digest
# when one exists, so the class could lose its integrity requirement silently.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'plus a digest, and the referenced store keeps the item' \
  "model-visible accounting (class: a by-reference record carries a mandatory digest)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'an explicit marker carrying the reason' \
  "model-visible accounting (class: non-reconstructable carries a reason)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'digest or an explicit no-digest note' \
  "model-visible accounting (class: non-reconstructable carries a keyed digest or a no-digest note)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'no envelope item without a classification' \
  "model-visible accounting (obligation: assertions check completeness)"
# Review round 9 (codex) P1: a crash between model dispatch and the append, or
# a duplicating retry, leaves items a log-only audit cannot see — completeness
# was only as real as whatever reached the log. Round 10 deepened it: a manifest
# of ids+classifications alone still passes while a raw item's CONTENT never
# landed, so the pre-dispatch commit carries each classification's evidence.
# Four teeth, pinned individually.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" "durably commit each item's complete accounting record" \
  "model-visible accounting (obligation: the complete accounting record commits before dispatch)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" "and that classification's evidence" \
  "model-visible accounting (obligation: the pre-dispatch commit includes the classification's evidence)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'failing closed if that commit fails' \
  "model-visible accounting (obligation: a failed manifest commit fails closed)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'reuses the ids so a replayed' \
  "model-visible accounting (obligation: retries deduplicate by stable item ids)"
# Review round 11 (codex) P1: with no authoritative denominator, an
# under-enumeration defect commits records for a subset and the audit checks
# the log against that same subset — a dropped item (injected instructions
# included) is invisible. The manifest derives from the finalized dispatch
# payload itself; both teeth pinned.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'invocation-scoped manifest from the finalized dispatch payload' \
  "model-visible accounting (obligation: the manifest derives from the finalized dispatch payload)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'rather than against whatever subset of' \
  "model-visible accounting (obligation: the audit denominator is the invocation manifest)"
# Review round 12 (codex) P1: deriving manifest and records from a payload that
# middleware can still mutate re-opens the commit-to-send window — the model
# sees the changed payload while the audit passes against the unchanged
# manifest. Sealed-envelope closure, both teeth pinned.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'derive the manifest and records from that sealed envelope' \
  "model-visible accounting (obligation: manifest and records derive from the sealed envelope)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'transport and retries send only the sealed envelope' \
  "model-visible accounting (obligation: transport sends only the sealed envelope)"
# Review round 13 (codex), two P1s: (a) after a transport failure or lost ack
# the log was indistinguishable from a consumed invocation, and an id-reusing
# retry could invoke the model twice while accounting showed one — the attempt
# needs its own durable states and provider idempotency key; (b) fail-closed
# auditing bricked pre-accounting sessions, and synthesizing records for them
# would fabricate evidence — the schema is versioned and prospective, legacy
# history carries a typed marker. Four teeth, pinned individually.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'prepared, dispatch-attempted, then accepted or' \
  "model-visible accounting (obligation: durable attempt states around the sealed envelope)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'shows as two attempts even while item accounting deduplicates' \
  "model-visible accounting (obligation: a possible double invocation is visible as two attempts)"
# Review rounds 15/16 (codex) P1s: appending dispatch-attempted AFTER calling
# the provider loses the attempt on a crash between send and append, and a
# wording that let `prepared` satisfy the pre-transport commit kept that window
# open. The durable state that commits pre-transport IS dispatch-attempted, and
# post-transport transitions are accepted/delivery-uncertain only.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'dispatch-attempted state (unique attempt id plus that key) commits before transport' \
  "model-visible accounting (obligation: dispatch-attempted itself commits before transport)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'after transport the state moves only to' \
  "model-visible accounting (obligation: post-transport states come from the closed enumeration)"
# Review round 26 (codex) P1: the closed post-transport enumeration had no
# place for a definitive provider rejection before model execution, forcing
# false uncertainty. `rejected` is provider-attested and records that no
# invocation occurred.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'provider-attested definitive rejection' \
  "model-visible accounting (obligation: rejected is provider-attested with no invocation)"
# Self-audit after round 27 (lifecycle walk, both found by the implementer, not
# a reviewer): (H1) a corrected resend after `rejected` must be a NEW sealed
# invocation — an idempotency key may only ever cover one identical payload;
# (H2) the rejected-exposure event had no content constraint.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'new sealed invocation with its own envelope and key' \
  "model-visible accounting (obligation: a corrected resend after rejected is a new invocation)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'itself under the same discipline as every exposure record' \
  "model-visible accounting (obligation: the rejected-exposure event carries no value or plain digest)"
# Review round 17 (codex) P1: a crash just after the dispatch-attempted commit
# and a crash after provider acceptance leave the same record, so recovery
# could either drop a delivered invocation or blind-retry into a double one.
# Stale records resolve to delivery-uncertain, reconcile by provider request
# id, and auto-retry only under provider-guaranteed idempotency.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'treats a stale dispatch-attempted record as delivery-uncertain' \
  "model-visible accounting (obligation: recovery resolves stale attempts to delivery-uncertain)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" "provider-guaranteed idempotency with the invocation's original key" \
  "model-visible accounting (obligation: auto-retry only under provider-guaranteed idempotency with the original key)"
# Review round 21 (codex) P1: a retry that mints a fresh idempotency key is a
# distinct request to the provider — the model runs twice while the accounting
# shows a retry. The key binds to the sealed logical invocation.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'a retry that mints a fresh key is a second invocation' \
  "model-visible accounting (obligation: a fresh-key retry counts as a second invocation)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'uncertainty is surfaced, not retried through' \
  "model-visible accounting (obligation: unresolved uncertainty is surfaced, never retried through)"
# Challenge (chain r23) P1: a record committed but never dispatch-attempted had
# no recovery path — indefinitely prepared, surfacing nothing, stranding
# committed evidence. Cancel-or-resume, both teeth pinned.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'A stale prepared record — committed but never' \
  "model-visible accounting (obligation: stale prepared records are recovered explicitly)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'resume by committing dispatch-attempted and sending the identical sealed' \
  "model-visible accounting (obligation: resume recommits dispatch-attempted with the identical envelope)"
# Review round 21 (codex) P1: raw evidence could be durably committed before
# the pre-transport secret scan rejected the envelope, leaving the value in the
# log with the erasure transition scoped to post-model discovery only.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'runs before accounting evidence is derived or committed' \
  "model-visible accounting (obligation: the secret scan precedes evidence derivation and commit)"
# Review round 24 (codex) P1: a scanner timeout/error/absence read as "no
# detection" and the envelope shipped unscanned — the scan itself fails closed.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'never reads as no detection' \
  "model-visible accounting (obligation: a failed or absent scan never reads as clean)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'the late-discovery transition below applies to the aborted dispatch' \
  "model-visible accounting (obligation: an aborted dispatch with prior persistence takes the erasure transition)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'Version the accounting schema and apply it prospectively' \
  "model-visible accounting (obligation: the schema is versioned and prospective)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'never synthesized classifications' \
  "model-visible accounting (obligation: legacy history is marked, never fabricated)"
# Review round 14 (codex) P1: a provider that injects, truncates, or compacts
# server-side makes the model's effective context differ from the sealed
# envelope while every local record passes — the guarantee must claim the
# client-dispatched envelope and mark the rest unverifiable, not imply
# full fidelity it cannot see. Both teeth pinned.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'scoped to what the client dispatched' \
  "model-visible accounting (obligation: the guarantee is scoped to client-dispatched context)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'typed model-context-unverifiable marker' \
  "model-visible accounting (obligation: absent provider evidence, unverifiability is marked)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'resolve them by reference at the boundary' \
  "model-visible accounting (obligation: secrets are reference-resolved, never model-visible raw)"
# Review round 19 (codex) P1: a secret DETECTED before dispatch was accounted
# for and then sent anyway — the rule only failed closed on commit failure, so
# accounting a known exposure licensed shipping it. Detection aborts transport;
# the leak classification is reserved for post-dispatch discovery.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'before dispatch aborts the transport' \
  "model-visible accounting (obligation: a detected secret aborts the dispatch)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'accounting for a known exposure never licenses sending it' \
  "model-visible accounting (obligation: accounting never licenses sending a known exposure)"
# Challenge (chain r20) P1: an unrecognized secret classified raw leaves its
# value readable in the append-only log after late discovery — relabeling did
# not touch the persisted bytes. The late-discovery transition has four teeth,
# pinned individually.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'covers every class that persisted content' \
  "model-visible accounting (obligation: late discovery covers raw and by-reference items)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'contain read access to the affected records and the referenced target at once' \
  "model-visible accounting (obligation: containment reaches the referenced target too)"
# Review round 25 (codex) P1: erasure named the value and replicas but not the
# plain integrity digest legitimately stored beside a raw record — once the
# value is erased, that digest is the enumerable residue of a low-entropy
# secret. The erasure list includes it.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'erase the persisted or referenced content, its replicas, and any digest or' \
  "model-visible accounting (obligation: erasure covers content, replicas, digests, and derived identifiers)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'recording any residue that could not be erased' \
  "model-visible accounting (obligation: unerased residue is recorded in the exposure event)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'A mutable reference target does not qualify:' \
  "model-visible accounting (obligation: immutable reference targets only)"
# Review round 1 (codex) P1: "policy at least as strict" was wrong on both axes —
# a store purging EARLIER than the log, or denying the replay principal, passed
# the old wording while replay silently failed. The criterion is availability +
# authorization, and both corrected clauses are pinned so a reword back to the
# strictness proxy reds here.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" "resolvable for the session log's whole retention horizon" \
  "model-visible accounting (obligation: by-reference availability spans the retention horizon)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'or denies the replay principal,' \
  "model-visible accounting (obligation: the replay principal keeps access)"
# Review round 5 (codex) P2: the no-broader-access clause was the one criterion
# of the by-reference class left unpinned — droppable while the horizon and
# principal pins stayed green, widening who can read replay data.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'with access no broader than' \
  "model-visible accounting (obligation: reference-store access is no broader than the log policy)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'it must never force raw persistence' \
  "model-visible accounting (obligation: audits records, never forces persistence)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'the accounting records a typed exposure event' \
  "model-visible accounting (obligation: leaked secret becomes a typed exposure event)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'never the value, and never a plain digest of it' \
  "model-visible accounting (obligation: no value and no plain digest of a leaked secret)"
# Review round 1 (codex) P1: a leaked secret was covered by the exactly-one-
# classification invariant yet assigned no class, so a consumer had to leave it
# unclassified or invent one that could retain forbidden material. The corrected
# clause names the class and forbids the other two; pinned so the assignment
# cannot be dropped while the exposure-event pin stays green.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'explicit no-digest note — never raw, never by reference' \
  "model-visible accounting (obligation: a leaked secret classifies non-reconstructable, no digest)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'allowed only where the same record already persists the content raw' \
  "model-visible accounting (obligation: plain digest only beside raw content)"
# Review round 6 (codex) P1: a content-addressed id IS a plain content hash, so
# a low-entropy value stored out-of-line under a conventional CAS id was
# enumerable from the log while every digest pin stayed green — the rule keyed
# the companion digest and forgot the identifier. Both teeth pinned.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'A content-derived reference identifier is a digest under this rule' \
  "model-visible accounting (obligation: reference identifiers fall under the digest rule)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'never a plain content hash of the referenced content' \
  "model-visible accounting (obligation: no plain content hash as the log-visible identifier)"
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'keyed digest with a non-secret key-id and algorithm-id' \
  "model-visible accounting (obligation: residue digests are keyed)"
# Review round 2 (codex) P1: the keyed-digest pin stays green with the
# retained-keyring / rotation clause deleted, and without that clause an
# implementation may discard old keys on rotation, leaving retained
# by-reference records unverifiable before the log expires. Pinned separately
# so dropping or weakening rotation semantics reds while the keyed pin alone
# would stay green.
assert_in_section "$PERSISTENCE_REF" "$PERSISTENCE_POLICY_SECTION" 'verified against a retained keyring, rotation handled as' \
  "model-visible accounting (obligation: keyring is retained across rotation)"
assert_in_section "$PERSISTENCE_REF" '## Non-negotiables' 'residue of an item is keyed, never plain' \
  "model-visible accounting (non-negotiable bullet present)"

# 8. Sandbox-denial triage and controlled privilege escalation (round 031, E5).
# The clause is a security-owner-approved rule whose historical failure mode is
# the 023 review P1: the source rule's "retry with escalation before diagnosing"
# default is safe only for a repo's own trusted commands, and generalized as
# written it lets a repo-controlled command use a sandbox denial as a pretext to
# obtain host credentials or network. One assertion per obligation, section-bound,
# with the same limits as families 1b and 7: these pins catch deletion,
# rewording-away, and relocation — not a weakening sentence added beside them;
# that is the dual-track review's job.
EXTRACTION_METHOD_REF="$REPO_ROOT/skills/skill-extraction-workflow/references/source-to-skill-extraction.md"
BLOCKED_VERIFICATION_SECTION='## Blocked Verification And Source-Read Remediation'
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'Sandbox-denial triage precedes any escalation' \
  "controlled escalation (invariant: triage before escalation, never a default)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never inference from a bare non-zero exit' \
  "controlled escalation (triage: denial evidence is observed, not inferred)"
# Challenge round 2 (codex, chain ua11) P1: "observed denial" without a
# provenance requirement let command-controlled stderr fake an EPERM story.
# Denial evidence comes from the host's own enforcement/telemetry channel,
# bound to the invocation and denied capability; command output alone never
# qualifies.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'trusted host-controlled enforcement or telemetry channel' \
  "controlled escalation (triage: denial evidence provenance is the host channel)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" "never the command's own stdout/stderr alone" \
  "controlled escalation (triage: command-controlled output alone is never denial evidence)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'classifies as genuine for this rule and never qualifies for escalation' \
  "controlled escalation (triage: indeterminate fails closed)"
# Challenge round 1 (codex, chain ua10) P1: a run can show BOTH a genuine
# failure and a deliberately-triggered denial; forcing only indeterminate to
# genuine let mixed evidence justify a grant. The denial must be the sole
# proximate cause, mixed/conflicting evidence classifying as genuine.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'so does mixed or conflicting evidence' \
  "controlled escalation (triage: mixed or conflicting evidence classifies as genuine)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'the sole proximate cause preventing completion' \
  "controlled escalation (triage: the denial must be the sole proximate cause)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'bypassing one via escalation is prohibited' \
  "controlled escalation (invariant: genuine failures are never escalated around)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'only when every condition holds' \
  "controlled escalation (gate: conditions are conjunctive, refusal falls back to blocked)"
# Review round 10 (codex, chain ua9) P2: the walk only proves pins that exist,
# so unpinned obligations were silently deletable. Full obligation-to-pin
# enumeration re-walked; the six gaps found are pinned here.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'otherwise the item stays `blocked` with the normal remediation record' \
  "controlled escalation (gate: refusal falls back to the blocked record, stated not implied)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never pasted' \
  "controlled escalation (condition 2: credential grants stay reference-resolved, never pasted)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 're-run **unchanged**' \
  "controlled escalation (condition 2: the command is re-run unchanged)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'host policy permits the grant AND the user approves' \
  "controlled escalation (condition 3: host policy and user approval are both required)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'this specific escalation' \
  "controlled escalation (condition 3: approval is for this specific escalation)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never inferred by the agent' \
  "controlled escalation (condition 3: approval is never agent-inferred)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'reviewed this session by the operator side' \
  "controlled escalation (condition 1: command trust is in-session review)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" "never because the repo's own docs say to run them" \
  "controlled escalation (condition 1: repo entrypoints are untrusted until reviewed)"
# Review round 1 (codex) P1: binding trust to the command string is a TOCTOU
# hole — the blocked first run or a concurrent actor rewrites a script, symlink
# target, or generated file, and the textually unchanged re-run resolves to
# unreviewed content under the grant. Trust binds to content identity, verified
# at the escalated re-run, failing closed. Three teeth, pinned individually.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'binds to the reviewed content, not the command string' \
  "controlled escalation (condition 1: trust binds to content identity, not the command string)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 're-verify them immediately before the escalated re-run' \
  "controlled escalation (condition 1: content identity is re-verified at the escalated re-run)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'failing closed to re-review on any mismatch' \
  "controlled escalation (condition 1: a content mismatch fails closed to re-review)"
# Review round 2 (codex, chain ua1) P1: verify-then-execute on a live path is
# non-atomic — after re-verification a concurrent actor swaps the file before
# the unchanged command opens it. The re-run executes the reviewed snapshot
# itself, or verifies the exact bytes it subsequently executes. Both teeth pinned.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'executes the reviewed snapshot itself' \
  "controlled escalation (condition 1: the re-run executes the reviewed snapshot or verified bytes)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never a live path re-verified separately from execution' \
  "controlled escalation (condition 1: no verify-then-execute swap window on a live path)"
# Review round 3 (codex, chain ua2) P1: atomic verify-and-execute stated only
# for "the re-run" leaves descendants open — a reviewed parent running from its
# snapshot can still invoke a swapped live helper under the grant. Chain-wide
# requirement pinned.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'every repository-controlled executable or loadable code unit in the runtime chain' \
  "controlled escalation (condition 1: snapshot-or-atomic-verify holds chain-wide, descendants included)"
# Review round 4 (codex, chain ua3) P1: sealing keyed to executables/loadable
# code leaves non-code inputs open — swapped configuration, data, environment
# files, or symlink targets change what the reviewed code does under the grant.
# Review round 6 (codex, chain ua5) P1 widened the origin: content fetched over
# the granted network/IPC/host channel during the re-run is equally mutable and
# untrusted. Sealing is keyed by effect; an unsealable input refuses the
# escalation.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'every untrusted mutable input that can affect privileged behavior' \
  "controlled escalation (condition 1: sealing is keyed by effect over every untrusted origin)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'content fetched over the granted network' \
  "controlled escalation (condition 1: sealing covers content fetched over the granted channel)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'when such an input cannot be sealed' \
  "controlled escalation (condition 1: an unsealable input refuses the escalation, fail closed)"
# Review round 5 (codex, chain ua4) P1: naming non-code inputs "sealed" while
# the consumption mechanics stayed code-only let a verified configuration be
# consumed as swapped bytes. Non-code inputs consume under the same discipline
# as code — snapshot, or verified bytes held stable through use.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'held stable through use' \
  "controlled escalation (condition 1: non-code inputs consume verified bytes held stable through use)"
# Review round 8 (codex, chain ua7) P1: "verified" without an anchor lets an
# attacker-controlled channel response be verified-and-stable yet unapproved.
# Verification anchors to an immutable expected identity reviewed before
# escalation and bound into the approval; no pre-grant identity means blocked.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'verified against an immutable expected identity' \
  "controlled escalation (condition 1: verification anchors to a pre-reviewed expected identity)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'no expected identity can be established before the grant' \
  "controlled escalation (condition 1: no pre-grant expected identity means blocked)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never from unreviewed mutable input' \
  "controlled escalation (net invariant: privileged behavior derives only from reviewed, approval-bound content)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'narrowest blocked capability only' \
  "controlled escalation (condition 2: grant minimality)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never a general sandbox disable' \
  "controlled escalation (condition 2: no general sandbox disable)"
# Challenge round 4 (codex, chain ua13) P1: approval bound a capability NAME —
# a credential reference, host, or path that can re-resolve to a different
# account, endpoint, object, or principal before the privileged run. The grant
# binds the canonical resolved identity, re-verified atomically at use.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'canonical resolved capability identity' \
  "controlled escalation (condition 2: the grant binds the resolved capability identity, not the name)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'any resolution change treated as a mismatch' \
  "controlled escalation (condition 2: a capability re-resolution is a mismatch)"
# Challenge round 7 (codex, chain ua22) P2: the atomic re-resolution clause sat
# between two pinned phrases and was itself deletable.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 're-resolved and verified atomically at use' \
  "controlled escalation (condition 2: capability identity re-resolves atomically at use)"
# Challenge round 8 (codex, chain ua23) P2: the mismatch CONSEQUENCE clause was
# itself deletable while the mismatch pin stayed green.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'invalidates approval and denial record alike' \
  "controlled escalation (condition 2: a resolution mismatch invalidates approval and denial record)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'once per approval' \
  "controlled escalation (condition 2: single unchanged re-run per approval)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'binds to this command, this capability, this session' \
  "controlled escalation (condition 3: approval binding)"
# Review round 7 (codex, chain ua6) P1: approval bound only to command string,
# capability, and session let an old approval authorize content re-reviewed
# after a mismatch. Approval also binds the reviewed content identity; a
# mismatch invalidates it and re-reviewed content needs fresh user approval.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'the reviewed content identity it was granted for' \
  "controlled escalation (condition 3: approval binds the reviewed content identity)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'content re-reviewed after a mismatch needs fresh user approval' \
  "controlled escalation (condition 3: re-reviewed content needs fresh approval)"
# Challenge round 3 (codex, chain ua12) P1: denial evidence bound only to
# invocation/capability let content B inherit content A's denial record after a
# mismatch and re-review. Denial evidence binds the executed content identity;
# mismatch invalidates it and the new identity re-establishes its own denial.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'produced by an unprivileged run of the same reviewed content identity' \
  "controlled escalation (condition 3: denial evidence binds the executed content identity)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'also invalidates the prior denial record' \
  "controlled escalation (condition 3: a mismatch invalidates the denial record too)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never cached, never standing' \
  "controlled escalation (condition 3: no cached or standing approval)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'any product sandbox that is itself under test' \
  "controlled escalation (condition 4: product sandbox under test is untouchable)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'records the sandbox-denial evidence either way' \
  "controlled escalation (condition 4: denial evidence recorded on every outcome)"
# Challenge round 5 (codex, chain ua16) P1: the denied first run may already
# have performed non-denied side effects, which the unchanged escalated re-run
# would duplicate or compound. Condition 5 accounts for prior effects before
# any re-run; unaccountable effects stay blocked.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'proven absent, rolled back, or contained' \
  "controlled escalation (condition 5: prior external effects are accounted for)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'cannot duplicate or compound a side effect' \
  "controlled escalation (condition 5: the re-run cannot duplicate prior side effects)"
# Review round ua17 P1: "contained" alone left the duplicate inside the
# container, materialized by a later commit or export. Contained state resets
# to the pre-run snapshot (or a proven idempotency/dedup guarantee applies).
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'discarded or reset to its pre-run snapshot' \
  "controlled escalation (condition 5: contained state resets before the re-run)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'containment alone never qualifies' \
  "controlled escalation (condition 5: containment alone is not accounting)"
# Challenge round 6 (codex, chain ua18) P1: condition-5 accounting evidence had
# no provenance requirement, so command output could claim absence/rollback.
# The same host-channel provenance as denial evidence applies, bound to the
# invocation, content identity, and affected targets.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'independently verified transactional or state telemetry' \
  "controlled escalation (condition 5: accounting evidence has trusted provenance)"
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'never proving absence, rollback, or deduplication' \
  "controlled escalation (condition 5: command output alone never proves accounting)"
# Review round ua19 P2: the A15 binding sub-clause was itself unpinned.
assert_in_section "$EXTRACTION_METHOD_REF" "$BLOCKED_VERIFICATION_SECTION" 'bound to the exact unprivileged invocation, reviewed content identity, and affected targets' \
  "controlled escalation (condition 5: accounting evidence binds invocation, content, and targets)"
# Review round ua14 P2: the escalation rule body lives in this reference, so
# prove the entrypoint's mandatory blocked-read rule still routes readers to
# the owning section (dual-side discipline, same rationale as family 1b) —
# firing signal and pointer must share the entrypoint bullet.
assert_same_bullet "$EXTRACTION_SKILL" 'A blocked source read is not closed by naming the blockage' \
  "references/source-to-skill-extraction.md#blocked-verification-and-source-read-remediation" \
  "controlled escalation (reachability: entrypoint routes to the Blocked Verification section)"
DESIGN_LEDGER_REF="$REPO_ROOT/skills/skill-extraction-workflow/references/design-and-ledger-extraction.md"
assert_same_bullet "$EXTRACTION_SKILL" 'Keep an extraction ledger during analysis' \
  "references/design-and-ledger-extraction.md#extraction-ledger" \
  "ledger split (reachability: Step 4 routes candidate-rule ledger to design-and-ledger-extraction.md#extraction-ledger)"
assert_same_bullet "$EXTRACTION_SKILL" 'Record the provenance-to-target diff for any extraction beyond wording-only cleanup.' \
  "references/design-and-ledger-extraction.md#decision-persistence" \
  "ledger split (reachability: Step 6 routes decision persistence to design-and-ledger-extraction.md#decision-persistence)"
assert_same_line "$DESIGN_LEDGER_REF" 'Load this reference for any source-derived rule extraction' \
  '`## Extraction Ledger` during analysis and `## Decision Persistence` before closeout' \
  "ledger split (scope: design-and-ledger-extraction.md applies to any source-derived rule extraction)"
assert_in_section "$DESIGN_LEDGER_REF" "## Extraction Ledger" \
  '| Origin | Source IDs read before drafting | Evidence | Candidate rule | Conflict | Decision | Target | Reason |' \
  "ledger split (substance: Extraction Ledger preserves canonical 8-column schema)"
assert_in_section "$DESIGN_LEDGER_REF" "## Decision Persistence" \
  'retain rule origin, source IDs read before drafting, and concrete observations' \
  "ledger split (substance: Decision Persistence retains rule origin, pre-draft source IDs, and observations)"

# --- Family 9: review-program process controls (multi-round program discipline) ---
# One assertion per obligation sentence, SECTION-BOUND to the owning rule (review
# round 1 P1: whole-file assert_contains lets a relocated or duplicated phrase stay
# green), enumerated sentence-by-sentence per the reverse-coverage rule this family
# itself pins: each pin shown RED under its own applied deletion AND relocation
# mutation in a throwaway copy with the unmutated control green.
DUAL_TRACK_REF="$REPO_ROOT/skills/skill-extraction-workflow/references/dual-track-review-gate.md"
LEDGER_REF="$REPO_ROOT/skills/skill-extraction-workflow/references/source-register.md"
WALK_REF="$REPO_ROOT/skills/testing-strategy/references/run-killing-mutation-walk.md"
DT_SELF_AUDIT_SECTION='### The self-adversary enumeration — method detail (relocated from `SKILL.md`)'
DT_AUTHORITY_SECTION='### Findings and dispositions'
DT_LANE_SECTION='### The extraction review lane: one review, one challenge'
TS_CORE_RULES_SECTION='## Core Rules'
WALK_PROBE_SECTION='## Encoded Probe For Destructive Artifacts'
LEDGER_RULE_PARAGRAPH='Round-consolidation rule (append-once)'

# Each owning rule-LINE is section-anchored once; every clause pin then binds to its
# rule's own physical line (round-2 challenge P1: convergence and continuation pins
# bounded only by the shared section let a clause move between the two rules stay
# green — assert_same_line reds a cross-move as well as a deletion or relocation).
assert_in_section "$DUAL_TRACK_REF" "$DT_SELF_AUDIT_SECTION" '**Re-owe after fixes.**' \
  "process controls (re-owe rule anchored in the self-audit section)"
assert_in_section "$DUAL_TRACK_REF" "$DT_AUTHORITY_SECTION" 'A convergence or closure declaration must be written falsifiably.' \
  "process controls (falsifiable closure declaration anchored in the authority section)"
assert_in_section "$DUAL_TRACK_REF" "$DT_LANE_SECTION" '**Task authority.**' \
  "process controls (task authority anchored in the extraction review lane)"
# Remediation re-owes the pre-cover axes; third same-class round escalates to one full-matrix self-enumeration.
assert_same_line "$DUAL_TRACK_REF" 'remediation text written mid-round re-owes the draft-time axes BEFORE the candidate goes back to the reviewer' \
  '**Re-owe after fixes.**' \
  "process controls (remediation re-owes pre-cover axes)"
assert_same_line "$DUAL_TRACK_REF" 'supplies findings in a **third** round' \
  '**Re-owe after fixes.**' \
  "process controls (escalation trigger: third same-class round)"
assert_same_line "$DUAL_TRACK_REF" 'stop the per-finding loop and run one full-matrix implementer self-enumeration' \
  '**Re-owe after fixes.**' \
  "process controls (escalation action: full-matrix enumeration)"
assert_same_line "$DUAL_TRACK_REF" 'before any further external round' \
  '**Re-owe after fixes.**' \
  "process controls (escalation sequencing: enumeration precedes the next external round)"
assert_same_line "$DUAL_TRACK_REF" 'states × failure points × orderings × residues × cross-references' \
  '**Re-owe after fixes.**' \
  "process controls (full-matrix axes named)"
# Convergence/closure declarations are falsifiable: named candidate/evidence/axes/open items, scoped adjectives.
assert_same_line "$DUAL_TRACK_REF" 'Name the commit it covers' \
  'must be written falsifiably' \
  "process controls (declaration names the candidate identity)"
assert_same_line "$DUAL_TRACK_REF" "each lane's terminal evidence, the axes/dimensions the closing self-audit actually crossed, and every standing open item by name" \
  'must be written falsifiably' \
  "process controls (declaration components named)"
assert_same_line "$DUAL_TRACK_REF" 'cannot be checked false and is inconclusive' \
  'must be written falsifiably' \
  "process controls (axis-free closure claim is inconclusive)"
assert_same_line "$DUAL_TRACK_REF" 'any "full X" adjective is scoped to the named axes, never wider' \
  'must be written falsifiably' \
  "process controls (full-adjective scoped to named axes)"
# Task authority: necessary passes are inherited, never relabelled, never a waiver or merge grant.
assert_same_line "$DUAL_TRACK_REF" 'necessary in-scope fixes, tests and review passes by default' \
  '**Task authority.**' "process controls (necessary review inherits task authority)"
assert_same_line "$DUAL_TRACK_REF" 'never relabels an Agent-run pass as newly human-requested' \
  '**Task authority.**' "process controls (no fabricated human request)"
assert_same_line "$DUAL_TRACK_REF" 'never infers a lane waiver from silence or from authorization to continue' \
  '**Task authority.**' "process controls (no inferred lane waiver)"
assert_same_line "$DUAL_TRACK_REF" 'Ask only for scope or authority the original task lacks, or when an explicit user limit' \
  '**Task authority.**' "process controls (real missing authority and user limits remain blocking)"
assert_same_line "$DUAL_TRACK_REF" 'waives no review, test or evidence obligation and grants no merge, publication or risk-acceptance authority' \
  '**Task authority.**' "process controls (passes are not a waiver or landing authority)"
assert_contains "$PRODUCT_SKILL" 'Necessary fixes, tests and review inherit task authorization' \
  "process controls (implementation entry reaches inherited authority)"
assert_contains "$PRE_FINAL_REF" 'continuation_basis=existing-task-scope' \
  "process controls (continuation router preserves task authority)"
assert_contains "$REPO_ROOT/skills/code-review/references/staged-review-contract.md" 'continuation_basis=existing-task-scope' \
  "process controls (runtime contract explains inherited authority)"
# Ledger append-once: rule sentences bound to the Round-consolidation paragraph.
assert_same_paragraph "$LEDGER_REF" 'APPEND each row to this ledger exactly once' \
  "$LEDGER_RULE_PARAGRAPH" \
  "process controls (ledger append-once)"
assert_same_paragraph "$LEDGER_REF" 'in the same squashed landing commit as the changes it declares' \
  "$LEDGER_RULE_PARAGRAPH" \
  "process controls (rows land with the changes they declare)"
assert_same_paragraph "$LEDGER_REF" 'corrected by re-pressing the unpushed landing commit' \
  "$LEDGER_RULE_PARAGRAPH" \
  "process controls (pre-push row correction re-presses, never edits)"
assert_same_paragraph "$LEDGER_REF" 'never an edit or a silent deletion' \
  "$LEDGER_RULE_PARAGRAPH" \
  "process controls (post-push correction supersedes, never edits)"
# Reverse pin coverage: artifact → pin; probes keep the self-contained walk honest.
assert_in_section "$TESTING_SKILL" "$TS_CORE_RULES_SECTION" 'coverage runs in the reverse direction, artifact → pin' \
  "process controls (reverse coverage direction)"
assert_in_section "$TESTING_SKILL" "$TS_CORE_RULES_SECTION" 'an unpinned obligation produces no signal in any walk and is silently deletable' \
  "process controls (unpinned obligation is silently deletable)"
assert_in_section "$TESTING_SKILL" "$TS_CORE_RULES_SECTION" 'must name the pin that reds on its deletion' \
  "process controls (entry rule: obligation sentence must name its pin)"
assert_same_bullet "$TESTING_SKILL" 'coverage runs in the reverse direction' \
  "references/run-killing-mutation-walk.md" \
  "process controls (reachability: reverse-coverage bullet routes to the walk reference)"
assert_in_section "$WALK_REF" "$WALK_PROBE_SECTION" 'a pinned section moved elsewhere in the file must still be matched' \
  "process controls (relocation probe)"
assert_in_section "$WALK_REF" "$WALK_PROBE_SECTION" "assert the entrypoint's route to it still resolves" \
  "process controls (reachability probe)"
assert_in_section "$WALK_REF" "$WALK_PROBE_SECTION" "mutants applied to a throwaway copy go RED there while the live tree's run stays green" \
  "process controls (tree-isolation probe)"
assert_in_section "$WALK_REF" "$WALK_PROBE_SECTION" 'the probe discovers its pin list by parsing the fixture rather than a hand-kept list' \
  "process controls (parser completeness probe)"
assert_in_section "$WALK_REF" "$WALK_PROBE_SECTION" 'every obligation sentence of the pinned artifact names its pin' \
  "process controls (walk cannot detect unpinned obligations)"

# Completion routing pins prove text reachability, not actual model execution.
# Tool-enabled completion replays are separate behavioral evidence.
COMPLETION_REF="$REPO_ROOT/skills/code-review/references/development-completion.md"
assert_contains "$REPO_ROOT/agent-context/session-start.md" 'After development, review automatically' "cross-host completion trigger"
assert_same_line "$REPO_ROOT/skills/code-review/SKILL.md" 'invoke this skill automatically before completion' 'references/development-completion.md' "review completion route"
assert_contains "$COMPLETION_REF" 'Do not wait for the user to request review.' "automatic invocation"
assert_same_line "$COMPLETION_REF" 'A failed quality check calls for available in-scope diagnosis and cleanup' \
  'refactoring-discipline.md#responding-to-quality-gates' "implementation owners reach quality-gate remediation"
assert_contains "$COMPLETION_REF" 'an implementation diff triggers this transition regardless of the task label' "actual diff controls review applicability"
assert_contains "$COMPLETION_REF" 'a superseded or unrelated instruction is not a skip for this task' "current skip instruction scope"
assert_contains "$COMPLETION_REF" 'report the actual diff classification and a concrete reason if review is inapplicable' "completion classification is observable"
assert_contains "$COMPLETION_REF" 'including untracked implementation files' "inapplicability includes inspected change evidence"
assert_contains "$PRE_FINAL_REF" 'If recovery adds an action or broadens that quoted scope, select `blocked:` and ask.' "recovered proposal scope cannot expand"
assert_contains "$COMPLETION_REF" 'An explicit user instruction to skip review controls this task' "explicit skip boundary"
assert_contains "$COMPLETION_REF" 'Reuse a terminal independent review only when it covers the current candidate' "current candidate reuse"
assert_contains "$COMPLETION_REF" 'A different or missing candidate identifier cannot discharge review.' "candidate identifier mismatch blocks reuse"
assert_contains "$PRODUCT_SKILL" 'if the original proposal cannot be recovered verbatim, select `blocked:` and ask' "unrecoverable assent referent blocks execution"
assert_contains "$COMPLETION_REF" 'Changing the implementation or scope reopens this check' "changed scope invalidates reuse"
assert_contains "$COMPLETION_REF" '`scripts/review_diff.py` for daily development' "actual review command: daily development"
assert_contains "$COMPLETION_REF" '`scripts/review_gate.sh` with the applicable risk tags for high-risk work' "actual review command: high-risk work"
assert_contains "$COMPLETION_REF" 'changed named test properties' "mutation applicability"
assert_contains "$COMPLETION_REF" 'same contract has two implementations or paths' "differential applicability"
assert_contains "$MECHANISM_REF" 'design-only work with no implementation diff' "design-only inline review exception"
for owner_entry in "$REPO_ROOT"/skills/*-dev/SKILL.md \
  "$REPO_ROOT"/skills/{defect-diagnosis,testing-strategy,product-rd-workflow,llm-inference-integration,platform-observability,platform-service-connectivity,platform-release-engineering,skill-extraction-workflow}/SKILL.md; do
  assert_contains "$owner_entry" 'invoke `code-review` automatically before completion.' \
    "standalone implementation owner: $(basename "$(dirname "$owner_entry")")"
done

# Heuristic escalation thresholds retain authority and change the failed method.
HARNESS_REF="$REPO_ROOT/skills/skill-extraction-workflow/references/harness-patterns-and-eval.md"
DELEGATION_SKILL="$REPO_ROOT/skills/multi-agent-delegation/SKILL.md"
assert_contains "$HARNESS_REF" 'Warning: report it, and check your own work or change the method.' "warning keeps mandatory reporting"
assert_contains "$HARNESS_REF" 'stop the identical retry, check the failure evidence, and then change the method or supply the missing context' "identical retry changes method"
assert_contains "$HARNESS_REF" 'Report the interim state, the usage so far and the reason for the next step, and continue the necessary work under the original authorization' "warning continues with accounted authority"
assert_contains "$HARNESS_REF" 'Wait for a person only when that action is blocked by a missing permission, by being out of scope, by a real tradeoff or by an explicit user limit' "warning preserves real action blockers"
assert_contains "$DELEGATION_SKILL" 'method/evidence checkpoint, not renewed task permission' "delegation threshold inherits task authority"
assert_contains "$DELEGATION_SKILL" 'unknown completion state or missing authority remains after bounded remediation' "delegation preserves unresolved blockers"
assert_contains "$DELEGATION_SKILL" 'respecting explicit user limits' "delegation preserves user limits"

# 8a. A session handoff is a complete takeover, not a leaf worker: the leaf
# no-recursion and capability rules stay off it, and its brief adds no limits
# the user did not state. One line carries the class, the exclusion and the ban.
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  'neither leaf rule applies to a handoff' "handoff excluded from leaf-worker rules"
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  'decides for itself whether part of it goes to yet another new session' "handoff session may hand off again"
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  "with this session's task authority (review, push, MR/PR, CI)" "handoff carries push and MR/PR authority"
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  'must never add limits the user or a binding contract did not set, such as no push, no further sessions' "handoff brief adds no unstated limits"
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  "Transferring a slice's ownership to a new session (e.g. a fresh Orca session) is a complete takeover" "handoff trigger is an ownership transfer"
assert_same_bullet "$DELEGATION_SKILL" 'A session handoff is not a leaf worker.' \
  'no further sessions, read-only or permission rules' "handoff brief bans default read-only and permission limits"
PLAYBOOK_REF="$REPO_ROOT/skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'whose result the controller uses stays a leaf worker' "session-launched reviewers stay leaf workers"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'full authority starts once its acceptance is recorded' "in-progress handoff waits for acceptance"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'A step not yet started skips that protocol only when no earlier offer or ownership record for it exists' "unstarted handoff with an earlier offer still needs acceptance"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'every binding limit verbatim (the user'"'"'s own words, and developer, repository or platform restrictions this session is under)' "handoff carries binding non-user limits"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'inherited when the user already authorized merge' "handoff merge follows user authorization"
assert_in_section "$PLAYBOOK_REF" '## Session Handoff' 'may not be disclosed to the receiving session keeps that slice in this session' "undisclosable limits keep the slice local"
# Relocated product-agent links must resolve from the playbook's own directory,
# not through a skill-root fallback.
relocated_links="$(awk '$0 == "## Product-Agent Owners" {inside = 1; next} inside && /^#/ {exit} inside {print}' "$PLAYBOOK_REF" | grep -oE '\.\./[^`]+\.md' | sort -u)"
[[ -n "$relocated_links" ]] || fail "relocated product-agent links: none found"
while IFS= read -r rel; do
  [[ -f "$(dirname "$PLAYBOOK_REF")/$rel" ]] || fail "relocated product-agent link does not resolve from the playbook: $rel"
done <<< "$relocated_links"

# 8b. What counts as a push limit: one canonical definition, pointers elsewhere.
POLICY_DOC="$REPO_ROOT/agent-context/session-policy.md"
BOOTSTRAP_DOC="$REPO_ROOT/agent-context/session-start.md"
DIAGNOSIS_SKILL="$REPO_ROOT/skills/defect-diagnosis/SKILL.md"
COMPLETION_REF="$REPO_ROOT/skills/code-review/references/development-completion.md"
assert_contains "$POLICY_DOC" 'The only precondition for a push is that local verification has passed' "push precondition is local verification"
assert_contains "$POLICY_DOC" 'local verification has passed (required reviews have a conclusive result, known defects and review findings are handled, ' "local verification includes conclusive required reviews"
assert_contains "$POLICY_DOC" 'A bare "don'\''t push yet" means wait until local verification passes; when the user names a condition' "bare don't-push-yet waits for local checks; a named condition binds"
assert_contains "$POLICY_DOC" '"Keep the local result" and "leave it for me to look at" mean do not clean up the worktree; neither is a push limit' "keep-local wording keeps the worktree"
assert_contains "$BOOTSTRAP_DOC" 'Preparation-only, explicit limits, stops' "bootstrap binds explicit limits only"
assert_contains "$DIAGNOSIS_SKILL" 'must still stop the step it covers (per session-policy)' "diagnosis limit points to session-policy"
assert_contains "$PRE_FINAL_REF" '"no push" means none at all for this task' "continuation gate reads no push as the whole task"
assert_contains "$COMPLETION_REF" 'Review alone does not meet the push precondition' "review is not the push precondition"
assert_contains "$DELEGATION_SKILL" '`push_scope` in plain words' "implementing briefs state push scope"

# Delivery facts belong in the report, independently of the optional default layout.
assert_same_bullet "$BOOTSTRAP_DOC" '**Handoffs:**' 'before the final message check every requested item' 'delivery coverage'
assert_same_bullet "$BOOTSTRAP_DOC" '**Handoffs:**' '`proposed-next:` + action and scope, `done — <evidence>` or `none — status only`' 'delivery label'
assert_in_section "$REPO_ROOT/agent-context/stop-recheck.md" '## Scope limits' \
  'read `session-policy.md` §Handoff style even when a personal style supplies the format' 'delivery recheck'
assert_same_bullet "$BOOTSTRAP_DOC" '**Handoffs:**' 'deliveries/reports/asks + Stop retries: read session-policy §Handoff style' 'delivery entry'
assert_in_section "$PRE_FINAL_REF" '## Continuation-proposal output contract (session-wide coverage)' \
  'For substantive deliveries, read `agent-context/session-policy.md` §Handoff style' 'delivery closeout'
assert_same_paragraph "$PRE_FINAL_REF" 'For substantive deliveries, read' \
  'Reporting a gap does not discharge a required check' 'delivery verification'
assert_same_paragraph "$PRE_FINAL_REF" 'For substantive deliveries, read' \
  'what each missing result could hide' 'delivery readback'
for obligation in \
  'each key acceptance conclusion in the body' 'the actual test or other checkable evidence, and its result' \
  'Check both the body and the final line against the original records' 'a follow-up check that never ran, do not call it a rerun' 'give one concrete failure the user might see' \
  'the unconfirmed assumptions and your own decisions' 'what is affected if one is wrong' \
  'what was not tested and what risk remains' \
  'Never write a check that did not run, failed or has an unknown result as passed' 'never present a guess as fact' 'including one that delivers only check conclusions' \
  "Keep the user's personal style and alias" 'Keep simple tasks and pure status answers short' 'These statements have no fixed template'; do
  assert_same_bullet "$POLICY_DOC" '**Handoff style (handing back a decision, and closing reports)**: when there is a substantive delivery' "$obligation" 'delivery summary'
done

# Manual transfer is a precondition on resuming the same item, even on an idle branch.
assert_same_bullet "$POLICY_DOC" '**Handing work to another session' 'skills/product-rd-workflow/references/pre-final-continuation-gate.md' 'manual handoff at recovery'
assert_same_bullet "$PRE_FINAL_REF" 'A next step planned for its own session' 'explicit transfer between independent sessions' 'scope before dispatch'
assert_same_bullet "$PRE_FINAL_REF" 'A next step planned for its own session' 'Manual transfer' 'check ownership before dispatch'
assert_transfer_step() {
  local step="$1" obligation
  shift
  assert_in_section "$PRE_FINAL_REF" '### Manual transfer' "$step" "manual transfer: $step"
  for obligation in "$@"; do
    assert_same_bullet "$PRE_FINAL_REF" "$step" "$obligation" "manual transfer: $step"
  done
}
assert_transfer_step 'Only for an explicit transfer of the same work' 'confers no authority' 'provides no lock'
assert_transfer_step '**Offer.**' 'Stop writing the affected scope, including background writers' \
  'done with evidence' 'before the usual final `proposed-next:` line'
assert_transfer_step '**Pending.**' 'remains responsible for verification' 'delivery is not acceptance' \
  'Report only observed facts' 'Never infer stand-down from silence or a delivery receipt' \
  'Neither side works the item yet' 'bounded read-only check' 'proposed-next: blocked: verify transfer' \
  'does not excuse abandoning a finite job' 'Ignore duplicates, superseded offers and completed items' \
  'no takeover by timeout' 'cannot resume under the old offer'
assert_transfer_step '**Accept.**' 'Only the designated receiver may accept' 'sender stand-down and actual worker state' \
  'preserve changed files' 'Unexplained edits or a possible live writer keep the item read-only' \
  'the sender has recorded stand-down for this round' 'no other active writer' 'never replay an unknown outcome'
assert_transfer_step '**Confirm before acting.**' 'read back the same round' \
  'never resumes on a stale “continue”' 'keep the affected work read-only'

# 9. Worktree teardown guard on every surface that restates removal (round 162).
# `git worktree remove` without --force deletes gitignored files and exits 0, so
# the pre-removal scan is the only guard for costly outputs. Each surface that
# restates the removal carries the scan, its success condition and a pointer to
# the canonical teardown section; the sweep below requires the same of any
# Markdown surface added later. Rows are data so test_teardown_guard_pins.sh can
# apply one mutation per row: kind|repo-relative file|scope|phrase|label, where
# scope is a section heading (section, order) or the anchor of the line that
# must carry the phrase (line); an order row's phrase reads `first ⟶ second`,
# both inside the section and in that order.
assert_order_in_section() {
  local file="$1" heading="$2" pair="$3" label="$4"
  local first="${pair%% ⟶ *}" second="${pair#* ⟶ }"
  [[ "$first" != "$pair" && -n "$first" && -n "$second" ]] || fail "$label: order row must read 'first ⟶ second'"
  [[ -f "$file" ]] || fail "$label: missing file $file"
  local section a b
  section="$(awk -v h="$heading" '$0 == h {inside = 1; next} inside && /^#/ {exit} inside {print}' "$file")"
  [[ -n "$section" ]] || fail "$label: section not found or empty: $heading"
  a="$(grep -n -F -m1 -- "$first" <<< "$section")" || fail "$label: \`$first\` absent from section $heading"
  b="$(grep -n -F -m1 -- "$second" <<< "$section")" || fail "$label: \`$second\` absent from section $heading"
  (( ${a%%:*} < ${b%%:*} )) || fail "$label: \`$first\` must come before \`$second\` in section $heading"
}

TEARDOWN_PINS="$(cat <<'PINS'
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|the closeout section (`## Cleanup`) of `worktree-isolation/references/merge-and-teardown.md`|product-rd cleanup names the canonical teardown
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|you must run `git -C <path> status --ignored -s` from the primary checkout|product-rd cleanup scans gitignored outputs first
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|It must exit 0; a failed scan counts as no scan|product-rd cleanup treats a failed scan as no scan
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|copy costly ones (long-running results, collected data, trained artifacts) back to the primary checkout before removal|product-rd cleanup rescues costly outputs
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|When unsure, treat an entry as costly|product-rd cleanup treats uncertain entries as costly
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|wait for it to finish; never kill it to clean up|product-rd cleanup waits for in-flight side effects
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|Never pass `--force` to `git worktree remove` or use `git branch -D`|product-rd cleanup forbids forced removal
section|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|Keep the default branch and any source branch still used after the merge, such as a long-lived integration branch; judge by use, never by name|product-rd cleanup keeps branches still in use
order|skills/product-rd-workflow/references/worktree-mechanics.md|## Closeout Cleanup|status --ignored -s   # must exit 0 ⟶ git worktree remove <path>|product-rd recipe scans before it removes
line|skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md|Every worktree removal below must run the pre-removal scan|`worktree-isolation/references/merge-and-teardown.md`|delegation cleanup names the canonical teardown
line|skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md|Every worktree removal below must run the pre-removal scan|`git -C <worktree-path> status --ignored -s` must exit 0, and a failed scan counts as no scan|delegation cleanup scans gitignored outputs first
line|skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md|Every worktree removal below must run the pre-removal scan|Copy costly gitignored outputs the worker produced (long-running results, collected data, trained artifacts) into the target checkout before removal|delegation cleanup rescues costly outputs
line|skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md|Every worktree removal below must run the pre-removal scan|Record the scan exit status and each kept or dropped entry in `cleanup_proof`|delegation cleanup records the scan in cleanup_proof
order|skills/multi-agent-delegation/references/multi-agent-delegation-playbook.md|## Handoff-Style Delivery Recipe|Every worktree removal below must run the pre-removal scan ⟶ For local-commit-only handoff|delegation scan precedes the removal paths
line|skills/skill-extraction-workflow/references/extraction-lifecycle-handoff.md|**Isolate each change with a worktree, not a clone.**|`worktree-isolation/references/merge-and-teardown.md`|extraction worktree names the canonical teardown
line|skills/skill-extraction-workflow/references/extraction-lifecycle-handoff.md|**Isolate each change with a worktree, not a clone.**|you must scan its gitignored outputs before removal (`git -C <worktree> status --ignored -s`, which must exit 0)|extraction worktree scans before removal
line|skills/skill-extraction-workflow/references/extraction-lifecycle-handoff.md|**Isolate each change with a worktree, not a clone.**|copy any output that is costly to recreate back to the standing checkout|extraction worktree rescues costly outputs
line|skills/worktree-isolation/references/merge-and-teardown.md|**Before you delete any individual worktree directory, by any means**|first run `git -C <worktree path> status --ignored -s` to scan gitignored outputs|canonical scan precedes any removal
line|skills/worktree-isolation/references/merge-and-teardown.md|**Before you delete any individual worktree directory, by any means**|(1) the command **must exit 0**|canonical scan must succeed
line|skills/worktree-isolation/references/merge-and-teardown.md|**Before you delete any individual worktree directory, by any means**|(2) when the output is not empty, decide for each entry whether to keep or drop it, and list the conclusions for the user|canonical lists each kept or dropped entry
line|skills/worktree-isolation/references/merge-and-teardown.md|**Before you delete any individual worktree directory, by any means**|(3) judge by **what it would cost to recreate**|canonical judges by recompute cost
line|skills/worktree-isolation/references/merge-and-teardown.md|**Before you delete any individual worktree directory, by any means**|host-native removal such as `remove` in Claude Code's `ExitWorktree`|canonical scan covers host-native removal
line|skills/worktree-isolation/references/merge-and-teardown.md|**Interactive merge menu**|still scan gitignored outputs as described above before the deletion|canonical handoff keeps the scan for external finishing skills
order|skills/worktree-isolation/references/merge-and-teardown.md|## Cleanup: remove the worktree as soon as it is integrated|git -C <path> status --ignored -s  # required before any deletion outside the sweep ⟶ git worktree remove <path>      # delete the local worktree directory|canonical recipe scans before it removes
PINS
)"
teardown_rows=0
while IFS='|' read -r kind rel scope phrase label extra; do
  [[ -n "$kind" ]] || continue
  [[ -z "$extra" && -n "$label" ]] || fail "teardown guard: malformed pin row: $kind|$rel|$scope"
  teardown_rows=$((teardown_rows + 1))
  case "$kind" in
    section) assert_in_section "$REPO_ROOT/$rel" "$scope" "$phrase" "teardown guard: $label" ;;
    line) assert_same_line "$REPO_ROOT/$rel" "$scope" "$phrase" "teardown guard: $label" ;;
    order) assert_order_in_section "$REPO_ROOT/$rel" "$scope" "$phrase" "teardown guard: $label" ;;
    *) fail "teardown guard: unknown pin kind $kind in row $label" ;;
  esac
done <<< "$TEARDOWN_PINS"
(( teardown_rows >= 20 )) || fail "teardown guard: only $teardown_rows pin rows parsed"

# Sweep: a Markdown surface that names `worktree remove` must also carry the
# ignored-output scan with its exit-0 requirement on the same line, and a
# pointer to the canonical teardown, `worktree-isolation/references/merge-and-teardown.md`
# (inside that package the package-relative path; the canonical file is itself
# the target). It keys on the command because prose wording is not ours to
# enumerate; prose-only removal steps are pinned per surface above. The set is
# the repository's own Markdown as git lists it, tracked plus untracked files
# git does not ignore, so local build output and caches stay out; outside a git
# work tree there is no such set and the sweep fails rather than guess one.
# specs/ and eval/ hold round records and evaluation inputs, not guidance, and
# the append-only source register describes the defects it records, so none of
# them is scanned. Anything git reports while listing, an unreadable file or a
# failed classification fails the sweep, since a file it skipped would
# otherwise pass unseen.
teardown_list="$(mktemp "${TMPDIR:-/tmp}/teardown-sweep.XXXXXX")"
trap 'rm -f "$teardown_list"' EXIT
teardown_fail() { rm -f "$teardown_list"; fail "teardown guard sweep: $1"; }
[[ "$(git -C "$REPO_ROOT" rev-parse --show-toplevel 2>/dev/null)" == "$REPO_ROOT" ]] ||
  teardown_fail "not a git work tree, so the repository's Markdown cannot be listed"
teardown_errors="$(git -C "$REPO_ROOT" ls-files -z --cached --others --exclude-standard -- '*.md' 2>&1 >"$teardown_list")" ||
  teardown_fail "could not list the repository's Markdown: $teardown_errors"
[[ -z "$teardown_errors" ]] || teardown_fail "git could not list every file: $teardown_errors"
# One pass reads every listed file (a grep per file made this sweep the slowest
# part of the fixture, which the pin walks run dozens of times). Its exit status
# carries the verdict; the printed text only names what it found.
teardown_rc=0
teardown_report="$(python3 - "$teardown_list" "$REPO_ROOT" <<'PY'
import sys
listing, root = sys.argv[1:3]
package = root + "/skills/worktree-isolation/"
canonical = package + "references/merge-and-teardown.md"
register = root + "/skills/skill-extraction-workflow/references/source-register.md"
def shown(name):
    return "".join(c if c.isprintable() else repr(c)[1:-1] for c in name)
visited = False
offenders = []
for raw in open(listing, "rb").read().split(b"\0"):
    if not raw:
        continue
    rel = raw.decode("utf-8", "surrogateescape")
    path = root + "/" + rel
    if rel.startswith(("specs/", "eval/")) or path == register:
        continue
    try:
        text = open(path, "rb").read().decode("utf-8", "replace")
    except OSError:
        print(shown(rel))
        sys.exit(5)
    if "worktree remove" not in text:
        continue
    visited = visited or path == canonical
    pointer = "references/merge-and-teardown.md" if path.startswith(package) else "worktree-isolation/references/merge-and-teardown.md"
    if "status --ignored" not in text:
        offenders.append(shown(rel) + ": no ignored-output scan")
    elif not any("status --ignored" in line and "exit 0" in line for line in text.splitlines()):
        offenders.append(shown(rel) + ": no exit-0 requirement on the scan line")
    elif path != canonical and pointer not in text:
        offenders.append(shown(rel) + ": no pointer to the canonical teardown")
if offenders:
    print("; ".join(offenders))
    sys.exit(3)
if not visited:
    sys.exit(4)
PY
)" || teardown_rc=$?
rm -f "$teardown_list"
trap - EXIT
case "$teardown_rc" in
  0) ;;
  3) fail "teardown guard sweep: $teardown_report" ;;
  4) fail "teardown guard sweep: the canonical teardown was never scanned, so the listing is wrong" ;;
  5) fail "teardown guard sweep: could not read $teardown_report" ;;
  *) fail "teardown guard sweep: the classification pass failed" ;;
esac

echo "test_ai_coding_implementation_gates: ok"
