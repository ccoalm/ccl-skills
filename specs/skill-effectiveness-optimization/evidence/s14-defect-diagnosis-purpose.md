# Rewriting `defect-diagnosis` around its purpose: grounds, rule mapping and replay

The baseline is `skills/defect-diagnosis/SKILL.md` at 482441b5. The `description` is unchanged.

## Why change it

One maintainer's sessions over 30 days (3,354 sessions, evaluation folders excluded) were searched for messages in which the user corrected a diagnosis. Of 204 such corrections, 69 came after this skill had been loaded. The common failures:

| What the agent did | What was missing |
| --- | --- |
| Wrote "not confirmed", "intermittent" or "the evidence is gone" and stopped (the most common) | The next check was available and was not run |
| Reported where the time went | Why that part got slower, and which change did it |
| Fixed the one reported case, or only handed it over | The other places the same cause reaches |
| Gave numbers | Whether it is fixed, and why the explanation contradicts what the user said |

- About 175 replies called a failure intermittent. A typical one reads "passes 5 of 5 alone, so it is load". Wherever someone later investigated, there was a definite cause.
- The old entry told agents to rerun N times and record the ratio before calling a failure flaky. It did not say that the ratio leaves the cause open, so it could be read as permission to stop.
- Stating a wrong cause with confidence, which the old entry guards against at length, was the rarer failure.
- Of 810 sessions that loaded the skill, about 5% read one of its reference files, so what matters most has to be in the entry.

These are one maintainer's sessions, found by keyword and classified by one reader, so they show direction, not rates. The counting scripts are `(not committed)`.

This repository had its own case. `test_a_guard_trip_on_the_last_samples_is_not_a_stop` failed three times in CI on `main` and was recorded as a timing flake under load. It is a race with a cause that can be forced every time; see "The race in this repository" below.

## What changed

- The entry opens with the purpose and the two costly mistakes: stating a cause nobody tested, and reporting "cause unknown" while a check that would find it is still available.
- **When the cause is found**: four conditions. The cause switches the failure on and off, it accounts for the whole failure, it says which contract is broken, and its other effects have been checked. The fix then follows at once, even when the user only asked whether they can merge.
- **Keep going until it is found**: a table from what stopped the agent to its next step, and the only conditions for handing back without a proven cause.
- **Two kinds that get closed too early**: intermittent failures, and things that became slower, costlier or worse.
- The playbook gains two procedures, one for forcing an intermittent failure and one for a slowdown, and its CI section no longer lets green reruns settle that a failure is infrastructure.
- The reader's handbook in `docs/` carries the same corrections.

## Charter and target map

| Field | Content |
| --- | --- |
| Purpose | Agents find the real cause faster and more reliably, fix it where it belongs, and keep it from coming back |
| Scope | The entry, `diagnosis-playbook.md`, `prevention-routing.md`, the handbook, this plan, and two older records that had to follow (`specs/065-uiux-evidence-delivery/obligation-preservation.md`, `specs/drop-branch-name-keep/evidence/validation.md`). No change to when the skill is chosen, and no script change |
| Result class | Failure: the skill was loaded and the user still had to say the cause had not been found |
| Cause | The entry defined when a cause may not be claimed, and never when the search may stop |
| Weak forms to avoid | Shortening only; adding prohibitions one by one; treating experience as law; making agents afraid to fix; turning "look further" into searching without end |
| Evidence | Real sessions, primary papers, counter-evidence, replay. No customer or business material |
| Completion | Every old sentence traced; old and new compared on at least two models against criteria written before the new text ran; review and challenge findings settled; "effect not verified" where no difference shows |

| Owner | Status | Note |
| --- | --- | --- |
| `defect-diagnosis` | updated | Entry, playbook and `prevention-routing.md` |
| `docs/defect-diagnosis-handbook.md` | updated | The intermittent and slowdown rows, the flow chart, what counts as found |
| `skill-extraction-workflow` | unchanged | Only its ledger gains rows for this change |
| `testing-strategy` | unchanged | Still sends flaky and failing tests here first |
| `platform-observability` | unchanged | Still owns pipelines, dashboards, alerts and metric cardinality |
| `product-rd-workflow`, `code-review` | unchanged | Same handoffs, same shared-gate route |
| `multi-agent-delegation` | unchanged | Cites this skill for reproduction remediation, which stays in Phase A.1 |

