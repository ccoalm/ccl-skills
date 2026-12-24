# OE-1.2 validation

All scenarios use temporary Git worktrees and synthetic input. The baseline is `2505e4e9`. The items A1 to A6 are in the [plan](../plan.md). A7 and A8 came later and have [their own record](automatic-sessions.md).

## Tests that fail without the change

To check the baseline, copy this change's `hooks/test_long_session.py` and `hooks/long_session.py` into a temporary copy of the baseline. Keep the baseline's startup script and context, and run `python3 hooks/test_long_session.py Relay.test_original_index_needs_direct_read Relay.test_progress_in_startup`.

- **A6.** With the same path and Git state, the task file was changed from AC1 to AC2. Both compact outputs were the same, and so were both resume outputs. So the startup text does not show progress inside a task file; reading the file does. Changing another tracked file does change the output. The existing startup suite, `bash hooks/test_session_start.sh`, passed 44 tests on the baseline and on this version. A new assertion for the recovery instruction failed on the baseline and passes now. The startup text went from 7786 B to 7757 B, and the startup script did not change.
- **A1 to A4.** Of the first 8 tests, 4 failed and 2 ended in errors before the runner existed. Four more failed first for an empty plan, code fences, damaged records and the startup instruction. After the independent review, new checks gave 5 failures and 4 errors. After the challenge, three more failed: a 100470 B follow-up request, a session created above the limit, and inline code that swallowed an open item.
- **All tests.** `python3 hooks/test_long_session.py` passed 26. They cover usage below, at and above 35%, missing usage, a missing window and several model windows, task and global switches, recovery in place, fallback after a pre-check, lock contention, replay, damaged records and manual checks. The simulated host proves only the state machine.
- **Mutation tests.** In a temporary copy, 12 single changes to the code each made a test fail: comparison operators, the off setting, the choice to switch, the content check for changed files, blocking an unknown result, the lock, the checksum, reaping the child, the tool receipt, the check of host options, switching after a manual check, and fences. At first the checksum change was hidden by another changed file; the fixture was corrected.

## A5: real terminal

Claude Code 2.1.322 (external), logged in, ran in an Orca terminal with separate temporary user state and named branches. Only two lines of synthetic arithmetic were sent. Two plans with the same content asked for one number per item: `- [ ] Add 12 and 7.` and `- [ ] Triple the first answer.`. The commands ran from the root of the worktree, with the absolute path variable from the user documentation:

```bash
python3 -I "$runner" run on.md --threshold 0.1
python3 -I "$runner" task-off off.md
python3 -I "$runner" run off.md --threshold 0.1
python3 -I "$runner" status on.md
```

- **Handoff on and off.** One call finished both items, 19 and then 57, and recorded `start` and `handoff`. With handoff off for the task, the results were the same and the record shows `start` and `continue`. After each process exited, the runner checked that the host session in the initialization, the answer and the success result was the expected one, and that tools and MCP were empty. The repository holds no user identifiers or run logs.
- **Step by step.** With two new plans, the first item ran with `--one` and `resume` then handed over. After a global `off`, another task finished in its original session; after `on`, automatic handoff was enabled again. In both groups the second item gave 57.
- **Threshold.** The short tasks only tested a lowered threshold. The default of 35% is covered by the deterministic tests.
- **Cost of `status`.** Three reads in a row on one small worktree took 285, 270 and 277 milliseconds, including process start. No startup scan was added. Large repositories and provider latency were not measured.

## Security and limits

- **What protects what.** The worktree lock keeps one runner at a time, the settings lock orders switching off against starting, and the snapshots around each turn show whether the evidence is current. Results are kept in a private directory and replaced atomically. The checksum finds accidental damage.
- **What is trusted.** The user's home directory, local file locks, a trusted worktree and the installed host. Files ignored by Git and evidence outside the repository need a separate check.
- **What leaves the machine.** A plan goes to the provider only on an explicit run. Progress, errors and state paths do not go into shared Git text.
- **What never counts as success.** A timeout, a cancel, or an answer that cannot be verified.
- **Window size.** The runner relies on the usage the provider reported last. The 128 KiB limit on a request does not guarantee that it fits every model.
- **Not covered.** This was a first security check and an independent implementation review, with no dedicated security audit. Ordinary interactive Orca and Codex sessions have no proven way to hand over exclusive control, so they keep their session, plan updates and compaction. No second development task was started, and nothing was deployed, released or merged.
