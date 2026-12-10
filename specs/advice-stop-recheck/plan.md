# Recheck stops that end on a recommendation or a status question

## Problem

The user reported that Codex still ends turns mid-task with no blocker, and Claude does so occasionally. Recorded Codex sessions from the last week (code-mode transcripts, CLI 0.174) and one Claude session show the same shape: the user asks a short question about work in progress ("is acceptance needed?", "your suggestion?", "who does it?", "what is the progress?", or replies "ok"), the agent answers with a recommendation or a claim of the next step, and the turn ends. The user then has to ask why it stopped.

## Correction RCA

| Previous wrong behavior | Contributing causes | Missed gate | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- | --- |
| Codex ended on "I'll do it: I will resolve the conflicts on the feature branch…", "only a post-deploy smoke is recommended…", "if the shared environment already has the smoke record, we can close" and "only needed if you want to confirm in the test environment" | Validation gap: the Stop recheck for unlabelled hand-backs required file edits or a delivery-owner load, and merge, deploy, acceptance and takeover sessions have neither. Execution gap: the announced-step patterns missed "我来做" and had no recommendation or open-step forms. | `decision_due` returned False; replay of five user-corrected stops: 0/5 fired | Announced, recommended or open steps are rechecked after any tool call other than a skill load | `hooks/host_input_prose.py` `ANNOUNCED_STEP`, `hooks/host-input.py` `decision_due` | New unit tests fail on the old code; replay fires on 5/5 |
| Claude, in a new session opened with a progress question, got the continuation reminder on its declared next step and stopped again: "you only asked for progress, so I stop here" | Term undefined in the reminder: "respect status-only requests" never said what a status-only request is | The continuation reminder fired; the stop survived it on that term | Both reminders and the continuation gate define a status-only request as the user's own limiting words; a question about the work, or "ok", is answered and the in-scope steps continue | `hooks/host-input.py` `STATUS_ONLY`; `pre-final-continuation-gate.md` | Reminder-content test fails on the old code |

The session-policy text already said a mid-task follow-up question is not status-only; the stops happened anyway because the reminder text the agent sees at the stop did not carry it.

## Changes

- `hooks/host_input_prose.py`: `ANNOUNCED_STEP` also matches:
  - a claimed step: a clause opening "我来做/处理/…" or "I'll do it";
  - a recommendation: "我建议/只建议/建议先…", "I recommend", "… is recommended", "the next step is";
  - an open step: "还没做/还未验证", "才需要再跑", "如果…就可以收尾", "only needed if", "if …, we can close", "still needs to be run".

  Before matching, a line drops its list marker, inline code and quoted text (quotes are bounded to 400 characters). A clause that opens with "no" or "nothing" does not match.
- `hooks/host-input.py`: the transcript summary gains `ran_tools`: any tool call except the `Skill` tool and a Claude `Read` of a SKILL.md, counting code-mode scripts through their executed records and skipping sidechain calls. `decision_due` rechecks announced or recommended steps when `ran_tools` or the earlier work evidence holds. Permission questions keep the narrower evidence. A skill load alone still keeps "Next, I'll explain the error." quiet, as the existing test requires.
- `STATUS_ONLY` text joins the decision recheck and the continuation reminder. It also says a checked condition gates the step, and that a bare "ok" picks none of the alternatives that are still open.
- `pre-final-continuation-gate.md` carries the same definition and the new trigger. `session-start.md` is unchanged: it cannot grow, and the definition belongs at the firing point, the Stop reminder text.

## Measurement

Offline replay of every Codex stop in the December transcripts on this host (320 turn ends), old hook vs new, same inputs:

- Silent: 200 → 192. Decision recheck: 53 → 62. One turn moved from the handoff reminder to the decision recheck.
- The 8 new firings: 5 are the stops users corrected; 3 are recommendation endings whose next user message pushed the work forward. No new firing on a turn the user accepted as finished.
- The reminder is one bounded block per user turn and grants no authority, so a false positive costs one extra model pass.

Out of scope, recorded for a later round: after a merge, Codex repeatedly ends on "blocked: delete the local worktree — the current session still uses it", and the user has to ask for cleanup each time. That is a worktree-cleanup rule question (`worktree-isolation`), not this detection gap.

## Validation

See `evidence/validation.md`.
