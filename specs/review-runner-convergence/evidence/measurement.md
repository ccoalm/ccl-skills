# Measurement of both runners on current traffic

Slice 2 of `../plan.md`: inconclusive rate, wall time and passes per change,
per caller and per runner, before any caller moves.

## Window and source

- Window: 2026-11-03, the day after `review_diff.py` landed, to 2026-12-03.
  The runs used 16 installed revisions of the plugin and, in 59 runs, a
  checkout's own copy of the scripts; another 461 named the script through a
  variable. The window therefore covers the diff-first runner from its first
  release up to, but not including, the ACP and Orca clients merged on
  2026-12-03. The last two weeks (from 2026-11-19) are reported beside it.
- Source: one developer's Claude Code transcripts on the development host,
  across every repository they work in. Sessions run in the Codex CLI (about
  100 runner calls) are not included.
- Why transcripts: neither runner keeps a history. `review_diff.py` writes its
  result under the worktree's Git directory, which is deleted with the
  worktree; the packet controller prints its envelope and keeps only the
  receipt. Most callers redirect output to a session scratch directory that
  no longer exists.

### What counts as one run

One Bash call that starts `review_diff.py`, `review_gate.sh`/`review_gate.py`,
`extraction_review_gate.sh` or `claude_review.sh consult` with review
arguments is one run. Calls that only read, test, grep or print help for a
runner are not runs. A Bash call that starts more than one runner, or starts
one inside a loop, cannot be split into its runs from the transcript; those
316 calls (206 diff-first, 110 packet) are left out of every table below.

Packet runs are assigned to a caller by their flags, in this order:
`--mode complete`, `--review-harness`, `--review-chain-id` (a tracked
chain), `--risk-tag` without a chain id (risk-tagged, untracked), and
everything else.

### How an outcome is recovered

The first of these that exists gives the run's outcome:

1. the runner's machine line or envelope in the captured output;
2. `review_diff.py`'s own summary line (`findings: N … from codex in 3m12s`);
3. a status line the caller printed from the envelope
   (`inconclusive egress_denied …`);
4. the result file, only if it was written while that run was ending, its
   `mode` is the run's mode, and no other run that names the same path
   started while this one ran (callers reuse one `--out` path across reruns);
5. `review_diff.py`'s exit code, only when nothing after it masks it.

Checks on the rules: the summary line agreed with the envelope on 1,475 of
1,476 runs that had both; the caller-printed line matched on 12 of 12
sampled packet runs; a result file read without the time check disagreed with
the captured line on 31 packet runs, each time because a later run had
overwritten the file.

Runs without a recovered outcome are counted in "runs" but not in the rates.
The "if unknown were inconclusive" column bounds what they could do to each
rate.

### Time and worktrees

Wall time is the time from the Bash call to its result or completion notice,
the same boundary for both runners; it includes the runner's own setup
(candidate binding, packet or diff building) and any other command in that
call. Runs under 5 seconds, which are refusals before any reviewer starts,
are left out of the wall-time columns. `review_diff.py`'s own
`elapsed_seconds`, which starts after the diff is saved, is given separately.

Runs are grouped by the worktree they targeted. A worktree reused for several
changes merges them, and a change reviewed from two worktrees is split, so the
per-worktree figures approximate passes per change in both directions.

## Outcomes per caller

Full window. Percentages are of runs with a recovered outcome.

| Runner | Caller | Runs | Known | Passed | Findings | Inconclusive | If unknown were inconclusive |
| --- | --- | --- | --- | --- | --- | --- | --- |
| diff-first | daily review | 2,243 | 1,682 | 186 | 1,441 | 55 (3.3%) | 27.5% |
| diff-first | daily challenge | 1,077 | 806 | 131 | 654 | 21 (2.6%) | 27.1% |
| packet | tracked chain | 459 | 301 | 10 | 223 | 68 (22.6%) | 49.2% |
| packet | risk-tagged, untracked | 40 | 16 | 0 | 2 | 14 (87.5%) | 95.0% |
| packet | other | 94 | 62 | 3 | 50 | 9 (14.5%) | 43.6% |
| packet | `--review-harness` | 8 | 7 | 1 | 6 | 0 | 12.5% |
| packet | extraction lane | 84 | 47 | 1 | 37 | 9 (19.1%) | 54.8% |
| packet | `--mode complete` | 17 | 2 | 1 | 0 | 1 | 94.1% |
| packet | consult | 2 | 0 | – | – | – | – |

