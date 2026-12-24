# Checks of the fix for cleanup tests that read a command line too early

## Cause

CI on `main` failed once in `test_refusal_names_the_process_without_later_arguments`: the message named a process with `node []` where the test expected its command line. The same content had passed on the pull request.

When a test starts a process, Python returns as soon as the new program has replaced the old one. The system sets the new command line a moment later. In between, `/proc/<pid>/cmdline` is empty, although `/proc/<pid>/exe` already names the new program. The tests looked in that moment.

## The tests fail without the fix

In the `Transport` tests every command line now stays empty for the first five looks. Each wait was then removed in a copy:

| Wait removed | Tests that fail |
| --- | --- |
| None | None; all 8 pass |
| In `spawn` | `test_context_mode_helper_and_bun_child_are_allowed`, `test_each_predicate_is_needed`, `test_many_occupants_are_listed_and_cut`, `test_node_and_bun_child_pass_together`, `test_refusal_names_the_process_without_later_arguments` |
| In `child` | `test_context_mode_helper_and_bun_child_are_allowed`, `test_node_and_bun_child_pass_together` |
| In `test_occupant_without_stdin_is_named` | That test, with `node []` as in CI |
| All three | All six tests above |

A first version kept only the first look empty. The test without stdin then passed without its wait, because the cleanup looks twice. That is why it is five looks.

## Repeated runs

The `Transport` tests, run 64 at a time on 32 cores:

| Version | Runs | Failed |
| --- | --- | --- |
| Before the fix | 600 | 16 |
| After the fix, without the forced empty looks | 600 | 0 |
| After the fix | 600 | 0 |

Before the fix, 2 of 300 runs also failed with only 4 at a time.

## The cleanup errs on the safe side

`tool_transport` in `orca_cleanup.py` decides whether a process is a helper that may be running while the worktree is removed. It was called with 60 combinations of program, input, folder and parent, each with an empty command line and with five others. With an empty command line it accepts only `codex-code-mode-host` on a pipe, which it knows by the name of the program and accepts with any command line. Every other process counts as a stranger, and the worktree is kept. `describe` then shows an empty name. The cleanup is therefore unchanged.

## Other tests that look at a new process

All tracked scripts were searched for `/proc`, `ps`, `pgrep`, `pkill` and `lsof`.

| Place | Decision | Reason |
| --- | --- | --- |
| `spawn` in `test_orca_cleanup.py` | Fixed | Returned the process at once |
| `child` in `test_orca_cleanup.py` | Fixed | Waited for the name of the program, which is set before the command line |
| `test_occupant_without_stdin_is_named` in `test_orca_cleanup.py` | Fixed | Starts its process without `spawn` |
| The `external`, `background`, `outside` and `detached` cases in `test_orca_cleanup.py` | No change | They check that the cleanup refuses or removes, not the name of the process; an empty command line gives the same answer |
| `skills/code-review/scripts/test_review_gate.sh`, `skills/code-review/scripts/test_review_gate_abort_leak.sh` | No change | They read the command line only of programs that have already written a file of their own, or search all processes again and again |
| `scripts/test_select_affected_tests.py`, `test_eval_runtime.py`, `test_acp_packet.py`, `test_claude_packet.py`, `test_codex_packet.py`, `test_dsh_packet.py`, `test_kimi_packet.py`, `test_opencode_packet.py`, `test_review_scratch_cleanup.py`, `test_review_diff.sh` | No change | They read the state, start time or group of a process, which exist from its start, or nothing about a process |

## A process that was left running

`test_occupant_without_stdin_is_named` stopped the shell it had started, but not the `sleep 30` of that shell. In 40 runs the old test left 2 of them running. With the new wait and the old way of stopping it would have been 23, because the shell has time to start the `sleep`. The test now stops both, and 40 runs leave none.

## Suites

All on `04d3d22b`:

| Command | Result |
| --- | --- |
| `CCL_SKILL_BASE_REF=origin/main make test-affected` | Passes |
| `python3 skills/worktree-isolation/scripts/test_orca_cleanup.py`, as part of it | 25 tests pass |

## Reviews

An independent reviewer (Gemini) read the change.

| Pass | Commit | Findings | Result |
| --- | --- | --- | --- |
| Review | `04d3d22b` | 0 | [review.json](review.json) |
| Challenge: an attempt to break the change | `04d3d22b` | 0 | [challenge.json](challenge.json) |
