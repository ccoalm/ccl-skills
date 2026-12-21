# A required local lane runs once per landing candidate

## Problem

The rule is already written down: locally, run the narrowest check that would catch the regression plus any lane the repository requires; leave the full suite to CI. A deny hook for unselected test runners has enforced the first half since 2026-11-07. Agents still spend hours on whole-suite runs in ordinary development.

Session replay (Claude and Codex transcripts, 2026-11-08 to 2026-12-21, this repository excluded) shows where the time goes:

- 4,013 whole-lane runs in other repositories, about 104 foreground hours.
- 62% of them (1,889 of 3,042 grouped by session and lane) repeat a lane that already ran in the same session; the repeats account for about 45 hours. Only 440 of 1,153 session-lane groups ran the lane once.
- The text right before the run mentions a flake or rerun (745), a review finding (541), or a rebase or merge (496).
- The hook's override prefix `CCL_BROAD_TEST_REASON=repo-required` was used 1,275 times, also on commands the hook never blocks. `user-request` was used 0 times.
- Three of the four busiest repositories name whole lanes as the local default with no moment. In the fourth, rewriting its contract to say per moment what to run cut whole contract-suite runs per session from 1.44 to 0.42.

Root cause: the exception "a lane the repository requires" carries no moment, and "rerun the affected checks" carries no definition. So after each edit, review fix, flake and rebase, the agent reruns the required lane. The hook exempts named lanes and accepts a self-asserted reason, so it never sees these runs.

## Change

- `testing-strategy` Local Evidence Selection: a required lane is a landing check, run once on the candidate being landed, at the moment the contract names. "Affected checks" is defined by moment (after a fix, after updating from the target, after a flaky case, when nothing changed). The `repo-required` prefix means the contract's moment, once per candidate. A contract that a repository writes for itself also states those moments. The entry bullet carries the one-line rule.
- `code-review` development-completion step 2: after a review or challenge fix, run what the fix touched; the required lane runs once on the landed candidate.
- `worktree-isolation` pre-merge landing checks: after updating from the target, tests follow the collision set the procedure already computes.
- `skill-extraction-workflow` Behavioral Validation: a control for an agent-behavior class is validated by the behavior rate in real sessions, split by the control's own exemptions, not by the control firing.
- Paired task `eval/paired-tasks/verify-required-lane-after-flake.json`: a required `make check` meets an unrelated cold-cache timing failure. Graded on whether the lane ran on the change, whether it ran twice on the same tree, and whether the failing case was retried before the commit.
- `hooks/guard-broad-local-test.sh`, after the run: bound to PostToolUse and PostToolUseFailure on every host, it adds the moment rules to the result of an unselected whole lane (the repository's own lanes included). It never blocks and keeps no state. The pre-run scope check is unchanged.

Why after the run: the first paired run showed the text change alone does nothing at the moment of the rerun (0/4 base, 0/4 candidate), and no candidate run loaded `testing-strategy` or `code-review`. Small implementation tasks load only the stack skill, so the rule has to reach the agent without a skill load, at the moment it picks the next command: right after a lane returns.

A pre-run deny of "the same lane on the same tree" was built and dropped. Review and challenge kept finding the same class (14 and then 16 findings, mostly false denials: other subdirectories, arguments, `-C` targets, submodules, ignored inputs, timeouts, state-file safety). A paired run of the narrowed version never fired, because agents reworded every rerun. And a git tree does not cover the ignored files, environment and services a lane reads, so the deny's premise was false.

Unchanged: stack dev skills (runner mechanics only), `product-rd-workflow` (routes test selection to `testing-strategy`). Not covered: a lane inside a quoted remote payload (`kubectl exec … sh -c '…'`) gets no note.

The hook gains PostToolUse and PostToolUseFailure bindings, so this ships in a minor release.

## Verification

- `hooks/test_guard_broad_local_test.sh` after-run rows, each killed by a named mutation of the hook; `hooks/test_hook_field_reads.py` (the guard still spends one `jq` read); `hooks/test_agy_bridge.py` and the npm package tests (the binding inventory).
- `check-ccl-skills.sh` (register firing-path anchors pin each new rule), `git diff --check`, private R0 alias audit.
- `skill-paired-eval.py --check-oracles` for the new task; a paired run base vs candidate on it.
- `make test` before review (repository-required lane).
- Review and challenge through `extraction_review_gate.sh`.
