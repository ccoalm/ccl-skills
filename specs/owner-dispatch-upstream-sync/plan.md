# Owner-dispatch Stop: upstream syncs are not the session's change

## Context

A previous round (`specs/stop-recheck-ops-turns/`, section "Owner-dispatch baseline (defect 4) — deferred") reproduced the defect and stopped after five review rounds: when a checkout is fast-forwarded to its upstream after the session's first touch, owner-dispatch Stop diffs the tree against the first-touch HEAD and counts the synced upstream commits as the session's gated change, so a read-only turn is blocked. That round left one policy question open — authorship semantics or sync semantics.

The user chose **authorship semantics** and accepted its residual risks:

- a commit the session created in another worktree, pushed, and then fast-forwarded into this checkout is not counted (case 12w);
- moving HEAD forward onto someone else's published commits with a reset or through a local branch is not counted (case 12t).

This round takes design 4 from that record and repairs the two findings of its last review round that the decision did not settle.

## Extraction Charter

Written before any edit in this round. The registration is a deferred one, so its forms are hypotheses until reproduced against the current baseline (section "Reproduction").

| Field | Answer |
| --- | --- |
| Purpose | Stop the owner-dispatch Stop gate from blocking a read-only (or otherwise unchanged) turn because the checkout was fast-forwarded to published upstream commits after the first touch, while still blocking every gated change the session made in this worktree. |
| Scope | In: `scripts/owner-dispatch/owner-dispatch.sh` (`effective_base`, its two callers), `scripts/owner-dispatch/test.sh` (section 12), `scripts/owner-dispatch/README.md` (Stop description), this spec and its evidence, one `source-register.md` row, one pointer line in `specs/stop-recheck-ops-turns/plan.md`. Out: the PreToolUse gate, state-file layout (no new state file; `hooks/test_hook_field_reads.py` pins engine state byte for byte), committer-identity attribution (design 3, refuted by session B's repository), sync semantics (designs 1–2, not chosen), the `proposed-next` hook, skill bodies. No iterative-program watermark applies. |
| Depth | Generator/tooling change: deterministic engine logic with RED cases, control cases and an applied mutation walk. |
| Result classification | `failure/correction`: a real read-only session (B) was blocked by owner-dispatch Stop; its repository shows only `merge origin/main: Fast-forward` HEAD moves after the first touch, and 76 synced commits between the baseline and HEAD. Disconfirming observation: the current engine allowing the same synthetic shape (case 12a); it blocks (RED below). |
| Matching analysis | Deep RCA in `specs/stop-recheck-ops-turns/plan.md` (row "Owner-dispatch compares the tree to the session's first-touch HEAD"); this round adds the RCA of the two open review findings below. |
| Failure mode or success boundary | A weak fix either excuses the session's own commits (any reset/merge/pull/rebase path that lands a commit created here, a reflog that lost its creation entry, a failed or truncated reflog read), or keeps blocking syncs whenever the reflog is unusual. The chosen semantics does not see commits created in another worktree; that is the accepted residual, not a defect of this round. |
| Lifecycle impact | Implementation and iteration feedback (false Stop blocks on read-only turns waste a turn and hide the answer). Product intent, design/UX, testing-layer choice, launch: not affected. |
| Evidence plan | Produced artifacts first: the previous round's spec, evidence (`validation.md`, `reviews/final-2.json`) and design 4 with its 26 section-12 case groups and mutation walk (backup branch). Session B's repository and owner-dispatch state, read-only (private; not committed). Current code: `effective_base` candidate, `capture_baseline`, `session_gated_changed`, `agent_gated_changed`. Git behavior the guards rely on: reflog order and expiry (`git reflog expire`, `gc.reflogExpire`, `gc.reflogExpireUnreachable`), checked with synthetic repositories. External standards: not applicable (internal gate, no state-of-the-art claim). |
| Completion standard | New cases RED on `origin/main`, GREEN on the candidate; every guard mutated once and killed only by its owning case; `bash scripts/owner-dispatch/test.sh`, `python3 hooks/test_hook_field_reads.py`, `make test`, heavy lane, `check-ccl-skills.sh` with the private R0 audit, `check_review_evidence_present.py`, shared Git surface gate; `effective_base` returns HEAD on session B's real baseline (read-only); review and challenge through `extraction_review_gate.sh`; PR opened with CI followed, not merged. |

Tier: L2 per `skill-extraction-workflow/references/l0-l1-l2-routing.md` — a verdict change of a shared enforcement gate, in the loosening direction, so it is checked hardest (design-time operability check in `dual-track-review-gate.md`): the class that stops owing evidence is "commits on a remote-tracking ref that this worktree's HEAD reflog never created since the first touch".

## Reproduction

| Registered form | Probe | Control | Result |
| --- | --- | --- | --- |
| Defect 4: an upstream fast-forward after the first touch blocks a read-only turn | Case 12a (and 12b, 12g, 12n, 12o, 12q, 12t, 12w, 12x first half, 12aa control, 12ad, 12ae) | 8e: HEAD unmoved, clean tree => allow | Blocks on `origin/main` (`evidence/red-baseline.txt`) |
| Round-five P1: reflog retention dropped the creation entry, the later reset and fast-forward stay visible | Case 12ab (entries deleted up to the creation) | Same sequence without the deletion => block (creation visible) | Design 4 allows it (`evidence/validation.md` section 1) |
| Round-five P1: forward reset onto published work, or a session commit from another worktree | 12t, 12w | 12s (diverged), 12e/12i (created here) | Accepted residual by user decision; cases pin the allow |
| Round-five P2: `rev-list` buffers every commit before the 500 cap | Code read | — | Superseded: the commit list and its cap are gone (see below) |

## RCA of the findings

| Finding | Contributing factor | Control | Verification |
| --- | --- | --- | --- |
| Round five: retention drops the creation entry | Design 4 treated "fewer than 1000 entries read" as complete coverage; a reflog that starts after the first touch is complete as a file but not as a history of the session | Advance only if some entry read is at or before the first-touch second | 12ab; mutant R12 |
| Review 1: unreachable-entry expiry drops the creation entry of a reachable commit while a pre-touch entry survives | The first fix assumed expiry only removes a prefix plus entries of unreachable commits. Git's unreachable expiry checks both ends of an entry: the entry that created a commit by amending (old end now unreachable) goes, though the commit it created is published and reachable | Advance only if the first touch is later than the retention cutoff: the latest of `gc.reflogExpire`, `gc.reflogExpireUnreachable` and HEAD-matching `gc.<pattern>.*` keys, with git's 90- and 30-day defaults. No entry written since the first touch can then have been expired. No new state file is needed | 12ac with a real `git reflog expire`; 12af for the configuration reads; mutants R13, R15, R16 |
| Review 1: a pull from a URL reads as a creation | The move-only pattern excluded `:` from the arguments to keep a commit subject from imitating it; the anchor at the start already does that | Allow any argument text between the anchored `pull`/`merge` and the exact `: Fast-forward` end | 12ad; mutant R14; 12z still blocks |
| Review 1: a sync of more than 500 commits keeps the baseline | The 500-commit cap bounded the buffered commit list | Drop the list: check publication with `rev-list --count … --not --remotes`, and check each creation candidate (at most 200 distinct) with up to two ancestry reads: in the baseline (skip), else reachable from HEAD (keep the baseline) | 12ae, 12ag (discarded commit), 12ah (baseline made in the first-touch second); mutants R11, R17, R18 |
| Review 1: 12v's shim output could make the read-failure mutant survive on timing | The shim returned only the newest entry, which the coverage guard also rejects when the sync lands a second later | The shim returns the newest and the oldest entry; a control session gets the same output with exit 0 and is allowed | 12v and its control; mutant R8 |
| Challenge 1: `pull --rebase (pick): Fast-forward` reads as a fast-forward | Widening the fast-forward arguments for URLs also let a replay entry's `(pick)` through when the replayed subject is "Fast-forward" | Fast-forward arguments exclude parentheses; every rebase or `pull --rebase` replay entry carries an `(action)` | 12aj; mutant R19 (and R14 for the URL side) |
| Challenge 1: another worktree's stricter retention prunes this worktree's HEAD log | The cutoff was read as this worktree sees its configuration; with `extensions.worktreeConfig` another worktree's `config.worktree` applies when that worktree runs `git reflog expire --all` or gc | Also read every `config.worktree` and take the latest cutoff. Conditional includes that differ by context stay environment, out of scope per the engine trust boundary | 12af (linked worktree); mutant R20 |
| Self-review: a clock that went back after a session commit dates the later entries before the first touch | The walk stopped at the first entry older than the first touch | Read past that entry and keep the baseline if any older entry is dated at or after the first touch | 12al; mutant R21 |
| Delta 1: a ref name with parentheses (`origin/release(v2)`) reads as a replay | Challenge 1's fix excluded parentheses anywhere in the arguments, though git ref names may contain them; only the replay syntax puts `(` at the start of an argument | No fast-forward argument may start with `(` | 12am; mutants R19, R22 |
| Delta 1: with `extensions.worktreeConfig`, a value overridden only in this worktree, or a stricter value in an included file, is missed | The cutoff took this worktree's effective value and read other files without includes; another worktree inherits the shared value or git's default | Also count git's defaults and the shared config, and read every file with `--includes` | 12af (override, default, include); mutants R23, R24, R25 |
| Delta 1: the clock went back before a session commit, so its creation entry is dated before the first touch and after the last pre-session entry | Reflog entries carry wall-clock seconds only, and no state records the reflog position at the first touch | Not changed: the system clock is environment, out of scope per `scripts/owner-dispatch/AGENTS.md`; setting `GIT_COMMITTER_DATE` is deliberate evasion; recording the position needs a baseline-record change that `hooks/test_hook_field_reads.py` pins byte for byte against a fixed baseline | Residual in the Design section |
| Challenge 1: an own commit made just before the first touch in the same second counts as the session's | Reflog entries have second resolution and no state records the order within the first-touch second | Not changed: the error is on the blocking side (today's behavior), and recording the order would change the baseline record that `hooks/test_hook_field_reads.py` pins; 12ak pins the residual | 12ak |

