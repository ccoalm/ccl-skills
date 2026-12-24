# Findings of `delta-3.json`

This incremental review was the last external one after the challenge. All five findings are P2. Each was resolved as shown below from the source and tool output, without another review. "The plan" is `specs/architecture-skill-consolidation/plan.md`.

| Finding | What was done | Basis |
| --- | --- | --- |
| Line 3 of `validation.md` said that every check in the table ran on the final commit, but the design-task comparison and the implementation probe measured an earlier version of the skill text | Fixed | The introduction now says that only the first eight rows ran on the final commit, and each of the three behavior rows names the version it measured |
| The retest at the end of plan 11.12 was only described, without a record of each run | Added | `retest-strictest-task.md`, generated from the run records: validity, loaded files, bytes, cost and rubric items met for all 6 runs |
| Plan 11.12 said that the parenthetical notes of the three references had all been compared, without a record | Added, and the claim narrowed | `summary-qualifier-scan.md` lists the 13 candidates with a judgment each and says that the keyword scan may not be exhaustive. The plan now says "a keyword scan" and not "one by one" |
| The first two rows of `challenge-3a-dispositions.md` said only that nothing had changed after the rebase, without the comparison | Added | The end of that file has the `git diff` result, the register rows added and deleted, and the ledger audit output |
| The fourth row of `challenge-3a-dispositions.md` recorded only the limit for Bash and not the other paths of the hook | Added | The end of that file says that the branch changed only the text of the refusal, that dispatch, normalization, state and error handling are unchanged, and gives the test results |
