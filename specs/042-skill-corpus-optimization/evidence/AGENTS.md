# evidence Agent Contract

Measurements of round 042. The question whether line 106 can go was measured in three ways here and got three different answers, two of which are void. So the first rule is about which numbers may be quoted.

## Void readings: check before you quote

| Reading | File | Why it is void |
| --- | --- | --- |
| "L106 carries weight, 10/10 → 0/10" | `deletion-L106.json`, `deletion-L106.txt` | **Circular.** `deletion_arms.rb` accepted only keywords found in that one line. Without the line the model does not say the word, which shows a missing word and not a worse result. The later valid measurement agrees, but this one is not evidence |
| The keyword readings for L120 and L113 | `deletion-L120-L113.json` | The same |
| The keyword readings for the three changes of batch 1, such as `0/10 → 8/10` | The `status` field in `conflict-arms-*.json` | **The sizes are wrong.** The keywords were written after reading the new text, so the old arm was marked wrong for saying the same thing in other words. **The `out` field is still valid**; `rejudge.py` graded it again |
| "Swapping the two bullets works at no cost" | `order-probe.json` | Not reproducible (`discard` 4→2, then no change). Not adopted |

**Valid readings:** `rejudge-verdicts.json` (180 stored answers graded by obligation), `frozen-rubric-run.json` (frozen standard, two candidates as each other's control) and `final-verify.json` (count of the action the model chose, on the landed text). They show what the model says it would do, and two limits apply. The runs had no tools, so none of them is evidence of safety ([`safety-claim-status.md`](safety-claim-status.md)). And none of them proves a behavioral effect of the withdrawal: with the full text it did not reproduce ([`full-arms-README.md`](full-arms-README.md)).

## Rules

- **Frozen after landing.** Do not edit, regrade, trim or regenerate these files to make a later conclusion look better. To replace a reading, add a new measurement and say so, as this folder has done three times.
- **The runners are evidence tools and not gates.** Those that measure behavior call a live model and are not deterministic. Never connect them to `make test` or to a check that blocks. A green run here shows how the model answered that time and proves nothing about the repository.
- **Never edit `frozen-rubric.json`.** An independent reviewer wrote it without knowing any candidate for deletion, and it was committed before any run that used it (`96871383`, recorded at the time as `a82058c`). Its known limit (O3 combines a duty with the name of a file) is written down in `frozen-rubric.md` and stays unfixed.
- **Thresholds and the order of decisions are frozen with the standard.** Do not change the 30% bar in `run_frozen_rubric.py`, or its order (first whether the measurement works, then the candidates, then whether the repeats agree), because a result is unwelcome. If a change is unavoidable, report the results under every combination of old and new settings, as `batch-1-result.md` does once for four.
- **Do not relax the four checks of `conflict_arms.rb`** to get a better result: the old arm, the text before the change, must leave room for improvement (otherwise `INVALID_PROBE`); a result without a difference needs `n>=10`; the verdict must agree across independent repeats; both arms come from Git and are never copied by hand, because a hand-copied old arm overstated the effect. `--selftest` proves with made-up counts that all five verdicts can be reached (a difference, no difference, probe invalid, too few runs, grader error). Run it again after any change to the verdict logic.
- **A claim about a deletion needs a positive control.** "Deleting it does no harm" looks the same as an instrument that detects nothing. `run_frozen_rubric.py` uses two candidates as each other's control. A reading without a control does not count.
- **Report the numbers as measured.** Results against expectation stay in the record. Batch 2 was withdrawn twice, the free swap did not work, and three versions of a probe found no effect for one clause.
- **No credentials, no host paths, no third-party content.**

## Where the lessons went

The kinds of failure seen here are in `skills/skill-extraction-workflow/references/external-practice-controls.md#designing-a-behavioral-evidence-measurement`. The central one: **the grading standard must exist before the change it grades.** If that is impossible, let someone who has not seen the candidate write it. The repository already preregistered its dispositions (039, 041). Until this round it did not do so for its instruments.