## Design

`effective_base root base basehead-file` returns the baseline to diff against; both `session_gated_changed` and `agent_gated_changed` call it. It returns HEAD only when all of these hold, otherwise the stored baseline:

1. The baseline is not `UNBORN`, the first-touch time (the `.basehead` mtime) is readable, HEAD resolves and differs from the baseline.
2. The baseline is an ancestor of HEAD, with replace refs and grafts disabled for ancestry reads.
3. Every commit in `base..HEAD` is on some `refs/remotes/*` ref.
4. The first touch is later than the reflog retention cutoff (`reflog_retention_cutoff`). With `extensions.worktreeConfig`, git's defaults, the shared config and every `config.worktree` (each with its `include.path` files) also count, because any worktree's expiry applies its own values to this HEAD log.
5. One read of this worktree's HEAD reflog (at most 1000 entries) succeeds, its newest entry is HEAD, and it reaches back to the first touch: an entry at or before the first-touch second is read, the read did not stop at its limit while still inside the session, and no entry older than the first pre-touch entry is dated at or after the first touch (a clock that went back).
6. No commit created since the first touch is reachable from HEAD, except one already in the baseline (the entry that made the baseline can share the first-touch second). An entry at or after the first-touch second creates its commit unless its message is one of the anchored HEAD-move-only messages (checkout/switch, reset, fast-forward merge or pull none of whose arguments starts with `(`, rebase or `pull --rebase` start/finish/abort). A created commit that was later discarded does not count. More than 200 distinct created commits keeps the baseline.

