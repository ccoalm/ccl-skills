# Keep the short confirmation when a Claude Code session holds a large record

Artifact classification: gate implementation (`hooks/host-input.py`, Stop hook `proposed-next`).

## Extraction charter

| Field | Answer |
| --- | --- |
| Purpose | Stop agents from repeating a complete hand-back after the decision recheck in Claude Code sessions with a large record |
| Scope | The offer's summary condition in `proposed_next`, its tests and `hooks/AGENTS.md`. Out of scope: which stops draw the recheck, the reading limits, other users of `context_complete`, the offer's text |
| Depth | Targeted check: one hook condition |
| Result classification | Failure: a delivered recheck in a Claude Code session lacked the offer although its final met every text condition; replaying that session gave `context_complete: False` |
| Matching analysis | See Cause |
| Failure mode | Dropping the condition for every host would offer the short reply while a Codex rollout may hide an open repair |
| Lifecycle impact | Daily use of the Stop hook only |
| Evidence plan | Produced artifacts: the delivered reminder and its transcript, then `hooks/host-input.py`, its tests and contract |
| Completion standard | The new test fails on the base and passes after the fix; full local lane; one review, one challenge, a delta pass for later changes |

## Problem

After the decision recheck, a complete hand-back may be confirmed in one line instead of repeated. In a Claude Code session whose current context holds one record over 1 MiB, such as a tool result with an image, the offer was withdrawn and the agent repeated the whole message. The same happens when the current context exceeds the 16 MiB or 20,000-record window.

## Cause

`context_transcript` reports `context_complete: False` for such a session, and `proposed_next` withdraws the offer on any incomplete summary. The summary is consulted there only for a requested repair that is still open (`remedy_due`, `checked_repair`). `summarize` derives both from Codex `event_msg` records alone, so an incomplete Claude Code summary hides no open repair. The earlier tests patched the summary to incomplete without tying it to a host, so they fixed the over-broad withdrawal in place.

## Acceptance

| Transcript | Summary | Offer |
| --- | --- | --- |
| Claude Code | complete | yes (unchanged) |
| Claude Code | incomplete: a record over 1 MiB, the 16 MiB or 20,000-record window, or a failed fallback read | yes (was no) |
| Codex rollout, interactive | incomplete | no (unchanged) |
| host without `CLAUDE_CODE_ENTRYPOINT` (Antigravity bridge) | incomplete | no (unchanged) |
| any | missing (`None`) | no (unchanged) |
| any | open repair | no (unchanged) |
| first line missing, blank or unreadable | any | no (unchanged) |

## Tests and gates

- Unit: add to `hooks/test_proposed_next.py`, run it red then green. Integration: replay a real transcript through the hook. E2E and manual: not applicable, no rendered surface changes.
- Contract sync: `hooks/AGENTS.md`. Risk tag: shared gate; one independent review, then a challenge on the fixed candidate, recorded in `evidence/`.
- Residual risk: a wrong offer costs one short reply below a complete hand-back that stays visible above it; it grants no authority. Rollback: revert the commit.
