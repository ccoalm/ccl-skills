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
| 0 | a held lock keeps a stale pass after a concern stop | adopted at first (an unlocked removal of the prior verdict), then withdrawn after the code review (finding 1 below): see "Review" |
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


## RED on the baseline

The register's tests were added to `9700dea1` (code at `b9cef9f8`) and run
before any code change:

| Suite | Result on the baseline code |
| --- | --- |
| `test_review_receipt.py` | every case errors: `review_receipt.py` does not exist |
| `test_review_gate.sh` | 4 failures, all new: the missing-module case (A8), both concern stops and the late-findings case (A3); every other case passes |
| `test_review_diff.sh` | 2 failures, both new: `noreceipt-rc` (exit 0, expected 2) and `noreceipt-line` (A8) |
| `test_review_diff_acp.py` (the four new Orca cases) | 2 failures: the slow stop took 24.6 s against an 8 s bound (A9), and a killed start that printed its dispatch was never stopped (A10); the late start and the informal receipt pass, as the register expects |

## Fixes found while turning the register green

- The legacy rule "a receipt without a count proves one run" also counted
  diff-first receipts, which never count (C11); the concurrency case then
  ended at 301. The rule now applies only to packet receipts, which carry no
  `runner` field.
- The controller's counting fixture records a result with no status, which
  the receipt stores as `status: null`; a null status is now read as a legacy
  packet receipt, like a missing one (case added to `test_review_receipt.py`).
- The runner loaded the module through `exec_module`, which wrote bytecode
  next to the scripts; it now uses the clients' bytecode-free loader, as for
  `reviewer_identity.py`.

## Review

`review.json`: `review_diff.py --mode review` on `40fdee3a` against
`b9cef9f8`, Codex (`gpt-6.2-sol`), 13 findings. Each adopted row has a case
that fails on `40fdee3a` (run in a disposable worktree of that commit with
the new test files copied in) and passes on the fix.

Findings 0, 1, 8 and 9 are one class: what to do when the receipt lock is
held. The unlocked removal added for plan-review finding 0 created finding 1
(a race with the writer that holds the lock). The capability is removed
rather than patched again: nothing is written or removed without the lock.

| # | Finding | Disposition | Test that failed before the fix |
| --- | --- | --- | --- |
| 0 | a findings verdict that cannot take the lock leaves a stale pass | recorded: a lock held past the wait is a stuck process; the run's result and exit code carry the verdict, and the controller now prints that the receipt was not updated | `test_review_receipt.py` `test_a_held_lock_waits_no_longer_than_lock_wait_and_says_so` (stderr line) |
| 1 | the unlocked removal races the lock holder | adopted: removed; nothing changes without the lock | `test_nothing_changes_without_the_lock` (errors on `40fdee3a`: the receipt was deleted) |
| 2 | a worker created between the new start cutoff and the attempt end is lost | recorded: only at test-scale budgets; at the default 900 s the start runs until 10 s before the end, and a start that slow has no dispatch to stop in time either way | — |
| 3 | a helper holding the pipe loses the dispatch a killed start printed | adopted: the output the timeout carries is kept | `test_review_diff_acp.py` `test_killed_start_keeps_its_dispatch_when_a_helper_holds_the_pipe` |
| 4 | a poll can start at the working deadline and eat the reserve | adopted: no poll starts at or past it | source: the deadline check at the top of the poll loop in `review_diff_orca.py` |
| 5 | the 1 s floor and 5 s pipe drain overrun the attempt | recorded, as plan-review finding 2: inside the documented 60 s host margin | — |
| 6 | `--mode complete` restores a pass after a newer concern stop | recorded, as plan-review finding 9: staged-chain semantics, out of scope | — |
| 7 | a `--paths` review's concern stop leaves a whole-worktree pass | recorded: a scoped review records no receipt, verdict or not (`references/development-completion.md`); it does not review what the receipt covers | — |
| 8 | the lock wait turns a timely concern stop into `gate_timeout` | adopted: the wait is the shorter of `LOCK_WAIT` and the time left, and a concern stop reads the clock once before it writes | `test_a_held_lock_waits_no_longer_than_lock_wait_and_says_so` (hangs on `40fdee3a`: it waits the whole remaining deadline; stopped after 5 minutes) |
| 9 | an out-of-space write leaves a stale pass | recorded: an environment failure; the verdict is emitted either way | — |
| 10 | escaping can grow a receipt past `LIMIT` | recorded: needs a 400 KB timestamp field no writer produces | — |
| 11 | a `host: orca` receipt without `runner` stands for a run | adopted: a receipt with either field never does | `test_a_diff_first_receipt_without_a_count_is_not_a_run` |
| 12 | the missing-identity fixture also lacks the receipt module | adopted: the fixture has the receipt module and checks the identity load's own error | test strength only: identity loads first, so the case passed before and after |

## Challenge

`challenge.json`: `review_diff.py --mode challenge` on `f2dd35ac` against
`b9cef9f8`, Codex (`gpt-6.2-sol`), 11 findings. Each adopted row has a case
that fails on `f2dd35ac` (disposable worktree, new test files copied in)
and passes on the fix.

