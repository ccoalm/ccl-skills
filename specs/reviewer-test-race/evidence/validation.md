# Checks of the fix for tests that read a file too early

## Cause

CI on `main` failed once in `ControllerAttempt.test_a14_sigterm_to_the_controller_stops_kimi` with `ValueError: invalid literal for int() with base 10: ''`. The same content had passed on the pull request.

A test starts a stand-in for the reviewer program. A child process of the stand-in writes its process number to a file. The test waits until the file exists, stops the program and then reads the number, to check that the child is gone. But the file exists, empty, before the number is in it. If the test acts in that moment, the child is stopped before it writes, and the file stays empty.

The code under test was correct. It stopped the child as it should.

## The tests fail without the fix

Each file was held empty for 1.5 seconds between its creation and its content. The pause was added in copies of the repository, in the same way before and after the fix.

| Test | Before the fix | After the fix |
| --- | --- | --- |
| `test_claude_packet.py`: `test_a14_sigterm_to_the_controller_stops_claude` | Fails: `invalid literal for int()` | Passes |
| `test_claude_packet.py`: `test_b9_sigterm_during_consult_reaps_claude_and_reports` | Fails: `invalid literal for int()` | Passes |
| `test_kimi_packet.py`: `test_a14_sigterm_to_the_controller_stops_kimi` | Fails: `invalid literal for int()` | Passes |
| `test_opencode_packet.py`: `test_a14_sigterm_to_the_controller_stops_opencode` | Fails: `invalid literal for int()` | Passes |
| `test_codex_packet.py`: `test_a14_sigterm_to_the_controller_stops_codex` | Fails: `invalid literal for int()` | Passes |
| `test_abort_leak_readiness.py`: `test_actual_hang_is_selectable` | Fails: finds no process, for Claude and for Kimi | Passes |
| `test_skill_effectiveness_trial.py`: `test_provider_subprocess_is_reaped_in_popen_signal_window` | Fails: the file is empty | Passes |

## The tests still notice a child that survives

In a copy, the product was changed to stop only the reviewer program and not its children. The four tests for Claude, Kimi and OpenCode then fail with `True is not false`, as they should. With `eval/skill-effectiveness/provider_probe.py` changed in the same way, the signal-window test fails too. The assertions of all seven tests are unchanged.

## Other places that wait for a file

All tracked scripts were searched for loops that wait for a file.

| Place | Decision | Reason |
| --- | --- | --- |
| `eval/skill-effectiveness/trial.py:1274` | No change | Not a wait. It looks for the nearest parent folder that exists |
| `eval/test_skill_effectiveness_trial.py:6595` | Fixed | Stops the child as soon as the file exists, and the content is read afterwards |
| `hooks/test_merge_guard_grant.py:391` | No change | The file has no content; only its existence counts |
| `scripts/test_select_affected_tests.py:1851` | No change | The content is never read |
| `skills/code-review/scripts/test_dsh_packet.py:1067` | No change | Waits for a second file that is written after the process number is complete, and does not read that second file. Passes with the pause |
| `skills/code-review/scripts/test_codex_packet.py:831` | Fixed | Reads the process number as soon as the file exists |
| `skills/code-review/scripts/test_abort_leak_readiness.py:137` | Fixed in the stand-ins for Claude and Kimi | Reads the content as soon as the file exists |
| `skills/code-review/scripts/test_abort_leak_readiness.py:85` | No change | The content is never read |
| `skills/worktree-isolation/scripts/test_orca_cleanup.py:31` | No change | The product asks again until the message is complete. All 24 tests pass with the pause |
| `packages/ccl-skills-npm/test/opencode-auto-update.test.mjs:357` | No change | The signal does not stop the thread that writes, and the content is read after the program has ended. Passes with the pause |
| `packages/ccl-skills-npm/test/interruption.test.mjs:152`, `hooks/test_long_session.py:512` | No change | The files have no content |
| `skills/skill-extraction-workflow/scripts/test_eval_runtime.py:223` | No change | Nothing stops the writer for several seconds, and the content is read after that |
| `skills/skill-extraction-workflow/scripts/test_eval_runtime.py:279`, `skills/code-review/scripts/test_review_gate.sh:4660`, `hooks/test_session_start.sh:371`, and the log waits in `eval/test_skill_effectiveness_trial.py` | No change | They already wait for content, not only for the file |

## Suites

| Command | Commit | Result |
| --- | --- | --- |
| `python3 test_claude_packet.py` | `872c57ac` | 68 tests pass |
| `python3 test_kimi_packet.py` | `872c57ac` | 80 tests pass |
| `python3 test_opencode_packet.py` | `872c57ac` | 73 tests pass |
| `python3 test_abort_leak_readiness.py` | `872c57ac` | Passes |
| `python3 test_codex_packet.py` | `e4f7bd13` | 65 tests pass; its file is the same in `872c57ac` |
| `python3 -m unittest eval.test_skill_effectiveness_trial` | `e4f7bd13` | 71 tests pass; its file is the same in `872c57ac` |

`test_trial_artifact_is_hash_bound_atomic_and_resumable` in the last suite fails when new files are private by default (`umask 077`), and passes with `umask 022`. This has nothing to do with the change.

## Reviews

An independent reviewer (Gemini) read the change.

| Pass | Commit | Findings | Result |
| --- | --- | --- | --- |
| Review | `e4f7bd13` | 2 | [review.json](review.json) |
| Challenge: an attempt to break the change | `872c57ac` | 0 | [challenge.json](challenge.json) |

What became of each finding:

1. **P3: the file was renamed without being closed first.** Correct. The usual Python closes it at once, but the tests should not depend on that. The file is now closed before it is renamed.
2. **P3: the cleanup test of `worktree-isolation` may read an empty receipt.** Not changed. The reviewer could not show a failure either, and all 24 tests pass with the pause, because the product asks again until the message is complete.
