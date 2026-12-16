# Let a complete hand-back stand after the decision recheck

## Problem

The `proposed-next` Stop hook's decision recheck fires once per user turn on a stop that hands a decision or wait back to the user. Its reason asks the agent to "put everything the user needs to decide in this one message". When the hand-back already had its default sections, agents answered by repeating the whole message, so the user read the same hand-back twice.

## Correction RCA

| Previous wrong behavior | Contributing causes | Missed gate | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- | --- |
| A hand-back with its 【A】/【D】 sections drew the decision recheck and the agent repeated it in full | Wording gap: the recheck had no outlet for a hand-back that stands as written. Structural gap: the default section check reads only the final message, and the recheck did not claim it when the sections were present, so a one-line reply would draw a second block for lacking sections; only a full repeat passed | None: both checks behaved as written | When the recheck is this hook's whole block on an eligible hand-back, offer a short reply (what changed, then the `proposed-next:` line in a §Blockers proof form) and claim the turn's section check | `hooks/host-input.py` `CONFIRM_NOTE`, `confirmable_hand_back`, `proposed_next` | `hooks/test_proposed_next.py` `test_complete_hand_back_may_be_confirmed_instead_of_repeated` fails on base; mutation walk below |

## Scope

In scope: the offer's eligibility, its text and the section claim. Out of scope: which stops draw the recheck, the reserved-quote sources, the Codex re-stop check and `agent-context/stop-recheck.md`.

## Design

The offer depends on one condition: the format check finds no gap in the hand-back (`sections_note` is empty). It decides only how a standing hand-back is written; whether the hand-back stands is still decided by the rules the recheck names, and other reminders joined to the block keep their own demands. The stop that delivers the offer claims the turn's `handoff-sections` check inside the notice lock, beside the existing section-note claim; a lost claim costs at most the format block the base also gave.

Earlier candidates gated the offer on more detectors (one `blocked:` wait, no runnable step, no later-message note, an in-lock later-message read). Four review rounds kept finding races and edge cases in those detectors, while a full repeat, the behavior they protected, offers the same room to ignore a reminder. They were removed (see `evidence/validation.md`).

Known limit: on Codex the independent `Re-stop check:` still applies to the short reply, as it does to a rewrite.
