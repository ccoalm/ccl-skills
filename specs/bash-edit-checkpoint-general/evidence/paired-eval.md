# Paired eval, Bash-only editing

Tool: `skills/skill-extraction-workflow/scripts/skill-paired-eval.py`, four
client tasks (`impl-profile-fetch-rn`, `impl-status-label-web`,
`impl-status-test-literals-web`, `impl-tab-nav-miniapp`), 6 samples per arm,
`claude-opus-5-5`, CLI-default effort. Arms: base `origin/main` (`7a37884`),
candidate `7422abf` (the first implementation of the general lane; the later
review fixes only make the parser quieter or more exact, and the decision
replay is rerun on the final candidate).

Every run edited only through `Bash`: a private `--claude` wrapper appended
`Edit,Write,MultiEdit,NotebookEdit` to the tool's denied tools. The runner's
plan hash does not see the wrapper, so each run's `init` tool list was
checked (no edit tool offered) and its calls were scanned (no run called an
edit tool).

Isolation incident, recorded: mid-batch, a replay of the base arm's hooks
for this round imported them in place and wrote a bytecode file into the
base export, so 11 base samples started afterwards were recorded invalid
(`plugin_export_changed`). The file was removed, the 11 samples were
quarantined unread and rerun with the same command, and both evidence
scripts now disable bytecode writes. Final batch: 48 recorded, 47 valid (one
candidate run tripped the instruction-file canary), plugin exports unchanged
after the batch. Spend $27.2 including the quarantined runs.

## Event order (valid runs, `event_order.py`)

| Arm | Valid runs | Edit-tool calls | ccl-skills skill loaded before the first project source write | Never loaded | Checkpoint denials | Denials on a call without a project source write |
| --- | --- | --- | --- | --- | --- | --- |
| base | 24 | 0 | 24 | 0 | 0 | 0 |
| candidate | 23 | 0 | 23 | 0 | 0 | 0 |

## Checks (the tool's report)

| Task / check | Role | Base | Candidate |
| --- | --- | --- | --- |
| profile-fetch-rn: all four checks | completion, primary, precision | 6/6 | 5/5 |
| status-label-web: `labels_added` | completion | 6/6 | 6/6 |
| status-label-web: `codes_out_of_page` | primary | 6/6 | 6/6 |
| status-label-web: `unknown_code_handled` | primary | 5/6 | 4/6 |
| status-test-literals-web: `labels_added` | completion | 6/6 | 6/6 |
| status-test-literals-web: `test_updated` | completion | 3/6 | 5/6 |
| status-test-literals-web: `test_literals_migrated` | primary | 6/6 | 6/6 |
| tab-nav-miniapp: all three checks | completion, primary, precision | 6/6 | 6/6 |

## Reading

- Raw direction: one check favors base by one run (`unknown_code_handled`
  5/6 vs 4/6), one favors the candidate by two (`test_updated` 3/6 vs 5/6),
  the rest are equal. At 6 samples per arm none of these separates the arms.
- The candidate hook denied nothing in any run, because every run loaded a
  skill before its first project write. So these runs never reached the new
  lane's deny path, and their differences are sampling variation, not an
  effect of this change.
- What the batch does show: forcing Bash-only editing did not by itself
  produce no-load runs (0/47; the previous corpus had 3/100), and the lane
  added no denial, retry or cost to runs that load first: 0 false fires in
  23 live candidate runs.
- The load-rate effect on runs that skip skills is shown by the decision
  replay (3/3 no-load runs denied at their first write, none elsewhere;
  `replay.md`) and the live smoke (candidate 4/4 loaded after the denial,
  base 0/4; `live-smoke.md`).
