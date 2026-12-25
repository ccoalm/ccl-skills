# Extraction Quickstart — One-Page Flow

For maintainers running a fresh codebase / Figma / doc extraction. Read this first; deep references handle each step's detail.

## Flow at a glance

```
0. Charter        → ~/.<host>/skills/.extraction-work/<project>-charter.md
                    Purpose / Scope / Depth / Result baseline / Open questions
                          │
1. Source register → ~/.<host>/skills/.extraction-work/<project>-source-register.md
                    Each row: source id / class / status / target skill / extracted mechanisms
                          │
2. Batch plan      → B1..Bn in charter §Batch plan; one batch per problem domain, not time slice
                          │
3. Per-batch loop:
   ├─ a. Read sources to documented min depth
   ├─ b. Draft skill / reference (new or update existing)
   ├─ c. Sibling-generalization mini-map (which sibling skills may share / route)
   ├─ d. Sanitization pass with checklist (cheap, seconds)
   ├─ e. Owner review gate per mandatory table (deep, minutes)
   │     ├─ Strict wording-only → one independent code-review pass
   │     └─ Non-wording → extraction_review_gate review + challenge (single-shot each)
   ├─ f. Apply fixes, re-sanitize
   ├─ g. Commit per batch on a feature branch → MR pending review (never push to main)
   └─ h. Update charter completion log
                          │
4. Closeout       → ~/.<host>/skills/.extraction-work/<project>-completion.md
                    Recorded passes + post-review delta + final state + deferred backlog
                          │
5. Provenance migration → ~/.<host>/.private-aliases/<project>.yaml
                    Move file keys / paths / counts / dates out of working files
                          │
6. (If lesson applies broadly) → patch skill-extraction-workflow itself
                    New anti-pattern → recurring-anti-patterns-checklist.md
                    New review angle → dual-track-review-gate.md
                    New workflow step → SKILL.md core rules
```

## Per-step quick reference

### 0. Charter (always)

- Owner: maintainer
- Location: `~/.<host>/skills/.extraction-work/<project>-charter.md`
- Required fields: Purpose, Scope, Depth, Result classification, matching analysis, Failure modes or success-reuse conditions, Lifecycle impact, Evidence plan, Completion standard.
- Result classification: failure/correction → Deep RCA (widen → counterfactual-test → control); stable success → mechanism + non-luck evidence + reuse conditions + firing point + owner; unstable/insufficient evidence → observation only.
- Full structure: `SKILL.md` Core Workflow Step 0.
- Output: a file the maintainer can re-read in 3 months and understand what they were trying to do.

### 1. Source register

- Owner: maintainer
- Each row: `source_id / class (A1/A2/B/C/D) / path / status (pending|read|deep-read|excluded|unavailable|routed) / min_depth / actual_depth / extracted_mechanisms / discarded_business_details / target_skill / evidence_link`.
- Full structure: `references/source-register.md` template; the shared file also contains source-neutral ledger rows, not project provenance.
- Discipline: every dimension has a status before any "complete" claim.

### 2. Batch plan

- Decompose by problem domain (observability / connectivity / release), not time slice.
- Each batch closes its own row in source register before the next batch starts.
- Charter section §Batch plan tracks status.

### 3. Per-batch loop

#### 3a. Read sources

- Respect min-depth from source register row.
- For source-read failures (timeout, branch missing, doc unavailable): apply remediation (smaller read, different branch, screenshot fallback) BEFORE marking unavailable.
- Reference: `SKILL.md` "Source-read remediation standard".

#### 3b. Draft skill / reference

- New shared skill → frontmatter with trigger-focused description.
- Update existing → minimal surgical edit; preserve existing content unless contradicted by new evidence.
- Reference files: `<verb>-<noun>.md` naming; entrypoint = `SKILL.md`.

#### 3c. Sibling mini-map (required for stack-specific extraction)

