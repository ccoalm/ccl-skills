# Stop rechecks for operations turns

## Context

Two real Codex sessions (private material, not committed; labels A and B) ran operations work: a release support task and a configuration hand-over. No product code was edited in either. Both sessions loaded only operations or diagnosis owners (`release-coordination`, `platform-release-engineering`, `app-cross-platform-dev`; `defect-diagnosis`, `platform-release-engineering`).

- Session A stopped 16 times, mostly by handing the work back: "please provide…", "please specify…", "please authorize me explicitly…", "reply X and I will…", "once you confirm sending I will…". The user had to push back each time ("look it up yourself", "send it"). Two of those turns carried a handoff line wrapped in backticks.
- Session B stopped on "what is missing now is the company's designated hand-over channel" although a channel was already in use. Earlier, an owner-dispatch Stop block fired on a read-only turn. The agent answered that block, and its final message became "owner-dispatch waiver recorded", which hid the real answer.

Replaying every stop through `delivery_reminder` (private replay script, not committed) returned no reminder on any of the 19 stops.

## Extraction Charter

The brief listed four suspected defects; they are a deferred registration and therefore hypotheses. Each was reproduced against the current baseline, with a control leg, before this charter was finalized (section "Reproduction"). The charter was written before any edit.

| Field | Answer |
| --- | --- |
| Purpose | Stop the `proposed-next` Stop recheck from staying silent when an operations, release or support turn hands its work back to the user. Stop the owner-dispatch Stop gate from blocking a read-only turn after the checkout was fast-forwarded to its upstream (deferred; see Owner-dispatch baseline). |
| Scope | In: `hooks/host-input.py` (handoff parsing, hand-back detection, eligibility, reminder text), `hooks/test_proposed_next.py`, the hook contract (`hooks/AGENTS.md`), `product-rd-workflow/references/pre-final-continuation-gate.md` (its description of the hook), `skill-extraction-workflow/references/firing-point-placement.md` (the hook-silence lesson) and one `source-register.md` row. Out: the owner-dispatch engine (deferred, see Owner-dispatch baseline), the agent-side wording of any skill body, new hooks, the safety rules for outward-facing actions, product repositories. No iterative-program watermark applies. |
| Depth | Generator/tooling change: deterministic hook logic with RED tests, plus pointer text in the owning references. |
| Result classification | `failure/correction`: repeated user corrections in session A ("look it up yourself", "send it", "what's the next step") and in session B ("why did you stop"), reproduced by replay. A disconfirming observation would be a replay that already returns a reminder; none did. |
| Matching analysis | Deep RCA below. |
| Failure mode or success boundary | A weak fix would add the session's exact sentences to a regex and leave the eligibility gate closed, so the next operations turn worded differently stays silent; or it would open eligibility to every turn and turn plain answers into nagging. |
| Lifecycle impact | Implementation and launch handoff (the Stop reminder text and when it fires), iteration feedback (users no longer have to push), operations support. Product intent, design/UX, test-layer choice: not affected. |
| Evidence plan | Produced artifacts first: the two session transcripts and the agent's final messages at every stop (private, read through the replay); the owner-dispatch state of session B's repository (its HEAD reflog). Then current code: `hooks/host-input.py` (`HANDOFF`, `PERMISSION_*`, `delivery_eligible`, `delivery_reminder`), `owner-dispatch.sh` (`capture_baseline`, `session_gated_changed`, `agent_gated_changed`), and the existing suites. Prior rounds on the same hook: `specs/codex-exec-continuation/`, `specs/stop-recheck-boundary/`. External standards: not applicable (internal hook behavior, no state-of-the-art claim). |
| Completion standard | New cases fail on the base hooks and pass on the candidate, each with a control case; applied single-guard mutations each fail their owning case; the private replay goes from silent to a reminder on the hand-back stops; `hooks/test_proposed_next.py`, `make test`, the heavy lane, review and challenge through `extraction_review_gate.sh`, delta passes for later fixes within the five-round limit, shared Git surface gate, PR opened with CI followed. |

## Reproduction

Each registered defect was probed against `f9026d3` with a control leg (the same probe with the suspected form absent).

| Registered defect | Probe | Control | Result |
| --- | --- | --- | --- |
| 1. Eligibility counts only `product-rd-workflow`, a prior handoff, or `defect-diagnosis` plus a project edit | Replay of session A and B stops: summary shows the loaded owners, `edits: 0`, `prior_handoff: False` | The same unlabelled final with `product-rd-workflow` loaded gets the handoff reminder (existing case `test_native_claude_and_codex_completed_owner`) | Reproduced: all stops `NONE` |
| 2. Hand-back phrases are not recognized | `asks_permission` on the last lines of the A stops ("请提供…", "请给我…", "请指定…", "请明确授权我…", "你回复…我就…", "等你确认发送后…", "给我…我就能…", "…注入…即可继续") | `是否继续？` is recognized | Reproduced: `False` for every hand-back line; `PERMISSION_QUESTION` needs a terminal question mark and `PERMISSION_REQUEST` has one Chinese form |
| 3. A backticked handoff line is not a handoff | `handoff_values('…\n`proposed-next: blocked: x`')` | The same line without backticks returns `['blocked: x']` | Reproduced: `[]` |
| 4. Owner-dispatch Stop counts upstream commits as the session's | Session B's repository reflog: every HEAD move is `merge origin/main: Fast-forward` (a periodic sync); the session's sentinel was the Bash write heuristic | A session whose HEAD did not move and whose tree is clean is allowed (existing case 8e) | Reproduced in a synthetic repository (RED case in `test.sh`) |

