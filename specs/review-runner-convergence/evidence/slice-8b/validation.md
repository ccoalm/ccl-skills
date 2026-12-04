# Slice 8b validation

Slice 8b of `../../plan.md`, planned in `../../slice-8b.md`: OpenCode packet
input through its adapter, and the OpenCode packet wrapper deleted.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on `ccd60cb0` against
`5d1b2703`, Codex, 18 findings (3 P1, 12 P2, 3 P3), 357 s. Each was checked
against the wrapper, `parse_opencode_review.py` and the adapter on
`5d1b2703`, and finding 3 against the installed OpenCode 2.4.4 binary, whose
`run --format json` emitter writes `retry` and `background_wait` events
besides the ones the probe saw. All 18 hold. The adopted changes are listed
in `slice-8b.md` (Changes from the plan review).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a resolved `allow` after the deny-all would cascade to Kimi | adopted: `tool_boundary_violation`, not cascade (A3) |
| 1 | the export was not bound to the streamed session | adopted: `info.id` must equal the stream's id (A7) |
| 2 | prose findings that `concern_excerpt` cannot see could be retried or cascade | adopted: only a clean no-findings assertion may retry or fall back (A8) |
| 3 | OpenCode's `retry` event would read as an unknown event | adopted: `retry` benign, `background_wait` a violation (A5) |
| 4 | a `stop` followed by a hang at shutdown lost a complete verdict | adopted: exported and credited with `transport_tail_timeout` (A10) |
| 5 | a typed 401 with no finish matched both the incomplete and the auth rule | adopted: a typed error decides before completion (A10) |
| 6 | raw streams kept on ordinary runs | adopted: nothing of a failed run is kept (A10) |
| 7 | an export's tool name copied unbounded into `attempted_tool` | adopted: bounded name (A4) |
| 8 | version probe and `git init` not charged to the deadline | adopted (A13) |
| 9 | an interrupted setup probe would cascade | adopted: `operator_interrupt` (A14) |
| 10 | nested export shapes and replacement-decoded bytes | adopted: strict bytes and shapes (A7) |
| 11 | a `#variant` naming another family reclassified the model | adopted: the reported model has no variant (A11) |
| 12 | a malformed `$OPENCODE_CONFIG` kept the earlier file's model | adopted: a present unreadable config refuses (A11) |
| 13 | `scripts/test_lane_isolation.py` names the deleted suites | adopted (A15) |
| 14 | the concurrency promise had no test | adopted (A14) |
| 15 | "no process" assertions contradict the planned order | adopted: assert no `run` and no prompt |
| 16 | the profile itself names owners | adopted: assert no added loading instruction (A12) |
| 17 | the earlier-finding case did not exercise an eligible fallback | adopted: quota after a finding, paired run without it (A8) |