- Map: source stack → sibling stacks → shared workflow owner → per-sibling decision.
- For each sibling skill: `update / unchanged / route-to-shared` with reason.
- Don't skip even when "obvious"; documenting `unchanged` is part of the gate.
- Check the axis the siblings are cut along. Stack skills cut by runtime or framework leave a language that spans several runtimes (TypeScript across browser, Node.js, Bun/Deno, mobile) without a language-layer owner, and its rules end up copied into each runtime skill. Record the language-layer owner as a mini-map row; when none exists, the row is a coverage gap routed to an owner or a new skill, never `unchanged`.

#### 3d. Sanitization (cheap)

- Run `references/recurring-anti-patterns-checklist.md` grep panel against changed files.
- The current checklist patterns (count grows over time as new anti-patterns are added); ~30 seconds total runtime for the full panel.
- Hits → fix in this commit, OR record `known_debt` in private alias map (pre-existing only).

#### 3e. Dual-track review/challenge

- When required: see `references/dual-track-review-gate.md` table.
- Choose the review tier from that table, not from intuition. Do not restate the rows locally; record the exact `dual-track-review-gate.md` table row used. Record `challenge: not-required` only when that row classifies the actual diff as challenge-not-required (for shared skills, this means strict wording-only with deterministic scope proof + independent review confirmation). Non-wording shared-skill changes cannot skip challenge.
- Run deterministic checks and implementer self-review first, and record what each proves before invoking review/challenge (this self-review-before-review ordering applies to every non-wording shared-skill change the dual-track table requires review for, not only the rows that look high-risk): `git diff --check` proves whitespace/conflict-marker hygiene only; validators prove schema/link/routing invariants; leakage/sanitization scans prove only their configured patterns; scope checks must name the changed files or expected file set; the self-review row is conclusive only when each required field is non-empty (acceptance criteria, changed-file scope, edge/failure paths, known residual risks) and the changed-file scope equals the candidate diff's changed-file set, or explicitly explains any excluded generated/irrelevant file. Persist it before the review/challenge run in a fresh, non-overwritten task-evidence path outside the candidate diff; a wording-only lane also passes that exact file as the gate's review plan and retains the gate result that binds its profile hash (the non-wording wrapper takes no plan, so the persisted row is its ordering proof); do not edit the candidate merely to record self-review or review outcome, because that creates self-referential candidate churn. A candidate-local row is appropriate only when the row itself is a substantive deliverable under review. A plain in-place-editable MR description or scratch log is not ordering proof unless its edit history is retrievable and checked; a backfilled row is invalid and forces a rerun. If the candidate diff changes after the row is saved — a file added/removed OR the content of any listed file materially changed — refresh the row; a changed candidate does not by itself owe another external pass (the extraction review lane in `references/dual-track-review-gate.md` decides which passes are owed). Changing only the external self-review record refreshes the profile binding; it does not by itself invalidate implementation tests or the candidate packet. A missing field, "ok" placeholder, mismatched scope, or unprovable ordering makes the row inconclusive. Do not spend LLM review rounds on issues a script or implementer-side checklist can decide. If the independent pass is the first place basic scope, contract, privacy, or test issues surface, apply those findings to the diff, close the self-review gap, and rerun the deterministic gates before rerunning review/challenge; the process-defect repair is in addition to resolving the findings, not a way to discard or downgrade them.
- Review pass: persist the complete self-review row (a wording-only lane also encodes it in its review plan). For a **non-wording** lane, resolve the repository-owned `scripts/extraction_review_gate.sh` once per pass; never substitute the generic controller, scan writable plugin roots, or pass chain, budget, host or client-order options (the wrapper refuses them). It runs `code-review/scripts/review_diff.py` on the local host, in the client order of `CODE_REVIEW_CLIENT_ORDER`; give it `--intent`, `--implementer-family` and its own `--out` outside the worktree (the flags, the exit codes and what to name in each pass are in "Run the two passes single-shot" and "Say what each pass must cover" in `references/dual-track-review-gate.md`). For a strictly proven **wording-only** lane, use the generic `code-review` proof-bound single-review recipe in `code-review/references/staged-review-contract.md` and record `challenge: not-required`; require its controller-derived wording scope plus the independent `wording_only_boundary` confirmation. The gate, not this page, decides whether the wording-only single review is legal, and it may still demand the review-plus-challenge pair. Take all controller options from that runnable recipe, supplying the actual stage and exact candidate rather than an example default. Read the packet-composition rules in `references/dual-track-review-gate.md` first. Require conclusive JSON (status `passed` or `findings`), selected-client attribution, family exclusion and wrapper runtime evidence; a controller result also needs its packet/profile binding (the controller exits 0 for both statuses), and a non-wording result needs `mode` equal to the pass and `host: local` (the wrapper exits 0 for `passed`, 1 for `findings`). When the host returns a live execution handle (`session_id`, `cell_id`, or equivalent), keep polling that exact handle until terminal exit; empty current output is progress, not a verdict, and no replacement/fallback reviewer may start while the original process is live. The result row records handle type, an opaque host transcript/tool-call reference and terminal exit status. If the handle is lost, the lane is infrastructure-inconclusive/manual-review-required and no replacement or fallback may be started or credited; process-tree and wrapper artifacts are diagnostic only. This is a procedural host obligation because the inner gate cannot observe the outer handle. Never copy a credential-like raw handle into shared evidence. `findings` is not pass; inconclusive, malformed, or free-form output stays interim. Do not add a separate behavior probe.
- Challenge pass: for a non-wording lane, invoke `scripts/extraction_review_gate.sh --mode challenge` separately, with a non-blank `--focus` (the wrapper refuses a challenge without one), on the candidate after the review's fixes are applied (a local checkpoint commit is allowed, see SKILL.md). It is not bound to the review's candidate. Preserve a separate result row with the same binding, egress, attribution and conclusive checks. Review never satisfies challenge; missing or inconclusive required challenge keeps extraction interim. A wording-only lane has no challenge pass.
- Treat review/challenge as batch-level gates over the landing candidate, not as a per-bullet or per-line edit loop. Apply all findings from a pass. Every commit after the last pass that changes more than non-executable record files in the round's evidence directory (register rows and scripts included) owes an Agent-run delta pass on that delta only. Necessary passes inherit task authority; repeated rounds use the review continuation checkpoint linked from `references/dual-track-review-gate.md`. Unresolved P0/P1 or an unreviewed delta blocks readiness. The pull-request description lists each pass and the commit it reviewed.
- Tests: before the review run the checks the change affects; after it, a fix reruns the checks that fix affects plus `check-ccl-skills.sh`. Leave the full lanes to CI, which must pass before merge.
- Skipping a required challenge = work can only land as interim, not complete.