The diff-first runner carries 83% of runs. Last two weeks: daily review 2.7%
inconclusive (31 of 1,160 known), challenge 2.7% (15 of 553), tracked chain
25.7% (57 of 222), extraction 18.2% (6 of 33).

Coverage is about 75% for the diff-first runner and 40–66% for the packet
callers with more than a few runs. The comparison between runners holds only
if runs without a recovered output fail at a similar rate on both; the
transcripts cannot show that, and the bounds above are wide enough to reverse
it.

## Why runs were inconclusive

| Cause | Daily review | Daily challenge | Tracked chain | Risk-tagged, untracked | Extraction |
| --- | --- | --- | --- | --- | --- |
| the candidate changed during the review | 47 | 18 | 5 | – | – |
| the operator stopped the run | 3 | 3 | – | – | – |
| the reviewer failed, timed out or answered off-format | 4 | – | 4 | – | 1 |
| packet tool boundary (`tool_boundary_violation`) | – | – | 13 | – | – |
| controller input and chain checks | – | – | 30 | 12 | 6 |
| egress secret scan | – | – | 4 | – | – |
| reason not captured | 1 | – | 12 | 2 | 2 |

"Controller input and chain checks" are the reason codes `invalid_input`,
`review_chain_invalid`, `review_chain_required`, `self_review_incomplete` and
`completion_checkpoint_invalid`.

These are each run's final reason. A diff-first run tries the next client
when one fails, so a run can end conclusive after an earlier attempt failed.
On the 1,087 diff-first runs whose progress lines were captured, 16 of 1,182
attempts (1.4%) failed: 11 exited with an error, 4 answered off-format and 1
timed out.

All 14 tool-boundary failures in the table and in "other" came from Codex:
2 by the envelope's attempt list, 12 because Codex was the first client in
the run's order that was not of the implementer's family, and the wrapper
stops the run at that failure.

## Time and passes per worktree

| Runner, caller | Wall per run, min (median / p90 / max) | Worktrees | Runs per worktree (median / p90) | Worktrees with an inconclusive run | Review minutes per worktree (median / p90) |
| --- | --- | --- | --- | --- | --- |
| diff-first, daily review | 3.2 / 6.0 / 24.6 | 1,000 | 2 / 4 | 5% | 5.5 / 16.3 |
| diff-first, daily challenge | 3.4 / 6.2 / 32.4 | 813 | 1 / 2 | 2% | 3.9 / 9.3 |
| packet, tracked chain | 2.4 / 4.5 / 19.6 | 116 | 3 / 7 | 40% | 6.5 / 19.8 |
| packet, other | 1.8 / 3.6 / 12.7 | 53 | 1 / 4 | 11% | 1.8 / 8.4 |
| packet, extraction lane | 2.8 / 5.0 / 25.2 | 24 | 4 / 6 | 25% | 5.3 / 12.3 |

p90 is the value that 90% of runs or worktrees stay under. Pooled per runner:
diff-first review and challenge take 3 runs per worktree (p90 6) and 8.1
review minutes (p90 23.2); the packet review callers (tracked, risk-tagged,
other, harness; not complete mode, consult or extraction) take 4 runs (p90 8)
and 6.1 minutes (p90 17.6). `review_diff.py`'s own clock gives a median of
3.0 minutes for review and 3.1 for challenge.

The callers review different changes under different rules, so these rows
describe each caller's traffic; they do not compare the runners on the same
candidate.

## What this means for the plan

- On recovered outcomes, the diff-first runner's final reasons are mostly a
  candidate that changed during the review; reviewer failures end 4 runs,
  and 1.4% of its attempts fail before a fallback answers.
- The tracked chain's recovered inconclusive runs come mostly from the
  controller's input and chain checks (30 of 68) and the Codex packet tool
  boundary (13). This supports moving Codex first (slice 7) and keeping the
  chain checks in the controller, where the staged chain still needs them.
- The extraction lane is 2% of runs; 6 of its 9 recovered inconclusive runs
  come from the controller's input and chain checks. Slice 5 moves it to the
  diff-first runner.
- Slices 4 and 4b add reason codes of their own. Their cost is measured by
  counting those codes in later traffic, not by comparing the headline rate
  with this one.
- The measurement does not compare wall time per change between the runners;
  the case for converging rests on why runs end inconclusive and on one
  client stack.
