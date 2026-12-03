# Measurement of both runners on current traffic

Slice 2 of `../plan.md`: inconclusive rate, wall time and passes per change,
per caller and per runner, before any caller moves.

## Window and source

- Window: 2026-11-03, the day after `review_diff.py` landed, to 2026-12-03.
  The last two weeks (from 2026-11-19) are reported beside it.
- Runner versions: 16 installed revisions of the plugin, none of which
  carries the ACP runner, plus checkout copies of the scripts (54 runs) and
  460 runs that name the script through a variable the transcript does not
  resolve. The 9 calls made in the worktree of the branch that added the ACP
  and Orca clients (7 runs, 2 consults) are left out, so the figures describe
  the runners before those clients as far as the paths show.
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
313 calls (204 diff-first, 109 packet) are left out of every table below, so
every share and count describes the 4,018 runs analyzed.

A call to `extraction_review_gate.sh` is the extraction lane whatever its
flags. Other packet runs are assigned by flag, in this order:
`--mode complete`, `--review-harness`, `--review-chain-id` (a tracked
chain), `--risk-tag` without a chain id (risk-tagged, untracked), and
everything else.

### How an outcome is recovered

The first of these that exists gives the run's outcome:

1. the runner's machine line or envelope in the captured output;
2. `review_diff.py`'s own summary line (`findings: N … from codex in 3m12s`);
3. a status line the caller printed from the envelope
   (`inconclusive egress_denied …`);
4. the result file, only if no other call names the same path (compared
   after resolving links, and counting the multi-run calls left out above),
   it was written while this run was ending, and its `mode` is the run's
   mode;
5. `review_diff.py`'s exit code, only when nothing after it masks it.

Checks on the rules: the summary line agreed with the envelope on 1,475 of
1,476 runs that had both; the caller-printed line matched on 12 of 12
sampled packet runs; result files read without these checks disagreed with
the captured line on 31 packet runs, each time because a later run had
overwritten the file. 26 outcomes that only a shared result path could give
are counted as not recovered.

Runs without a recovered outcome are counted in "runs" but not in the rates.
The "if unknown were inconclusive" column bounds what they could do to each
rate.

### Time and grouping

Wall time is the time from the Bash call to its result or completion notice,
the same boundary for both runners; it includes the runner's own setup
(candidate binding, packet or diff building) and any other command in that
call. Runs whose recovered outcome is a controller input or chain refusal,
which happens before any reviewer starts, are left out of wall time; an
egress refusal can follow a reviewer's attempt, so it stays in. Runs without
a recovered outcome stay in, so a caller whose runs are mostly unrecorded
refusals (risk-tagged, complete mode) shows times near zero; compare those
rows over time only under the same recovery rules. `review_diff.py`'s own
`elapsed_seconds`, which starts after the diff is saved, is given separately.

Runs are grouped by the worktree they targeted, and tracked chains also by
chain id. 18 runs carry chain-succession flags; a succession under a new
chain id counts as a second chain, while the worktree grouping keeps it
with its change. A worktree reused for several changes merges them, and a change
reviewed from two worktrees is split, so the per-worktree figures
approximate passes per change in both directions.

## Outcomes per caller

Full window. Percentages are of runs with a recovered outcome.

| Runner | Caller | Runs | Known | Passed | Findings | Inconclusive | If unknown were inconclusive |
| --- | --- | --- | --- | --- | --- | --- | --- |
| diff-first | daily review | 2,240 | 1,678 | 186 | 1,437 | 55 (3.3%) | 27.5% |
| diff-first | daily challenge | 1,075 | 803 | 131 | 652 | 20 (2.5%) | 27.2% |
| packet | tracked chain | 459 | 289 | 10 | 213 | 66 (22.8%) | 51.4% |
| packet | risk-tagged, untracked | 40 | 14 | 0 | 2 | 12 (85.7%) | 95.0% |
| packet | other | 94 | 60 | 2 | 49 | 9 (15.0%) | 45.7% |
| packet | `--review-harness` | 8 | 4 | 0 | 4 | 0 | 50.0% |
| packet | extraction lane | 84 | 42 | 1 | 34 | 7 (16.7%) | 58.3% |
| packet | `--mode complete` | 17 | 2 | 1 | 0 | 1 | 94.1% |
| packet | consult | 1 | 0 | – | – | – | – |

The diff-first runner carries 83% of the runs analyzed. Last two weeks:
daily review 2.7% inconclusive (31 of 1,156 known), challenge 2.5% (14 of
551), tracked chain 25.7% (55 of 214), extraction 14.3% (4 of 28).

Outcomes were recovered for 75% of diff-first runs; for packet runs, 35–65%
for the review callers, 12% for complete mode and 58.5% across all of them. The comparison between runners holds only if
runs without a recovered outcome fail at a similar rate on both; the
transcripts cannot show that, and the bounds above are wide enough to
reverse it.

