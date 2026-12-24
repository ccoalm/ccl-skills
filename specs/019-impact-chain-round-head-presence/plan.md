# 019: Impact-chain gate checks evidence at each round's own commit

The impact-chain gate, `skills/skill-extraction-workflow/scripts/impact-chain-gate.rb`, covers certain skills. When a change to one of them lands, the gate requires a row for that skill in the source register, `skills/skill-extraction-workflow/references/source-register.md`. The row names the skill and the evidence for the change. The gate splits a branch into *rounds*: each commit that touches the register ends one, and any work after the last such commit forms one more round, which has no rows. The *round head* is the last commit of a round; for that final round it is HEAD.

**Classification:** `gate implementation`, risk tag `shared-gate`. It makes a deterministic check over Git history stricter and does not change trust, credentials or permissions. Status: done.

## Goal

Close two gaps left over from the change that introduced rounds. Both were listed among the remaining items in `docs/skill-taxonomy-optimization-plan.md`, where both are now marked as resolved.

1. **A renamed skill could escape the gate.** If one round changed skill X without a row and a later round renamed X to Y, nobody ever had to declare the change to X.
2. **Nothing proved that `--first-parent` matters.** Rounds are cut along the first-parent history. Removing that flag broke no test.

The gate used to look in the working tree for the `SKILL.md` that a row names. After a rename the old file is gone, so a row for X would have been refused, and the gate therefore excused X in every round. The merge fixture showed only that a merged round works. It could not tell the two ways of walking history apart.

## What changed

**Evidence is checked at the round head.** A row's `SKILL.md` must exist as a regular file in Git at the head of the round the row belongs to. Three things had to move together, because each one alone would open a new hole or block an honest author:

- **Who must declare.** The gate follows renames from round to round. Every name a skill has had, including one that existed only in between (Y in X → Y → Z), must be declared in the rounds where its `SKILL.md` still exists at the round head. The round that renames it away is excused only if the gate also covers the new name, because the new name must then be declared there. The gate covers a fixed list of skills, plus every `*-architecture` and `platform-*` skill. After a rename to a name it does not cover, the old name must still be declared. Deleted skills were never excused and still are not.
- **Which rows count.** A row under any of those names is accepted as the declaration.
- **Which rows are validated.** Such a row gets the same checks as every other row. Its *firing path*, the line or command it names as the place where the rule takes effect, must resolve within the row's own round. Each skill also needs at least one row with a failing baseline (the check failed without the change). Neither rule applies in two cases, and the gate checks both itself: only Markdown files changed and no changed line contains a letter or a digit; or the change only replaces the old name of another skill that was renamed. The renamed skill itself gets no exception.

**A fixture that separates the two walks.** On a branch, the register row is committed before the change to the skill, and the branch is merged with `--no-ff`. With `--first-parent` the whole branch is one round, so row and change belong together and the gate passes. Without the flag, the change falls into a later round that has no row, and the gate refuses.

## Acceptance cases

| # | History | Before | Now |
| --- | --- | --- | --- |
| 1 | Round 1 changes X without a row; round 2 renames X → Y with a row for Y | pass (escape) | **fail**: `impact_chain_gate_missing`, naming X |
| 2 | Round 1 changes X with a row for X; round 2 renames X → Y with a row for Y | fail: `impact_chain_evidence_missing_file` | **pass** |
| 3 | The row comes before the change, merged with `--no-ff` | pass | **pass**; without `--first-parent` it **fails** |
| 4 | All existing fixtures | unchanged | **unchanged**; a deleted skill is still refused |
| 5 | X → Y with a row; Y changes without a row; Y → Z with a row | pass (escape) | **fail**, naming Y |
| 6 | The same, with a row for the change to Y | not tested | **pass** |
| 7 | Round A deletes X without a row; round B creates a similar skill Y with a row for Y | pass: the gate compared only the start and end of the branch, which looked like a rename | **fail**, naming X. Only a rename within one round is excused |
| 8 | A declared rename cycle: A → B with a row for B, then B → A with a row for A | fail (a correct branch was refused) | **pass** |
| 9 | The same cycle without a row for the first rename | not tested | **fail**, naming B |

Cases 1, 2, 3, 5, 7 and 8 were each run and seen to give the wrong result on the version without the fix, or on the version with the flag removed.

## Reviews

All reviews were by `codex`. Each chain covers one fixed candidate with a review and then a challenge, a second review that tries to break the change. The budget is five such runs in total. Every finding was accepted, fixed, and covered by a fixture that failed on the version before the fix.

| Chain | Candidate | Findings |
| --- | --- | --- |
| `gate-round-head-presence-r1` | `432be5ca…` | Review and challenge found the same P1: the intermediate name in case 5 |
| `gate-round-head-presence-r2` | `d392452a…` | Review P1: case 7. Challenge P1: case 8 |
| `gate-round-head-presence-h1`, an extra pair the maintainer approved after four of the five budgeted runs, because the fifth could not be used | `c3fadabc…` | Review clean. Challenge P1: `git show ref:path` also succeeds for a directory, so a directory called `SKILL.md` could pass as the file. This change had introduced that bug; the old check of the working tree refused directories |

After the last finding, all three existence checks accept only regular files (mode 100644 or 100755). Symlinks, submodules and directories count as missing, so the gate treats them like a deleted skill and refuses. The full harness then passed with 77 fixtures.

**Accepted limit:** that last fix was not sent out for another review. The merge decision was made with this disclosed. The maintainer had approved the extra pair on the condition that the change would be merged only with no P0 or P1 open, and none was. The fifth review of the budget could not be used: the review runner refuses a challenge without a review in the same chain (`review_chain_invalid`), and it refuses a review without a challenge for a high-risk change (`invalid_input`).

## Not changed

Lines 251 and 252 of the gate at that time, which decide whether a renamed skill is left out for the branch as a whole, also read the working tree. With a clean tree that gives the same answer as HEAD, so it is not part of this gap. The other classification rules and the way `check-ccl-skills.sh` calls the gate are unchanged. No end-to-end or manual test applies.
