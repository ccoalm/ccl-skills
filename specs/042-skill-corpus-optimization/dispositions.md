# 042: the withdrawn redesign of the judgment rules

> This page is about an earlier form of the round, which was withdrawn: new terminal states for the rules of 039 (`keep`, `dormant` and so on). It records why. The current plan is [`plan.md`](plan.md) and the results are in [`batch-1-result.md`](batch-1-result.md).

One review and one challenge, in which the reviewer tries to break the candidate (chain `042-terminal-set-r1a`, candidate `d40ebb935d48e25a…`, both on the same candidate) raised four P1 findings. **All four were accepted.** The reviewers got no plan file, so the tool used its default plan (`review_plan_source=derived-default`); the implementer's own review, [`self-review.md`](self-review.md), had been committed before both rounds.

**How the versions are counted here:** v1 and v2 of 039's rules defined `dormant` as zero search hits. v3, the version in force, requires a positive finding by an independent reviewer. The v4 decision table was this round's proposal. (041 counts differently.)

## R1-1: the probe was caught by its own finding

`anchor_zero_hit_probe.py` checks itself with two anchors that cannot exist. They were written out in the script, so as soon as Git tracked the file, `git grep -F` found them there and the control went red. The PASS output in the tree could only have been produced before the file was tracked: a false green. A rerun confirmed it (`exit=1`).

**Fixed.** The anchors are now put together at run time. Both parts pass, the search for real anchors and the control with the two made-up ones, and the output was regenerated.

The probe was built to show that a rule's own text always matches, and the same thing happened to the probe. **An instrument can stop being valid when it becomes part of the text it scans.** A check that passed before the file was committed may fail afterwards.

## R1-2: the defects belonged to versions already dropped

The decision to delete `dormant` rested on two arguments: zero hits cannot be satisfied, and 041's scan can be bypassed. But v3 is no zero-hit rule. The "Search protocol" section of `specs/039-design-first-shrink/plan.md` says that the first two versions failed because they used zero hits as proof of a negative, that `dormant` is a positive finding by a reviewer who has seen every hit, and that the slot is `insufficient evidence` when the material does not allow an answer.

Checked one by one against v3:

| # | Defect as registered by 041 | Does it hold for v3? |
| --- | --- | --- |
| 1 | Zero hits cannot be satisfied | **No.** That was v1 and v2. The probe is right about them |
| 2 | A positive finding cannot be produced | **No.** The review tools do have a structured field for verdicts, `concern_results`. v3 also accepts a verdict in prose, which no machine can check, but that is a design choice and not a defect |
| 3 | Rules that back each other up have no state | **Yes.** The list of states is incomplete. This has nothing to do with `dormant` |
| 4 | "No mechanical entry reaches the file" cannot be decided | **No.** 041 chose that method for one group of slots. The two bypasses measured here (`pathlib.rglob` and a path put together at run time) show that the method is unreliable |

**On this evidence, `dormant` in v3 has no proven defect.** The decision to delete it was withdrawn. It was not turned into "keep" or "narrow" either, which would need evidence as well. The reviewer suggested running v3's search and verdict on controlled cases of three kinds (yes, no, not enough material); that has not been done. **The new decision is left to the user.**

Two earlier statements of this round fell with it: that defects 1 and 4 share a live root cause, and that the return of the same kind of defect justifies asking whether the state should exist. The number of live defects of that kind is zero.

The lesson: a registered defect has to be reproduced against the current baseline, and that includes the current **version of the rules**, not only the current code. Three of 041's four entries were about older versions or its own method.

## R1-3: a real requirement was weakened

The candidate said that withdrawing a claim only calls for running the four design checks once more, and that whether to adjust or retire the mechanisms built on it could be settled later. `design-review-gate-mechanics.md` says otherwise. Every such mechanism must be moved to a claim that still holds, or retired, **in the same landing**. Until a named accountable person has accepted the loss, it stays in force.

**Restored to the original wording.** The author had introduced the error during the self-review, after reading only the beginning of one very long line. The repository already warns that an agent reading a file in large blocks can lose the middle; here that happened within a single line. Only the outside review caught it.

## R2-1: the repair rule tested a proxy

The first step of the v4 table (step 0) would point a self-referring row at an executable file named in its Evidence column, and step 3 would then say `keep`. Any unrelated `.sh`, `.py` or `.rb` file in that column would pass, even if it never reads, calls or enforces the rule. The existing control `m1`, which points register row 53 at an executable from its own Evidence column, used a hook known to be relevant and could not reveal this. The `exec` class in `evidence/selfref_probe.py` has the same flaw: it looks only at the `command:` prefix and the file extension.

**Accepted and not implemented**, because the table it belongs to had been withdrawn. If the idea comes back, the file extension may only suggest candidates. Both steps must have evidence, which others can check, that the target really reads, calls or enforces the rule, and a negative control must show that an unrelated executable does not lead to `keep`.

## Where this form ended

| Item | Status |
| --- | --- |
| 51 of 186 register rows name their own rule text as their firing path; 13 of them could name an executable instead, 38 could not | **Holds**, reproduced exactly, with controls |
| 041's wide D2 probe, which looks for such rows, does not notice when one is repaired | **Holds**, measured with `m1` |
| Defect 3 (no state for mutual backup) | **Holds.** The only proven defect of v3 |
| Defects 1, 2 and 4 as defects of v3 | **None holds** |
| Decision to delete `dormant` | **Withdrawn**; the user decides |
| The v4 decision table | **Never frozen.** Everything except step 4 depended on the withdrawn decision, and R2-1 was still open for steps 0 and 3 |
| Review budget | 2 of 5 rounds used. The candidate had changed, so it would have needed a full new review |

No slot of 039 was touched.
