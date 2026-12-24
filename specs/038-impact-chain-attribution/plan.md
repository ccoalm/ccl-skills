# 038: Which skill does a register row cover?

Status: **interim**, which means that a required step was still open: the last review and challenge. The record closed with the change implemented, all deterministic gates green, and the review budget used up. The change then landed through PR #30 with all six CI jobs green; the record was not updated.

The impact-chain gate (`skills/skill-extraction-workflow/scripts/impact-chain-gate.rb`) requires a row in the source register (`references/source-register.md` of the same skill) for every shared skill that a branch changes. The skill is called the *owner* of the change. A row *makes a claim* when it contains `behavioral-evidence:`, which states how the change was tested. Its *firing path* names the line or command where the changed rule takes effect. A register commit ends a *round*, and the gate judges each round on its own.

**Classification:** risk tags `shared-gate`, `release-ops` (the gate is a required check, so changing it changes the merge rules for the whole repository) and `security-review` (it decides whether an undeclared change can slip through). There was no dedicated security owner, so the independent adversarial review covered this; it is not claimed to equal a professional security audit.

## The three gaps

Earlier work had recorded three gaps and assumed one common cause. The first step here was to reproduce them on `origin/dev` 5146b3b:

| Case | Situation | Should be | Was |
| --- | --- | --- | --- |
| Control | One owner change with one complete row | pass | pass |
| Form 1 | A rebase or conflict puts the owner's file back to its old content, but the row stays | fail | **pass** |
| Form 2 | A row makes a faulty claim, and its evidence cites another file of the owner, such as a script, instead of its `SKILL.md`. The gate skipped such rows | fail | **pass** |
| Form 3, different owners | A branch merges its upstream branch, which changed another owner | pass | pass |
| Form 3, same owner | The same, and both branches changed the same owner | pass | **fail** |

The control matters. Twice while the tests were being written, a case failed because the fixture was broken. One failure was taken for a reproduced gap, the other for a gap that was already closed. If the control is not green, no other result counts.

The three forms turned out to have two causes:

- **Forms 1 and 2.** The gate found a row's owner by filtering the row's paths through the list of changed owners. If the owner was not in that list, the row was neither checked nor required.
- **Form 3.** The gate compares the first and last commit of a round. When the last commit is a merge, changes that came from upstream look like changes of this round. Their rows already exist in the base, so the author has no new row to offer. The gate refuses the round only for an owner that it also counts as changed by the branch as a whole, and that is the case exactly when both branches changed the same owner. If they did not, the gate passes, so the note in the register that a merge always fails was too broad.

## What was decided

### Forms 1 and 2: fixed

Only this part was released, and it only makes the gate stricter. Its rules apply to rows that were added in the round and are still in the register at HEAD.

- **Two separate questions.** First, which owner does this row name? Then, did that owner change? If not, the gate refuses with `impact_chain_row_vouches_for_unchanged_owner`. The plan expected this to catch misspelled names too. It does not, because the gate looks only for names it knows (next point).
- **An owner is recognized by name anywhere in a path.** The gate looks in the evidence cell for a known owner name followed by a slash (`(?<![\w-])<name>/`). The names are a closed list that the gate owns: the skills it covers, plus the names a renamed skill had before.
- **The wider matching applies only to rows that make a claim.** The register holds other tables with five columns, and rows without that marker are treated exactly as before.
- **A row that names several owners is refused** if it makes such a claim. Until then it was dropped with a warning.
- **The check also runs when only the register changed.** Without that, a restored owner left the gate with nothing to check.

Requiring every claim to cite a `SKILL.md` was considered and rejected. In the real register, 68 of 183 rows (37%) legitimately cite another file of the skill, such as a script. Another 108 named exactly one covered owner, and 7 named only skills outside the gate's list, which it must keep skipping.

### Form 3: not fixed; rebase instead of merging

**Decision by the risk owner on 2026-08-23: remove the exception that had been built for form 3.** The documented workaround stays: bring in the upstream branch by rebase.

The exception told the gate not to demand a row for changes that a merge brought in from a parent already on the base branch. To know that, it had to show that "this round wrote nothing of its own", and it did so by comparing text. Three reviews in a row found eight ways around it:

| Review | Ways around |
| --- | --- |
| r1 | Delete a rule in the merge; move a rule to another file; duplicate a rule |
| r2 | Take over only part of the upstream change; take over none of it; undo a deletion made upstream |
| r3 | Duplicate lines that cancel each other out when lines are counted; binary and file-mode changes, which a text comparison does not see |

The plan had set three reasons to stop:

- A review finds a way around the exception, and no limited fix can close it. Then the user decides, and the exception is not released.
- The stricter check turns out to judge changes that have already landed.
- This change can pass its own check only by exempting itself.

The first one had occurred. A rule of `skill-extraction-workflow` applied as well: the same kind of finding coming back in review after review is a sign that the design is wrong. Then the check should be based on an exact property that the gate owns, or the ability should be removed. That decision must be made by a risk owner who is independent of the proposer.

The two risks are not equal. Form 3 happens only when a branch and its upstream branch both change the same owner, and it then costs the author one rebase. The exception could silently accept an undeclared change to a shared skill, which is what forms 1 and 2 are about. About 140 lines and eight tests were removed.

**Anyone who reopens this must start from an exact property. Another comparison of text will not do.** One idea is to compute the clean three-way merge with `git merge-tree` and compare the owner's files with it. Git 2.50.1 supports that, but it needs evidence of its own and was deliberately not added to this change.

### Why names and not paths