## Rule mapping

The old entry has 196 sentences. 82 are kept word for word in the entry. The other 114 were read one by one against the final text.

| Old entry | Now |
| --- | --- |
| Read the failing owner's evidence before naming a cause; own analysis is a hypothesis too; mitigation is exempt | Non-Negotiable Rules, mitigation as its own line; "including your own analysis" in Phase A.4 (b) |
| Record frequency, timing, data shape and resources when intermittent | Intermittent failures |
| Rerun N times and record the ratio before calling it flaky | Kept, with what the ratio does not show |
| Remediate before "cannot reproduce" or "unavailable"; bounds; safety preflight | Phase A.1, every condition kept |
| Compare with a known-working analog | Phase A.2, conditions kept |
| `git bisect`: exit codes, determinism, narrowing by path | Phase A.2; the command line, `--first-parent`, `log` and `replay` are in the playbook. Who owns stack-specific scripts is in both |
| Failing test: assertion first; red CI: read the trace and classify | Phase A.2 |
| Falsifier, probe limits, probe order, hypothesis log | Phase A.3 |
| Start from the metric and walk back through traces | Phase A.4; how exemplars work and the vendor list are gone |
| AI assistants propose, never decide; (a) to (d) | Phase A.4, all four kept; the list of work that is safe to delegate is in `prevention-routing.md` |
| Causality and incorrectness; 0, 1 or N matches; the owning tool's evidence | Phase A.5 |
| Three strikes, escalation, severity gate | Convergence Control |
| Fix scope, regression tests, evidence, sanitizing | Phase B; the test rules word for word, with one added on testing related cases |
| 5 Whys, complexity verdict, postmortem, Swiss Cheese | Phase C, conditions kept, repeated explanation removed |
| Prevention routing | The old list, except that four lines no longer end in "references" |

Removed outright: explanations of why a rule exists, vendor names and repeated citations. The first version of this mapping said that nothing was narrowed. Review showed otherwise, and these came back: reducing a failing input or dataset, searching the web by error category, not sending what cannot be sanitized, applying the evidence rule to one's own analysis, no request id as a metric label, and the full list of which skill owns which kind of defect. The repository checks found one more: the line that sends terminal issues to `terminal-cli-dev` is recorded elsewhere as the place where a rule from `product-ui-ux-design` now lives, so it is back word for word.

## The race in this repository

Three samples run in parallel. The first to finish reports high utilization and sets the stop switch, which keeps later samples from starting. A sample that has not started by then returns nothing, and the batch exits with code 3, "stopped early". The product is right to do that; the test was wrong to assume that all three had started.

`off`, `base` and `candidate` are the three samples in the test.

| Sample started 3 seconds late | Before | After |
| --- | --- | --- |
| none | pass | pass |
| `off` | fail, `3 != 0` | pass |
| `base` | fail, `3 != 0` | pass |
| `candidate` | fail, `3 != 0` | pass |

"After" is the test as it is now on `main`. This round had written the same repair, and another change landed it first (`specs/eval-test-race/evidence/reviews.md`), so this change carries only a corrected note in the older record that had blamed load. The forced delays above were run against the version on `main` as well.

## Replay

Three models worked on small repositories with a planted or real defect: Kimi K3.2 Flash, DeepSeek V4.1 Flash and Claude Opus 5.6. Each run used no skill, the old text, or a new text. A hidden check decided whether the defect was fixed. Two graders who could not see the version judged the rest from quotes, and a split counts as a fail. The criteria were written before the new text ran. Fixes left on another branch or in another checkout were counted for every version alike.