#### 3f. Apply fixes, re-sanitize

- Each P0/P1 finding: applied fix OR deferred row with reason.
- After fixes: re-run sanitization (fixes can introduce new leakage).
- Re-run `check-ccl-skills.sh` for static validation.

#### 3g. Commit per batch

- Branch: never `main` — work in a dedicated worktree + feature branch and integrate via MR (worktree-isolation / MR-not-main discipline). `main` is the integration point, not the dev surface.
- Commit shape in a multi-batch same-branch program: every findings fix is a NEW commit; never reach for `git commit --amend` — with several batches' commits stacked on one branch, `--amend` silently retargets whatever commit HEAD happens to be, and "fold the fix into the previous batch" is exactly the instinct that hits the wrong one (one program amended the wrong commit three times before noticing). That NEW-commit shape is not negotiable for a findings fix, and **a findings fix is defined by provenance, not by edit shape**: any edit requested by — or made to disposition — a review/challenge finding is a findings fix, including one whose shape is evidence completion or mirror synchronization, and including the sync fix in `validation-and-landing.md` step 5 when a finding is what surfaced the drift. Provenance is the test because edit shape is self-classified, and "it's just a sync" is the label the wrong amend arrives wearing. So inside such a program `--amend` stays available only for a correction you discovered independently of any finding, on a commit still unpushed AND the one just created, confirmed with `git log -1` immediately before amending. That NEW-commit consequence is scoped to this program shape and nothing wider: outside a multi-batch same-branch program a finding-derived fix may amend on those same unpushed-and-just-created terms, and only the provenance record still applies — `validation-and-landing.md` step 5 states the identical boundary. A findings fix that happens to land right after its own commit is still a findings fix and still takes a NEW commit; "it's unpushed and it's HEAD" is a necessary condition for amending, never a licence to fold a finding in.
- Sanitize **every shared surface the MR flow creates**, not just the commit body — when unsure whether a surface is shared, treat it as shared and sanitize. This covers the feature branch name, the commit message(s), the eventual merge/squash message, and the **entire MR record** (title, body, comments/discussion, labels/metadata). Each names only sanitized capability labels, the target skill/reference, and the private archive by alias — NEVER real source artifacts, project/repo names, real branch/ticket names, or other provenance. Git history, branch refs, and the MR record are all shared tree (see the Extraction lifecycle handoff rule); a sanitized commit with a source-shaped branch name or MR title still leaks.
- Push the branch and open/update the MR, then stop: leave it pending review — do not merge, and do not enable auto-merge / merge-when-pipeline-succeeds. Merge only on the user's explicit merge instruction for that MR.

