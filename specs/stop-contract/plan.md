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
| `proposed-next: blocked: refused — <refusal excerpt>` | allowed when a tool call in this session failed and its output contains the excerpt, and no later call of the same command succeeded. The excerpt can be a short non-sensitive part of the refusal (`403 Forbidden`); the command need not be quoted. |
| `proposed-next: blocked: reserved — 「<quote>」 (<source>)` | allowed when the quote appears verbatim in a genuine user message of this session, or in the committed version of the governing contract named as source: the repository's root `AGENTS.md`, `CLAUDE.md` or `CODEOWNERS`, or the user's global instruction files. Tool output, pasted material and files edited in this session are not sources. A merge the user's instructions reserve uses this form. |
| `proposed-next: wait — <task>` | allowed when the line names live work the host can report: a Claude Code background task (its id) started in this session with no completion record, in an interactive session; an Orca handle or session id that appears in this session's tool output; or a CI run started or polled by a tool call in this turn. |
| any other `blocked:` line, or one of the above without its proof | one block: what proof is missing, and that a step within the request's authorization runs now (or its safe dry run), while an approval the request or a contract names stays a blocker and is quoted as `reserved`. |
| a final with no line, `done — …`, or `none — status only` that names a step the agent can still run | one block: nothing running is not the same as nothing to do; finish what the answer named. This no longer needs work evidence in the turn. |
| the same with no runnable step named | allowed, as today; informational answers and exact-output finals stay untouched |
| a declared action (`proposed-next: <action>`) | the existing continuation reminder, unchanged |

Any allowed line that also names runnable independent work is still blocked by the runnable-step rule. Bounds are unchanged: the host's `stop_hook_active` retry guard and the per-turn claim give a stop chain at most one block, and the stop after a block is let through whatever its line (an exit, not a validated handoff). The post-merge cleanup check, the document closeout note and the mid-task message note keep their own claims. When the turn cannot be bounded in the transcript window, a missing proof is treated as absent, so the stop gets the same one block it gets today.

Not a proof under any form: "might lack permission", "need to confirm authorization", "cannot verify you are authorized", "this should need approval", "risky", "outward-facing".

## Premise check (offline replay over private transcripts, not committed)

Corpus: 4,722 turn ends — Claude Code transcripts from the last 12 days (4,399) and the December Codex rollouts (323). For each stop the replay records its handoff line, whether the final names a runnable step (the `announces_steps`/`hands_back` detectors), tool refusals in the turn, tool use, and the user's next message. A nudge ("continue", 「继续」, 「所以呢」, …) or a push ("那做", "我让你加") marks the stop premature; the session ending or an unrelated request marks it accepted. Excluded: host artifacts (129 Claude: "No response requested.", quota messages), 「清理worktree」 nudges (359 Claude, 23 Codex; the post-merge cleanup check covers the merging turn, not all of them), and stops followed by a question (397 Claude, 72 Codex; neither label fits). "Today" approximates the current hook's first verdict: declared actions and `blocked:` lines blocked, named steps blocked only with tool use. Labels are proxies; a "continue" after a plan-only answer may authorize a new phase, and an abandoned session supplies no nudge.

| Variant | Premature stops caught (Claude / Codex) | Accepted stops blocked (Claude / Codex) | Blocks added vs today on accepted stops |
| --- | --- | --- | --- |
| today | 9/11 · 11/19 | 1,631/3,503 · 63/209 | — |
| full allow-list (every stop needs a typed line) | 8/11 · 18/19 | 1,210 · 162 | +648 · +112 |
| proof-checked lines (this plan) | 9/11 · 12/19 | 1,534 · 61 | +0 · +3 (and −97 · −5 proven `blocked:` lines let through) |

The full allow-list catches 5 more of the 30 premature stops but adds 760 blocks on accepted stops, mostly unlabelled informational answers, and rewrites about 60 of 106 existing tests. This plan keeps today's catch, adds one Codex catch, and blocks fewer accepted stops. Further:

- `blocked:` stops by proof: Claude 131 (reserved merge 80, refusal 34, neither 17); Codex 47 (neither 38, reserved merge 8, refusal 1). The "neither" stops include the recorded authorization loop.
- Finals naming a runnable step with no tool use in the turn, which today's hook lets through: these are the new blocks (Codex 3 accepted, 1 premature).
- The `wait` form needs adoption before it reduces blocks: 545 Claude declared actions wait on CI (326) or another session (219) and get the continuation reminder today.

## Changes

- `hooks/host-input.py`: proof checks for `blocked: refused`, `blocked: reserved` and `wait`; a proven line suppresses the decision and continuation rechecks; an unproven `blocked:` line keeps the decision recheck and adds the missing-proof sentence; the runnable-step recheck no longer requires work evidence for finals with no line, `done` or `status only`. Evidence: genuine user messages and failed tool output in the last 1 MiB, Claude background tasks without a completion record, Orca ids in tool output, CI commands in the turn, committed contract files via `git show HEAD:<file>` and the user's global instruction files.
- `agent-context/session-start.md`: the `blocked:` proof forms and the `done` definition, within the current byte count. `agent-context/session-policy.md` and `pre-final-continuation-gate.md`: the forms, the `wait` line, and the `done` definition.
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