| # | Finding | Disposition | Test that failed before the fix |
| --- | --- | --- | --- |
| 0 | late findings get one lock try and lose to ordinary contention | adopted: a controller receipt write waits at least a 2 s grace, even past its deadline | `test_review_receipt.py` `test_a_late_write_gets_through_brief_contention` |
| 1 | draining a pipe a helper holds spends the teardown reserve | adopted: the drain after a kill is bounded by the call's deadline (at least 0.5 s) | `test_review_diff_acp.py` `test_killed_start_keeps_its_dispatch_when_a_helper_holds_the_pipe` (8.6 s against a 6.5 s bound) |
| 2 | a worker created between the start cutoff and the attempt end is lost | recorded, as review finding 2: the start gets until `end - reserve / 2` so the stop has time; giving the start the whole attempt returns the stop to an unbounded overrun | — |
| 3 | an interrupt after the start printed its dispatch leaves the worker | adopted: the interrupt carries what the start printed, and the worker is stopped before the run ends | source: `call()` sets `orca_payload` on the re-raised interrupt; `Worker.run` reads it before the `finally` that stops the worker |
| 4 | a cut multibyte character on stderr crashes cleanup | adopted: the CLI's output is decoded with `errors="replace"` | `test_killed_start_with_a_cut_character_on_stderr_stops_its_worker` (the runner crashed and wrote no result) |
| 5 | an older pass written after a newer concern receipt | recorded, as review finding 1: two concurrent reviews of one HEAD; the later writer wins, as on `b9cef9f8` |  — |
| 6 | a failed write leaves a stale pass silently | adopted: every failed controller receipt write prints one stderr line | `test_a_failed_write_says_so` |
| 7 | `--out` naming the receipt file | recorded, as plan-review finding 10 | — |
| 8 | the same result file named two ways keeps a pass | adopted: the receipt records the result path resolved | `test_review_diff.sh` `receiptkeep-same-out-relative` |
| 9 | with stderr closed the warning goes to stdout | adopted: the warning is dropped when stderr is `None` | `test_a_receipt_warning_never_reaches_stdout` |
| 10 | escaping grows a receipt past `LIMIT` | recorded, as review finding 10 | — |

Method checkpoint: the Orca teardown drew findings in the plan review, the
review and the challenge. Each round's findings were fixed, but they share a
root: Orca gives a caller no handle on a start it lost (no client-chosen
request id), so every bound trades a lost worker against a late stop. The
plan's residual (Orca-side expiry of an unacknowledged start) is that root;
no further local bound closes it.

## Delta, the last external pass

`delta.json`: `review_diff.py --mode review` on `84033b0a` against
`f2dd35ac` (the challenged commit), Codex (`gpt-6.2-sol`), 10 findings on
the post-challenge fixes. No further external pass follows; each finding is
dispositioned by a test that fails first, by source evidence, or with a
reason.

| # | Finding | Disposition | Evidence |
| --- | --- | --- | --- |
| 0 | at a 12 s attempt, a drain after a slow start leaves too little time for a slow stop | recorded: the Orca teardown trade-off at test-scale budgets (method checkpoint above); at the 900 s default the start ends 10 s before the attempt, the drain takes at most 0.5 s past it | — |
| 1 | an interrupt whose drain times out drops the output it read | adopted: the drain timeout's output is kept | source: `call()` reads `drained.output` in the drain's `TimeoutExpired` handler |
| 2 | a signal between reading the receipt and recording the dispatch | recorded: a window of a few bytecodes; the teardown that follows runs under `clients.shielded()` | — |
| 3 | a relative result path in a receipt written before this change | recorded: a one-time transition that needs the same relative `--out` reused across the upgrade and a transient failure on it | — |
| 4 | an unreadable receipt directory leaves a stale pass silently | recorded: a damaged local install; the refusals of the git-directory walk stay quiet by design | — |
| 5 | a broken stderr pipe changes the gate's exit status | adopted: stderr is pointed at `/dev/null` when its reader left | source: `warn_receipt_not_updated` in `review_gate.py` |
| 6 | case-insensitive aliases of one result file | recorded: needs two spellings of `--out` on such a volume | — |
| 7 | the output directory link retargeted between write and resolve | recorded: a concurrent change to the developer's own output path | — |
| 8 | `errors="replace"` also rewrites the prompt sent to Orca | adopted: the call encodes and decodes UTF-8 whatever the locale | `test_review_diff_acp.py` `test_the_prompt_reaches_orca_unchanged_under_a_c_locale` (on `84033b0a` the spec read `r?viser la cl?`) |
| 9 | a too-deep JSON reply masks an interrupt | adopted: `RecursionError` reads as no reply, in both parses | source: the `except (ValueError, RecursionError)` clauses in `call()` |

## Commits

The reviewed candidates were local commits, folded before push into one
code commit and one evidence commit after each round:

| Pass | Candidate | Kept on |
| --- | --- | --- |
| plan review | `519e95da` | this branch |
| review | `40fdee3a` | `backup/slice6-pre-squash` (local) |
| challenge | `f2dd35ac` | `backup/slice6-post-challenge` (local) |
| delta | `84033b0a` | `backup/slice6-post-delta` (local) |

The landed code is `99612ed2`: the delta candidate's code plus the four
adopted delta fixes and their test, none reviewed again (see "Delta"),
rebased onto `025f2c1d` (`main` after the scratch-cleanup PR, which touched
`Makefile` and `references/diff-first-runner.md`; the only conflict was the
`Makefile` test list, where both new suites are kept). The plan commits were
`519e95da` and `9700dea1` before the rebase.
