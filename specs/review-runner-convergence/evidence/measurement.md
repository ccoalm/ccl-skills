# Measurement of both runners on current traffic

Slice 2 of `../plan.md`: inconclusive rate, wall time and passes per change,
per caller and per runner, before any caller moves.

## Window and source

- Window: 2026-11-03, the day after `review_diff.py` landed, to 2026-12-03.
  The last two weeks (from 2026-11-19) are reported beside it.
- Source: one developer's Claude Code transcripts on the development host,
  across every repository they work in. Every Bash call that ran
  `review_diff.py`, `review_gate.sh`/`review_gate.py`,
  `extraction_review_gate.sh` or `claude_review.sh consult` counts as one run;
  calls that only read, test, grep or print help for a runner do not.
  Sessions run in the Codex CLI (about 100 runner calls) are not included.
- Why transcripts: neither runner keeps a history. `review_diff.py` writes its
  result under the worktree's Git directory, which is deleted with the
  worktree; the packet controller prints its envelope and keeps only the
  receipt. Most callers redirect output to a session scratch directory that
  no longer exists.

The outcome of a run comes from the first of these that exists:

1. the runner's machine line or envelope in the captured output;
2. `review_diff.py`'s own summary line (`findings: N … from codex in 3m12s`);
3. a status line the caller printed from the envelope
   (`inconclusive egress_denied …`);
4. the result file, only if it was written while that run was ending, because
   callers reuse one `--out` path across reruns;
5. `review_diff.py`'s exit code, only when nothing after it masks it.

Checks on the rules: the summary line agreed with the envelope on 1,475 of
1,476 runs that had both; the caller-printed line matched on 12 of 12
sampled packet runs; a result file without the time check disagreed with the
captured line on 31 packet runs, each time because a later run had
overwritten the file.

Wall time is the runner's `elapsed_seconds` where captured, otherwise the time
from the Bash call to its result or completion notice. p90 is the time that
90% of runs stay under. A change is the
worktree the run targeted; a worktree reused for several changes counts as
one, so passes per change read high.

## Traffic and outcomes

Full window. "Known" is the number of runs whose outcome was recovered;
percentages are of known runs.

| Runner | Caller | Runs | Known | Passed | Findings | Inconclusive |
| --- | --- | --- | --- | --- | --- | --- |
| diff-first | daily review | 2,370 | 1,776 | 199 | 1,521 | 56 (3%) |
| diff-first | daily challenge | 1,156 | 864 | 137 | 705 | 22 (3%) |
| packet | staged chain | 641 | 400 | 10 | 293 | 97 (24%) |
| packet | no stage options | 44 | 24 | 3 | 15 | 6 (25%) |
| packet | `--review-harness` | 9 | 7 | 1 | 6 | 0 |
| packet | `--mode complete` | 17 | 2 | 1 | 0 | 1 |
| packet | extraction lane | 100 | 53 | 1 | 43 | 9 (17%) |
| packet | consult | 3 | 0 | – | – | – |

The diff-first runner carries 81% of runs. Last two weeks: daily review 3%
inconclusive (31 of 1,216), challenge 3% (15 of 591), staged chain 26% (80 of
310), extraction 16% (6 of 37).

Coverage is 75% for the diff-first runner, 62% for the staged chain and 53%
for the extraction lane. If every run without a recovered outcome had been
inconclusive, the rates would be at most 27%, 44% and 48%.

## Why runs were inconclusive

| Cause | Diff-first (78) | Staged chain (97) | Extraction (9) |
| --- | --- | --- | --- |
| the candidate changed during the review | 66 | 5 | – |
| the operator stopped the run | 6 | – | – |
| the reviewer failed, timed out or answered off-format | 5 | 6 | 1 |
| Codex packet tool boundary (`tool_boundary_violation`) | – | 18 | – |
| controller input and chain checks (`invalid_input`, `review_chain_invalid`, `review_chain_required`, `self_review_incomplete`) | – | 47 | 6 |
| egress secret scan | – | 5 | – |
| reason not captured | 1 | 16 | 2 |

On the diff-first runner, 5 of about 2,640 known runs (0.2%) were
inconclusive because a reviewer failed; nearly all the rest refused a
candidate that changed while it was being reviewed. On the staged chain,
reviewer and transport failures (Codex tool boundary, client failures, egress)
make 29 of 400 known runs (7%), and the controller's own input and chain
checks make another 47 (12%). The output of two packet runs and two
extraction runs mentions the packet size limit.

## Time and passes per change

| Runner, caller | Wall per run (median / p90 / max) | Changes | Runs per change (median / p90) | Changes with an inconclusive run | Review time per change (median / p90) |
| --- | --- | --- | --- | --- | --- |
| diff-first, review and challenge | 3.2 / 5.9 / 24.6 min (review); 3.4 / 6.2 / 34.1 min (challenge) | 1,057 | 3 / 6 | 7% | 8.5 / 24.2 min |
| packet, all callers but extraction | 2.4 / 4.6 / 19.6 min (staged chain) | 146 | 4 / 10 | 44% | 7.8 / 22.8 min |
| packet, extraction lane | 2.6 / 4.8 / 25.2 min | 27 | 4 / 6 | 22% | 6.1 / 12.3 min |

A packet run reviews one stage or concern, so it is shorter than a diff-first
run, but a staged change takes more runs. Review time per change is about
the same on both runners.

## What this means for the plan

- The diff-first runner already finishes almost every run it starts; its
  inconclusive runs are refusals of a moving candidate, not reviewer
  failures. Slices 4 and 4b add refusals, so a rise above 3% after they land
  is their cost.
- The packet lane's inconclusive runs come from the Codex tool boundary and
  the controller's input and chain checks. This supports moving Codex first
  (slice 7) and keeping the chain checks in the controller, where the staged
  chain still needs them.
- The extraction lane is 2% of runs and inconclusive on 17% of known runs,
  6 of 9 from the controller's input and chain checks. Slice 5 moves it to
  the diff-first runner.
- The measurement does not show a time saving per change from either runner;
  the case for converging rests on conclusive rate and on one client stack,
  not on wall time.
