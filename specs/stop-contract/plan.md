# Default-continue stop contract

## Classification

`gate design` + `gate implementation` (shared-gate, `product-rd-workflow` §shared-gate artifact classification): the Stop hook in `hooks/host-input.py` emits a stop verdict (allow, or one block) on every turn end for Claude Code and Codex. The always-on layer (`agent-context/session-start.md`) and `skills/product-rd-workflow/references/pre-final-continuation-gate.md` state the contract agents write against. `feature-risk-router` shared-gate decision is recorded before push.

## Problem

Agents end turns with nothing blocking the next step, and the user has to push them on. Each recent round taught the Stop hook one more phrasing of a premature stop (authorization loop, scope fence, operations turns, dispatch, recommendations); the stops then reappeared in new phrasings. A deny-list of bad phrasings cannot be completed. An allow-list of legitimate stops, each with a proof the hook can check, can.

## Contract

A final message ends the turn only with one handoff line of these kinds. The hook checks the proof against the transcript; anything else gets one generic keep-going block.

| Kind | Line | Allowed when |
| --- | --- | --- |
| done | `proposed-next: done — <evidence>` | the final names no step the agent can still run (a recommendation, a step it says is not done yet, an announced next step). Nothing running is not the same as nothing to do. `done — answered` fits a purely informational answer. |
| refused | `proposed-next: blocked: refused — <command> → <refusal line>` | a tool call in this session failed and its output contains the quoted refusal line. |
| reserved | `proposed-next: blocked: reserved — 「<quote>」 (<source>)` | the quote appears verbatim in a user message of this session, or in the named contract file (`AGENTS.md`, `CLAUDE.md`, `CODEOWNERS`, or the user's global agent instructions). Merges reserved by the user's instructions use this kind. |
| scope | `proposed-next: scope: 「<user's words>」 — <next action>` | the quote appears verbatim in a user message of this session. |
| wait | `proposed-next: wait — <background task>` | (Claude Code) a background task started in this turn has not reported completion yet; the host wakes the agent when it does. |

Not a blocker under any kind: "might lack permission", "need to confirm authorization", "cannot verify you are authorized", "this should need approval", "risky", "outward-facing". The keep-going block says to try the action, or its safe dry run, and report what the tool returns.

## Decision table (verdict per input)

| Final's line | Proof in transcript | Final names a runnable step | Verdict |
| --- | --- | --- | --- |
| `done — …` | — | no | allow |
| `done — …` | — | yes | block: "nothing running is not nothing to do; finish what your answer named" |
| `blocked: refused — cmd → line` | failed call whose output contains `line` | — | allow |
| `blocked: refused — …` | none | — | block: "no tool call refused this; try it and report what it returns" |
| `blocked: reserved — 「q」 (src)` | `q` in a user message or in `src` | — | allow |
| `blocked: reserved — …` | quote not found | — | block: "the quote is not in your user's messages or that file" |
| `scope: 「q」 — action` | `q` in a user message | — | allow |
| `scope: …` | not found | — | block |
| `wait — …` | Claude background task still running | — | allow |
| `wait — …` | none running | — | block |
| old `none — status only` (migration, one release) | — | no | allow (as done) |
| old `blocked: <other>` (migration) | refusal or merge reserved by a user message or contract | — | allow |
| anything else (no line, an action line, old `blocked:` without proof) | — | — | block once |

Bounds: the host's `stop_hook_active` retry guard and the per-turn claim stay, so a stop chain gets at most one block, and the next stop is allowed whatever its line (the loop guard is N = 1 block per stop chain, which the current hook already enforces). The post-merge cleanup check, the document closeout note and the mid-task message note stay independent of the verdict.

## Premise check (offline replay, private transcripts, not committed)

Corpus: 4,722 recorded turn ends — Claude Code transcripts from the last 12 days (4,399) and the December Codex rollouts (323). Each stop is classified by its current final line, whether the final names a runnable step (the existing `announces_steps`/`hands_back` detectors), refusals in the turn's tool output, and the user's next message: a nudge ("continue", 「继续」, 「所以呢」, …) or a push ("那做", "我让你加") means the stop was premature; the session ending or an unrelated request means it was accepted. Host artifacts ("No response requested.", quota messages; 129 Claude) are excluded.

- Premature stops, excluding 「清理worktree」 (359 Claude and 23 Codex nudges, now handled by the merged post-merge cleanup check): Claude 11, Codex 19. The contract blocks 6 and 12, and lets through 5 and 7 (stops whose final claims completion without naming the remaining step, or "waiting" with no running task).
- Accepted stops, by the verdict a correctly labelled line would get: Claude 3,503 — done 1,872, reserved (merge) 378, refusal 33, wait 213, blocked 1,007; Codex 209 — done 143, reserved 9, wait 1, blocked 56.
  - The 1,007 Claude blocks are 920 declared next steps (326 waiting on CI, 219 on another session, 68 gated on the user's merge, 307 other), 70 finals that name a runnable step, 17 unproven `blocked:` lines. The current hook already blocks the 920 and the 17 once (continuation and decision rechecks). The new blocks are the other-session waits and the finals naming a runnable step.
- `status only`/unlabelled finals that name a runnable step (the corrected `done` rule's target): Claude 83, Codex 19, all blocked under the contract; the old wording passed them.
- `blocked:` stops by proof: Claude 131 — reserved (merge) 80, refusal 34, neither 17; Codex 47 — neither 38, reserved 8, refusal 1. Most Codex `blocked:` stops carry no checkable proof; they include the recorded authorization loop.
- Format adoption cost: 851 Claude and 179 Codex finals carry no handoff line today (mostly informational answers). Each gets one block until agents end them with `done — answered`.

## Changes

- `hooks/host-input.py`: a stop-contract verdict decides allow or block before the existing reminders; an allowed stop suppresses the delivery, decision and continuation reminders; a blocked one keeps their text when one applies, otherwise a generic keep-going text plus the missing proof. Transcript evidence: user messages and failed tool output in the last 1 MiB, Claude background tasks without a completion record.
- `agent-context/session-start.md`: the handoff line kinds, within the current byte count.
- `skills/product-rd-workflow/references/pre-final-continuation-gate.md` and `SKILL.md` continuation-proposal contract: the kinds, the `done` definition, the migration.
- Tests: new cases per decision-table row for both hosts; existing quiet-stop assertions on unlabelled finals change to the new verdict (about 60 of 106 tests reference a quiet result; each is reviewed, not bulk-edited).

## Validation

RED tests per row before the hook change; mutation walk per guard; replay of the corpus above on the candidate; `make test`, heavy regressions, private R0, review evidence and shared-surface gates; review, challenge and delta passes; `feature-risk-router` shared-gate record.
