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

The offer needs a stop that hands back to the user (`hands_back_to_user`), names no step (`names_step`) and has no format gap (`sections_note` is empty), on a host that is not headless. These are the detectors that already decide the recheck and the format check; no new detector is added. The offer decides only how a standing hand-back is written; whether it stands is still decided by the rules the recheck names, and other reminders joined to the block keep their own demands. The stop that delivers the offer claims the turn's `handoff-sections` check inside the notice lock, beside the existing section-note claim, tracked by an internal flag; a lost claim costs at most the format block the base also gave.

Earlier candidates gated the offer on new detectors (a single `blocked:` wait, a per-sentence step scan, an in-lock later-message read). Review rounds kept finding races and edge cases in them, while a full repeat, the behavior they protected, gives the same room to ignore a reminder. They were removed (see `evidence/validation.md`).

Withheld when an outstanding-test or unproven-access note joins the recheck: that hand-back may not stand as it is, and the joined text then stays within the 700-character display budget for the access note (the test-note join is the base text, unchanged).

On Codex the `Re-stop check:` reads the short reply like a rewrite: a proven reserved wait ends the turn, while a refused or free-form `blocked:` line is asked once more, since the re-stop check exempts only reserved waits (tested in the same user turn with a transcript that records the delivered recheck).

Known limit: the claim spends the turn's one format check, as the section note already does.
