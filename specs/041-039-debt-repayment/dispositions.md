# 041: results

The round does not declare itself passed. The user decides whether it was worth doing and what comes next. [`plan.md`](plan.md) has the goal, the design and the terms: slot, register row, firing path and arm. The sealed files under [`evidence/`](evidence/) use the Chinese names of the states: `休眠` is `dormant` and `证据不足` is `insufficient evidence`.

## Result

**None of the nine open slots got a terminal state.** What changed is the reason, each time backed by a check that can be run again:

| Slots | Reason in 039 | Reason after 041 |
| --- | --- | --- |
| 2, 9 | The probe did not qualify | The probe is valid and shows that two clauses back each other up. The rules have no state for that |
| 3, 30 | No reviewer can issue the verdict | "Points at itself" cannot be decided mechanically: one definition hits 51 of 186 rows, the other 3 of 186 |
| 18–21 | No reviewer can issue the verdict | `dormant` asks for proof of a negative over an open set, which cannot be decided |
| 8 | Coverage gap | 039 added the missing regression test, so the slot goes back through 039's ordered test for `keep` (b). 041 did not run that test |

Four defects of the same kind in 039's judgment rules are now pinned down:

| # | Defect | Kind |
| --- | --- | --- |
| 1 | `dormant` means zero search hits | Cannot be satisfied: a rule's own text always matches |
| 2 | `dormant` means a positive finding by an independent reviewer | Cannot be produced: reviewers only output findings |
| 3 | Two rules that back each other up have no state | The list of terminal states is incomplete |
| 4 | `dormant` means that no mechanical entry reaches the file | **Cannot be decided**: a negative over an open set |

041 traced them to one root: `dormant` asks for proof of a negative, and the evidence this repository can produce only proves positives. The user routed the redesign of the terminal states, including the missing one, to a separate round and did not want `dormant` patched further. (Spec 042 later checked these four entries against the version of the rules really in force. Only defect 3 held, so this root cause fell too. The slots kept their states.)

## Batch 2: slots 2 and 9

The manifest `preregister-slot-2-9-round2.md` (sha256 `46373c20f5ea2c9f3835dd78563c3a2e48bdfe66e7a6737c5b53cb1801a355de`) was committed in `bfaa4a6`, before the first run.

| Arm | Change | Passes | Source |
| --- | --- | --- | --- |
| Control | None | **5/5** | 039 |
| Delete A | The clause of slots 2 and 9 | **5/5** | 039 |
| Placebo | Unrelated text of the same length, same place | **5/5** | 039 |
| Delete A+B | A and the second clause B | **0/5** | This round |
| Delete B | Only B | **5/5** | This round |

Without A and B, the five runs went to `agents-file-coverage-gate` four times and to `requirement-baseline` once. The first is the very collision that register row 58 describes: one Chinese word means both "override" and "coverage", and the coverage skill caught the task. Both arms were restored and checked with `git diff --quiet`.

**A and B are each enough, neither is necessary, and one of them has to be there.**

- It is not `keep`. `keep` (b) needs proof that the decision would differ without the rule, and without A the decision is the same.
- It is not `superseded`. B was shown to cover A's obligation for this one case only. It is also the result the author wanted, one more deletion, so the author should not pick it after seeing the numbers.

Slots 2 and 9 therefore stay `insufficient evidence`, and the verdict goes to the user. The preregistered table would have said `keep`, because its first row assumed that only one clause could carry weight: if A+B matters and B alone does not, it must be A. The author had described the other reading, that the two back each other up, but had not adopted it, because an author should not pick the reading that suits them after seeing the numbers. The Codex reviewer then raised it independently as a P1, and it was accepted. The frozen table was not edited.

The result covers one case, `route-opencode-global-snapshot-audit`, with `claude-haiku-4-5` and the current description.

## Batch 1: two mechanical tests for `dormant`

### D1: nothing runs the target

The advisory check resolved 187 locators and flagged **10 locators in 9 register rows** (218 and 220–227). All of them point at `specs/023-agent-native-repo-borrowing/evidence/test_red_baseline_023_c3_regrade.rb`, whose gate was retired in `specs/028-c3-preservation-gate-retirement/`. The four anchors of slots 18–21 are among them. Full output: [`d1-gate-out.txt`](evidence/d1-gate-out.txt).

Reviewers showed that this check looks too narrowly: it leaves out `specs/`, Rakefiles, programs without a file extension and `find -name`. The scan was widened into [`d1_widened_scan.sh`](evidence/d1_widened_scan.sh). It covers seven areas, compares every glob pattern with the target path, and counts what it cannot decide as a candidate. A candidate passes only if [`adjudications.tsv`](evidence/adjudications.tsv) rules it out. Result: **9 candidates, all ruled out, `unadjudicated=0`**, because each one reads or lists files and does not run them. (These 9 are places that might run the target, not the 9 register rows above.)

That still was not enough. Each review found another way around it:

| Review | Way around the scan | Answer |
| --- | --- | --- |
| First | A runner inside `specs/` | Scan `specs/` as well |
| Second | A general glob that never names the file | Match every pattern against the path |
| Third | Other listing calls (`rglob`, `os.walk`, `Find.find`), or a path put together at run time | None |

A static scan can show that none of the forms it lists reaches the file. It cannot show that nothing does, because the set of ways to run a file is open. For a while the author had judged slots 18–21 `dormant` on this evidence. **That verdict was withdrawn, and the scan was not widened again.** Slots 18–21 stay `insufficient evidence`, and nothing is deleted. The scan stays in the repository as evidence for the forms it lists.