An earlier version parsed the paths in the evidence cell. Four times in a row, someone found a way of writing a path that it did not recognize: `./skills/`, `/skills/`, a path with `@` or Unicode characters after the skill name, and `../../<owner>/`. Every time, the row was skipped before any check could refuse it. The cell is prose written by people, so the list of spellings has no end. All of these forms contain `<name>/`, which is what the gate now looks for.

The price is small. A URL that contains an owner name is read as that owner. Such a link usually points to that very skill, and then the match is right. It is wrong only when an unrelated site has a path segment equal to an owner name, and then the author sees a refusal with an explanation. That is better than a row that is silently never checked. On the real register, then at 189 rows, 122 named one owner, none named several, and 67 were skipped.

## Results

| Check | Result |
| --- | --- |
| Test suite, `test_impact_chain_round_attribution.sh` | all 12 cases pass; 7 of them fail on the old gate in `origin/dev`. Every case that expects a refusal also checks which refusal it is, because an exit code alone once hid a wrong reason |
| Old and new gate on real history, `test_impact_chain_gate_verdict_differential.sh` | all 64 merges (the test compares its list with Git's own and fails if one is missing), plus two generated cases, one of which the old gate refuses. 60 merges give the same answer. **4 are refused now, on purpose:** they added missing rows for owner changes that were already in their base, and in the diff that looks exactly like form 1. They are listed by name, and each exception covers only a change from accepted to refused with exactly the expected message, so it cannot hide a change in the other direction. A gate that accepts everything and one that refuses everything both fail this test |
| Regression suites | 30 suites, `test_check_ccl_regressions_full_ok` |
| The gate on this change's own rows | passes. Amending the round so that the cited sentence is reworded, or only the script is reverted, makes it fail with `impact_chain_firing_path_missing`. It has to be an amend: a new commit starts a new round and fails with `impact_chain_gate_missing`, which says nothing about this check |
| `check-ccl-skills.sh`, `make eval-routing` | clean; nothing blocking |

The gate judges only what a branch changes. Rows already in the register, including those four merges, are not judged again.

The comparison on real history needs the full Git history, so a job that runs this test has to check out with `fetch-depth: 0`. If a commit is missing, the test fails and names it. A review objected that a shallow clone would block every change. That was rejected: all six CI jobs of the time and `npm-publish.yml` checked out the full history. The review package had not contained the CI configuration. By the rules of the `code-review` skill, such a gap is a fault in the input: extend the package and run that review again, and do not change the candidate to suit it.

The rule "before you implement a postponed fix, reproduce the bug" also came out of this work. It went into `references/source-to-skill-extraction.md`, because the size gate does not let the entry page of `skill-extraction-workflow` grow.

## Known limits

- **Form 2 is not fully closed.** 42 rows in the real register use paths without the owner's name, such as `scripts/x.rb`, and still match no owner. Falling back to the row's firing path was tried on five of them and named the wrong owner in two. It would also contradict the gate's own message, which says that the evidence cell decides. So it was not done here; it needs evidence of its own first.
- **One fix has no test of its own.** For a rename chain X → Y → Z, an earlier version of this change no longer accepted a row under the intermediate name Y, which the old gate did accept. That was restored, and it can only make the gate accept a valid declaration. No fixture could be built within one round, because the rename must be an exact move while a valid row needs a real change. The only evidence is that the condition now matches the one in the old code.
- **A local run on the tip of a branch can differ from CI,** which judged the merge result at the time. The tip of PR #25 fails on the old and the new gate alike: one of its rounds changed an owner, but the register row for that round was added in the merge that brought in rows from `dev`. This change did not cause it, and it is not form 3. The comparison on real history covers only the merge results.
- **A row that mentions a skill the branch did not change,** for example as a control, must give its bare name, such as `testing-strategy`, without a slash. Otherwise the gate reads it as an owner and refuses the row. The refusal message says so.
- **The last version may not have been reviewed.** Matching by name replaced the path parser after the reviews listed below, and the record names no review of it. The final review and challenge and the CI run were still open items when the record closed.

## Reviews

By `codex`, on nine successive candidates, followed by one challenge, a review that looks for ways around the change. All findings in the table below were accepted and fixed.

| Round | Findings | What was done |
| --- | --- | --- |
| r1 | P1: three ways around the form 3 exception. P2: the wider matching pulled in rows of other tables | Stricter comparison; the `behavioral-evidence:` condition |
| r2 | P1: partial or missing imports passed | Comparison in both directions |
| r3 | P1 × 2: duplicate lines; binary and mode changes | **The exception was removed** |
| r4 | P2 × 2: tests covered the three forms but not the other acceptance criteria; the comparison tool was not in the repository | Tests added; the tool became a registered suite |
| r5 | P1: when the new gate accepted a merge that the old one refuses, the comparison tool only printed a notice | A change in either direction now fails |
| r6 | P1: an old gate that fails for another reason would hide a regression | Each merge must first pass on the old gate |
| r7 | P1: rows without a claim that name several owners were now refused | Only rows that make a claim |
| r8 | P1 × 2: rows without a claim had lost an old refusal; `./` paths were not recognized | Rows with and without a claim are handled separately |
| r9 | P1: the comparison does not cover branch tips. P2: the path pattern was too wide | The claim was narrowed; the pattern was tightened |
| Challenge | P1: `/skills/<owner>/` was no longer recognized, so the row escaped every check | Fixed, then replaced by matching names |

Two of these, in r7 and r8, were new bugs introduced by the fix before. That confirmed twice that a fix is part of the current candidate and has to go through the complete check again. A verdict counts only for the candidate it was given for. The challenge found in one round what nine reviews had missed, because it asked how to get around the gate instead of whether the code was right.

The budget allows one review and up to four challenges; this work used more because the candidate kept changing. Whether to spend more was left to the risk owner.
