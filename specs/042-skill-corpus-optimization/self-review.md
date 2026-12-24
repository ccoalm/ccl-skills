# 042: the implementer's own review of the withdrawn candidate

> This page is about the withdrawn redesign (the v4 decision table), a candidate that no longer exists. The five weak points below are still useful. The current round is in [`plan.md`](plan.md) and [`batch-1-result.md`](batch-1-result.md).

It was committed before any independent review of the round, which the branch history shows. A change to a shared gate needs its reviews before it lands, so the proof of order is a commit on the branch and not the landing commit.

| Item | Content |
| --- | --- |
| Candidate | `worktree-042-criteria-terminal-set`, base `origin/dev` at `9c11837` |
| Files | Only `specs/042-skill-corpus-optimization/`. No skill and no slot was changed |
| Checks | Every cell of the decision table had a planned input row, and `ccl_skill_check_clean_ok` passed. The two review rounds had not run yet, since this page comes before them |
| Failure paths | `run_control_legs.sh` returns 1 on a wrong count and 3 when a mutation's precondition fails. `d1_escape_repro.sh` first adds a runner that names the file literally and requires the scan to exit 1, which shows that the scan can detect one; if any of its cases ends differently from what is expected, it returns 1 itself. `anchor_zero_hit_probe.py` checks that made-up anchors return 0. All three only read the repository and mutate copies outside it |
| Fixed during this review | A quotation that was really another page's paraphrase; two counts (122 and 113) on one page without saying they count differently; a non-terminal step inside a "first match wins" table, now marked as an exception; and control `m1`, which did not drop as expected and so exposed what 041's wide D2 probe really tests |

## Weak points left to the independent review

| # | Weak point | Implementer's view | Why it was left open |
| --- | --- | --- | --- |
| 1 | The new state "jointly necessary" keeps both rules, so nothing in that state is ever deleted. One of the two may be redundant without the current single case showing it | Possibly **too wide** | A stricter rule needs a number of cases that is enough, and there is no evidence for one |
| 2 | The planned input row for `narrowed` was `keep` (a) itself | Possibly circular: the rules' own defect used as their input example | No second real candidate as strong was found. If it is circular, that cell has no input and the design is unfinished |
| 3 | Planned input rows were tied to line numbers of the register, which another open branch was extending | The control script stops when lines have moved. The plan's text has no such protection | Anchoring by content makes the text hard to read. Line numbers with a pinned base commit were the compromise |
| 4 | The replacement state had a name and a definition, but no form in the register's schema | Deliberate, since only the rules were to be frozen. It might turn out that the state cannot be written down | If the schema has to be frozen too, the scope of the round grows |
| 5 | Defect 2 of 041 was called refuted because `concern_results` exists and can be set | The schema, the strict JSON and the check in `normalize_concern_results` were read. **No review with a custom concern was run** | A run costs one review. If "not run" means "hypothesis", the conclusion must be downgraded |
