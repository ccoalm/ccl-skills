# Slice 6 validation

Slice 6 of `../../plan.md`, planned in `../../slice-6.md`: one receipt writer
for both review runners, and Orca teardown inside the attempt deadline.

## Race probe

The race the plan recorded was probed on `b9cef9f8` before any code, with a
probe script (not committed): a packet writer (`record_local_review`) and a
diff-first writer (`lock_receipts` + `write_receipt`) in two processes, 300
runs each, on one git directory. With both taking the directory lock, the
final count was 300 in two runs; in the control leg, where the diff-first
writer skipped the lock, it was 125 and 170. The race is closed on `main`;
A1 keeps it closed.

## Plan review

`plan-review.json`: `review_diff.py --mode review` on
`519e95da` against `b9cef9f8`, Codex (`gpt-6.2-sol`), 17 findings. The
dispositions follow the plan's threat model (daily development on the
developer's own machine).

| # | Finding | Disposition |
| --- | --- | --- |
| 0 | a held lock keeps a stale pass after a concern stop | adopted: a receipt that is not a verdict and cannot take the lock removes a prior verdict (A4) |
| 1 | a pass decided before a concurrent concern stop on the same HEAD writes after it | recorded: two concurrent reviews of one HEAD with different outcomes; the later writer wins, as on `b9cef9f8`, and both result files and stdout keep the concern. Ordering by `recorded_at` would need one timestamp format across both runners, which changes the receipt |
| 2 | Orca teardown still overruns through the 1 s floor and pipe draining | adopted in part: no release after a cut stop (A9); the floor and the 5 s drain stay inside the documented 60 s host margin |
| 3 | a worker created after the working deadline is orphaned | adopted: the start runs until `end - reserve / 2`, and a dispatch id printed before a kill is used (A10); a start that printed nothing stays residual |
| 4 | an Orca pass counted as a run | adopted: informal receipts never stand for a run (A2) |
| 5 | the lock wait outlasts the packet gate's deadline | adopted: the wait is bounded by the gate's remaining time (A4) |
| 6 | the transient-keep test must keep the final status and the overall reason | adopted: `keep` is the whole condition on `b9cef9f8` |
| 7 | a kept verdict and a lock timeout both return `None` | adopted: `ReceiptLocked` |
| 8 | late findings at `gate_timeout` keep a stale pass | adopted: that branch records an inconclusive receipt (A3) |
| 9 | `--mode complete` can record a pass after a newer concern stop | recorded: a gap in what completion checks, which the plan puts out of scope (staged-chain semantics); on `b9cef9f8` the stale pass was never replaced at all |
| 10 | `--out` naming the receipt file writes outside the lock | recorded: the developer's own flag pointed at the runner's own file; not a guard this threat model needs |
| 11 | the Orca attempt timer starts from a rounded-up budget | recorded: at most 1 s of rounding, inside the 60 s host margin that slice 4 documented |
| 12 | A3 must cover both concern-stop returns | adopted (A3, plus the deadline branch) |
| 13 | existing count fixtures seed receipts with no status | adopted: a legacy receipt without a status keeps its one run (A7) |
| 14 | check that an Orca run writes an informal receipt | adopted (A11) |
| 15 | the missing-module case must not reuse the missing-identity fixture | adopted (A8) |
| 16 | a 64 KiB limit drops receipts the runner reads today | adopted: `LIMIT` is 1 MiB |