Authorship semantics, accepted residuals: commits created in another worktree (12w) and forward resets onto published commits (12t) are not the session's change here. A session older than the retention cutoff (30 days by default) always keeps its baseline. An own commit made just before the first touch in the same second counts as the session's (12ak). A system clock set back before a session commit, past the first touch, can date its creation before the first touch and hide it; the clock is environment under the engine's trust boundary.

## Target-Output Map

| Owner | Direction | Status | File or reason |
| --- | --- | --- | --- |
| owner-dispatch engine | owner | updated | `scripts/owner-dispatch/owner-dispatch.sh`, `test.sh` section 12, `README.md` Stop paragraph |
| `scripts/owner-dispatch/AGENTS.md` | contract | unchanged | Rules (fail-closed strict mode, cases for allow/deny/stale state, review + challenge + behavioral evidence) already cover this change; trust boundary already declares environment/plumbing evasion out of scope |
| `hooks/test_hook_field_reads.py` | state pin | unchanged | No state file or payload field read changes; run as a check |
| `specs/stop-recheck-ops-turns/plan.md` | design record | updated | One pointer line from the deferred section to this spec; the historical record is otherwise kept |
| `skill-extraction-workflow` references | process | unchanged | The lesson (five rounds on one function → stop and hand the policy choice to the user) already matches the root contract's review-loop rule; nothing new to land |
| `product-rd-workflow`, `agent-context/session-policy.md` | coordinator | unchanged | They describe owner-dispatch's purpose, not its baseline mechanics |
| `hooks/hooks.json`, `hooks/agy-bridge.py` | binding | not-applicable | No hook added or removed |
| `testing-strategy` | test discipline | unchanged | RED-then-green with control cases and mutations follows its existing rules |

Sibling mini-map: not stack-specific (one Bash engine).

## Pre-Cover Axes

1. Security / authority / data loss: the change only loosens the Stop verdict; each guard falls back to the stored baseline (block side). Negative cases: own commit (12d), commit-push-reset-ff (12e), local-branch and pull-from-`.`/path/configured-local-upstream (12f, 12i, 12i-2, 12l, 12m, 12m-2), unpublished commit (12p), diverged reset (12s), failed reflog read (12v), `pull --rebase` replay (12x), unlogged HEAD move (12y), imitation subject (12z), unreadable first-touch time (12aa), lost creation entry (12ab), creation entry pruned by unreachable expiry (12ac), another worktree's stricter retention and an invalid retention value (12af), a replayed commit titled "Fast-forward" (12aj), a clock set back after a session commit (12al), another worktree's inherited, default or included retention (12af).
2. Concurrency / lifecycle: no new state; the first-touch time is the mtime of the `.basehead` file `capture_baseline` writes once.
3. Resource bounds: the publication check counts without buffering; one reflog read capped at 1000 entries; at most 200 creation candidates, up to two ancestry reads each.
4. Rollout: ships with the plugin; old `.basehead` files keep working (their mtime is the first touch).
5. Over-broad absolute: syncs, chained syncs, `pull --rebase` with nothing to replay, explicit pull without upstream, pull from a URL, a 501-commit sync, a discarded session commit, the baseline's own commit in the first-touch second, a ref name with parentheses, same-identity upstream commits (12a, 12b, 12n, 12o, 12q, 12x, 12ad, 12ae, 12ag, 12ah, 12am) allow.
6. Enumeration completeness: HEAD-moving commands enumerated from git's reflog messages (checkout, switch, reset, merge, pull, rebase, cherry-pick, commit, am, revert); anything not anchored as move-only counts as creation.
