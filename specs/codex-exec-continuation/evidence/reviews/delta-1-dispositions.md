# Delta 1 dispositions

- Pass: `extraction_review_gate.sh --mode review --base 8f93eb4` over the challenge fixes; reviewer Codex (OpenAI family). This is the last external pass; later findings are settled with tests or source evidence.
- Reviewed commit: `36bd454`. Result: `findings`, 5 P2. Record as issued: `delta-1.json`.

| # | Sev | Finding | Disposition |
| --- | --- | --- | --- |
| 0 | P2 | A literal NUL in a `file://` query or fragment passes the directory check | Fixed: a raw NUL anywhere in the record makes the directory unusable; case `read-nul-query` is RED on `36bd454` (`red-delta-fixes.txt`) and mutation M20 fails it |
| 1 | P2 | Policy says reviews "run" while the recheck says "pass" | Fixed: session-policy requires conclusive required reviews; the pin fails on `36bd454` |
| 2 | P2 | Known limits omit the keep-local reading and overstate the worker `cwd` shape | Fixed in the plan: keep-local disposition recorded; worker `cwd` stated as this delivery's assumption |
| 3 | P2 | A register row was rewritten in place | Declined: the row was added in this round's own unpushed commit, so no landed ledger record is replaced; earlier rounds' rows are untouched |
| 4 | P2 | Current-candidate lane results missing | Recorded in `validation.md` |