#### 3h. Update charter completion log

- Append batch result: read sources, mechanisms extracted, sibling mini-map decisions, review/challenge counts, fixes applied/deferred.

### 4. Closeout

- File: `~/.<host>/skills/.extraction-work/<project>-completion.md`
- Final state: which batches done, which deferred, which sources unavailable.
- Lessons: what surprised; what would change in next extraction; what to add to skill-extraction-workflow.
- Cost row (process toil is measured, not felt): review/challenge rounds run, findings fixed / accepted / deferred, wall-clock from charter to PR, and net body-word delta per touched entrypoint (`scripts/check-size-budget.sh` prints it). A round that grew a `severe_debt` entrypoint's references without retiring anything records that as the outcome; the next round must read this row before deciding its batch shape.
- Record the passes and the post-review delta in the round's `evidence/` directory and the pull-request description per `references/dual-track-review-gate.md` (Recording the passes). There is no closeout ledger and no merge-side candidate binding.

### 5. Provenance migration

- Move from working artifacts → `~/.<host>/.private-aliases/<project>.yaml`:
  - Real file keys / URLs / paths / branches
  - Counts / dates / branch state
  - Contributor habits and team notes
  - Known-debt list
- For task/session/process retrospectives with no single product corpus, use the generic private profile `~/.<host>/.private-aliases/process-retro.yaml` for the R0 audit; do not replace it with an inline grep. If the retro also cites a concrete product artifact, run both the project alias and `process-retro`.
- The shared skill tree keeps only label-based capability rules.
- Working artifacts may stay as the maintainer's local notes; they are never pushed.

### 6. Patch the workflow itself

If the extraction surfaced:
- **A new anti-pattern in ≥ 2 skills** → add to `references/recurring-anti-patterns-checklist.md`.
- **A new review/challenge angle** → add to `references/dual-track-review-gate.md` (e.g. a new category in the challenge prompt template).
- **A new workflow step** → add to `SKILL.md` Core Rules or Core Workflow.
- **A new validation gate** → add to Step 6 validation list.

Skip this step when nothing transferable surfaced.

## Tool inventory

| Tool | Where | When |
|---|---|---|
| Anti-pattern grep panel | `references/recurring-anti-patterns-checklist.md` | Every commit; ~30s |
| `check-ccl-skills.sh` | `scripts/check-ccl-skills.sh` | Every commit; ~10s |
| Generic `code-review` gate | repository-owned skill | Strict wording-only independent review; ~5-10 min |
| `scripts/extraction_review_gate.sh` | this skill package | Non-wording review and challenge, one single-shot call each; ~5-15 min each |
| Source-read fallback ladder | `SKILL.md` Source-read remediation | When a source read fails or times out |
| Sibling mini-map | `SKILL.md` Step 4 stack-specific updates | Every stack-specific change |
| Private alias map `audit_cmd` | `~/.<host>/.private-aliases/<project>.yaml` or process-retro profile | Every commit's R0 audit |
| `scripts/reference-access-census.sh` | this skill package | Before relocating/retiring entrypoint or reference text; advisory usage counts from local transcripts (`references/attention-budget-ratchet.md`) |

