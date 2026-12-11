# One more reminder for a stop that ignores the first

## Classification

`gate design` + `gate implementation` (shared gate, per `product-rd-workflow` §shared-gate artifact classification): the Stop hook in `hooks/host-input.py` decides at every turn end on Claude Code and Codex whether to let the stop through. This round changes when a second Codex stop in the same user turn may end it. `feature-risk-router` route: `shared-gate` (recorded in `evidence/validation.md` before push). It changes a shared Stop verdict, so a release carrying it takes the next minor version (`docs/npm-release.md`); nothing is published in this round.

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Prevent a turn from ending when the agent answers a continuation or decision reminder by rewording its stop with no tool call; the user then has to push again. |
| Scope | `hooks/host-input.py` Stop recheck (`proposed_next`), its tests, `hooks/AGENTS.md`. Out of scope: prose detectors (`host_input_prose.py`), the first reminders' text and triggers, Antigravity's bridge loop guard, the always-on contract. |
| Depth | Generator/tooling change: a deterministic hook branch keyed on transcript structure. |
| Result classification | Failure/correction: two observed re-stops in one Codex session (2026-12-10), each ending the turn after the hook's reminder with zero tool calls; the user had to push twice. |
| Matching analysis | RCA below. |
| Failure mode | A weak fix would widen prose detectors (stepped back from in the handoff-style round), loop the agent, block legitimate waits (background work, merge decisions), or leave an escape that the evasion itself uses. |
| Lifecycle impact | Implementation and delivery closeout on Codex; Claude Code and Antigravity unchanged (premise check below; Antigravity's bridge never reports a retry). |
| Evidence plan | Produced artifacts first: the Codex rollout of the observed session (private, read locally, not copied) and the current hook code on `origin/main`. Then the private transcript corpus for the premise replay. |
| Completion standard | RED-then-green unit cases for both observed turns on both host shapes, the hooks suites green, a live Codex and Claude Code check in a scratch repository, dual-track review, the repository-gates run steps and the private R0 audit. |

## Problem and cause

Observed (synthetic restatement): turn 1 ends on `proposed-next: <merge the target branch into the feature branch and resolve conflicts>`; the continuation reminder fires; the agent's next message makes no tool call, repeats the same `proposed-next:` and adds "the request did not ask for conflicts to be resolved", a reason the reminder lists as invalid; the turn ends. Turn 2 (user: "so ?") ends on "should I resolve them now?"; the decision recheck fires; the next message makes no tool call, drops the question and the label and ends on a status line; the turn ends.

Cause (verified by the RED cases on `origin/main`): `proposed_next` returns at once when the host reports `stop_hook_active: true`, and when a host reports `false` the per-turn `delivery-recheck` claim suppresses any second block. Either path lets the first stop after a reminder end the turn whatever it says. The first reminder worked as designed; there was no second check.

## Premise check (offline replay over private transcripts, not committed)

Corpus: local Claude Code transcripts modified since 2026-11-25 that contain one of this hook's two reminder headers (816 files) and the November–December Codex rollouts that do (42 files). For each continuation reminder or decision recheck, the replay finds the next stop, counts tool records between them, and labels the user's next message. Distinct zero-tool re-stops (deduplicated by final text):

| Host | Zero-tool re-stops | Next message pushes the agent to act (「做啊」, "so", 「继续」, 「你直接查啊」…) | Background-task or orchestration wake-up | Merge, cleanup or deploy decision | Other or session end |
| --- | --- | --- | --- | --- | --- |
| Codex | 62 | 29 | 3 | 13 | 17 |
| Claude Code | 1,638 | 14 | 985 | 343 | 296 |

Labels are proxies (a keyword list over the next message). The rule as first specified, applied to both hosts, would add about 1,700 blocks to catch about 43 premature stops; on Claude Code almost all re-stops wait on background work, an orchestration worker or the user's merge decision, and a second reminder there has nothing to run. On Codex about half are followed by the user pushing the agent to act. Codex is underrepresented in the corpus, so its rate, not its count, is the signal.

Decision: the re-stop check reads only Codex rollout records; Claude Code and Antigravity stay unchanged.

## Rule

| Stop | Verdict |
| --- | --- |
| first stop of a user turn | unchanged |
| a Claude Code or Antigravity stop | unchanged |
| a later Codex stop in the same user turn whose most recent hook prompt is this hook's continuation reminder or decision recheck, with no tool record after it, and whose final is not a quiet ending below | one block: the re-stop check, naming the evasion and saying it is the last reminder |
| the same, and the final quotes the user's words (even the request itself, as the observed turn-1 re-stop did) without the reserved form | one block, like any other re-stop |
| the same, and the final is a proven reserved wait or an option-question status answer (the existing `reserved_wait` pass) with no declared action beside it | quiet |
| the same, and the final relabels to `done —` or `none —`, or is machine-shaped output | one block |
| a tool record (started or completed) after that prompt, no such prompt at the previous stop of this user turn, or the prompt is another hook's (its Stop run id, XML-decoded, names another `hooks.json`, or its text does not start with this hook's reason heads; each prompt of a message is judged alone), or the handoff-format, cleanup-only or reserved-quote correction | quiet |
| any stop after the re-stop check in that user turn | quiet (hard cap: two reminders per user turn) |
| turn identity or claim state unavailable | quiet |

