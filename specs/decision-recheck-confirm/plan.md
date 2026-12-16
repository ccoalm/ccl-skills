# Let a complete hand-back stand after the decision recheck

## Problem

The `proposed-next` Stop hook's decision recheck fires once per user turn on a stop that hands a decision or wait back to the user. Its reason asks the agent to "put everything the user needs to decide in this one message". When the hand-back already had its default sections, agents answered by repeating the whole message, so the user read the same hand-back twice.

## Correction RCA

| Previous wrong behavior | Contributing causes | Missed gate | Corrective rule | Target | Verification |
| --- | --- | --- | --- | --- | --- |
| A hand-back with its 【A】/【D】 sections drew the decision recheck and the agent repeated it in full | Wording gap: the recheck had no outlet for a hand-back that stands as written. Structural gap: the default section check reads only the final message, and the recheck did not claim it when the sections were present, so a one-line reply would draw a second block for lacking sections; only a full repeat passed | None: both checks behaved as written | When the recheck is this hook's whole block on an eligible hand-back, offer a short reply (what changed, then the `proposed-next:` line in a §Blockers proof form) and claim the turn's section check | `hooks/host-input.py` `CONFIRM_NOTE`, `confirmable_hand_back`, `proposed_next` | `hooks/test_proposed_next.py` `test_complete_hand_back_may_be_confirmed_instead_of_repeated` fails on base; mutation walk below |

## Scope

In scope: the offer's eligibility, its text and the section claim. Out of scope: which stops draw the recheck, the reserved-quote sources, the Codex re-stop check and `agent-context/stop-recheck.md`.

## Eligibility

The offer is added last, only when all hold:

- the delivered reason is exactly what `decision_recheck` wrote (no document, cleanup, outstanding-check, close-conflict or later-message note joined);
- default handoff style (no personal style file), sections present, no table or bold heading;
- exactly one `proposed-next: blocked:` wait and no runnable step in any sentence (advice beside a choice the user is asked to make excluded);
- the later-message check, run inside the notice lock right after the delivery claim, is empty;
- this stop wins the turn's `handoff-sections` claim (a lost or failed claim withdraws the offer).

Known limits: blocks from other hooks that the host joins are outside this check, so the offer text is conditional on no other reminder asking for more; on Codex the independent `Re-stop check:` still applies to the short reply, as it does to a rewrite.
