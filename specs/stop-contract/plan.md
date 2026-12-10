# Proof-checked stop lines

## Classification

`gate design` + `gate implementation` (shared gate, per `product-rd-workflow` §shared-gate artifact classification): the Stop hook in `hooks/host-input.py` decides, at every turn end on Claude Code and Codex, whether to let the stop through or block it once. `agent-context/session-start.md` and `skills/product-rd-workflow/references/pre-final-continuation-gate.md` state the rules agents write against. The `feature-risk-router` shared-gate decision is recorded before push. The change alters the stop verdict for every host, so it ships as minor version 0.19.0.

## Problem

Agents end turns with nothing blocking the next step, and the user has to push them on. Two shapes carry most of it:

- A `blocked:` line whose blocker is the agent's own judgment ("cannot verify you are authorized", "needs approval", "might lack access") rather than anything a tool returned or the user reserved.
- A final that names its own next step ("I recommend…", 「还没做」, 「尚未推送」) and stops there, which the hook rechecks only when the turn shows work evidence.

Each recent round taught the hook one more phrasing. This round checks proofs instead of phrasings where the stop claims a blocker, and stops requiring work evidence where the final names its own next step.

## Rules

| Final | Verdict |
| --- | --- |
| names a step the agent can still run (announced, recommended, not done yet such as 「尚未推送」 or "not pushed yet", also inside a `done —` or `none —` label) | one decision recheck, now without needing work evidence in the turn: nothing running is not the same as nothing to do; an advice-only or report-only request (the user's own words) still ends at the advice |
| `proposed-next: blocked: reserved — 「<quote>」 (<where>)`, the quote (at least six characters) said by the user in this session — not inside a quotation, a blockquote or after a negation; searched in the last 1 MiB, then in the whole transcript under a time budget — or found in the committed root `AGENTS.md`, `CLAUDE.md` or `CODEOWNERS` (`git show HEAD:`) or the user's global instruction files, and no runnable step named | turn ends, no recheck |
| the same with the quote not found or too short | one block with a one-sentence correction (quote the exact words that reserve the decision, or run the step) |
| `proposed-next: none — …` answer that asks the user to choose between options (a question with an alternative marker) and names no runnable step | turn ends, no recheck |
| any other `blocked:` line (a refusal, or a free-form blocker) | the existing decision recheck, whose text now states the proof forms (`blocked: refused — <the refusal a tool returned>`, `blocked: reserved — 「…」 (<where>)`) and that the agent's own judgment that a step needs permission is not a proof |
| `proposed-next: done — <evidence>` naming no runnable step | status label, like `none — status only`; turn ends |
| a declared action (`proposed-next: <action>`) | the existing continuation reminder, unchanged |
| a final with no line that names no runnable step | unchanged: informational answers and exact-output finals stay untouched |

Bounds are unchanged: the host's `stop_hook_active` retry guard and the per-turn claim give a stop chain at most one block, and the next stop is let through (an exit, not a validated handoff). The post-merge cleanup check, the document closeout note and the mid-task message note keep their own claims.

### Decisions after the plan reviews

- Refusal and wait lines get no allow path. The two plan reviews found that each proof that lets a stop through needs ever-finer binding (a refusal from unrelated work, a CI or Orca wait with no host wakeup, a finished task), while the replay shows these allow paths would save about 100 passes in 12 days. A stop with a real refusal still ends on the next stop after one recheck, as today; the recheck text teaches the forms.
- The reserved allow path stays, because the alternative failed in the field: a design Q&A ended every turn on a decision the developer had reserved, the recheck fired on every turn, and the developer had the hook removed, losing the whole check. Its binding: genuine user prompts only (tool output, pasted context in tool results and sidechains are excluded), committed contract versions only, a six-character minimum, and no runnable step named. Residual: a reservation the user later lifted still matches; the cost is one turn that ends on a question to the user.
- Only `blocked: reserved — 「<quote>」` is the reserved form; a recommendation beside a choice question is advice on that choice. Both were settled after three review passes on the same heuristic class (`evidence/validation.md`). Recorded residuals: a recommended run beside a choice question is not rechecked; a withdrawn reservation still matches; oversized records, quotations over 2,000 characters and more than 50 quoted copies fall back to the one-sentence correction.
- Hand-backs ("please provide the ticket") and permission questions keep their work-evidence requirement: they ask the user for something rather than naming the agent's own step.
- Not adopted from the dispatcher's first draft: the catch-all block on every unlabelled final (replay: +760 blocks on accepted stops for 5 more caught premature stops) and the `scope:` form (the existing scope-limit text covers it).

## Premise check (offline replay over private transcripts, not committed)

Corpus: 4,722 turn ends — Claude Code transcripts from the last 12 days (4,399) and the December Codex rollouts (323). For each stop the replay records its handoff line, whether the final names a runnable step (the `announces_steps`/`hands_back` detectors), tool refusals in the turn, tool use, and the user's next message. A nudge ("continue", 「继续」, 「所以呢」, …) or a push ("那做", "我让你加") marks the stop premature; the session ending or an unrelated request marks it accepted. Excluded: host artifacts (129 Claude: "No response requested.", quota messages), 「清理worktree」 nudges (359 Claude, 23 Codex; the post-merge cleanup check covers the merging turn, not all of them), and stops followed by a question (397 Claude, 72 Codex; neither label fits). "Today" approximates the current hook's first verdict: declared actions and `blocked:` lines blocked, named steps blocked only with tool use. Labels are proxies; a "continue" after a plan-only answer may authorize a new phase, and an abandoned session supplies no nudge.

| Variant | Premature stops caught (Claude / Codex) | Accepted stops blocked (Claude / Codex) | Blocks added vs today on accepted stops |
| --- | --- | --- | --- |
| today | 9/11 · 11/19 | 1,631/3,503 · 63/209 | — |
| full allow-list (every stop needs a typed line) | 8/11 · 18/19 | 1,210 · 162 | +648 · +112 |
| proof-checked lines (an earlier draft letting proven refusal and reserved lines through) | 9/11 · 12/19 | 1,534 · 61 | +0 · +3 (and −97 · −5 proven `blocked:` lines) |
| this plan (reserved and option-question passes only) | 9/11 · 12/19 | about today's, less the reserved waits once labelled | +0 · +3 |

The full allow-list catches 5 more of the 30 premature stops but adds 760 blocks on accepted stops, mostly unlabelled informational answers, and rewrites about 60 of 106 existing tests. This plan keeps today's catch, adds one Codex catch, and blocks fewer accepted stops. Further:

- Decision-waiting Q&A: in the old hook, consecutive rechecks across waiting turns numbered 25 on Claude (longest streak 7 turns) and 2 on Codex. Correctly labelled reserved waits and option questions get none under the new rules (tests on both hosts). Historical finals written as free-form `blocked:` lines keep their recheck until agents adopt the quote form, which the always-on text, both reminders and the one-sentence correction teach.
- `blocked:` stops by proof: Claude 131 (reserved merge 80, refusal 34, neither 17); Codex 47 (neither 38, reserved merge 8, refusal 1). The "neither" stops include the recorded authorization loop.
- Finals naming a runnable step with no tool use in the turn, which today's hook lets through: these are the new blocks (Codex 3 accepted, 1 premature).
- The `wait` form needs adoption before it reduces blocks: 545 Claude declared actions wait on CI (326) or another session (219) and get the continuation reminder today.

## Changes

- `hooks/host-input.py`: `names_step` (prose and `done`/`none` label text) drives the decision recheck without work evidence; `reserved_wait` lets a quoted reserved wait or an option-question status answer end the turn and returns the one-sentence correction for a quote not found; `NOT_BLOCKERS` states the proof forms in both reminders; `STATUS_ONLY` carries the `done` definition. `hooks/host_input_prose.py`: `done` is a status label; unpushed and no-MR/PR open-step forms. `hooks/AGENTS.md` records the rules.
- `agent-context/session-start.md`: the `blocked:` proof forms and the `done` definition at the same byte count (7,788). `agent-context/session-policy.md` and `pre-final-continuation-gate.md`: the forms, the reserved and option-question passes, and the `done` definition. Release notes for 0.19.0 (`release-notes-0.19.0.md`, published as the GitHub release with the tag) tell installs that removed the Stop hook how to restore it.
- `docs/npm-release.md`: a change that alters a shared gate's verdict for every host (Stop and continuation verdicts, the always-on session-start contract) takes the next minor version; patch stays the default otherwise. `packages/ccl-skills-npm` version 0.19.0.
- Tests: one case per rule row on Claude and Codex fixtures, RED on the base hook; existing tests change only where a proven line is now let through or a no-evidence named step is now blocked.

## Test layers

| Layer | Decision |
| --- | --- |
| unit | add: `hooks/test_proposed_next.py` per rule row, both hosts, run RED on base; mutation walk per guard |
| integration/contract | run: `hooks/test_host_input.py`, `make test`, heavy regressions; replay of the corpus on the candidate (private) |
| E2E/host smoke | not applicable: the Stop hook is exercised through recorded payloads; live-host behavior is the replay |
| manual | not applicable |

## Gates

Independent plan review (done on the first draft; rerun on this one), RED tests, review, challenge and delta passes, private R0, review-evidence and shared-surface gates, `feature-risk-router` shared-gate record, version 0.19.0 checked unpublished and untagged.
