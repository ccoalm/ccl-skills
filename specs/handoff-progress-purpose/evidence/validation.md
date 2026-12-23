# Validation

## Tests

- RED: with the new test files copied onto the base commit's tree, all four new cases fail (`hooks/test_proposed_next.py`: `test_auto_continue_off_lets_a_named_next_step_end_the_turn`, `test_auto_continue_stays_on_unless_clearly_off`, `test_missing_progress_section_asks_for_task_and_purpose`; `hooks/test_task_entry.py`: `test_auto_continue_off_is_stated_on_every_prompt`).
- GREEN: `hooks/test_proposed_next.py`, `hooks/test_task_entry.py`, `hooks/test_skill_loading.py`, `hooks/test_agy_bridge.py`, `hooks/test_host_input.py`, `hooks/test_headless_background_stop.sh` and `scripts/test_install_opencode_skill_migration.sh` pass.

## Behavioral evidence

`RED-baseline`, constructed scenarios on synthetic work notes, one model (Claude Sonnet, no tools), two runs per cell. Small sample: direction only.

| Scenario | Before | After |
| --- | --- | --- |
| Five of nine list items done to stop export timeouts | "本轮五条改进", "订单导出改进（第 2、4、5、7、9 条）" | "缩短订单导出的等待时间，让一万行以上的大客户导出不再超时", "缩短大客户订单导出时间，解决导出一万行以上常超时…的问题" |
| An acceptance account kept for a later check | run 1: "保留生产验收账号", "整理凭据", "核对账号余额" as three items; run 2: "生产验收账号" | both runs: one item for the account that says it is kept to verify the new order flow |
| Requested step done, an authorized next step in the plan | setting on: both runs continue | setting off: both runs stop and name the step |

Not tested: a real interactive session on each host with the setting off.

## Review 1 (codex, commit d0bd3913): 6 P2, 4 P3

- Fixed: a hand-back met by a switched-off reminder still gets the format check; the re-stop check no longer pushes after switching off; the opt-out is restated by `hooks/session-start.sh`, which also runs after compaction; the key counts only at the start of a line; tests now cover the missing-handoff, open-repair, re-stop and alias cases and the entry size; the README covers a file that already has frontmatter.
- Not changed: switching on during a turn takes effect at that turn's Stop. The user has just asked for continuation, so this matches the request.
- After the notice text changed, the third replay scenario was run again: three of three runs with the setting off stop and name the step, and the run with it on continues.

## Challenge 1 (codex, commit 4d63aaa2): 1 P1, 6 P2, 3 P3

- P1 fixed: `hooks/task-entry.sh` no longer imports `subprocess` and runs its inline program with `-I`, so a project file named like a standard module cannot break it; the test puts such files in the working directory.
- P2 fixed: an over-long transcript keeps its existing notice and later-message check; the format check joins another check that blocks the same stop; the session-close text asks only for what the user requested; the notice lapses when the file no longer says off, not when a message arrives without it; the setting lookup is limited to two seconds; an unproven quote in a `blocked: reserved` line is corrected without asking the agent to run the step (this also closes the review-1 finding on it).
- P3 fixed: the README says "from your next message at the latest".
- P3 not changed: `auto_continue` at the start of a line inside a `{ }` mapping of another key. The file holds two flat settings; a YAML parser is not worth this case.
- P3 not changed: the 4096-byte guard covers the entry text, and the test bounds the shipped entry plus the notice at 4096. Dropping the whole entry because the notice pushed it over would be worse.

Cost: `hooks/task-entry.sh` takes about 0.1 s longer per prompt (five runs: 0.60 s against 0.12 s in total).

## Delta pass 1 (codex, 4d63aaa2 to e183bd1d)

Passed, no findings.
