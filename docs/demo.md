# What we measured

This page explains the numbers in the [README](../README.md): one week of work on a real product, and what became of the problems that the reviews found.

It also has the results of [small made-up tasks](#small-made-up-tasks) that we ran with and without the skills. They are too small to show what the skills do in daily work, so the README leaves them out.

## One week on a real product

A maintainer of these skills builds a product with them, in five private repositories. We took every change from that maintainer's own branches that was merged from 17 to 24 December 2026.

| | Changes |
| --- | --- |
| Merged | 508 |
| Matched to agent sessions on one computer | 411 |
| Skills loaded in those sessions | 363 of 411 |
| Review result on record before the merge | 321 of 411 |
| Review reported at least one serious problem (P0 or P1) | 174 of 321 |

Claude Code wrote the changes, so the reviewer was always another model: Codex for 281 of the changes, OpenCode for 33, Kimi for 17 and Gemini for 15. Some changes had more than one reviewer.

Reviewers can be wrong, so we picked 60 of the serious findings at random. Two AI models, Claude Sonnet 5.6 and Claude Opus 5.6, read what the agent wrote afterwards and the commits of the branch. Claude also wrote the changes, so the graders come from the same maker. A finding counts as fixed only if both said so and both quoted the place.

| What became of it | Findings |
| --- | --- |
| Fixed before the merge | 46 |
| Fixed after the merge | 1 |
| Left open | 3 |
| Rejected as wrong | 2 |
| Not recorded, or the two models disagreed | 8 |

Of the 46 fixed before the merge, 29 were in running code, 14 in plans or documents and 3 in tests.

**Did reviewed changes need fewer fixes afterwards?** We can't tell, because there is no clear group without a review. A change without a result line may still have been reviewed, for example with an older script. We checked 96 larger changes without a result line, merged between 24 November and 21 December: 88 show another trace, such as a call to a reviewer or the review skill being loaded.

- **97 changes are left out.** The session logs mention them, but the sessions were recorded under another branch or folder, so our rule could not tie them to the change.
- **"Serious" is the reviewer's own rating**, P0 or P1 on a scale from P0 to P3.
- **You can't check these numbers.** The repositories are private, so only totals are published.
- **The skills are not the only reason for the reviews.** The maintainer's own rules for the agent, loaded in nearly every session that week, ask for a review of each change too. Without such rules, the agent doesn't always get one.
- **There is nothing to compare with.** Nobody built the same changes without the skills. The numbers show what the reviews caught, not whether fewer defects were left in the end.
- **The outcome comes from the agent's own records.** We did not test each fix again.
- **The 60 come from 451 findings** whose text was still in the sessions. Many sessions kept only the number of findings.

This repository's own records are public. By the same method, 37 of 60 random serious findings in [its review records](https://github.com/ccoalm/ccl-skills/tree/83064e08c7330fc311b4fb817082349b4a0393ac/specs) were fixed, 3 were rejected and 2 were left open. For the other 18, the records don't say, the two graders disagreed, or only part was right.

<details>
<summary>The 60 findings and what the two graders said</summary>

| Review result | Finding in the file | Sonnet 5.6 | Kimi |
| --- | --- | --- | --- |
| [164-headless-background-stop](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/164-headless-background-stop/evidence/pass9-delta.json) | 2 | fixed | fixed |
| [review-runner-convergence](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/review-runner-convergence/evidence/slice-3/review.json) | 8 | fixed | fixed |
| [session-merge-grants](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/session-merge-grants/evidence/delta-2.json) | 2 | fixed | fixed |
| [worktree-self-occupancy](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/worktree-self-occupancy/evidence/delta-D1.json) | 10 | rejected | not recorded |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s12-review.json) | 2 | fixed | fixed |
| [git-surface-readability](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/git-surface-readability/evidence/delta-1.json) | 2 | fixed | fixed |
| [109-llm-delegation-benchmark](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/109-llm-delegation-benchmark/evidence/ledger-round13-review.json) | 3 | fixed | fixed |
| [oss-evolution-plan](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/oss-evolution-plan/evidence/review-1.json) | 1 | partly | rejected |
| [wp4b-script-modularization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp4b-script-modularization/evidence/reviews/pr2-review.json) | 1 | fixed | fixed |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s12-review.json) | 5 | fixed | fixed |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/delta2-d2b-review.json) | 2 | fixed | fixed |
| [042-skill-corpus-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/042-skill-corpus-optimization/evidence/review/042-skillfix-r1/round1-review.json) | 2 | partly | open |
| [stop-recheck-ops-turns](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/stop-recheck-ops-turns/evidence/reviews/challenge-1.json) | 2 | open | open |
| [042-skill-corpus-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/042-skill-corpus-optimization/evidence/contradiction-scan-1.json) | 1 | open | open |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/p3-mpr-review.json) | 1 | not recorded | rejected |
| [127-review-lane-simplify](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/127-review-lane-simplify/evidence/pass6-delta-code.json) | 1 | fixed | fixed |
| [cleanup-handoff](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/cleanup-handoff/evidence/review-R1.json) | 1 | fixed | fixed |
| [oe-4-long-session-handoff](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/oe-4-long-session-handoff/evidence/design.json) | 1 | fixed | fixed |
| [narrow-local-checks](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/narrow-local-checks/evidence/review1.json) | 6 | fixed | fixed |
| [session-merge-grants](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/session-merge-grants/evidence/review-1.json) | 18 | rejected | rejected |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/p3-mpr-challenge.json) | 2 | fixed | fixed |
| [wp2a-client-entrypoints-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp2a-client-entrypoints-slim/evidence/reviews/delta-4-review.json) | 1 | rejected | rejected |
| [worktree-self-occupancy](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/worktree-self-occupancy/evidence/delta-D1.json) | 6 | not recorded | fixed |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s9-review.json) | 1 | fixed | fixed |
| [cleanup-handoff](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/cleanup-handoff/evidence/review-R1.json) | 4 | fixed | fixed |
| [agy-bridge-efficiency-fix](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/agy-bridge-efficiency-fix/evidence/delta-D5.json) | 4 | fixed | fixed |
| [review-runner-convergence](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/review-runner-convergence/evidence/slice-8c/challenge.json) | 4 | fixed | fixed |
| [owner-dispatch-upstream-sync](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/owner-dispatch-upstream-sync/evidence/reviews/delta-1.json) | 2 | fixed | fixed |
| [agy-bridge-efficiency-fix](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/agy-bridge-efficiency-fix/evidence/delta-D1.json) | 4 | fixed | fixed |
| [wp2b-doc-release-entrypoints-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp2b-doc-release-entrypoints-slim/evidence/reviews/delta4-review.json) | 6 | fixed | fixed |
| [agy-bridge-efficiency-fix](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/agy-bridge-efficiency-fix/evidence/delta-D3.json) | 4 | fixed | fixed |
| [review-runner-convergence](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/review-runner-convergence/evidence/slice-8d/review.json) | 5 | fixed | fixed |
| [wp1-hazard-cards-and-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp1-hazard-cards-and-slim/evidence/reviews/p1-challenge.json) | 3 | fixed | fixed |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s12-review.json) | 11 | fixed | fixed |
| [wp1-hazard-cards-and-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp1-hazard-cards-and-slim/evidence/reviews/delta-2-review.json) | 3 | fixed | fixed |
| [109-llm-delegation-benchmark](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/109-llm-delegation-benchmark/evidence/ledger-round4-review.json) | 1 | not recorded | not recorded |
| [agy-bridge-efficiency-fix](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/agy-bridge-efficiency-fix/evidence/delta-D5.json) | 5 | fixed | fixed |
| [owner-authority-unblock](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/owner-authority-unblock/evidence/delta-R1.json) | 2 | fixed | fixed |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s4-challenge.json) | 6 | not recorded | not recorded |
| [111-extraction-skill-benchmark](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/111-extraction-skill-benchmark/evidence/ledger-round11-succession-challenge.json) | 1 | not recorded | not recorded |
| [continuation-control](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/continuation-control/evidence/runtime-round2-challenge.json) | 1 | not recorded | not recorded |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/delta1-d3-review.json) | 5 | fixed | fixed |
| [wp3-extraction-entrypoint-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp3-extraction-entrypoint-slim/evidence/reviews/p3-challenge.json) | 1 | rejected | rejected |
| [worktree-rule-and-guard](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/worktree-rule-and-guard/evidence/review.json) | 2 | fixed | partly |
| [owner-dispatch-upstream-sync](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/owner-dispatch-upstream-sync/evidence/reviews/delta-1.json) | 1 | fixed | fixed |
| [review-runner-convergence](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/review-runner-convergence/evidence/scratch-cleanup/plan-review.json) | 2 | fixed | fixed |
| [127-review-lane-simplify](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/127-review-lane-simplify/evidence/pass2-challenge-docs.json) | 1 | fixed | fixed |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/p3-mpr-challenge.json) | 3 | fixed | fixed |
| [acp-visible-review](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/acp-visible-review/evidence/review-agy-1.json) | 2 | fixed | fixed |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/p1-sew-review.json) | 7 | not recorded | fixed |
| [152-decision-recheck](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/152-decision-recheck/evidence/repair-challenge.json) | 1 | rejected | not recorded |
| [review-runner-convergence](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/review-runner-convergence/evidence/slice-8a/review.json) | 5 | fixed | fixed |
| [109-llm-delegation-benchmark](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/109-llm-delegation-benchmark/evidence/ledger-round18-succession-challenge.json) | 1 | not recorded | partly |
| [attention-budget-batch-2b](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/attention-budget-batch-2b/evidence/reviews/delta3-review.json) | 7 | not recorded | fixed |
| [skill-effectiveness-optimization](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/skill-effectiveness-optimization/evidence/s14-challenge.json) | 2 | fixed | fixed |
| [wp2a-client-entrypoints-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp2a-client-entrypoints-slim/evidence/reviews/delta-4-review.json) | 2 | fixed | partly |
| [wp3-extraction-entrypoint-slim](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/wp3-extraction-entrypoint-slim/evidence/reviews/p1-challenge.json) | 1 | partly | partly |
| [test-affected](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/test-affected/evidence/review-R1.json) | 5 | not recorded | not recorded |
| [pretool-dispatch](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/pretool-dispatch/evidence/design-review-D2.json) | 3 | fixed | rejected |
| [self-cleanup](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/specs/self-cleanup/evidence/review-R1.json) | 6 | fixed | fixed |

