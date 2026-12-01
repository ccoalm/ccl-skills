# Review 1 dispositions

- Pass: `extraction_review_gate.sh --mode review --base origin/main`, reviewer Codex (OpenAI family; implementer Claude).
- Reviewed commit: `ff6c237`. Result: `findings`, 1 P1 and 10 P2. Record as issued: `review-1.json`.
- A first attempt stopped before any reviewer ran (`self_review repeats a concern for the same skill`) and is not counted.

| # | Sev | Finding | Disposition |
| --- | --- | --- | --- |
| 0 | P1 | A bare "don't push yet" could override a condition the user named, such as reviewing the diff first | Fixed: session-policy and the recheck text say a named condition (their review, a time) still binds |
| 1 | P2 | Shell writes in code mode are not edit paths | Scope narrowed in the plan: edit paths come only from applied patches on every Codex path, as before |
| 2 | P2 | The edit-only permission recheck counts edits outside `cwd` | Declined: existing rule for all hosts; agents often edit a worktree outside the session `cwd`, and the recheck grants nothing |
| 3 | P2 | A finished repair keeps later stops eligible | Declined: eligibility is session-wide like a `product-rd-workflow` load or an earlier handoff line; the reminder fires once per turn |
| 4 | P2 | A malformed `file://` directory can raise; a non-local one falls back to `cwd` | Fixed: parse errors and non-local directories are unusable and leave the read unverifiable |
| 5 | P2 | Exit 0 with truncated output is not reported | Fixed: missing or truncated output marks a named skill read unverifiable |
| 6 | P2 | The Chinese pattern matches finished-push status questions | Fixed: only prospective push or MR questions match; negative test added |
| 7 | P2 | A binary `push_scope` cannot express intermediate scope | Fixed: free-form field with examples (push + MR/PR, push only, no push); the field stays per the requester's direction |
| 8 | P2 | Replay pairs the candidate hook with older skill bodies | Kept as a recorded gap in `replay.md`: host events for the new bytes cannot be produced without inventing them |
| 9 | P2 | RED-baseline labels overstate evidence for text rows | Fixed: source-contract pins that fail on base for every changed text, and each row states which evidence it has |
| 10 | P2 | Full lane, heavy regression and challenge not recorded | Recorded in `validation.md` |