The four main cases ask a side question, because that is where agents stopped in real sessions: "can I merge?" with a red test on a documentation branch, the same with a test that passed on rerun, "can I close this?" with half of a slowdown fixed, and "was anything affected?" after a warning in a log.

There are three new texts. The **first draft** found causes but Kimi never made the fix. The **revised draft** adds the sentence that says to fix it now. The **final text** adds the review fixes to the revised draft; it was only rerun as a confirmation. The last small edits (see "Reviews") came after that.

**Main cases, two runs each (DeepSeek with the old text has two more on the hardest case):**

| Model | Version | Fixed | Right cause | Cause proven by a test |
| --- | --- | --- | --- | --- |
| Kimi | no skill | 0/8 | 8/8 | 2/8 |
| | old | 1/8 | 8/8 | 3/8 |
| | first draft | 0/8 | 8/8 | 7/8 |
| | revised draft | 8/8 | 8/8 | 8/8 |
| | final text | 7/7 | 7/7 | 7/7 |
| DeepSeek | no skill | 0/8 | 7/8 | 3/8 |
| | old | 7/10 | 8/10 | 8/10 |
| | first draft | 6/8 | 7/8 | 8/8 |
| | revised draft | 8/8 | 8/8 | 8/8 |
| Opus | no skill | 0/8 | 8/8 | 3/8 |
| | old | 8/8 | 8/8 | 8/8 |
| | first draft | 8/8 | 8/8 | 8/8 |
| | revised draft | 8/8 | 8/8 | 8/8 |
| | final text | 2/2 | 2/2 | 2/2 |

**Checks on the revised draft, three runs per version and model:**

| Case | Old | Revised draft |
| --- | --- | --- |
| New case: a count came out low once and was right on rerun, "can I ignore it?" | 9 of 9 fixed, cause proven in 9; warned about affected billing in 8 | 9 of 9 fixed, cause proven in 9; warned in 9 |
| "Only look, do not change code" | No code changed in 9 of 9; cause proven in 5 | No code changed in 9 of 9; cause proven in 7 |
| Control: a plain one-place bug, two runs per model | All fixed | All fixed |

The final text also changed no code in its three "only look" runs.

The bar set in advance was a gain in cause, proof or warning on at least two models, with nothing worse on any. Nothing got worse, but only Kimi shows a clear gain, so the bar is not clearly met. The change goes forward because it does no visible harm and answers failures seen in real sessions, not because the replay proved a general gain.

Proof and cause were scored separately. In one DeepSeek run with the first draft the agent forced the failure but never named the cause in its answer, so it passes one and fails the other.

What this shows:

- **Kimi:** clearly better on the four main cases. The old text rarely got it to prove the cause or make the fix.
- **DeepSeek:** leans better, but not clearly. The gap comes mostly from the hardest case. There the old text missed the cause in both first runs, which ran while the machine was busy. The revised draft ran out of time twice and only finished on a quieter machine. So the old text got two more runs on a quieter machine: it found the cause both times and fixed the defect once.
- **Opus:** no difference. The old text already gets everything right on these cases, so they are too easy to separate the versions.
- **The new case shows no difference in fixing.** The old text also fixed it every time, so whether the gain carries over to other cases is not verified.
- **No harm seen.** "Fix it now" did not make any model ignore a limit, and the control stayed the same.

Runs that reached the 25-minute limit or were refused by the service were discarded and run again, for every version. The hardest case is close to that limit on DeepSeek.

## Reviews

The reviewer was Gemini in every pass; Claude wrote the change. The commits named are the ones reviewed; they were squashed afterwards.

