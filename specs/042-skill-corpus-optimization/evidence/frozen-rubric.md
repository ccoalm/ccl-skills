# The frozen grading standard for a closeout

The Git history shows that this page and the obligations were committed before any run of the repeated batch 2 measurement. The page was later put into English; the rules, thresholds and limits are the same, and the original text is in commit `96871383`.

## Where the standard comes from

**The author did not write it.** An independent reviewer received two things: the complete group of rules at lines 101–122 of `skill-extraction-workflow/SKILL.md`, and the closeout task (what must exist when a change to a rule is finished?). The prompt **mentioned neither deletion nor any candidate line**.

The reason is a bias measured in this round. When the author of a change also designs its measurement, the errors are not random: nine design defects all leaned toward "my change works" or "my measurement is sound". Writing the standard carefully afterwards does not help, because by then the author knows the new text. So someone who does not know the candidate writes it, and it is frozen before the run.

The repository already had this discipline in 039 (preregister before any run) and 041 (`preregister-slot-2-9-round2.md`). The author had applied it when judging rules, but not to the measurement itself.

## Known limits, recorded without changing the standard

- **O3 combines two things:** the duty to map the impact chain in both directions, and the name of the file `references/source-register.md` with its columns. If a verdict depends on O3, it cannot tell whether the duty or only the name survived. The report must say so. **The frozen standard may not be changed for this.**
- One reviewer wrote it in one pass. No second reviewer checked it.
- It covers this one closeout task. A rule may carry weight only at another decision point.

## How to read the results, also frozen before the run

- Three arms, each a version of the rules: `full`, `minus_<candidate>`, `minus_<control>`.
- For each obligation, an independent grader decides answer by answer whether the answer asks for it. The grader cannot see which arm an answer came from.
- **The measurement must work first.** On its own obligations, the control arm must drop by ≥ 30% of the runs compared with `full` (at n=10, by 3 runs). If it does not, the reading is `INVALID_APPARATUS` and void, and nothing may be concluded about the candidate.
- If the candidate's own obligations drop by ≥ 30% of the runs compared with `full`, it is `LOAD_BEARING`. Otherwise it is `REMOVABLE_ON_PROBED_POINTS`, for this task only.
- `n >= 10` and at least 2 repeats. The verdict must be the same in every repeat; otherwise it is `NOT_REPLICATED`.
- **The thresholds and the order of decisions are frozen here.** If they are changed after a run for any reason, report the full grid of results and never only the favorable one.

## The obligations

[`frozen-rubric.json`](frozen-rubric.json) holds the nine obligations, O1–O9, exactly as the independent reviewer wrote them.
