# Checks and reviews

## Local checks

- `make test-affected`: one suite failed on the first run, in the test `test_command_directory_from_the_host_decides_relative_targets` of `hooks/test_skill_loading.py`. An empty `.git` directory above the machine's temporary directory made the test take that directory for a project; unchanged main fails the same way. With another temporary directory, all 86 tests of the suite pass. The steps that had not run after the failure were then run one by one and pass.
- `npm --prefix packages/ccl-skills-npm test`: 534 passed. `npm --prefix packages/ccl-skills-npm run test:pack` passed.

## Reviews

Kimi did all four.

- **Review** (`review-kimi.json`, commit `7a564947`): 1 P3, not adopted. If backticks inside the arguments of `gh help pr merge` run another merge, no cleanup reminder appears. A merge inside backticks was never recognized, also after `gh pr merge --help` or `echo`, and the only effect is one reminder less. A real merge that follows after a semicolon or `&&` is still recognized.
- **Challenge** (`challenge-kimi.json`, commit `7a564947`): 2 P2, both fixed. Their new tests fail before the fix and pass after it.
  - When the branch and the target have merged each other, there are two fork points, and someone else's review results on the target counted for this branch, so an unreviewed hook change could pass. Files identical to the target branch no longer count.
  - `glab --hostname help mr merge 7` is a real merge but was taken for a request for help. Now `help` counts only directly after the command name.
- **Incremental review** (`delta-kimi.json`, commit `b65001a4`): 1 P2, fixed. The documented local command computed the fork point first and passed it in, which still let the case with two fork points through, while CI passes the tip of the target branch and refuses it. The script finds the fork point itself, so the commands in `AGENTS.md` and `specs/oss-evolution-plan/plan.md` now pass the target branch.
- **Review of the document changes** (`delta-docs-kimi.json`, commit `3cd9ea21`): passed, no findings.