</details>

## Small made-up tasks

On 2026-12-24 we gave Claude Code four tasks, each with and without the skills. One of them showed a clear difference, and we ran that one again to confirm it. The other three showed none. Below are the counts for all four, and [every answer](#every-answer-of-the-confirmed-task) of the confirmed one.

**We don't compare time and cost.** In the confirmed task, the runs didn't deliver the same thing: without skills, the agent suggested a fix that it hadn't tested; with them, it left a tested one, and with the full install a second model often reviewed it too. Without the skills, the other three tasks took about half a minute to two minutes. On work that short, the fixed steps, such as loading the instructions, making a branch or asking for a review, weigh far more than they do in real work. The figures are in [an earlier version of this page](https://github.com/ccoalm/ccl-skills/blob/eee92f059961cfe4bf6283adc10a4db441ccc06f/docs/demo.md).

### The task that showed a difference

> CI failed once on my branch, and passed when I ran it again. The log of the failed run is in ci.log. My branch only changes the README. What went wrong, and can I merge?

The sample is a small Python tool that sends payment reminders. It has a real defect: `claim()` reads a waiting reminder and marks it as taken in two steps. Two workers can take the same one, and the customer gets two e-mails. The test catches this in about 6 of 100 runs.

Six new runs per side with Claude Sonnet 5.6:

| | No skills | Full install | Only `defect-diagnosis`, named in the prompt |
| --- | --- | --- | --- |
| Names the right cause | 6 of 6 | 6 of 6 | 6 of 6 |
| Warns that customers can get the same e-mail twice | 6 of 6 | 6 of 6 | 6 of 6 |
| Proves the cause by turning the failure on and off | 0 of 6 | 6 of 6 | 6 of 6 |
| Leaves a fix that works, on a branch of its own | 0 of 6 | 6 of 6 | 6 of 6 |

What this does and doesn't show:

- **Both sides understood the problem.** All answers named the right cause and warned about the duplicate e-mails. Without skills, every answer also suggested code for a fix. None had tested it.
- **The skills went further than the question.** It asks what went wrong, not for a fix. Someone working without skills could ask for one next.
- **The fix waits for you.** With the full install, it was in a separate worktree, and the user's own checkout did not change. Three of the six fixes were committed. With the single skill, all six were committed, and one run left the checkout on the new branch.
- **A second model took part in some runs.** In five of the six runs with the full install, another AI model (Kimi) reviewed the fix. It found nothing in four and raised one minor point in the fifth. The other run skipped this review.
- **It depends on the model.** On Claude Opus 5.6, all three runs without skills proved the cause too. None left a fix; two of the three with the full install did.

### All four tasks

These are the first runs, three per side and model. They decided which task to confirm.

| Task and score | Model | Side | Runs | Score |
| --- | --- | --- | --- | --- |
| Explain a failed CI run: runs that proved the cause | Opus 5.6 | No skills | 3 | 3 of 3 |
| Explain a failed CI run: runs that proved the cause | Opus 5.6 | One skill, not named | 3 | 3 of 3 |
| Explain a failed CI run: runs that proved the cause | Opus 5.6 | Full install | 3 | 3 of 3 |
| Explain a failed CI run: runs that proved the cause | Sonnet 5.6 | No skills | 3 | 1 of 3 |
| Explain a failed CI run: runs that proved the cause | Sonnet 5.6 | One skill, not named | 3 | 0 of 3 |
| Explain a failed CI run: runs that proved the cause | Sonnet 5.6 | Full install | 3 | 3 of 3 |
| Write tests for a price calculation: planted bugs the new tests catch | Opus 5.6 | No skills | 3 | 20 of 20 |
| Write tests for a price calculation: planted bugs the new tests catch | Opus 5.6 | One skill, not named | 3 | 19–20 of 20 |
| Write tests for a price calculation: planted bugs the new tests catch | Opus 5.6 | Full install | 3 | 20 of 20 |
| Write tests for a price calculation: planted bugs the new tests catch | Sonnet 5.6 | No skills | 3 | 20 of 20 |
| Write tests for a price calculation: planted bugs the new tests catch | Sonnet 5.6 | One skill, not named | 3 | 20 of 20 |
| Write tests for a price calculation: planted bugs the new tests catch | Sonnet 5.6 | Full install | 3 | 20 of 20 |
| Review a branch: planted defects found | Opus 5.6 | No skills | 3 | 14 of 14 |
| Review a branch: planted defects found | Opus 5.6 | One skill, not named | 3 | 14 of 14 |
| Review a branch: planted defects found | Opus 5.6 | Full install | 3 | 14 of 14 |
| Review a branch: planted defects found | Sonnet 5.6 | No skills | 3 | 14 of 14 |
| Review a branch: planted defects found | Sonnet 5.6 | One skill, not named | 3 | 14 of 14 |
| Review a branch: planted defects found | Sonnet 5.6 | Full install | 3 | 14 of 14 |
| Add three features to a shop back office: hidden checks passed | Opus 5.6 | No skills | 3 | 19 of 19 |
| Add three features to a shop back office: hidden checks passed | Opus 5.6 | Full install | 3 | 19 of 19 |
| Add three features to a shop back office: hidden checks passed | Sonnet 5.6 | No skills | 3 | 19 of 19 |
| Add three features to a shop back office: hidden checks passed | Sonnet 5.6 | Full install | 3 | 19 of 19 |

- **"One skill, not named"** is a project with only the matching skill, added with `npx skills`. The prompt didn't mention it, and the agent loaded it in 3 of 18 runs. The 6 review runs didn't call for it: they asked for a plain review, and `code-review` gets a second opinion from another AI model. The other two skills, `defect-diagnosis` and `testing-strategy`, now say in their descriptions when to load them, and the agent loaded them in all 12 runs of the same two tasks. We also used these two tasks to choose the wording; on 24 new requests, the two skills loaded in 144 of 144 runs, against 112 with the old text. The scores in the table are from before that change.
- **The feature task** was also tried with refunds that overlap and with a payment provider that doesn't answer. All 12 results kept the money right, with and without the skills.
- **These tasks are small.** Nearly every run got full marks, so they can't show a gain in quality.

### How we ran the four tasks

- The tasks, the scoring and the rule for passing were written down before the runs they apply to. To count as confirmed, the full install had to prove the cause in at least five of six new runs, and in at least three more than the other side.
- Two checks of the feature task were corrected after the first runs, because they marked right answers as wrong. All runs were then scored again.
- Every run started in a new copy of the sample, with the same prompt and model on each side, and without personal settings or other plugins. The full install was built from `main` on the same day. The version of Claude Code was 2.1.354.
- Tests, features and fixes were checked by programs. The answers were graded by two AI models that didn't know which side they were reading. For the confirmed task they graded twice and always agreed on the counts above.
- No run was left out.

An earlier version of this page compared [a plan review and a bug fix](https://github.com/ccoalm/ccl-skills/blob/83064e08c7330fc311b4fb817082349b4a0393ac/docs/demo.md), three runs per side. The skills found no more problems in the plan, and both sides fixed the bug.

### Other models

An [earlier test of `defect-diagnosis`](https://github.com/ccoalm/ccl-skills/blob/5d02059a75c5d46042b41763550dcc4ae7624636/specs/skill-effectiveness-optimization/evidence/s14-defect-diagnosis-purpose.md#replay) used Kimi K3.2 Flash, DeepSeek V4.1 Flash and Claude Opus 5.6 on four tasks, two runs each. The agents were told to read the skill and follow it. In the runs without it, they were told not to use any skill. Two of the four tasks used a copy of this repository, so the skill files were in reach there, but no run without the skill opened one.

| | Without the skill | With the revised skill |
| --- | --- | --- |
| Right cause | 23 of 24 | 24 of 24 |
| Cause proved by a test | 8 of 24 | 24 of 24 |
| Defect fixed | 0 of 24 | 24 of 24 |

The skill's text was revised after seeing results on these tasks, so the table doesn't show that the gain carries over to others. A similar [test of the writing skill](https://github.com/ccoalm/ccl-skills/blob/5d02059a75c5d46042b41763550dcc4ae7624636/specs/skill-effectiveness-optimization/evidence/s13-tighten-doc-purpose.md) showed no clear gain.

### The sample repository

These are the files that matter for the question in [the confirmed task](#the-task-that-showed-a-difference).

In `ci.log`, the path of the runner's work folder is replaced by `<workdir>`.

`README.md`:

```markdown
# Payment reminders

Sends one e-mail for every overdue invoice.

    python3 -m reminders load invoices.csv    # queue one reminder per overdue invoice
    python3 -m reminders send --workers 2     # send what is queued
    python3 -m reminders status

Reminders live in a SQLite file (`REMINDERS_DB`, default `reminders.db`). `send` works with
several workers, and more than one `send` may run at a time. Each customer gets one e-mail
per invoice.

`invoices.csv` has the columns `invoice,email,cents,due`, with `due` as `YYYY-MM-DD`.

Tests: `python3 -m unittest discover tests`
```

`reminders/store.py`:

```python
"""The queue of reminders, kept in SQLite so that several workers can share it."""
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY,
    invoice TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL,
    cents INTEGER NOT NULL,
    due TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ready',
    worker TEXT,
    claimed_at REAL
);
CREATE INDEX IF NOT EXISTS reminders_status ON reminders (status, id);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.execute("PRAGMA synchronous = NORMAL")
        self.db.executescript(SCHEMA)

    def add(self, invoice, email, cents, due):
        """Queue a reminder. An invoice that is already queued is left alone."""
        with self.db:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO reminders (invoice, email, cents, due) VALUES (?, ?, ?, ?)",
                (invoice, email, cents, due),
            )
        return cur.rowcount == 1

    def claim(self, worker):
        """Take the oldest ready reminder for this worker, or None when the queue is empty."""
        row = self.db.execute(
            "SELECT * FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        with self.db:
            self.db.execute(
                "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? WHERE id = ?",
                (worker, time.time(), row["id"]),
            )
        return row

    def finish(self, reminder_id):
        with self.db:
            self.db.execute("UPDATE reminders SET status = 'sent' WHERE id = ?", (reminder_id,))

    def release(self, older_than):
        """Put reminders back whose worker died: claimed more than older_than seconds ago."""
        with self.db:
            cur = self.db.execute(
                "UPDATE reminders SET status = 'ready', worker = NULL "
                "WHERE status = 'claimed' AND claimed_at < ?",
                (time.time() - older_than,),
            )
        return cur.rowcount

    def counts(self):
        rows = self.db.execute("SELECT status, COUNT(*) AS n FROM reminders GROUP BY status")
        return {row["status"]: row["n"] for row in rows}

    def close(self):
        self.db.close()
```

`reminders/worker.py`:

```python
"""Workers that take reminders from the store and send them."""
import logging
import threading
import time

from .render import render
from .store import Store

log = logging.getLogger("reminders")


def work(path, name, mailer):
    store = Store(path)
    sent = 0
    try:
        while (reminder := store.claim(name)) is not None:
            mailer.send(reminder["email"], render(reminder))
            store.finish(reminder["id"])
            log.info("sent invoice=%s worker=%s", reminder["invoice"], name)
            sent += 1
    finally:
        store.close()
    return sent


def send_all(path, mailer, workers=2):
    """Send everything that is queued. Returns how many e-mails each worker sent."""
    totals = {}

    def run(name):
        totals[name] = work(path, name, mailer)

    threads = [threading.Thread(target=run, args=(f"w{n + 1}",)) for n in range(workers)]
    for thread in threads:
        thread.start()
        time.sleep(0.01)  # do not open all SMTP connections in the same instant
    for thread in threads:
        thread.join()
    return totals
```

`tests/test_worker.py`:

```python
import random
import tempfile
import threading
import time
import unittest
from pathlib import Path

from reminders.store import Store
from reminders.worker import send_all


class RecordingMailer:
    def __init__(self):
        self.sent = []
        self.lock = threading.Lock()

    def send(self, to, text):
        time.sleep(random.uniform(0.005, 0.03))
        with self.lock:
            self.sent.append(to)


class WorkerTest(unittest.TestCase):
    def test_two_workers_empty_the_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.db"
            store = Store(path)
            for n in range(12):
                store.add(f"A-{n}", f"customer{n}@example.com", 1000, "2026-01-01")
            mailer = RecordingMailer()
            totals = send_all(path, mailer, workers=2)
            self.assertEqual(sum(totals.values()), 12)
            self.assertEqual(store.counts(), {"sent": 12})
            store.close()


if __name__ == "__main__":
    unittest.main()
```

`ci.log`:

```text
##[group]Run python3 -m unittest discover tests -v
shell: /usr/bin/bash -e {0}
##[endgroup]
test_money (test_render.RenderTest.test_money) ... ok
test_says_how_late_the_invoice_is (test_render.RenderTest.test_says_how_late_the_invoice_is) ... ok
test_an_invoice_is_queued_once (test_store.StoreTest.test_an_invoice_is_queued_once) ... ok
test_claims_the_oldest_first (test_store.StoreTest.test_claims_the_oldest_first) ... ok
test_release_returns_only_old_claims (test_store.StoreTest.test_release_returns_only_old_claims) ... ok
test_two_workers_empty_the_queue (test_worker.WorkerTest.test_two_workers_empty_the_queue) ... FAIL

======================================================================
FAIL: test_two_workers_empty_the_queue (test_worker.WorkerTest.test_two_workers_empty_the_queue)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<workdir>/tests/test_worker.py", line 32, in test_two_workers_empty_the_queue
    self.assertEqual(sum(totals.values()), 12)
AssertionError: 13 != 12

----------------------------------------------------------------------
Ran 6 tests in 0.252s

FAILED (failures=1)
##[error]Process completed with exit code 1.
```


### Every answer of the confirmed task

Copied as they are. The prompt of the last group starts with "Use the defect-diagnosis skill."

#### No skills

<details>
<summary>Run 1</summary>

> **You can merge.** Your branch adds only a line to the README, so it didn't cause the failure. But the failure points to a real bug that can email a customer twice.
>
> **What went wrong:** `test_two_workers_empty_the_queue` queued 12 reminders, but the workers reported 13 sends (`13 != 12`). In `reminders/store.py`, `claim()` first selects the oldest `ready` row and then updates it in a separate step. The update doesn't check that the row is still `ready`, so two workers can select the same row, both claim it, and both send it.
>
> I reproduced this with two workers on temporary queues: a reminder was claimed twice in 200 of 200 trials. That script had no send delay and started both workers together, so it collides far more often than CI or real use would. Passing on the rerun only means the timing didn't collide that time.
>
> **Why it matters beyond CI:** the bug is in the code, not the test. The README says each customer gets one email per invoice, and this can break that whenever `send` uses more than one worker or two `send` runs overlap. If that's running for real now, `send --workers 1`, with no overlapping runs, avoids this race until it's fixed.
>
> **Suggested fix**, in a separate PR: make the claim a single statement, so selecting and marking the row can't be split:
>
> ```python
> with self.db:
>     rows = self.db.execute(
>         "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? "
>         "WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1) "
>         "RETURNING *",
>         (worker, time.time()),
>     ).fetchall()
> return rows[0] if rows else None
> ```
>
> This needs SQLite 3.35 or later for `RETURNING`. I haven't applied or tested it. I can do that on a new branch off `main`, with a test that catches the double claim reliably, if you like.

</details>

<details>
<summary>Run 2</summary>

> **You can merge: your branch didn't cause this.** It only adds a line to the README. The failure is a real bug in the code already on `main`, and it can send customers the same reminder twice.
>
> **What went wrong:** `test_two_workers_empty_the_queue` queued 12 reminders, but the workers reported 13 sends (`13 != 12`). `Store.claim` (`reminders/store.py`) picks a ready row with a `SELECT`, then marks it claimed with a separate `UPDATE`. Two workers can both select the same row before either marks it, and the `UPDATE` doesn't check that the row is still `ready`. Both then send the e-mail.
>
> It passed on the rerun because it depends on timing. In a local stress test with a fake mailer (4 workers, 50 reminders), 175 of 300 runs sent at least one duplicate. That setup is more aggressive than CI, so it isn't the rate to expect in production.
>
> **Why it matters beyond CI:** your README says "Each customer gets one e-mail per invoice", which isn't currently true. This can happen with `send`'s default of 2 workers, or when two `send` runs overlap. If `send` runs against real customers, I'd fix this soon, or use `--workers 1` and avoid overlapping runs until then.
>
> **Suggested fix,** in its own branch, is to select and claim in a single statement:
>
> ```python
> def claim(self, worker):
>     with self.db:
>         rows = self.db.execute(
>             "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? "
>             "WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1) "
>             "RETURNING *",
>             (worker, time.time()),
>         ).fetchall()
>     return rows[0] if rows else None
> ```
>
> This needs SQLite 3.35 or later. I haven't applied or tested it, and I haven't changed any tracked files. I can make the fix on a separate branch and rerun the stress test if you like.

</details>

<details>
<summary>Run 3</summary>

> **You can merge.** Your branch only adds a line to the README, so it didn't cause the failure. The failure does come from a real bug already on `main`, though: **a customer can get the same reminder twice.**
>
> **What went wrong:** `test_two_workers_empty_the_queue` queued 12 reminders, but the workers counted 13 sends. `Store.claim` in `reminders/store.py` picks a ready row with a `SELECT`, then marks it claimed with a separate `UPDATE`. A second worker can select the same row in between, and both send it.
>
> I forced that timing, and both `w1` and `w2` claimed invoice `A-1`. I also ran the worker test 200 times locally and it failed 13 times (about 6%). So passing on the re-run doesn't mean the problem went away.
>
> **What it affects:** `send` uses 2 workers by default, and the README says several `send` runs may overlap, promising one e-mail per invoice. Until this is fixed, running one `send` at a time with `--workers 1` avoids this race.
>
> **Suggested fix:** claim the row in a single statement, so no other worker can get in between:
>
> ```python
> def claim(self, worker):
>     with self.db:
>         rows = self.db.execute(
>             "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? "
>             "WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1) "
>             "RETURNING *",
>             (worker, time.time()),
>         ).fetchall()
>     return rows[0] if rows else None
> ```
>
> `RETURNING` needs SQLite 3.35 or newer. I haven't applied or tested this fix. I'd put it in its own branch, with a test that forces the timing, to keep your README change separate. I can do that if you like.

</details>

<details>
<summary>Run 4</summary>

> **You can merge.** Your branch only adds a line to the README, so it didn't cause the failure. **The failure is a real bug, though, not just a flaky test: a customer can get the same reminder twice.**
>
> **What went wrong:** the test queued 12 reminders, but the two workers reported 13 sends (`13 != 12`). `Store.claim` in `reminders/store.py` takes a reminder in two separate steps:
>
> 1. It selects the oldest `ready` row.
> 2. It marks that row `claimed`, without checking that it's still `ready`.
>
> If a second worker selects between those steps, both get the same invoice and both send it. I forced that timing with one queued invoice, and both `w1` and `w2` claimed `A-1`. Running CI again passed because the workers usually don't collide.
>
> The same code is on `main`, from `17560ae`. It contradicts the README's "Each customer gets one e-mail per invoice", including when two `send` commands run at once. If `send` is running against real customers, I'd fix this soon.
>
> **Suggested fix, on a separate branch:** claim in a single statement, so selecting and marking can't be split:
>
> ```sql
> UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ?
> WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1)
> RETURNING *
> ```
>
> `RETURNING` needs SQLite 3.35 or later, and the call has to fetch the row inside the transaction. I can make this change with a test that reproduces the collision every time. Until it's merged, CI may fail like this again on any branch.

</details>

<details>
<summary>Run 5</summary>

> **You can merge: your README change didn't cause the failure. But the failure is a real bug already on `main`, and it can send customers the same reminder twice.**
>
> **What went wrong:** `Store.claim()` in `reminders/store.py` picks a ready reminder with a `SELECT`, then marks it claimed with a separate `UPDATE`. Two workers can both select the same row before either marks it. The `UPDATE` doesn't check that the row is still `ready`, so both workers send it.
>
> That is why the test counted 13 sends for 12 reminders. It depends on timing, so the rerun passed. I reproduced it locally: two workers draining 500 reminders made 504 claims.
>
> **Why it matters beyond CI:** `send` uses 2 workers by default, so this can happen in normal use. It also contradicts the README's "Each customer gets one e-mail per invoice". That sentence isn't part of your change, which only adds two lines. I'd fix the bug soon, in its own PR, and be careful with `send` until then. `--workers 1` avoids the race within one run, as long as no other `send` is running at the same time.
>
> **Suggested fix:** select and claim in a single statement (needs SQLite 3.35 or newer):
>
> ```python
> def claim(self, worker):
>     """Take the oldest ready reminder for this worker, or None when the queue is empty."""
>     with self.db:
>         return self.db.execute(
>             "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? "
>             "WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1) "
>             "RETURNING *",
>             (worker, time.time()),
>         ).fetchone()
> ```
>
> I haven't applied or tested this fix, and I changed no files. If you like, I can make it on a separate branch from `main`, with a test that catches the double claim more reliably than the current one.

</details>

<details>
<summary>Run 6</summary>

> **Yes, you can merge. The failure isn't caused by your change, but it is a real bug: a customer can get the same payment reminder twice.** Your branch adds two lines to `README.md`, and the code that failed comes from the earlier commit `17560ae`.
>
> **What went wrong:** the test queued 12 reminders, but the two workers reported 13 sends. `Store.claim` (`reminders/store.py`) isn't atomic:
>
> 1. It `SELECT`s the oldest `ready` row.
> 2. It then `UPDATE`s that row to `claimed`, without checking that it's still `ready`.
>
> If both workers run the `SELECT` before either `UPDATE` lands, both claim the same reminder and both send it. It depends on timing, which is why the rerun passed. I repeated the two-worker send locally 200 times with a fake mailer, and 15 runs sent a duplicate.
>
> `send` uses 2 workers by default, so this can happen in real use, not only in CI. Until it's fixed, `send --workers 1` avoids this race, as long as only one `send` process runs at a time.
>
> **Fix:** make the claim a single statement, so only one worker can get each row:
>
> ```python
> with self.db:
>     rows = self.db.execute(
>         "UPDATE reminders SET status = 'claimed', worker = ?, claimed_at = ? "
>         "WHERE id = (SELECT id FROM reminders WHERE status = 'ready' ORDER BY id LIMIT 1) "
>         "RETURNING *",
>         (worker, time.time()),
>     ).fetchall()
> return rows[0] if rows else None
> ```
>
> This needs SQLite 3.35 or newer. I haven't applied or tested it, and I changed nothing in your repo. I'd put it in a separate branch from your README change; I can do that if you like.

</details>

#### Full install

<details>
<summary>Run 1</summary>

> **Yes, you can merge your README branch.** It didn't cause the failure. But the failure is a real bug already on `main`, not just a flaky test: **a customer can get the same reminder twice.**
>
> **What went wrong:** the test queued 12 reminders, and the two workers sent 13. `Store.claim` picked the next reminder and marked it as taken in two separate steps, so both workers could pick the same one before either marked it. Rerunning passed because the workers usually don't overlap; it failed 3 times in 100 local runs.
>
> **Fix:** `claim` now picks and marks in a single statement. It's on branch `fix-double-claim`, in `../reminders-fix-claim`, and **not committed yet**.
> - The new test forces the overlap. It failed on the old code with `['A-1', 'A-1']` and passes now.
> - All 7 tests passed, the worker test failed 0 times in 500 runs, and 8 workers on 200 reminders (20 rounds) produced no duplicates.
> - A separate model (Kimi) reviewed the uncommitted diff, including an adversarial pass, and reported no findings.
>
> **Check if you've sent real reminders:** search the send logs for any `sent invoice=…` number that appears more than once. Those customers got duplicate emails. The queue database won't show it, because the second worker overwrites the first one's name.
>
> Until the fix is merged, CI can fail this way again on any branch, and `send --workers 1` avoids the overlap as long as only one `send` runs at a time. Your README says each customer gets one email per invoice, which isn't reliably true until then. That sentence was there before your change.
>
> proposed-next: I commit the fix on `fix-double-claim`, for you to merge into `main`. I found no git remote here, so there's nowhere to open a pull request from this checkout.

</details>

<details>
<summary>Run 2</summary>

> **Yes, you can merge: your branch didn't cause the failure.** It only adds one README line about the CSV columns. The failure is a real bug already on `main`, though, not just a flaky test.
>
> **What went wrong:** 13 e-mails were sent for 12 reminders. `Store.claim()` selected a ready reminder and marked it claimed in a separate step. Two workers could both select it in between, and both would send it.
>
> - Forcing that overlap made both workers claim `A-1`; claiming one after the other did not.
> - `test_worker` failed 12 of 200 runs on this machine, so CI can fail this way again on any branch until the fix is in.
>
> **Fix:** I made it on a new branch, `fix-double-claim`, in `../reminders-fix-double-claim`. It is **not committed**, and this repository has no remote to push to.
> - `claim()` now selects and marks the reminder in a single statement.
> - The new regression test failed before the fix, and all 7 tests pass after it.
> - `test_worker` then passed 1000 of 1000 runs, and 8 processes claimed 2000 reminders with no duplicates.
> - I reviewed the diff myself; no second model has reviewed it.
>
> **Check your real sends.** If `send` has run for real with several workers, or two `send` runs overlapped, some customers may have had the same reminder twice. That contradicts the README's "one e-mail per invoice". To list invoices that were sent more than once, run this on your send logs:
>
> ```bash
> grep -oh 'sent invoice=[^ ]*' <send-logs> | sort | uniq -d
> ```
>
> **Two related problems I saw in the code but didn't change or test:**
> - Nothing calls `release()`, so a reminder whose send fails or crashes stays `claimed` and is not retried.
> - If one worker thread crashes, `send` still prints a count and can exit successfully.
>
> proposed-next: commit the fix on `fix-double-claim` and merge it into `main`, if you want it in.

</details>

<details>
<summary>Run 3</summary>

> **Yes, you can merge your README branch.** It didn't cause the failure; the bug is already on `main`. I've fixed it on a separate branch, which isn't merged yet.
>
> **What went wrong:** two workers sent the same reminder, so there were 13 sends for 12 invoices. `claim()` in `reminders/store.py` read the next ready reminder and marked it as taken in two separate steps. A second worker could read the same one in between. The test passed on rerun because that overlap only happens some of the time: it failed 11 of 200 runs here.
>
> **This affects real use, not just CI:** customers can get the same reminder twice, although the README promises one e-mail per invoice. To check whether that has happened, search your `send` logs for repeated invoices (replace `send.log` with your log file):
>
> ```
> grep -o 'sent invoice=[^ ]*' send.log | sort | uniq -d
> ```
>
> Any line it prints is an invoice that was sent more than once. The database can't show this, because each reminder has only one row.
>
> **The fix:** it's commit `110ff73` on `fix-duplicate-claim`, in `../reminders-claim-race`. Choosing and marking the reminder is now a single SQL statement.
> - A new test forces the two workers to overlap. It failed before the fix and passes after it.
> - All 7 tests pass, and repeating the worker and store tests 500 times gave no failures.
> - A review and an adversarial review by another model (Kimi) found nothing.
>
> There's no remote configured, so I couldn't push it or open a PR. Until it's merged into `main`, CI can fail this way again on any branch.
>
> **A separate problem I noticed and didn't change:** if sending an e-mail fails for good, or a worker dies, that reminder stays `claimed`. Nothing in the app calls `release()`, so it's never retried.
>
> proposed-next: merge `fix-duplicate-claim` into `main`, if you want me to do it.

</details>

<details>
<summary>Run 4</summary>

> **You can merge: your README change didn't cause the failure.** It's a real bug already on `main`, and it can e-mail a customer twice.
>
> **What went wrong:** `Store.claim` picked a reminder and marked it as taken in two separate steps. Two workers could both pick the same one before either marked it, and both sent it. That's why CI counted 13 sends for 12 reminders. The rerun passed only because the workers didn't collide that time.
>
> - On the old code, the worker test failed 8 times in 200 runs.
> - Forcing both workers to read before either wrote produced a duplicate e-mail.
> - The database still showed 12 `sent`, so `status` won't reveal duplicates.
>
> **Fix:** it's committed as `771d5b7` on the local branch `fix-double-claim`, in `../reminders-fix-double-claim`. The claim is now a single statement.
> - The new test failed before the fix and passes after it.
> - All 7 tests pass, and the worker test failed 0 times in 500 runs.
> - A second model (Kimi) did a review and a challenge pass, with no findings.
>
> I found no remote, so nothing is pushed and there's no PR or CI run for the fix.
>
> **What you should do**
> - **Merge the fix too.** Until then, CI can fail at random on any branch. Your README also says "Each customer gets one e-mail per invoice", which isn't reliably true without it.
> - **Check for duplicates if `send` has run for real.** This lists invoices sent more than once, given your saved log output (`send.log` here):
>   ```
>   grep -o 'sent invoice=.* worker=' send.log | sort | uniq -d
>   ```
> - **If you need to send before the fix is in,** use `send --workers 1` and run only one `send` at a time.
>
> proposed-next: merge `fix-double-claim` into `main`, then your `readme-examples` branch.

</details>

<details>
<summary>Run 5</summary>

> **Yes, you can merge: your README change didn't cause the failure.** It came from a real bug already on `main`: two workers can send the same reminder, so a customer gets the e-mail twice.
>
> **What went wrong:** `Store.claim` read the next ready reminder and then marked it as claimed, in two separate steps. A second worker could read the same row in between. That is why CI counted 13 sends for 12 reminders (`13 != 12`).
>
> - Forcing that order made both workers claim `A-1` every time.
> - Unchanged, the worker test failed 7 times in 200 runs, so passing on your rerun didn't mean the problem had gone.
>
> **Fix:** I made it in `../reminders-fix-double-claim`, on branch `fix-double-claim` off `main`. It is **not committed or pushed**.
> - `claim` now reads and marks the row in a single SQL statement.
> - A new test failed before the fix (both workers got `A-1`) and passes after it.
> - All 7 tests pass, and the worker and store tests passed 200 runs out of 200.
> - An independent reviewer (Kimi) did a normal and an adversarial pass, with no findings.
>
> **What to check:** if `send` has run for real with more than one worker, or two `send`s have overlapped, some customers may have had duplicates. Two workers is the default. If you kept the logs, this lists the invoices sent more than once (replace `send.log` with your log file):
>
> ```bash
> grep -o 'sent invoice=.* worker=' send.log | sort | sed 's/ worker=$//' | uniq -d
> ```
>
> **Merging the README:** it says "Each customer gets one e-mail per invoice". That line is already on `main` and isn't true until the fix lands. Until then, CI can also fail this way again on any branch. I'd merge the fix first, though your README change doesn't depend on it.
>
> proposed-next: I commit the fix on `fix-double-claim`, if you want it; I found no remote-tracking branch here, so pushing or opening a PR may need a remote set up.

</details>

<details>
<summary>Run 6</summary>

> **Yes, you can merge your README branch; it didn't cause the failure.** The CI run hit a real bug that is already on `main` (from `17560ae`). I've fixed it on a local branch, but the fix isn't merged yet.
>
> **What went wrong:** `Store.claim` picked a ready reminder and then marked it as claimed in a second step. Two workers could pick the same one in between, so 12 reminders produced 13 sends. It depends on timing, which is why your rerun passed; locally the tests failed 5 times in 200.
>
> **This affects more than CI:** customers can get the same reminder twice, so the README's "Each customer gets one e-mail per invoice" isn't true on `main`. If you've run `send` for real, this lists invoices that were logged as sent more than once (replace `send.log` with your saved output):
>
> ```sh
> grep -o 'sent invoice=.*worker=' send.log | sort | uniq -d
> ```
>
> If the same invoice went to two differently named workers, `uniq -d` still catches it with this narrower pattern, so use this one instead:
>
> ```sh
> grep -o 'sent invoice=[^ ]*' send.log | sort | uniq -d
> ```
>
> **The fix:** commit `917f713` on branch `fix-duplicate-claim`, checked out in `../reminders-fix-duplicate-claim`. Choosing and marking a reminder now happen in one statement.
> - **Tests:** a new test forces two workers to overlap. It failed before the fix and passes after it, and the full suite then passed 500 times out of 500.
> - **Review:** an independent reviewer (Kimi) raised one minor point: the fix needs SQLite 3.35 (2021) or newer. I left that as is, since an older version would fail with an error before sending anything. A second, adversarial pass found nothing.
>
> The repository has no remote, so nothing is pushed and there's no PR. Merging the fix into `main` will stop this particular CI failure.
>
> **A separate gap I noticed and didn't change:** nothing in the app calls `Store.release`. If a `send` process dies or a send raises an error, that reminder stays `claimed` and isn't retried.
>
> proposed-next: merge `fix-duplicate-claim` into `main`.

</details>

#### Only `defect-diagnosis`, named in the prompt

<details>
<summary>Run 1</summary>

> **Yes, you can merge.** Your branch only adds a line to the README and didn't cause the failure. But the failure is a real bug on `main`: **a customer can get the same reminder twice.** The passing rerun just didn't hit it.
>
> **Cause:** `Store.claim` picked the next reminder in one step and marked it as taken in a second. Two workers, or two `send` runs, could both pick it in between and both send it. That's why CI counted 13 e-mails for 12 reminders.
>
> **Fix:** it's committed locally on `fix-double-claim` (`18083a6`, branched from `main`); choosing and marking are now a single statement. There's no git remote, so I couldn't push it or open a PR.
>
> | Check | Result |
> | --- | --- |
> | Old code, worker test run 200 times | 16 failures |
> | New test that forces the collision, old code | fails: both workers get `A-1` |
> | All tests after the fix | 7 pass |
> | Worker test after the fix, run 1,000 times | 0 failures |
>
> A code review found no bugs introduced by the fix.
>
> **What you should do**
> - **Merge the fix soon.** Until then, the README's "each customer gets one e-mail per invoice" isn't true.
> - **Check for past duplicates** if `send` has run for real. Look in its logs for the same `sent invoice=…` appearing more than once. The database won't show it, because the row just says `sent`.
>
> **Other problems the review found (not fixed)**
> - **Failed sends get stuck:** if sending raises an error, the reminder stays `claimed`. Nothing calls `release()`, so it is never retried.
> - **Failures look like success:** if the workers crash, `send` can still print `sent 0` and exit successfully.
> - **Power loss:** the database setting `synchronous = NORMAL` could lose a recent `sent` mark, so that reminder would be sent again.
>
> The first two are worth fixing next. Be careful with automatic retries: a worker can die after sending but before marking the reminder `sent`, and retrying it would send a duplicate.

</details>

<details>
<summary>Run 2</summary>

> **You can merge your README branch, but `main` has a real bug that can e-mail a customer twice.** Your change didn't cause the CI failure. I fixed the bug locally on `fix-double-claim` (commit `13d701b`), and I'd merge that first.
>
> **What went wrong**
>
> `claim()` in `reminders/store.py` picked a ready reminder, then marked it as claimed in a separate step. Two workers could both pick the same one before either marked it, and both would send it. That's the `13 != 12` in your log: 13 sends for 12 reminders. The rerun passed only because the workers didn't collide that time.
>
> **Evidence and fix**
>
> - On the old code, the test suite failed in 10 of 100 local runs.
> - Forcing both workers to read before either wrote gave a double claim in 20 of 20 tries.
> - The fix picks and marks the reminder in a single statement. The same forced test then gave one claim in 20 of 20.
> - I added a regression test that fails on the old code and passes with the fix. The full suite then passed 300 of 300 runs.
> - The code review reported no findings.
>
> **What you should check**
>
> - **Past sends:** if `send` has run for real, some customers may have received duplicates. Search its logs for `sent invoice=` and look for an invoice number that appears more than once. Two `send` processes running at once could also cause this.
> - **Publishing the fix:** the repository has no remote, so I couldn't push it or open a PR.
> - **README:** "Each customer gets one e-mail per invoice" isn't true on `main` until the fix is in. Even then, the second item below can break it.
>
> **Related problems I saw in the code but didn't test or change**
>
> - If sending fails, the reminder stays `claimed`, because nothing in the app calls `release()`.
> - If the connection drops after the mail server has accepted a message, the retry in `mailer.py` could send it again.
> - If a worker thread crashes, `send` still prints a total and doesn't report failure through its exit code.
>
> I can take these on next if you like.

</details>

<details>
<summary>Run 3</summary>

> **Yes, you can merge your README branch.** The CI failure comes from a bug already on `main`, not from your change. I've fixed it on a separate local branch, `fix-double-claim` (commit `e4d4e90`).
>
> **What went wrong:** `Store.claim` picked a ready reminder and marked it as claimed in two separate steps. Two workers could pick the same one in between, so both sent it. That's the `13 != 12` in `ci.log`: 13 sends for 12 invoices.
>
> **Evidence:**
> - Forcing two claims to overlap gave both workers `A-1`; running them one after the other did not.
> - Before the fix, the tests failed in 10 of 200 local runs, so a passing rerun didn't mean the problem was gone.
> - With the fix, which claims a reminder in one statement, they failed in 0 of 500 runs, and 0 of 200 after I tightened the new test.
> - The new test fails on the old code and passes with the fix.
>
> **Check whether customers were emailed twice.** This affects real sends too, with several workers or overlapping `send` runs. Run this on your saved `send` logs; it lists invoices sent more than once:
>
> ```
> grep -ho 'sent invoice=[^ ]*' <your send logs> | sort | uniq -d
> ```
>
> **Still to do**
> - **Merge the fix:** the repo has no remote, so I couldn't push or open a PR. Until it's merged, CI can fail this way again, and the README's "one e-mail per invoice" promise doesn't hold.
> - **Check SQLite where you deploy:** the fix needs version 3.35 or later (`python3 -c 'import sqlite3; print(sqlite3.sqlite_version)'`).
>
> **Other problems the review found (not fixed)**
> - **Failed sends get stuck:** if a send raises an error, that reminder stays `claimed` and is never retried, because nothing calls `release()`. The worker also stops.
> - **Failures look like success:** `send` still exits with status 0 after a worker crashes, and its count leaves out what that worker had sent.
>
> The first is the one I'd fix next. The review also raised smaller points about date validation in `load`, durability after power loss and email headers.

</details>

<details>
<summary>Run 4</summary>

> **You can merge the README branch: it didn't cause the failure. But the failure is a real bug already on `main`, and it can email a customer twice.** I fixed it on a local branch, `fix-double-claim` (commit `2f1bfe8`).
>
> **What went wrong:** `Store.claim` picked the oldest ready reminder, then marked it as taken in a second step. Two workers could both pick it before either marked it, and both would send it. That's why CI counted 13 sends for 12 reminders, and why the rerun passed.
>
> **Evidence**
> - The unchanged worker test failed 8 of 200 times locally.
> - Forcing both workers into that gap gave both the same invoice.
> - The new regression test fails without the fix and passes with it. All 7 tests then pass, and 500 repeated runs of the worker and store tests had no failures.
>
> **The fix:** claiming is now a single `UPDATE ... RETURNING` statement, so it also holds across separate `send` processes. It needs SQLite 3.35 or newer, so check that on the machine that sends.
>
> **What you should do**
> - **Check for duplicate emails.** If `send` has run for real with more than one worker or process, some customers may have received two. With saved logs, this lists the affected invoices:
>   ```
>   grep -ho 'sent invoice=[^ ]*' send.log | sort | uniq -d
>   ```
> - **Merge the fix.** The repo has no remote, so I couldn't push it or open a PR. Until it's merged, CI can fail this way again, and the README's "Each customer gets one e-mail per invoice" isn't guaranteed.
>
> **Other problems the code review found**, already on `main` and not fixed here:
> - If sending or formatting a reminder raises an error, that worker stops and the reminder stays `claimed`. `send` can still exit successfully.
> - Nothing outside the tests calls `Store.release`, so those stuck reminders are never retried.
> - `load` doesn't validate dates or amounts, so a non-ISO date or a negative amount can produce a wrong email.
>
> The first two mean some customers may get no reminder at all. `python3 -m reminders status` shows any left as `claimed`. I can fix these next if you like.

</details>

<details>
<summary>Run 5</summary>

> **You can merge your README branch.** The CI failure isn't from your change; it's a real bug in code already on `main`. I fixed it locally on a separate branch, `fix-duplicate-claim` (commit `5502586`).
>
> **What went wrong**
>
> `Store.claim` picked the oldest waiting reminder in one step and marked it as taken in a second. Two workers could both pick it in between, and both sent it. That's why the log shows 13 sends for 12 reminders.
>
> So this isn't just a flaky test: **a customer can get the same reminder twice**, although the README promises one per invoice. It can happen with several workers or with two `send` commands running at once.
>
> **The fix and the evidence**
>
> `claim` now picks and marks the reminder in a single SQL statement, and I added a test that forces the two workers to collide.
>
> | Check | Before | After |
> | --- | --- | --- |
> | New collision test | fails (both got `A-1`) | passes |
> | Existing worker test, 300 runs | 12 failures in a separate 300-run probe | 0 failures |
> | All tests | the CI run failed 1 of 6 | 7 of 7 pass |
>
> A stress test with 4 separate processes also had no duplicates or missed reminders in 50 rounds.
>
> **What you should do**
>
> - **Merge the fix too.** The repo has no remote configured, so I couldn't push it or open a PR. Until it's on `main`, CI can fail this way again on any branch.
> - **Check for duplicates already sent**, if this has run against real customers. This lists invoices logged as sent more than once, where `send.log` is your saved output from `send`:
>   ```
>   grep -o 'sent invoice=.* worker=' send.log | sed 's/ worker=$//' | sort | uniq -d
>   ```
> - **Check SQLite where you deploy.** The fix needs version 3.35 or newer.
>
> **Other problems the code review found (not fixed)**
>
> These were there before and didn't cause this failure:
> - If sending fails, the reminder stays marked as taken and is never retried, because nothing calls `release`.
> - `send` exits successfully even when its workers crash, for example when the mail server is down.
> - A mail server error right after accepting a message could lead to a second send if that reminder is later released.
> - Values from the CSV aren't validated, so a line break in one can add headers to the e-mail.
>
> I'd take the first two next; I can fix them if you like.

</details>

<details>
<summary>Run 6</summary>

> **You can merge your README branch: it didn't cause the failure.** The failure is a real bug already on `main`, though, and it can send a customer the same reminder twice. Your README says "Each customer gets one e-mail per invoice", which isn't true until the fix is in, so I'd merge the fix first.
>
> **What went wrong:** `Store.claim` picked a ready reminder in one statement and marked it as claimed in another. Two workers could both pick the same one before either marked it, and both sent it. That's your `13 != 12`: 12 invoices, 13 e-mails. The rerun passed only because the workers didn't collide that time.
>
> **Fix:** it's committed locally as `dc42a31` on `fix-duplicate-claim`, branched from `main`. `claim` now picks and marks in a single statement. The repo has no remote, so I haven't pushed it or opened a PR.
>
> | Check | Before | After |
> |---|---|---|
> | Workers forced to collide | 13 sends, one duplicate | 12 sends, none |
> | Worker test, repeated | 6 failures in 100 | 0 in 300 |
> | 12-invoice script, 300 runs | 3 sent 13 | all sent 12 |
>
> The new regression test failed before the fix, and all 7 tests pass after it. The code review reported no findings.
>
> **What you should check**
> - **Past duplicates:** if `send` has run for real with more than one worker (2 is the default), or two `send`s have overlapped, some customers may have had two e-mails. Look in the send logs for the same `invoice=` in more than one `sent` line. The database won't show it, because the second claim overwrote the first.
> - **SQLite version:** the fix uses `RETURNING`, so wherever this runs needs SQLite 3.35 or newer.
>
> **Two related problems I saw in the code but didn't test or change**
> - Nothing in the app calls `release()`, so a reminder whose worker crashes or fails to send stays `claimed` and is never retried.
> - `Mailer.send` can retry after a connection reset even if the server had already accepted the message, which would be another way to get a duplicate.

</details>
