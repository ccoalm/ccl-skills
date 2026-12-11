# Validation — handoff-sections

## Review rounds

| Round | Reviewer | Candidate | Result | Disposition |
| --- | --- | --- | --- | --- |
| 1 review | Grok (Orca worker) | `32cd2b47` | 1 P1, 2 P2 | All fixed in `19f3daea`: the re-stop check carries the section note and claims the format allowance; a colon no longer ends a sentence; PR/MR mentions are read from the raw text. |
| 2 challenge | Grok (Orca worker) | `19f3daea` | 3 P2 | All fixed in `40d380b0`: sections count only as heading lines; code spans are single-line; a popup ask needs a state sentence ended by `。！；;，` or an English period before it. |
| 3 delta review | Codex (`review_diff.py --host local`, `round3-delta-review.json`) | `40d380b0` | 8 P2, 7 P3 | See below. |

Orca worker results are not repository evidence (`check_review_evidence_present.py` ignores `host: orca`); their reports stay outside the repository.

## Design bound

Every detector in this round is a heuristic over free text. The checks are built so a heuristic error has a bounded cost: a miss leaves the stop as it was before this change, and a false block costs at most one extra block per user turn (the `handoff-sections` claim, shared with the decision recheck and the re-stop check). Round 3 findings were triaged against that bound: findings that broke it, or showed a clear correctness gap, were fixed; findings that only move a heuristic boundary were recorded as residual, because rounds 1 to 3 kept finding new boundary cases of the same class.

## Round 3 dispositions

Fixed in `f8a01ba1`, each with a test that fails on `40d380b0`:

- A proven reserved wait now owes the sections too (`test_a_proven_reserved_wait_owes_its_sections_once`).
- The section check uses one hand-back predicate for first stops and retries, including an unlabelled choice (`hands_back_to_user`).
- A stop that only announces its own next step gets no section note and spends no allowance (`test_announced_work_spends_no_section_note`).
- The transcript-overflow fallback returns the re-stop check with the section note.
- Fenced blocks are removed before heading detection, and a bare `[A]`/`[B]` option label is not a section.
- The popup denial names the question by number instead of quoting it.
- The OpenCode runtime test sets its own `XDG_CONFIG_HOME`, so a runner's handoff style does not change the result.

Residual, not fixed:

- OpenCode Stop: the plugin passes `last_assistant_message: null` on `session.idle`, so no Stop hand-back check fires there. This predates the change and applies to every Stop reminder.
- PR/MR mentions without a number or link (`PR 已开`) do not require the MR/PR section.
- Popup sentence boundaries: a comma clause before the ask counts as state (`要现在合并，还是等明天？` passes), a four-character state sentence does not (`构建通过。是否合并？` is denied), and a question mark inside a quoted label ends the context.
- After a re-stop check and a later tool call, a hand-back without sections can draw one format block if the re-stop did not already carry the note.
- The format allowance after a decision recheck is claimed by finding the note's phrase in the reason text.
- A `handoff-style.md` with frontmatter only counts as the default style, as the existing style reader already treats it.
- Antigravity runs the same Stop hook, so its hand-backs get the section note; only the popup check is unsupported there.

## Local checks

- `python3 -m pytest hooks/test_proposed_next.py hooks/test_host_input.py hooks/test_agy_bridge.py` on `f8a01ba1`: 273 passed.

## Real-host runs

See `live-hosts.md`.
