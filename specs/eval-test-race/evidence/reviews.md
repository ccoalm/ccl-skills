# A random failure in one evaluation test

`test_a_guard_trip_on_the_last_samples_is_not_a_stop` failed once in CI and passed on a rerun of the same commit. It starts three samples that each report the usage limit as reached and expects all three to run. The runner refuses to launch a sample once a finished one has reported that. The test failed when two samples finished before the third started.

The fake client now waits until all three samples have started. The runner is unchanged.

Results on temporary copies:

- One launch delayed by 4 seconds: the old test fails with `3 != 0`, as in CI, and the new test passes.
- The runner changed to report an early stop although every sample ran: the new test fails.
- Only two samples run at once: the new test fails.

## Reviews

All passes were answered by Gemini. The result files are as returned, except that the local diagnostics path is removed.

| Pass | Commit | Findings |
| --- | --- | --- |
| Review | `6e67411a` | 1 P2, 1 P3 |
| Challenge | `6e67411a` | 1 P2 |
| Delta | `6cfb4b42` | none |

- P2, both passes: a sample that gave up waiting was still counted, so the test could pass without testing the guard. Fixed: every sample must be valid and report the limit.
- P3: a sample that gave up leaves its marker behind. Not changed: such a sample is invalid, so the new assertion already fails the test.