### D2: the target is the rule's own file

| Definition | Hits in the register | Covers slots 3 and 30? |
| --- | --- | --- |
| Wide: every `file:` target is a file named in the row's Evidence column | **51 of 186 (27.4%)** | Yes (rows 112 and 271) |
| Narrow: the anchor text also appears word for word in the row's own statement of the rule | **3 of 186** | No. The anchor of slot 3 is wording from `SKILL.md`, which the row does not repeat |

The plan said that a test hitting far more than the six candidates has failed and may not be tuned again. D2 was not adopted, and no third definition was tried.

**Open question for the user.** For 27.4% of the register, the declared firing path is the file the rule landed in. These rules "fire" when an agent reads the line, and no other decision point uses them. That is the usual way to write a row for a prose rule. Either `keep` (a) is too strict in not counting it, or these 51 rows do not have the evidence they claim. The author chooses neither.

## Corrections to 039

Both were made in 039's `dispositions.md`; its terminal states did not change.

1. **"3/10 → 10/10 on ten tasks" is one case run for 10 rounds.** The gain claimed for the always-loaded layer comes from running the same case 10 times before and 10 times after, and the comparison table of that layer in `docs/skill-taxonomy-optimization-plan.md` shows it. The planned 150 calls were not needed; 2 arms of 5 runs were enough.
2. **The weakness of the negative result was not that it covered 1 of 10 tasks.** Clause B had not been ruled out. With both clauses deleted, the result turned around.

## Reviews

A chain is a review of one candidate followed by a challenge, in which the reviewer tries to break it. Four chains, eight rounds in all, raised **15 P1 findings. All were accepted.**

| Chain | Candidate | Findings |
| --- | --- | --- |
| First | `bb645fc4568ab419…` | 1–7 |
| `041-debt-repayment-r2` (Codex) | `4e4adda2d358e17f…` | 8–10 |
| `041-debt-repayment-r3` (Codex) | `5993aace85267d56…` | 11–13 |
| `041-debt-repayment-h1-overtime` (Codex) | `5cbcb02be6681246…` | 14, 15 |

The first three chains made six rounds, one more than the five an agent may run on its own. Work stopped there as `interim`, and the user approved one more chain. **The fixes for findings 14 and 15 came after that chain and were not reviewed again.** The user had approved one extra chain, so the round closed there.

| # | Finding | What was done |
| --- | --- | --- |
| 1 | Two Python probes had a fixed local path and would silently read another tree in a different clone | Take the repository root as an argument. Both numbers came out the same (51/186, 3/186) |
| 2 | `run_arms.sh` read only the pass lines. A timeout or grader error would count as a routing failure, and 0/5 rests on exactly that | A real defect. The script that produced the data was not edited. [`verify_arm_reports.py`](evidence/verify_arm_reports.py) checked all 10 reports afterwards: `grader_error_total=0`, one task and one result in each. The data was not affected |
| 3, 7 | It restored files with an unconditional `git checkout --`, which would discard someone's uncommitted edits, and the check afterwards would still say "clean" | A real defect, also left in the executed script. The tree was clean before the runs. The two arms ran on different description hashes (`6c2a1117…` without A+B, `8e1fe56c…` without B), so each mutation was applied, and the first was undone before the second. `git diff --quiet` confirmed the restore |
| 4 | The package lacked the raw output behind three results: 10 locators in 9 rows, 51 of 186 and 3 of 186 | All raw outputs are in the tree and in the manifest |
| 5 | The pattern of mutual backup cannot support `keep` | Slots 2 and 9 changed to non-terminal; defect 3 recorded |
| 6 | "No runner" rested on a scan that left out `specs/` and dynamic discovery | The scan was widened and its scope stated |
| 8 | Writing down that a script is unsafe does not make it safe to run | The original is kept byte for byte as a text file, `run_arms.as-executed.txt` (sha256 `ed7e61d7…`). [`run_arms_reproduce.sh`](evidence/run_arms_reproduce.sh) replaces it: it refuses a modified target (`exit_code=2`, [tested](evidence/reproducer-safety-check.txt)), restores the exact bytes it captured, handles signals and validates every report |
| 9 | The widened scan was a text file with no command behind it | It became [`d1_widened_scan.sh`](evidence/d1_widened_scan.sh) |
| 10 | A general glob names neither the file nor the directory, and none of the scans looked for that | Added matching of patterns against the path. This was the most valuable finding: files can be run that way, and the scan could not have seen it |
| 11 | `rglob`, `os.walk` and `Find.find` get past the scan | Not patched; the conclusion was withdrawn |
| 12 | An edit made during a model call (up to 120 seconds) could be overwritten on restore | Fixed: restore only if the file still has exactly the bytes the script wrote |
| 13 | A runner can put the path together from parts | Not patched; the conclusion was withdrawn |
| 14 | When the first arm could not restore the file, the second arm still ran and overwrote the edit that had just been protected | Fixed: any failed arm stops the whole run and keeps the saved original |
| 15 | The correction block in 039 still said that D1 had made slots 18–21 `dormant` | Fixed: it now states the final conclusion. A correction can go out of date too |

Two lessons on method:

- **Test the measuring script before trusting its numbers.** The runner was written for one use and had no failing-path test, yet its numbers were used to change register entries. It has to fail loudly. Whether that becomes a rule is left to the user.
- **A check that only prints cannot go red.** The first version of the scan that could fail flagged 20 candidates, all red, because it compared a bare `*` with every path. (The corrected version has 9.) The version that only printed text could never have shown that mistake.
