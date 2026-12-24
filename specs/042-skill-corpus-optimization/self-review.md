# 042: the implementer's own review of the withdrawn candidate

> This page is about the withdrawn redesign (the v4 decision table), a candidate that no longer exists. The five weak points below are still useful. The current round is in [`plan.md`](plan.md) and [`batch-1-result.md`](batch-1-result.md).

The branch history shows that it was committed before any independent review of the round. The landing commit cannot show that, because a change to a shared gate is reviewed before it lands.

| Item | Content |
| --- | --- |
| Candidate | `worktree-042-criteria-terminal-set`, base `origin/dev` at `9c11837` |
| Files | Only `specs/042-skill-corpus-optimization/`. No skill and no slot was changed |
| Checks | Every cell of the decision table had a planned input row (a row of the source register chosen as its test case), and `check-ccl-skills.sh` passed (`ccl_skill_check_clean_ok`). The two review rounds had not run yet, since this page comes before them |
| Failure paths | `run_control_legs.sh` returns 1 on a wrong count and 3 when a mutation's precondition fails. `d1_escape_repro.sh` first adds a runner that names the file literally and requires the scan to exit 1, which shows that the scan can detect one. If any case ends in an unexpected way, the script itself returns 1. `anchor_zero_hit_probe.py` checks that made-up anchors return 0. All three only read the repository and mutate copies outside it |
| Fixed during this review | A quotation that was really another page's paraphrase; two counts (122 and 113) on one page that were defined differently without saying so; a non-terminal step inside a "first match wins" table, now marked as an exception; and control `m1`. It repairs a register row that named its own rule text as its firing path, by pointing it at an executable, so 041's wide D2 probe should have counted one row fewer (50 instead of 51). It did not, which showed that the probe only asks whether the target is listed in the row's Evidence column |

## Weak points left to the independent review

| # | Weak point | Implementer's view | Why it was left open |
| --- | --- | --- | --- |
| 1 | The new state "jointly necessary" keeps both rules, so nothing in that state is ever deleted. One of the two may be redundant without the current single case showing it | Possibly **too wide** | A stricter rule has to say how many cases are enough, and there is no evidence for any number |
| 2 | The planned input row for `narrowed` was `keep` (a) itself | Possibly circular: the rules' own defect used as their input example | No second real candidate as strong was found. If it is circular, that cell has no input and the design is unfinished |
| 3 | Planned input rows were tied to line numbers of the register, which another open branch was extending | The control script stops when lines have moved. The plan's text has no such protection | Anchoring by content makes the text hard to read. Line numbers with a pinned base commit were the compromise |
| 4 | The replacement state had a name and a definition, but no form in the register's schema | Deliberate, since only the rules were to be frozen. It might turn out that the register cannot express the state | If the schema has to be frozen too, the scope of the round grows |
| 5 | Defect 2 of 041 (no reviewer can give a verdict) was called refuted because the field `concern_results` exists and can be filled in | The schema, the strict JSON and the check in `normalize_concern_results` were read. **No review with a custom concern was run** | A run costs one review. If "not run" means "hypothesis", the conclusion must be downgraded. [`dispositions.md`](dispositions.md) kept the refutation |