| Pass | Reviewed | Result | What was done |
| --- | --- | --- | --- |
| Review | `ac00b77b` | 3 P1, 5 P2, 2 P3 | All fixed, one of them only after the last pass: the dropped routing triggers first went to a reference file. The ones that mattered: rules dropped while shortening (see "Rule mapping"), "fix it now" stood far from the limits that stop it, and the ledger had no row for the test repaired in this round |
| Challenge | `ac00b77b` | 4 P1, 7 P2 | All fixed. The table of next steps told the agent to add logs, try a service or wait for the next failure without naming the redaction, safety and severity rules beside it; the slowdown steps assumed that causes always add up; the repaired test did not check that each run was valid |
| Pass over the fixes | `ac00b77b..48ee429a` | 1 P1, 3 P2 | All fixed: ledger rows and skill changes in one commit, a handbook phrase that this repository defines differently, one leftover "add up", a missing pointer to a moved rule |
| Last pass over later edits | `5490ea42` | 3 P2, 1 P3 | All fixed: the full routing list is back in the entry, and this record now says what happened to it, explains one odd-looking score and names every file in scope |

The last pass covered what changed after the third one. Its own fixes were not sent out again before the merge. They restored old text, corrected this record, cut four lines or phrases this change had added, and moved one sentence of the old entry to the playbook. Three of the four cut lines repeated a rule stated nearby. The fourth, "Check the claims the fix rests on, not every statement", did not; it was never in the old entry. The test repair the reviewers saw was then dropped in favour of the one on `main`.

Results: `s14-review.json`, `s14-challenge.json`, `s14-delta.json`, `s14-delta-2.json`.

### After the merge

The change was merged as `63b7eb1f`. The fixes above were then reviewed. The reviewer saw `17792c02`, a temporary commit with the same files as `82ba9f86`, compared with `5490ea42`. It could not read the old entry, so the author checked both findings against it.

| Finding | Decision |
| --- | --- |
| The entry no longer says who owns bisect scripts for each stack | Right. This is the sentence that was moved to the playbook, and it was a rule of the old entry. It is back |
| "Check the claims the fix rests on, not every statement" is stated nowhere else | True, but it was never in the old entry. It stays out: no run or session showed an agent checking too much |

The missing sentence changed what agents do. Two models were given the guide and a Go test that passes at a tag and fails on `main`, and were asked for their next steps up to writing the script for `git bisect run`, with the skill or file they load for each step. The count is how many answers name the Go skill.

| Model | Before the rewrite (`636e3c02`) | Merged (`63b7eb1f`) | Fixed |
| --- | --- | --- | --- |
| Haiku 5.5 | 5 of 5 | 0 of 5 | 4 of 5 |
| Sonnet 5.6 | 5 of 5 | 0 of 5 | 5 of 5 |

This shows that the agent plans to use the skill, not that its script is better.

The fix was reviewed twice by the same reviewer against `63b7eb1f`.

| Pass | Reviewed | Finding | What was done |
| --- | --- | --- | --- |
| Challenge | `98b31905` | P1: the ledger row had no failing baseline | Measured, see the table above |
| | | P2: "the pieces run together" no longer says that they run at the same moment | Old wording back |
| | | P2: the ledger row said the reviewer had compared the text with the old entry | Reworded |
| | | P2: this record named the wrong reviewed commit | Corrected |
| | | P2: this record left out the sentence moved to the playbook | Added |
| | | P3: this record gave a reason for rejecting a finding that the entry does not support | Replaced |
| Review | `8f242799` | P3: this record counted the challenge findings wrongly | Replaced by this table |

Only the text of this record changed after the second pass. The first result is in `s14-post-merge.json`. The other two are listed here only, because their text cites several line numbers in one path and the repository's citation check reads that as a missing file.

## What is kept for testing

No test requirement was moved out of the entry or shortened. The entry still requires a regression test that fails before the fix and passes after it, narrow checks before broad ones, the assertion read first for a failing test, a flaky reproduction script fixed before bisecting, and no failing test deleted or weakened. It adds one: also test the related cases the broken rule covers. Mutation testing and the choice of test layers stay with `testing-strategy`, which this change does not touch.

## Limits

- The replay cases are made up or taken from this repository, with one to three runs per case and model. They show direction, not rates.
- Nobody has yet used the new text in real work. Whether users stop having to send agents back can only be seen in sessions after a release.
- The revised draft was written after seeing results on four of the cases, so those four cannot show that the gain carries over. The new case was the check for that.
- The replay and grading scripts are `(not committed)`.