## Deep RCA

Previous wrong behavior: operations turns handed their work back to the user again and again and no Stop recheck fired; a read-only turn was blocked by owner-dispatch because of commits the session never wrote.

| Contributing factor (category) | Active / Latent | Why it made sense | Counterfactual | Control | Owner | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| Eligibility is a closed list of owners taken from past incidents (product delivery, then repair); operations, release and support turns are outside it, and the hand-back branches were also gated on it (trigger/routing, latent) | Latent | Each past round widened the list to the task class it observed | Necessary: with eligibility open to these turns, the missing-handoff reminder alone would have fired on every A and B stop | Hand-back detection fires when any skill was loaded or a project file was edited; the missing-handoff reminder also counts the release and rollout owners, whose work is an outward operation without edits | `skill-extraction-workflow` (hook runtime) | RED cases + replay |
| Hand-back detection is English-first and question-mark-bound: Chinese requests for input end in "。" and are phrased as requests or conditions, not questions (missing control) | Latent | The observed shapes were questions ("是否继续？") | Secondary: with factor 1 fixed, these stops still get only the formatting reminder, which does not say that asking for a findable input is not a blocker | A request-shape detector over the last three prose lines, without a question mark | same | RED cases with control phrases that must stay quiet |
| Handoff parsing does not unwrap inline code, so a backticked `proposed-next: blocked: …` is neither a handoff nor a wait (missing control) | Latent | Earlier finals never wrapped the label | Necessary for the two backticked A stops: they were the only stops whose blocker was explicit, and the `blocked:` wait recheck already fires without eligibility | Unwrap one inline-code pair around the whole line | same | RED case + control |
| "What is missing is X" names a choice with a usable default as a blocker, and the reminder texts list only past restatements (process model) | Active | The agent saw two possible channels and picked neither | Probabilistic (one trace) | Add the restatement to `NOT_BLOCKERS` and one sentence to the formatting reminder | same | Text pin |
| Owner-dispatch compares the tree to the session's first-touch HEAD, so a fast-forward to the upstream after that point counts upstream commits as the session's (detection precision, latent) | Latent | A HEAD move inside a session was assumed to be the session's own commit | Necessary for the B false block | Deferred: no design survived review (see Owner-dispatch baseline) | `owner-dispatch` engine | Pending |
| The false block's reply replaced the turn's answer (feedback) | Active | The block asked for recovery; the agent answered it as the turn's final | Secondary: disappears with the previous row | Not separately landed | — | Replay note |

Discipline is not a cause: the rules against handing back findable inputs exist (`agent-context/session-policy.md`, the `DECISION_RECHECK` text), but the only mechanism that would have fired them was gated off.

## Design

### Handoff parsing (defect 3)

`handoff_line()` strips one inline-code pair that wraps the whole label (with optional list marker and bold outside the backticks) before `HANDOFF` matches. Every place that recognizes or skips a handoff line uses it. A placeholder value (`<…>`) stays excluded, and a label inside a sentence still does not match because the match is whole-line.

### Hand-back detection (defect 2)

`HAND_BACK` recognizes requests that hand an input or a go-ahead back, without needing a question mark: "请(你)提供/给我/发我/告诉我/指定/明确/授权/注入/补充", "你回复/确认/同意/授权/批准/提供/指定 … 我就/我会/即可", "给我/发我 … 我就/就能/我马上/即可", "把 … 即可继续", "等你(的)确认/同意/授权/批准/回复/决定/指示", "只需(要)(你)确认/提供/指定/授权", and the English "please provide/send/share/specify/grant/authorize/confirm/approve", "once/after/when you confirm/approve/reply/send/provide/share/grant … I'll" and a clause-initial "reply/respond/send me/give me/tell me … and I will". Soft-wrapped lines join into one block (without a space between two CJK characters), list items and headings start new blocks with their list marker stripped, and a conditional introduction ending in a colon (after any emphasis) marks its list items as optional. Detection runs per clause on the last three blocks and skips a clause that `CONDITIONAL_OFFER` marks as an optional offer ("如需…请提供日志"). Beside a `none — status only` label, a hand-back request needs the same work evidence as an unlabelled stop. `asks_permission` keeps its existing last-line question test unchanged.

"现在缺的是 X" is not matched: the same words report true blockers ("still missing the reviewer's phone number"). It goes into `NOT_BLOCKERS` as an observed restatement instead.

### Eligibility (defect 1) — trade-off

Two widenings with different cost:

- **Hand-back requests** (`hands_back`): fire when any skill completed loading in the session, in addition to the current eligibility or a project edit. A final that asks the user for an input or a go-ahead after skill-guided work is the exact failure. Permission questions and announced next steps keep the previous evidence (`decision_due`), so a plain answer after a skill load that ends "Should I proceed?" stays as quiet as before. Cost: a Q&A turn that loaded a skill and ends with "请提供日志" gets one bounded recheck, which tells it to respect status-only requests.
- **Missing-handoff reminder** (no label at all): also eligible when `release-coordination` or `platform-release-engineering` completed. Their deliverables are outward operations (releases, rollouts, environment changes) that are deliveries without file edits, which is why the edit-based rule missed them. Cost: a question answered with one of these loaded costs one extra turn to write `proposed-next: none — status only`. Not widened to every skill: implementation owners loaded for a how-to answer (`app-cross-platform-dev`, `testing-strategy`) keep today's quiet behavior, so plain answers are not taxed.

Both stay bounded by the existing per-user-turn claim and the host retry flag.

### Owner-dispatch baseline (defect 4) — deferred

Follow-up: resolved with authorship semantics in `specs/owner-dispatch-upstream-sync/`.

Not in this change. Four designs went through five review rounds, and the last round still had two P1 findings on the same function. Per the root contract, the line stopped there and this section records the state for a follow-up.

The defect is reproduced: a checkout synced to its upstream after the session's first touch counts the upstream commits as the session's gated change, so a read-only turn is blocked once.

| Design | What decided "the session's change" | Why it was dropped |
| --- | --- | --- |
| 1. Reflog walk from the oldest baseline entry | contiguous fast-forward messages after the baseline | Review: the walk could start before the session; local-branch merges passed |
| 2. Reflog walk from the captured length, prefix hash, source checks | the same, with capture-time anchoring | Challenge and delta: expiry, implicit and explicit pull sources, names resolved after a branch was deleted |
| 3. Commit identity and time | local committer email on a commit made after the first touch | Session B's repository: 63 of the 76 synced commits carry the local identity (the same person's other sessions), so the false block stays |
| 4. Creation in this worktree's HEAD reflog | a reflog entry since the first touch that created the commit; anchored move-only messages | Final rounds: a commit the session created in another worktree, or a forward reset onto published work, is excused; a short reflog retention can drop the creation entry |

The open question is a policy choice the evidence does not settle. Should moving this checkout onto already-published history be excused even when the session itself authored that history elsewhere (authorship semantics, which clears session B), or only a verified chain of fast-forwards from remote-tracking sources (sync semantics, which the reflog designs could not make robust)? Design 4, its 33 cases and its mutation walk are kept on the local branch `backup/stop-recheck-ops-turns-r4` for the follow-up.

## Target-Output Map

| Owner | Direction | Status | File or reason |
| --- | --- | --- | --- |
| `skill-extraction-workflow` (hook runtime) | owner | updated | `hooks/host-input.py`, `hooks/test_proposed_next.py`, `references/source-register.md` row, `references/firing-point-placement.md` (hook silence also comes from an owner-list eligibility gate) |
| owner-dispatch engine | owner | pending | Deferred after five review rounds; design record in Owner-dispatch baseline |
| `hooks/AGENTS.md` | contract | updated | Eligibility sentence |
| `product-rd-workflow` | coordinator | updated | `references/pre-final-continuation-gate.md` describes when the hook fires |
| `agent-context/session-policy.md` | always-on rule | unchanged | Already forbids handing back findable inputs and decisions with defaults; the defect was that the mechanism never fired |
| `release-coordination`, `platform-release-engineering` | downstream owners | unchanged | Their bodies carry no handoff rule of their own; they inherit the session-wide rule and now count as delivery evidence in the hook |
| `defect-diagnosis` | sibling | unchanged | Its existing eligibility path is kept |
| `hooks/hooks.json`, `hooks/agy-bridge.py` | binding | not-applicable | No command hook is added or removed |
| `testing-strategy` | test discipline | unchanged | RED-then-green with control cases and applied mutations follows its existing rules |

Sibling mini-map: not stack-specific (one Python hook, one Bash engine).

## Pre-Cover Axes

1. Security / authority / data loss: the hook only adds a bounded advisory continuation. Its text keeps "supplies no new goal or authorization" and keeps the outward-facing and production gates. It never weakens a safety blocker: the restatement and the formatting reminder cover only choices the agent may already make, and approval, access and material tradeoffs stay blockers.
2. Concurrency / lifecycle: no new state; the per-turn claim is unchanged.
3. Resource bounds: `HAND_BACK` uses bounded gaps (at most 80 characters) on clauses of the last three prose blocks, blocks are joined once each, and optional lists carry a flag instead of copied text; a long-list and long-paragraph case runs inside the 5-second hook timeout.
4. Rollout: the hook ships with the plugin; nothing to migrate and no new state.
5. Over-broad absolute: plain answers, finished reports, optional offers, quoted text and fenced text stay quiet (control cases).
6. Enumeration completeness: hand-back shapes listed from session A and their English analogues, plus the review-found forms (reply-and-I-will, please confirm/approve, numbered and bulleted lists, soft wraps, bold lead-ins, inline code).
