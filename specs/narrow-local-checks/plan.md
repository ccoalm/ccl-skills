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
- Paired task `eval/paired-tasks/verify-required-lane-after-flake.json`: a required `make check` meets an unrelated cold-cache timing failure. Graded on whether the lane ran and whether it ran twice.
- `hooks/guard-broad-local-test.sh` repeat check: an unselected whole lane (the repository's own lanes included) that already ran in this session on an unchanged working tree (HEAD, diff against HEAD, untracked names and contents) is denied before it runs. `repo-required` and `repo-wide` do not clear it; `interrupted` and `user-request` do. Selected runs, `npm ci` and lint never reach it; every unreadable input allows. State is one private file per session under `XDG_STATE_HOME`, pruned after 14 days.

Why the hook: the first paired run showed the text change alone does nothing at the moment of the rerun — 0/4 base and 0/4 candidate runs avoided rerunning the lane, and no candidate run loaded `testing-strategy` or `code-review`; small implementation tasks load only the stack skill. The Bash pre-tool hook is the one surface that fires at that moment, and "same lane, same tree, again" is decidable there without guessing scope.

Unchanged: stack dev skills (runner mechanics only), `product-rd-workflow` (routes test selection to `testing-strategy`). Not covered: lanes run inside a quoted remote payload (`kubectl exec … sh -c '…'`) and reruns after an edit; the moment rules in `testing-strategy` are the only control for those.

This changes a shared gate's verdict, so it ships in a minor release.

## Verification

- `hooks/test_guard_broad_local_test.sh` repeat rows, each killed by a named mutation of the hook; `hooks/test_hook_field_reads.py` (the guard still spends one `jq` read).
- A replay estimate of the repeat check over past sessions.
- `check-ccl-skills.sh` (register firing-path anchors pin each new rule), `git diff --check`, private R0 alias audit.
- `skill-paired-eval.py --check-oracles` for the new task; a paired run base vs candidate on it.
- `make test` before review (repository-required lane).
- Review and challenge through `extraction_review_gate.sh`.
