# Progress titles that say the purpose, and a switch for automatic continuation

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | A user reading only the progress section of a hand-back must learn what the task is and why it is done. A user who wants to decide each next step must be able to turn automatic continuation off. |
| Scope | In: the default handoff style in `agent-context/session-policy.md`, the section template and Stop flow in `hooks/host-input.py`, `hooks/task-entry.sh`, their tests, `hooks/AGENTS.md`, `README.md`. Out: a user's own style text, the other Stop checks, skill bodies. No covered-through watermark applies. |
| Depth | Targeted check plus tooling change. |
| Result classification | Failure/correction: two real hand-backs were unreadable to their user. One title only counted the changes; the other listed facets of one task (credentials, balance, records) with no title for the task. The switch is a direct user request. |
| Matching analysis | The style said "one task per item" but never asked for the purpose, and told every section to keep its numbered line to a short title, so a count and a status satisfied it. The Stop template showed the bare section name. For the switch: the push comes from two places, the Stop reminders and the standing rules, so turning off only the reminders would leave the agent continuing. |
| Failure mode or success boundary | Weak version: a longer title rule that the "short title" sentence still contradicts. Over-reach: a hook that judges whether a title is clear; or a switch that also excuses unfinished requested work or silences the format and session-close checks. |
| Lifecycle impact | Iteration feedback and team onboarding. Other stages: not-applicable. |
| Evidence plan | Produced artifacts: the two reported hand-backs (screenshots, not committed). Then the style text, the hook source and its tests. |
| Completion standard | Red-then-green tests, a before/after model replay on synthetic work notes, the affected checks, one review and one challenge. |

## Design

- Title rule in the style text, with one bad and one good example; the "short title" sentence now excludes the progress section. The Stop template names it in a few characters because the reminder has a 700-character budget. No title check in the hook: whether a title explains its purpose is a reading judgment.
- The switch is `auto_continue: off` in the frontmatter of the existing `handoff-style.md`, beside `proposed_next_alias`. A second config file or an environment variable would need its own reader and would not reach desktop hosts reliably. Default on; anything other than `off`, `false` or `no` keeps it on.
- Off skips the four reminders that push work on: continuation, decision recheck, missing handoff line, open repair. The format, session-close, cleanup and later-message checks stay.
- `hooks/task-entry.sh` states the opt-out after the entry text on every prompt, so a change applies from the next message. `hooks/session-start.sh` repeats it, because a compaction reinjects the standing rules without a new prompt.

## Target-output map

| Owner | Status |
| --- | --- |
| `agent-context/session-policy.md`, `hooks/host-input.py`, `hooks/task-entry.sh`, `hooks/AGENTS.md`, `README.md` | updated |
| `agent-context/session-start.md`, `agent-context/stop-recheck.md` | unchanged (default behavior; the opt-out notice overrides them) |
| `skills/product-rd-workflow` | unchanged (its continuation gate is the default the opt-out overrides) |
| OpenCode plugin, Antigravity bridge | unchanged (both run the same two scripts) |

## Safety

The setting is read only from the user's own config directory, never from a repository. Forging it can only make an agent stop earlier; it grants no permission. Its text never enters a message.
