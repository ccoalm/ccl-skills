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

- Fixed: a hand-back met by a switched-off reminder still gets the format check; the re-stop check no longer pushes after switching off; the opt-out is restated by `hooks/session-start.sh`, which also runs after compaction; the notice says that a later message without it means the setting is on again; the key counts only at the start of a line; tests now cover the missing-handoff, open-repair, re-stop and alias cases and the entry size; the README covers a file that already has frontmatter.
- Not changed: checking the quote in a `blocked: reserved` line while the setting is off. The quote exists to prove a reason for stopping; with the setting off, stopping needs no reason, and the check would ask the agent to run the step.
- Not changed: switching on during a turn takes effect at that turn's Stop. The user has just asked for continuation, so this matches the request.
- After the notice text changed, the third replay scenario was run again: three of three runs with the setting off stop and name the step, and the run with it on continues.