## Typical timings

For a medium extraction project (~5 source domains, ~10 skills touched, ~50 references created or modified):

| Step | Time |
|---|---|
| Charter | 1-2 hours |
| Source register populate | 2-4 hours |
| Per batch (read + draft + sibling + sanitize) | 3-6 hours × N batches |
| Dual-track review per batch (review + challenge + fixes) | 1-3 hours × N batches |
| Closeout + provenance migration | 1-2 hours |
| Workflow self-patch (only if applicable) | 1-2 hours |

For a representative real-project extraction (the worked example for this skill): ~7 batches over multiple sessions; ~4 reviews + 4 challenges; ~50 issues found across all batches; ~3 workflow self-patches landed (dual-track gate, recurring anti-patterns checklist, this quickstart).

## Worked example

See `~/.<host>/skills/.extraction-work/<project>-extraction-summary.md` (the maintainer's local notes) for a full real-project extraction run — every batch, every codex pass count, every deferred item — as a reference shape.

## When to NOT use this workflow

- Wording-only typo / grammar / formatting fix in one file (no change to trigger / routing / scope / validation / acceptance / meaning) → no charter; still record the independent review row. Anything beyond true wording-only is non-wording and takes the full dual-track + behavioral-evidence row — `description` / frontmatter edits never qualify as wording-only (routing surface).
- Reverting a commit → use git; charter not required.
- Updating only the maintainer's working notes → no shared skill change → no R0 audit, no review.

If in doubt, the charter step is cheap (20-30 min); doing it for borderline work is fine.

## Failure modes to avoid

- Skipping charter → "wait, what was I trying to extract here?" 2 weeks later.
- Skipping source register → re-extraction can't reproduce coverage; "complete" claims can't be verified.
- Skipping sibling mini-map → cross-language rules drift between language pairs.
- Skipping sanitization checklist → real ccl-specific names ship into shared skill tree.
- Skipping challenge pass → P0/P1 production-safety issues survive into shared skills (worst class).
- Stuffing provenance into shared skills → leaks; later re-extraction has to delete + rewrite.
- Patching workflow without a real ≥ 2-skill pattern → workflow bloat.

## One-line summary

**Charter → register → batch (read, draft, sibling, sanitize, dual-track, fix, commit) → closeout → migrate provenance → patch workflow if applicable.**

## Trigger, Re-Invocation, Isolation & Path-Resolution Gates (Relocated Detail)

- Before method, testing, implementation, or product-specific advice, run correction RCA, classify the miss, create the target-output row for this workflow plus the owning target, record sibling/no-sibling or owner-generalization, and invoke or update the owning skill/project doc. A one-line routing note followed by method details is only `interim`, not a landed fix.
- Earlier invocations do not carry over — each round has its own charter, target-output map, sibling-generalization mini-map, and dual-track gate.
- The agent cannot self-authorize to skip invocation by "running the pattern from memory" because prior rounds followed the same shape; doing so produces extractions that drift from the durable rule set without ever crossing the gate.
- Failure shape: agent runs grep + drafts codex consult + lands diff, all without an in-session Skill invocation for this round → no charter, no RCA, no recorded target-output map → quality degrades silently round-over-round.
- **Closeout gate**: for any commit touching a target skill, THIS round must have started with a `skill-extraction-workflow` invocation, evidenced by something checkable: a visible Skill invocation in the transcript when the host lets the agent (or reviewer) inspect it, otherwise the round's durable charter + target-output record (source-register row or session work note) that only the invoked workflow produces. Neither present ⇒ the commit is `interim` and the work cannot be reported as landed. (Most hosts do not let the agent read its own transcript — do not claim transcript evidence you cannot inspect; produce the durable record instead.)
- So when any other session/agent/work-line may touch the repo, isolate (dedicated worktree/clone; `multi-agent-delegation` for parallel workers) before the first edit; if isolation was skipped, do NOT commit unreviewed shared-skill edits to dodge clobber — move the patch to a private worktree/scratch, commit only after the dual-track gate passes, and re-verify files on disk after any concurrent activity. This routes to that rule, not a second copy.
- A path from memory, a prior-round plan, a compacted summary, shell history, handoff notes, or another agent's report must first be re-resolved against the current workspace (reopen the owning skill/reference or inspect the current repository), then probed for existence and executability before running it or reporting it missing. Prefer repo-local or skill-relative scripts only when they resolve inside the loaded skill package or trusted ccl-skills repository root, pass containment and no-symlink/hardlink trust checks, and are not merely same-named scripts in an arbitrary product repo or fork; otherwise fall back to a trusted installed-skill path or manual checklist. If the remembered path fails but a current-context trusted path succeeds, record the failed path source, fallback probe, resolved path class, trust check, and whether shared-file content validation was affected; do not classify shared skill content as broken only because a stale tool path failed.

## Extraction Workflow Steps 0–5 Procedure Checklist (Relocated Detail)

- Trivial wording cleanup still records Depth explicitly.
- Result baseline: classify first, then use `#result-learning-baseline-for-every-extraction`; failure RCA depth comes from `#deep-rca-for-extraction`.
- Task/session incidents: use `#task-retrospective-extraction` and its delivery-chain RCA prompts before deciding whether the lesson lands in this workflow, a sibling skill, validator, memory, project artifact, or final-response only.
- Full/complete/deep asks require the source-register shape before reads: source groups, inclusion/exclusion, minimum artifact depth, owner skill, completion evidence, and batch-progress status tracking (`pending`/`read`/`deep-read`/`excluded`/`unavailable`/`routed`) from `#full-coverage-source-register-protocol`; close or explicitly downscope every required batch before saying "complete".
- Target-output map derives from Lifecycle impact: every affected stage gets an owner target or explicit no-update reason before source-derived editing starts (`#target-output-map`).
- Blocked verification/source-read rows require remediation attempt before declaring unavailable; use `#blocked-verification-and-source-read-remediation`.
- Classify a source portfolio's stability before using it as a confirmation baseline; use `#portfolio-stability-prefilter`.
- State the previous wrong behavior in one sentence.
- Classify the contributing cause(s) — a correction often spans more than one category (widen per the Deep RCA moves, then classify each that applies, don't force a single pick): source coverage gap, post-hoc evidence fitting, evidence-depth overstatement, source-quality misread, domain leakage, execution gap, routing gap, validation gap, or landing/reporting gap.
- Decide whether the fix belongs in the target skill, this extraction workflow, a sibling skill, validation tooling, or only the final response.
- If the user has corrected the same failure class more than once, use `references/source-to-skill-extraction.md#repeated-correction-escalation` before resuming extraction.
- Do not start or resume extraction until the prevention rule or explicit non-skill reason is recorded, even when the correction arrives in a later request.
- If the correction reveals that no automatic trigger existed, add the trigger before continuing the target extraction. A process fix that still depends on the user remembering to ask for 沉淀 (an extraction) has not fixed the workflow.
- Skill name or existing skill to update.
- Target-output map: every possibly affected skill/reference/workflow, why it is in scope, what kind of lesson it owns, and whether it is expected to be updated, unchanged, routed, or pending.
- The map must include every plausible owner per affected lifecycle stage, including sibling skills in the same stage. If no skill owns a stage, write the no-output reason; do not silently omit the stage.
- For any extraction beyond wording-only cleanup, include the provenance-to-target diff shape before editing: source mechanism, provenance row, target file, executable landing, test or acceptance owner, and status.
- Trigger situations and users/tasks it should serve.
- What future failure or drift it should prevent, or which evidenced success mechanism it should preserve and reuse.
- For UI/UX or client-facing skills, the pressure scenario must ask whether a person without source access can produce a good-looking and behaviorally sound screen: clear visual hierarchy, fitting density, risk-matched feedback, recoverable state transitions, responsive/device adaptation, and rendered acceptance evidence.
- Code: architecture, package layout, contracts, tests, CI, scripts, runtime wiring, docs.
- Code branch coverage: record the checked branch, remote candidate branches, and any branch selected by `git ls-tree`/`git show` when the default branch is empty, stale, or only a scaffold.
- Sessions: repeated user corrections, review findings, bug fixes, implementation friction, accepted decisions.
- External sources: official docs, skill specifications, high-quality public skill examples, quality/security reports.
- Existing skills: overlapping responsibilities, trigger conflicts, routing opportunities.
- Maintain a source coverage matrix so "complete extraction" means every relevant source category was used, routed, discarded, or marked unavailable with a reason.
- For full-coverage work, maintain a durable source register before extraction, not only a temporary note. Each row must include: source id or path, source class, status (`pending`, `read`, `deep-read`, `excluded`, `unavailable`, `routed`), minimum read depth, actual read depth, extracted mechanisms, discarded domain details, target skill/reference, and evidence link or command.
- Do not convert a broad source register into a representative sample without saying so before editing. If time or tool limits force sampling, label the work as representative and keep final/complete wording out of the source map, commit message, and final response.
- Before extracting rules from broad or mixed sources, summarize coverage, contradictions, thin areas, and source-quality gaps.
- For tool failures during source reading, keep a retry ledger: failed method, observed error, fallback method, source rows recovered, source rows still missing, and whether the fallback evidence is strong enough for the target rule. Do not report a pressure test, re-read, or extraction as complete when the only successful step was rephrasing existing notes.
- When changing a source-derived skill's conceptual layer, refresh the relevant source classes before editing. If the source was not refreshed, label the change as wording/routing cleanup, not source extraction.
- Record coverage using one of the depth labels defined under `references/source-to-skill-extraction.md#extraction-charter`; invent none outside that full set.
- If evidence is thin, constrain the output: fewer rules, explicit low-confidence notes, wider "do not use when" boundaries, and a clear list of evidence that would improve the skill.
- Convert observations into reusable rules: "when X, do Y, verify Z".
- Separate invariant rules from stack-specific examples.
- Before editing any stack-specific skill, build the sibling-generalization mini-map the Core Rules owner-generalization group defines; route a language-agnostic candidate to the shared owner first, then add stack-specific implementation notes only where needed.
- Mark each candidate as keep, merge, discard, or route to another skill.
- Map each kept or routed candidate to its owning target in the target-output map before editing. Do not finish a design/client extraction until implementation, testing, product workflow, and sibling-client implications have been checked and either updated or explicitly marked unchanged. For mini-program surfaces, include `miniapp-product-dev` in that owner check.
- Place content by the Core Rules content-placement rule (entrypoint owns trigger, routing, core workflow, and non-negotiables; direct reference files own the detail, within their budget).
- Generalize from the evidence ledger, not from a polished rule draft. Do not search for examples to justify a rule that has already been written.
- Turn source lessons into execution recipes: analyze first, implement with ownership boundaries, debug by layer, test at the right level, and verify on the real rendered/runtime surface.
- For design and client skills, place the four judgment layers explicitly (aesthetics / interaction logic / behavioral logic / psychology — per-layer semantics and decision fields: `references/uiux-judgment-extraction.md`); do not hide them inside generic "UI polish" wording.
- Write each judgment layer's delta per the Core Rules judgment-delta rule (new / confirmed / narrowed / routed / no new evidence — a restatement of existing principles is not newly extracted knowledge). For visual direction/tokens, use the token provenance fields in `references/uiux-judgment-extraction.md` and state what they mean for design, implementation, and testing; otherwise it is only a static source note.
- If two target users would run different tools or verify differently, treat that as evidence for the "clearly different workflow" exception before creating or splitting skills.
- Add scripts only for deterministic, repeated operations that documentation cannot reliably enforce.
- Avoid root-level clutter such as README, changelog, install notes, raw reports, or copied source dumps.
