# Challenge 1 dispositions

- Pass: adversarial challenge, `extraction_review_gate.sh --mode challenge --base origin/main --stage build --risk-tag shared-gate` with a focus on false denials, missed first writes and regressions of the shared lane; reviewer Codex (implementer Claude). Result as issued: `challenge-1.json`.
- Challenged candidate: commit `0c33845` (`packet_sha256` `de0f2925…ccffc9`).
- Result: 6 findings, all P2; no P0/P1.

Recurring class: bound-name resolution edge forms came back in the plan review (#0), review 1 (#0, #1) and this challenge (#0, #1). Decision `narrow`: the capability stays, because it is the observed miss (the first write of all three no-load runs uses it), but a name now resolves only in straight-line code. When any binding of the name sits deeper than the call, the name is unknown, whatever order or scope the bindings have. A strict "bound exactly once" variant was measured first and rejected: it moved one no-load run's denial past its first write (replay), while the straight-line rule keeps all three at the first write.

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | A rebinding inside `if True:` is dropped and the earlier project literal wins | Fixed by the `narrow` decision above. Case `p = 'src/x.tsx'` / `if True:` rebinding to scratch / call: empty. The review-1 function-body case is now empty too |
| 1 | `print(Path(p).write_text)` reads as a write | Fixed: the `Path(...)` write methods must be called, for literal and bound arguments alike |
| 2 | `D=src` in a pipeline member leaks into the parent shell | Fixed: pipeline members and `( ... )` groups get a copy of the variables, restored when the group closes. Cases for both |
| 3 | `cd -P .` drops the shared-surface target | Fixed: `-L`, `-P`, `-e`, `-@` options are skipped before the directory. Shared-surface case `cd -P . && touch hooks/gate.py` added |
| 4 | Replay validates denials with the parser that made them | Fixed: `replay.md` records hand labels for the three denied runs from reading their saved calls (calls 0 and 1 read only, call 2 the first source write), and the base-hooks control shows the decision replay can return zero |
| 5 | Smoke verifier counts any Skill request and any later write | Fixed: `event_order.py` counts a Skill call only when it names a ccl-skills skill and its result is not an error, and a retry only when its result is not an error. Smoke readout unchanged under the stricter count; the graded worlds also show the retried change applied (`labels_added` passes in every candidate run) |
