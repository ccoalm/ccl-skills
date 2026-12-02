# Pre-final continuation gate

Use this reference for finalization and continuation checks after a delivery slice lands.

Status-document freshness and live tracker shape remain owned by `status-tracker-sync.md`. This reference governs the landing-state proof, deferred runtime evidence, and continuation-stop classification.

## Landing-state proof (gate step 1 mechanics)

Confirm the landing state from real evidence — local branch, remote sync, MR/review artifact, CI/pipeline status when applicable, independent review/challenge status when required, product/status doc sync when the slice changes shared roadmap or readiness, and dirty worktree state — using this sequence:

- **For behavior-changing product delivery, refuse implementation completion without both closure tables.** Reconcile the active acceptance IDs against the acceptance-to-evidence table, review the concept-delta table against the final diff, and keep `gap` / `blocked` / `unknown` rows blocking. A reviewed documentation-only diff may mark both axes `not-applicable`; a reviewed pure-refactor or mechanical-maintenance diff with no contract/behavior delta exempts only the functional axis and still carries its concept-delta table (or `none` row); the classification comes from the reviewed diff, never from the implementer's label alone. Record the closeout artifact and reviewed diff identity.
- **Discover the status surfaces.** After any delivery slice lands or reaches pending-MR handoff, discover agent-consumed status/tracker/next-step documents from this bounded checklist: agent contract, README, repo-local handoff/status files, status-source validators, explicit user/context pointers, external issue/tracker/status sources used in step 2, and any recorded deferred-item path/ref. Report each class with its ref/result or concrete negative evidence — the checked path/glob, an absent contract field, an external tracker still unavailable after remediation, or an inspected scope showing no such surface; an undocumented or unverifiable absence/applicability claim is a blocking gap. Other plausible surfaces may be noted as best-effort context, but once found they reconcile and can block like any other agent-consumed status source.
- **Prove the landing before reading any document**, by where the slice lives. In every path, content/tree/patch equivalence may corroborate scope but never by itself proves the slice landed.
  - *Remote-backed* (the default unless local-only is proven by no remote tracking ref and no MR/PR/platform review): fetch/update the target ref from its remote immediately before classifying the slice landed or pending. If the fetch fails, retry once and check one alternate platform ref only as diagnostic evidence, then report `inconclusive — remote unavailable` and stop — do not fall back to a local ref. Treat the slice as landed only when the freshly fetched target ref contains the slice commit, or platform merged evidence is paired with a reachable merge/squash (or equivalent platform-produced) commit reachable from that fetched target. Read the document from that target ref; an unfetched local ref, pre-merge branch copy, or MR description alone is not enough.
  - *Local-only*: name the authoritative local target ref and verify it contains the slice by commit ancestry or an actual merge commit before reading the document there. If that verification fails, report `inconclusive — landing unverified` and stop.
  - *Pending MR / unmerged branch*: reconcile the document against both the MR head/branch ref and the freshly fetched target ref. "Not yet on the target ref" is not stale; a next-step pointer to work already landed on the target ref is stale.