## Why runs were inconclusive

| Cause | Daily review | Daily challenge | Tracked chain | Risk-tagged, untracked | Other packet | Extraction |
| --- | --- | --- | --- | --- | --- | --- |
| the candidate changed during the review | 47 | 18 | 5 | – | – | – |
| the operator stopped the run | 3 | 2 | – | – | – | – |
| the reviewer failed, timed out or answered off-format | 4 | – | 4 | – | 2 | 1 |
| packet tool boundary (`tool_boundary_violation`) | – | – | 13 | – | 1 | – |
| controller input and chain checks | – | – | 28 | 10 | 1 | 4 |
| egress secret scan | – | – | 4 | – | 1 | – |
| reason not captured | 1 | – | 12 | 2 | 4 | 2 |

"Controller input and chain checks" are the reason codes `invalid_input`,
`review_chain_invalid`, `review_chain_required`, `self_review_incomplete` and
`completion_checkpoint_invalid`.

These are each run's final reason. A diff-first run tries the next client
when one fails, so a run can end conclusive after an earlier attempt failed.
On the 1,060 diff-first runs whose progress lines were captured, 1,072
attempts started: 1,058 answered, 11 (1.0%) failed (7 exited with an error,
3 answered off-format, 1 timed out) and 5 have no outcome line. 9 of the
failures were followed by an answer from a later client; 3 runs ended on a
failed attempt.

Of the 13 tool-boundary failures in the tracked chain, 2 are Codex's by
the envelope's attempt list. For the other 11, and the 1 in "other packet",
the captured output does not name the client; Codex was the first client in
the run's order not of the implementer's family, but a fallback after a
Codex failure could also have produced them.

## Time and passes per worktree

| Runner, caller | Wall per run, min (median / p90 / max) | Worktrees | Runs per worktree (median / p90) | Worktrees with an inconclusive run | Review minutes per worktree (median / p90) |
| --- | --- | --- | --- | --- | --- |
| diff-first, daily review | 3.1 / 6.0 / 24.6 | 999 | 2 / 4 | 5% | 5.5 / 16.3 |
| diff-first, daily challenge | 3.4 / 6.2 / 32.4 | 812 | 1 / 2 | 2% | 3.9 / 9.3 |
| packet, tracked chain | 2.1 / 4.3 / 19.6 | 116 | 3 / 7 | 40% | 6.4 / 19.8 |
| packet, tracked chain, by chain id | same runs | 275 chains | 1 / 3 | 21% | 2.8 / 7.8 |
| packet, risk-tagged, untracked | 0.0 / 0.1 / 2.6 | 26 | 1 / 2 | 46% | 0.0 / 0.1 |
| packet, other | 1.5 / 3.5 / 12.7 | 53 | 1 / 4 | 11% | 1.8 / 8.4 |
| packet, `--review-harness` | 1.2 / 2.2 / 3.9 | 5 | 2 / 2 | 0% | 2.2 / 3.9 |
| packet, extraction lane | 1.8 / 4.5 / 25.2 | 24 | 4 / 6 | 21% | 5.3 / 12.3 |

p90 is the value that 90% of runs, worktrees or chains stay under. Pooled per
runner: diff-first review and challenge take 3 runs per worktree (p90 6) and
8.1 review minutes (p90 23.2); the packet review callers (tracked,
risk-tagged, other, harness; not complete mode, consult or extraction) take
4 runs (p90 8) and 6.1 minutes (p90 17.6). `review_diff.py`'s own clock gives
a median of 3.0 minutes for review and 3.1 for challenge.

The callers review different changes under different rules, so these rows
describe each caller's traffic; they do not compare the runners on the same
candidate.

## What this means for the plan

- On recovered outcomes, the diff-first runner's final reasons are mostly a
  candidate that changed during the review; reviewer failures end 4 runs,
  and 1.0% of its attempts fail before a fallback answers.
- The tracked chain's recovered inconclusive runs come mostly from the
  controller's input and chain checks (28 of 66) and the packet tool
  boundary (13, of which 2 are attributed to Codex). This is consistent
  with moving Codex first (slice 7) and keeping the chain checks in the
  controller, where the staged chain still needs them; slice 7 should
  confirm the client before relying on the count.
- The extraction lane is 2% of the runs analyzed; 4 of its 7 recovered
  inconclusive runs come from the controller's input and chain checks.
  Slice 5 moves it to the diff-first runner.
- Slices 4 and 4b add reason codes of their own. Their cost is the runs a
  new code turns from a verdict into an inconclusive result, read from the
  result's attempt list: a run counts when an attempt that answered was
  refused by the new rule. A code that replaces another inconclusive reason,
  such as the total deadline ending a run whose reviewers were already
  timing out, is not a cost.
- The measurement does not compare wall time per change between the runners;
  the case for converging rests on why runs end inconclusive and on one
  client stack.