Structural signals only: the hook matches its own fixed reminder headers in Codex `<hook_prompt …>` user messages, Codex tool records (response items other than messages and reasoning, `item_completed` items other than reasoning, agent messages and hook prompts) and user prompts, task starts and compaction as the turn boundary. A Claude Code record ends the scan. A transcript tail without `<hook_prompt` is not parsed. No new prose classifier; the reserved pass reuses `reserved_wait`.

Rejected: the rule on both hosts (replay above); letting a quote of the user's words end the turn (the first draft did; replaying the real turn-1 rollout through it, the re-stop quoted the user's request back and passed); blocking every Codex re-stop (contradicts the continuation reminder's own scope-limit answer); exempting `blocked:` re-stops (on Codex they carried most of the pushes, including a recorded authorization loop); a counter in hook state instead of the transcript (cannot tell whether tool calls happened since the reminder).

Residuals: a Codex re-stop restating a real tool refusal, a reserved merge not written in the reserved form, a genuine scope limit, or work delivered in the reply itself gets one extra reminder before the turn ends (no `done —` exemption: a `done` label can sit beside an announced or declared step, and telling those apart needs the prose detectors this round does not widen); a transcript tail over 1 MiB without the hook prompt stays quiet; Claude Code keeps today's one reminder per turn.

## Implementation boundary

- Baseline: this plan, first on branch `ccoalm/restop-after-reminder` from `origin/main` `f2bb4d2b`, then rebased onto `ccoalm/handoff-style` (`6a7a2452`), the branch that lands it: that branch edits the same hook and tests, and its `decision_recheck` and close check stay as they are. `product-rd-workflow/references/pre-final-continuation-gate.md` states the rule beside the other Stop rechecks, and the source register carries the round's row.
- Implementation owner: `python-service-dev` (loaded); shared-gate process owners `product-rd-workflow`, `skill-extraction-workflow`, `feature-risk-router`, `testing-strategy`, `defect-diagnosis` (loaded).
- Delegation: `local` — one file and its tests; nothing independent to split.
- Visible UI: no (hook text only).
- Risk: `shared-gate`.
- Test-case-first: RED cases in `hooks/test_proposed_next.py` before the hook edit.

## Test layers

| Layer | Decision |
| --- | --- |
| unit | add: `hooks/test_proposed_next.py` — both observed turns in the Codex shape (retry flag reported either way), Claude Code shape unchanged, quiet cases (work after the reminder, quoted user limit, reserved wait, another hook's or format feedback, earlier turn), the cap, missing turn or state; RED on `origin/main` |
| integration/contract | run: full hooks suites (`hooks/test_*.py`, `bash hooks/test_*.sh`), `make test`, heavy regressions |
| E2E/host smoke | run: `codex exec` and `claude -p` in a scratch repository with only the candidate plugin; recorded in `evidence/validation.md` |
| manual | not applicable |

## Gates

RED tests, review and challenge via `scripts/extraction_review_gate.sh`, delta pass on later changes, private R0, review-evidence and shared-surface gates, `feature-risk-router` record, the repository-gates run steps, no version bump or publish.