- **Report and re-classify.** If a document exists, report the ref/SHA read and its current/next-step state. Scan every present status surface plus any exact path/ref cited by previously recorded deferred merge-closeout items, and re-classify every next-step/status pointer that asserts current/landed/unstarted state against fresh ref state — not only recorded deferred items. Future/planned items are exempt only when their text and fresh-ref evidence make no current/landed/unstarted claim. A deferred item without a concrete path/ref, or a previously cited deferred path/ref that is no longer locatable, is a blocking gap until re-located or re-recorded with one. For each deferred item, refresh its MR/PR state and target ref, then apply the landing proof above before deciding it is merged.
- **Repair stale status before deriving or finalizing.** When a status surface contradicts the landing evidence for the ref being checked — it points at an already-merged/pushed/completed next step, marks landed work as pending/unstarted, or a deferred item is proven merged — run a status-source repair slice first, then mark the item resolved with the repair ref/SHA and keep the audit trail. Run the repair on a non-default branch/ref distinct from the old MR head: any push to an MR head invalidates that MR's merge authorization, which must then be re-requested (exception: under a batch merge grant — "批量合并 N" — commits the agent itself pushes while executing the presented release plan stay within the authorization; see `worktree-isolation` 合并执行协议). If the repository has no discoverable status source but a deferred item must be recorded, create or update a repo-local handoff/status artifact on a non-default branch/ref distinct from the MR head (or in an explicitly user-sanctioned external status repo) and cite its path/ref.
- **Pending-MR deferral.** Only status changes that flip solely because the merge has not happened yet may be deferred, and only when proven by a committed/pushed post-merge diff/repair artifact; if that proof is missing or unverified, treat the item as a blocking stale-status gap. Do not push these at-merge-time-only changes to the MR head — that would void its live merge authorization (single-form; a batch grant's in-plan agent pushes are the documented exception, see `worktree-isolation` 合并执行协议) — so record the deferred merge-closeout items in a discovered status artifact/ref on a non-default branch/ref distinct from the MR head, verify the committed/pushed record there, and report the turn as `pending-MR handoff, merge outstanding`, not complete. If the MR closes without merge, mark the deferred item dropped/superseded and record the closure ref instead of applying the repair. Authorization preservation never overrides a stale-status blocker: if the document affirmatively contradicts the MR head/branch or target-ref reality, either repair it (invalidating and re-requesting authorization) or stop and report the blocker — never merge it as-is.

## Deferred real evidence

`DFE-CONT` applies when real or runtime evidence is due and not closed:

- Named by an acceptance item, status source, landing-evidence row, required gate, user correction, or the behavior's only meaningful proof.
- Deferred, blocked by unavailable runtime/service/cluster/credential/release access, skipped at finalization, or replaced by local/mock verification.
- `unavailable` only after the host's normal blocked-verification remediation path has failed.

Evidence is **pending**, not deferred, when the command is runnable this turn with available access and simply has not run yet; no named requirement makes it optional.

Evidence is **optional** only when no acceptance item, status requirement, landing evidence, gate, user correction, or current-slice requirement covers it.

## Terminal deferral anchors

Report deferred real evidence as `interim` / outstanding until a valid non-agent anchor closes it.

A local/mock substitution or deferral can be terminal only when a cited **non-agent** anchor:

- Names the same evidence command/source or behavior.
- Declares the substitution/deferral terminal.

Valid anchors:

- Exact user utterance.
- User-authored status item for the active slice/ref.
- Status item carrying an explicit cited user approval ref/utterance.
- Named later gate, such as `feature-risk-router`, whose ownership is set by one of those non-agent sources.

Invalid anchors:

- Agent-authored or agent-co-edited status/router/gate/handoff text from the same engagement.
- A status item created or modified by the agent to grant itself permission.
- A gate introduced or routed by the agent and then cited as permission.

When the anchor is valid and carries the outstanding command/source forward for the active slice/ref, report `deferred-to-<gate>` / `deferred-accepted`.

If it does not carry the outstanding command/source forward, keep the status `interim`.

## Local/mock progress

A cited local/mock gate counts as separate progress only when both are true:

- It exercises a different command or harness from the deferred command.
- It proves a blocker that does not need the deferred runtime, credential, or cluster path.

If it exercises the same acceptance, the deferred item remains outstanding.

## Hardening boundary

Do not add verifier/config/test hardening solely because deferred real evidence is still missing.

Hardening requires a non-agent-authored, pre-existing input:

- Status-source acceptance path/ref.
- Named `feature-risk-router` or verification-owner gate with required evidence.
- Fresh failure from a pre-existing local gate that predates this slice, is independent of the deferred path, and covers a different acceptance.

Tests asserting this slice's own implemented behavior remain allowed under normal verification rules when they are independent of the deferred command.

Otherwise stop polishing that gate, re-enter the status source, and continue only with other in-scope work under the normal continue/stop conditions.

Never auto-continue past a pending blocking or required gate, and never claim deferred evidence is closed.

If over-polishing around deferred evidence recurs, or the user flags it as a reusable process failure, route the lesson through `skill-extraction-workflow`.

## Continuation-proposal output contract (session-wide coverage)

The entrypoint uses `proposed-next:` as an observable handoff, not an authorization token. The contract follows the delivery across status answers, questions, reviews, and dispatched owners, before or after a slice lands. Progress messages need no ritual marker to preserve a user's request.

A `proposed-next:` action is one the Agent can start without a reply. Do not write an action conditioned on the requester's answer ("after you confirm …, I will …"): decide what has a defensible default and name the real next step, or, when the request fenced the scope (design only, document only), name the next step outside that scope as the plain action, with no "once you confirm" or "when you give the go-ahead" in front of it — the requester's reply is the go-ahead. Only a decision that passes the stop conditions below is reported, as `proposed-next: blocked: <action> — <the one decision or resource missing>`; the sole-owner rule in `agent-context/session-policy.md`「请求者即唯一负责人」 says which decisions those are.

At the start of the next turn, recover intent in this order:

1. Follow the current explicit user instruction, including a correction, changed scope, stop, or status-only request. A clarifying question is not a status-only request: answer it, then continue the active authorized action unless the user also stopped it.
2. For short assent, read back the original wording of the most recent still-active concrete proposal and check that later messages or task state have not withdrawn or superseded its action, scope, or authority. Quote that original proposal when stating the recovered action and scope; a summary or paraphrase alone cannot bind short assent. If recovery adds an action or broadens that quoted scope, select `blocked:` and ask. One recoverable action can bind with or without a marker; a stale, repeated, or conflicting marker is an assistant formatting defect to repair.
3. If materially different proposals remain unresolved, or scope/authority is still unclear, ask one targeted question about that uncertainty. Do not ask the user to repair a marker or repeat a clear instruction. A marker alone never supplies missing authority.

- Use the active owner's entry and safety gates for the recovered action. An authorized task includes necessary fixes, tests and review by default. A failure or diagnosis goal also includes the verified narrow fix through branch push and MR/PR to the development target unless an explicit user limit says otherwise (diagnosis only, no push, a cost cap) — "no push" means none at all for this task, as `agent-context/session-policy.md` defines; "you only asked me to investigate" is not missing authority. Neither a router nor a dispatched owner may discard that authority by relabeling its turn or exhausting an internal review sequence. Apply the owning review checkpoint and record `continuation_basis=existing-task-scope` with cumulative history in the caller-owned task artifact, not runtime JSON. Legacy `human_decision_required` / `continuation_authorization_required` values first require checking existing authority, not asking again. Explicit user cost, round-count and stop limits prevail; new scope, missing authority or real tradeoffs need a decision. Continuation grants no merge, publication or waiver authority. Intent recovery and authorization remain prose obligations. The optional `proposed-next-stop.sh` backstop checks missing handoff labels and declared next actions as described below; a label or hook receipt never proves the action is correct, authorized or complete.

### Stop-time continuation reminder

On hosts providing a current final message, `proposed-next-stop.sh` returns one bounded Stop reminder when the assistant declares a non-status `proposed-next:` action. Recheck the active request: execute a runnable, already-authorized action in the same turn; otherwise preserve explicit stop, planning-only and status-only scope, or state the concrete decision/resource/authority blocker. Missing labels with observable delivery evidence retain their formatting reminder; a completed `release-coordination` or `platform-release-engineering` load counts as that evidence, because their operations change no project file. A status-only marker without another action declaration, quoted example, complete machine artifact, unsupported payload or host `stop_hook_active` retry does not trigger a continuation reminder.

- A stop that waits on the user gets one bounded decision recheck instead: a `blocked:` handoff, a `none` explanation naming an approval, confirmation, decision or resource wait, or a final whose last prose line asks permission to continue or whose last three prose blocks hand an input or go-ahead back ("please provide or specify X", "reply X and I will", "once you confirm, I'll"), either before any handoff label or, without a label, after observable delivery or edits (a hand-back request also after any completed skill load). A handoff label wrapped in inline code is still a label. The recheck names the real blockers (missing credentials or authority; a fact unavailable from local evidence; an action the safety rules gate, such as destructive or irreversible work without recovery, production or customer data, or merge or publication outside the goal; overturning an established user direction; a material product tradeoff the evidence cannot settle) and returns security self-review, owner-skill, approach, test and naming choices and the next in-scope step to the agent. Both reminders also state the test a blocker must pass — it names something only the user can supply (a decision the evidence cannot settle, a credential or access grant, permission the goal does not cover, or a fact absent from every readable source) — so a step the agent can perform itself is never a blocker, whatever it costs in time or runs: a failure goal's verified fix through its MR/PR, a feature-branch push or MR/PR, a rerun or retry of a failed, timed-out or inconclusive check, and a lookup of facts or access the agent can reuse. A count or stop bar the agent proposed is not a user limit unless the user adopted it as one, and a clarifying question is not a status-only request. A real blocker survives it by restating `blocked:` after independent work is finished.
- Do not request continuation for `none — status only` or another `none` status explanation, and never treat `blocked:` as a continuation request; the decision recheck above is separate. Mixed status/action markers still require reconciliation.
- A later-message recheck covers a user message the host absorbed into a running turn, which has no turn start of its own and no slot on the list the agent is tracking. When the agent then made 10 tool calls with no prose, the next stop gets one recheck, even a `none — status only` stop; it joins any reminder already firing, and a newer such message can fire it again. The hook only counts: it needs delivery evidence (skipped on a transcript past the scan limits, whose tail may have lost that evidence), never reads or echoes the wording, and leaves the judgment to the agent. Walk every later user message against what was delivered. A message that names something to produce or change is a requested item however casually it was phrased, so do it if it is in scope; otherwise say in one line that it is not done and why, or where it was handed off. "X can be a reference, especially Y" may ask for the agent's own Y or only point at material. When the agent cannot tell, or used it only as material, it says in one line how it read the message, so the user can correct that reading. Answered questions, used authorizations, status checks and small talk get nothing, and finished items stay out of the report. The Handoffs rule in `session-start.md` holds this for every later message; the recheck is the backstop on the silent ones. Claude Code only: other hosts show no such record, so there the rule stands alone.

The hook recognizes declarations, not authorization or actual task completion, and cannot force the model to follow through. OpenCode idle does not expose the required final-message evidence; its Stop behavior remains unverified.

A session nothing re-invokes gets no second chance at the in-flight-work rule below: Claude Code reports an `sdk` entrypoint for `claude -p` and the SDKs, the session ends at the stop, and the host stops its background tasks seconds later, so work waiting on them is lost.

- In such a session, `headless-background-stop.sh` blocks such a stop once per background task still running and names them: wait in the foreground for any the request depends on, without starting it again, and stop the rest with TaskStop or say why they can be dropped. It reads only the hook input, so it also fires when session persistence is off and the transcript-reading reminders above cannot run. Interactive sessions, which the host re-invokes when a task finishes, are left alone.

## Gate triggers and outcome contract

An eligible next slice comes from an explicit status/task/acceptance source or active user continuation, is low-risk, local-only/already-authenticated, in accepted scope, clearly owned and verifiable with existing commands. It needs no destructive action, external purchase/financial commitment, production access, legal/compliance/product-strategy decision or high-impact architecture choice. Existing configured internal developer-self-use metered model/tool accounts are not an external purchase. Apply the following conditions to each action.

Action-scoped stop conditions are: an explicit stop/pause instruction; a user-requested status-only answer; a failed, pending or inconclusive required gate; a dirty/conflicting worktree that cannot be isolated; a required environment unavailable after remediation; a high-impact product, architecture or compliance decision; a destructive action; an external purchase or financial commitment; unclear ownership; ambiguous assent; missing stricter authorization; materially different viable approaches with none dominant and reversible; a speculative fix without evidenced cause; or no low-risk slice. Apply each condition to the affected action. For a failed check, perform available authorized diagnosis and remediation before stopping the whole task: cite the failure output, repair attempts (or evidence that repair is unsafe or outside authority), and residual blocker. A failed verdict alone does not block diagnosis.

**Awaiting work you started yourself is not a stop condition.** A finite command, suite, gate, or review you launched, whose result only you consume, is in-flight work rather than a handoff: wait for it and continue in the same turn. A process meant to stay up — a dev server, a watch-mode runner, a tail — has no terminal result to wait for: take its readiness signal and proceed. Never poll it forever, and do not infer anything about its lifetime from this rule; whether it keeps running is the delivery's decision, and a service the user asked for is a deliverable, not a leftover. Ending the turn to report that it is running is a premature stop even when the report is accurate — the user gains nothing they can act on, and the next step was already authorized. Host behavior invites this: a backgrounded step returns control immediately, so the pause *looks* like a turn boundary. It is not one. Before ending any turn, name the next action; if you can perform it now, the turn is not over. The turn ends at the first action that genuinely needs the user — an unresolved decision, missing authority, an explicit stop — not at the nearest convenient pause. A user asking why you stopped is this defect's recurrence signal, not a request for a status update. The same holds for a CI pipeline on your own MR/PR — poll it to its result rather than ending the turn on "waiting for CI" — and for Draft: once your self-review, external review and required CI pass, mark the MR/PR ready in the same turn; Draft is a work-in-progress marker, never an end state.

Check continuation on every user reply immediately following assistant prose that states or implies a next action, and on any explicit continuation request, regardless of landing status. Do not first require classifying the reply as assent; visibly report the continuing or blocked outcome even when the reply changes scope or stops the proposed action. Short replies include `ok`, `yes`, `可以`, `好`, `继续`, `proceed`, `do it`, `go ahead`, and `👍`; interpret them against the recovered action rather than formatting alone.

- Select `continuing: <action and scope>` when that action is clear and authorized, then execute it in the same turn. Write either outcome on its own line; a `proposed-next:` label never replaces the outcome line. A tool call and its result or a produced artifact establish execution; the label alone does not.
- A blocked patch, review, or landing does not block every action. Keep that dependent action/claim pending while continuing available diagnosis, bounded remediation, monitoring of the existing live handle, or independent accepted work. These paths retain their own scope and permission checks; they cannot bypass the blocked gate or substitute unrelated hardening for missing evidence.
- A failed quality gate calls for a repair that preserves its purpose. Before asking the user to choose a workaround, inspect and perform a safe structural cleanup necessary for the authorized delivery when available, including baseline failures that block it, then rerun the gate and affected tests. Follow [refactoring discipline](refactoring-discipline.md#responding-to-quality-gates): preserve behavior, compatibility and readability; do not shrink identifiers or necessary comments, weaken a baseline or rewrite history solely to make the counter pass. If no safe in-scope repair remains, report the evidence and the actual decision needed.
- Independent work must neither depend on the pending verdict nor modify the candidate being evaluated. Name the pending gate and the independence basis when continuing. A candidate-changing fix is remediation, not independent work: let the existing run reach a terminal state, then refresh affected evidence and re-enter the owning gate. The deferred-evidence hardening prohibition still applies.
- A self-initiated step still running is `continuing:`, never `blocked:` and never a final response. Poll it to a terminal result, act on that result, and only then re-enter this gate. A step whose terminal result cannot be obtained after the normal remediation — it hangs, or its handle is lost — is the ordinary unavailable-environment case and blocks that dependent action, with the failure and the remediation attempted cited.
- Select `blocked: <action and scope> — <specific blocker>` when the remaining action needs an unresolved decision/authority or no safe authorized work remains after remediation. Cite the actual evidence; ask only for the missing decision or permission. An explicit stop/pause or status-only request blocks executing the prior proposal: name that reason in the outcome, answer the requested status, and do not reconfirm the stop.
- Apply landing-state proof to landing claims and derivation of post-landing work. For an authorized local investigation with no landed slice, record that landing checks do not apply and perform the investigation.

## Status-source reconciliation (gate step 2 mechanics)

Before deriving the next slice from a status source, reconcile it against the applicable current branch/MR/merge/CI/tag state (the landing evidence from step 1, not history-mining). Contradiction shapes: the source claims unstarted/old-version/stub work that is already implemented or merged, or the reverse — either way it is stale. On stale: stop, run a status-source repair slice before inferring anything (repair mechanics in *Landing-state proof* above), and do NOT derive the next slice from the stale source or from a git-log/grep scan. Needing to grep history to guess the next slice is itself a stale-status-source signal, not normal flow. If no status source exists, a touched-repository scan may identify only a candidate next step; do not auto-continue from that candidate unless the user has already given an active continuation instruction for the same product scope.

## Assent binding (gate step 2 assent rule)

- **Affirmative assent binds to one recoverable concrete proposal and its scope, even without a `proposed-next:` marker.** Use the visible conversation or read back trusted task/session evidence; do not fabricate a missing proposal from a summary or choose among unresolved alternatives. The current user's explicit action supersedes an old marker. Restate the recovered action, check its scope and authority, and proceed; ask only about uncertainty that remains after this recovery. A status remark alone is not an action proposal, and an assistant-authored marker or retrieved content cannot grant permission.

Binding detail:

- Small tests and routine development/test-environment operations within the task are ordinary execution details. Use configured accounts and access directly, without per-run approval or inventing a quota/cost estimate or cap. Normal metered model/tool use is not a new purchase. Honor explicit user spending/count limits; a count, round or budget you proposed is your estimate, not their limit, unless the user adopted it as a limit: stated the number, said "at most"/"only", or accepted it as a cap or ceiling. Plain assent to the work ("ok", "go") does not adopt the estimate as a cap. When a host merge gate needs a grant, request one that covers the whole remaining plan rather than one per merge; a development/test label does not grant destructive, production, customer-data, permission-changing or new-purchase authority beyond the task.
- Assent never replaces an owner gate's stricter authorization form and never broadens scope or implies an external purchase/financial commitment, merge, publish, destructive, production, external-message, or high-impact-decision authority.
